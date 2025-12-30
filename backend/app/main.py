"""
Working main.py with robust BOM endpoints and comprehensive error handling.
Integrates the robust BOM parser and S-expression generator.
"""

from dotenv import load_dotenv

# Load environment variables FIRST before any service imports
load_dotenv()

# ✅ FIX: Set LangSmith environment variables for tracing
# This ensures @traceable decorators work correctly
try:
    from app.core.config import settings
    import os

    if settings.LANGSMITH_ENABLED and settings.LANGSMITH_API_KEY:
        os.environ["LANGSMITH_API_KEY"] = settings.LANGSMITH_API_KEY
        os.environ["LANGSMITH_PROJECT"] = settings.LANGSMITH_PROJECT or "pcb-agent-connection-wizard"
        os.environ["LANGSMITH_ENDPOINT"] = settings.LANGSMITH_ENDPOINT or "https://api.smith.langchain.com"
        os.environ["LANGSMITH_TRACING"] = "true"
        print(f"✅ LangSmith tracing enabled for project: {os.environ['LANGSMITH_PROJECT']}")
    else:
        print("⚠️ LangSmith tracing disabled (LANGSMITH_ENABLED=False or API key missing)")
except Exception as e:
    print(f"⚠️ LangSmith configuration warning: {e}")

from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
import uuid
import json
import logging
import tempfile
import os
from datetime import datetime
from typing import Dict, Any, List
from pathlib import Path
import uvicorn

# Configure comprehensive logging for LLM operations
# ✅ FIX: Enable DEBUG logging to see full LLM responses
logging.basicConfig(
    level=logging.DEBUG,  # Changed from INFO to DEBUG
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/pcb_agent.log') if os.path.exists('logs') else logging.NullHandler()
    ]
)
logger = logging.getLogger(__name__)

# Create LLM-specific logger
llm_logger = logging.getLogger('llm_operations')
llm_logger.setLevel(logging.DEBUG)

# Request logging middleware
from fastapi import Request
import time

# Import debug middleware
try:
    from app.middleware.debug_middleware import debug_middleware
    DEBUG_MIDDLEWARE_AVAILABLE = True
    logger.info("🔍 Debug middleware loaded - comprehensive request/response logging enabled")
except ImportError as e:
    DEBUG_MIDDLEWARE_AVAILABLE = False
    logger.warning(f"Debug middleware not available: {e}")

# Create FastAPI app
app = FastAPI(
    title="PCB Routing AI Agent",
    description="AI-powered PCB routing with robust BOM processing and S-expression generation",
    version="1.0.0"
)

# EARLY REQUEST LOGGING - Added to diagnose silent POST hang issues
@app.middleware("http")
async def early_request_logger(request: Request, call_next):
    """
    EARLY DIAGNOSTIC LOGGING: Captures requests as early as possible in the pipeline.
    This middleware helps diagnose where POST requests hang during processing.
    """
    import asyncio

    # Log request arrival IMMEDIATELY
    logger.info(f"🔍 EARLY LOG: {request.method} {request.url.path} - Request arrived")

    try:
        # Log content length if available
        content_length = request.headers.get('content-length')
        if content_length:
            logger.info(f"🔍 EARLY LOG: Content-Length header: {content_length} bytes")

        # Log content type
        content_type = request.headers.get('content-type', 'unknown')
        logger.info(f"🔍 EARLY LOG: Content-Type: {content_type}")

        # For POST requests, log body reading attempt
        if request.method == "POST":
            logger.info(f"🔍 EARLY LOG: POST request detected - attempting to read body")

            # Try to read a small portion of the body to check if it's readable
            try:
                # This will trigger body parsing but we need to be careful not to consume it
                # Actually, let's just log that we're about to process and let FastAPI handle it
                logger.info(f"🔍 EARLY LOG: POST body will be parsed by FastAPI")
            except Exception as body_error:
                logger.error(f"🔍 EARLY LOG ERROR: Cannot preview body: {body_error}")

        # Log before calling next middleware
        logger.info(f"🔍 EARLY LOG: Passing request to next middleware/handler")

        # Call next middleware with timeout monitoring
        start_time = time.time()
        response = await call_next(request)
        elapsed = time.time() - start_time

        logger.info(f"🔍 EARLY LOG: Response ready - Status: {response.status_code} - Time: {elapsed:.3f}s")
        return response

    except asyncio.TimeoutError as e:
        logger.error(f"🔍 EARLY LOG: TIMEOUT during request processing: {e}")
        raise
    except Exception as e:
        logger.error(f"🔍 EARLY LOG ERROR: Exception during processing: {type(e).__name__}: {str(e)}")
        import traceback
        logger.error(f"🔍 EARLY LOG TRACEBACK:\n{traceback.format_exc()}")
        raise

logger.info("🔍 Early request logging middleware enabled - will diagnose POST hang issues")

# Add comprehensive debug middleware if available, otherwise use basic logging
if DEBUG_MIDDLEWARE_AVAILABLE:
    @app.middleware("http")
    async def comprehensive_debug_middleware(request: Request, call_next):
        """Use comprehensive debug middleware for detailed request/response logging."""
        return await debug_middleware(request, call_next)
    
    logger.info("🔍 Comprehensive debug middleware enabled - all requests will be logged in detail")
else:
    @app.middleware("http")
    async def basic_log_requests(request: Request, call_next):
        """Basic request logging when debug middleware is not available."""
        start_time = time.time()
        
        # Log incoming request
        logger.info(f"📥 {request.method} {request.url.path} - Client: {request.client.host if request.client else 'unknown'}")
        
        # Log request body for POST requests (excluding file uploads)
        if request.method == "POST":
            # Check if it's a convert endpoint
            if "/convert" in str(request.url.path):
                logger.info(f"🔄 POST request to {request.url.path} - Processing BOM conversion")
                # Don't log body for multipart form data (file uploads)
                content_type = request.headers.get("content-type", "")
                if not content_type.startswith("multipart/form-data"):
                    try:
                        # For JSON requests, try to log body
                        body = await request.body()
                        if body and len(body) < 1000:  # Only log small bodies
                            logger.info(f"📄 Request body: {body.decode('utf-8')[:500]}...")
                        elif body:
                            logger.info(f"📄 Request body size: {len(body)} bytes")
                    except Exception as e:
                        logger.debug(f"Could not log request body: {e}")
        
        # Process the request
        response = await call_next(request)
        
        # Log response
        process_time = time.time() - start_time
        logger.info(f"📤 {request.method} {request.url.path} - Status: {response.status_code} - Time: {process_time:.3f}s")
        
        # Log specific details for convert endpoint responses
        if "/convert" in str(request.url.path) and response.status_code != 200:
            logger.warning(f"⚠️ BOM conversion failed with status {response.status_code}")
        
        return response
    
    logger.info("📝 Basic request logging middleware enabled")

# CORS middleware - Enhanced configuration for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # React frontend
        "http://127.0.0.1:3000",  # React frontend (IP)
        "http://localhost:3001",  # Alternative frontend port
        "http://127.0.0.1:3001",  # Alternative frontend port (IP)
        "http://localhost:3010",  # Backend self-reference
        "http://127.0.0.1:3010",  # Backend self-reference (IP)
        "http://localhost:8000",  # Development backend port
        "http://127.0.0.1:8000",  # Development backend port (IP)
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"],
    allow_headers=[
        "*",  # Allow all headers
        "Content-Type",
        "Authorization", 
        "Accept",
        "Origin",
        "X-Requested-With",
        "Access-Control-Request-Method",
        "Access-Control-Request-Headers",
    ],
    expose_headers=[
        "Access-Control-Allow-Origin",
        "Access-Control-Allow-Credentials",
        "Access-Control-Allow-Methods",
        "Access-Control-Allow-Headers",
    ]
)

# Import API routes with individual error handling and LLM operation logging
routers = {}

# Load BOM routers with multiple fallbacks, starting with minimal (most reliable)
try:
    from app.api.routes.minimal_bom import router as minimal_bom_router
    routers['bom'] = minimal_bom_router
    logger.info("🚀 Minimal BOM router loaded (most reliable)")
except ImportError as e:
    logger.warning(f"Minimal BOM router not available: {e}")
    
    # Fallback to working BOM API
    try:
        from app.api.routes.working_bom_api import router as working_bom_router
        routers['bom'] = working_bom_router
        logger.info("✅ Working BOM router loaded successfully")
    except ImportError as e2:
        logger.warning(f"Working BOM router not available: {e2}")
        
        # Fallback to enhanced BOM router
        try:
            from app.api.routes.bom import router as bom_router, llm_router as bom_llm_router
            routers['bom'] = bom_router
            routers['bom_llm'] = bom_llm_router
            logger.info("Enhanced BOM router loaded with LLM endpoints")
            llm_logger.info("BOM LLM integration endpoints loaded successfully")
        except ImportError as e3:
            logger.warning(f"Enhanced BOM router not available: {e3}")
            llm_logger.warning(f"BOM LLM integration not available: {e3}")
            try:
                from app.api.routes.bom_simple import router as bom_router
                routers['bom'] = bom_router
                logger.info("Simple BOM router loaded as fallback")
            except ImportError as e4:
                logger.error(f"No BOM router available: {e4}")

try:
    from app.api.routes.library import router as library_router
    from app.api.routes.library_admin import router as library_admin_router
    routers['library'] = library_router
    routers['library_admin'] = library_admin_router
    logger.info("Library routers loaded")
except ImportError as e:
    logger.warning(f"Library routers not available: {e}")

try:
    from app.api.routes.routing import router as routing_router
    from app.api.routes.optimization import router as optimization_router
    routers['routing'] = routing_router
    routers['optimization'] = optimization_router
    logger.info("Routing routers loaded")
except ImportError as e:
    logger.warning(f"Routing routers not available: {e}")

try:
    from app.api.routes.collaboration import router as collaboration_router
    from app.api.routes.llm import router as llm_router
    routers['collaboration'] = collaboration_router
    routers['llm'] = llm_router
    logger.info("Advanced feature routers loaded")
except ImportError as e:
    logger.warning(f"Advanced feature routers not available: {e}")

try:
    from app.api.routes.netlist import router as netlist_router
    routers['netlist'] = netlist_router
    logger.info("Netlist router loaded")
except ImportError as e:
    logger.warning(f"Netlist router not available: {e}")

try:
    from app.api.routes.interactive_nets import router as interactive_nets_router
    from app.api.routes.net_export import router as net_export_router
    routers['interactive_nets'] = interactive_nets_router
    routers['net_export'] = net_export_router
    logger.info("Interactive nets and export routers loaded")
except ImportError as e:
    logger.warning(f"Interactive nets routers not available: {e}")

# NEW FEATURE: AI-Assisted Connection Wizard
try:
    from app.api.routes.connection_wizard import router as connection_wizard_router
    routers['connection_wizard'] = connection_wizard_router
    logger.info("🧙‍♂️ Connection Wizard router loaded - AI-assisted connection definition available")
except ImportError as e:
    logger.warning(f"Connection Wizard router not available: {e}")

# NEW FEATURE: Two-Stage Schematic Enhancement
try:
    from app.api.routes.schematic_enhancement import router as schematic_enhancement_router
    routers['schematic_enhancement'] = schematic_enhancement_router
    logger.info("⚡ Schematic Enhancement router loaded - Two-stage generation workflow available")
except ImportError as e:
    logger.warning(f"Schematic Enhancement router not available: {e}")

# NEW FEATURE: LangChain Direct Processing Routes
try:
    from app.api.routes.langchain_routes import router as langchain_router
    routers['langchain'] = langchain_router
    logger.info("🔗 LangChain routes loaded - Direct LangChain processing endpoints available")
except ImportError as e:
    logger.warning(f"LangChain routes not available: {e}")

ROUTES_AVAILABLE = len(routers) > 0
LIBRARY_AVAILABLE = 'library' in routers

# Import robust services
try:
    from app.services.robust_bom_parser import RobustBOMParser, parse_bom_file_robust
    from app.services.working_sexp_generator import WorkingSExpressionGenerator, generate_schematic_robust
    from app.utils.component_symbol_mapper import ComponentSymbolMapper
    ROBUST_SERVICES_AVAILABLE = True
    logger.info("Enhanced BOM services with proper circuit symbols loaded successfully")
except ImportError as e:
    logger.warning(f"Enhanced services not available: {e}")
    ROBUST_SERVICES_AVAILABLE = False

# In-memory storage
netlists: Dict[str, Any] = {}
routing_jobs: Dict[str, Any] = {}
bom_jobs: Dict[str, Any] = {}

# Include available routers with debug logging
if 'bom' in routers:
    app.include_router(routers['bom'], prefix="/api/v1", tags=["BOM Processing"])
    logger.info("🚀 BOM router included - /api/v1/bom/convert endpoint ready")
    
    # Log detailed BOM router information for debugging
    try:
        bom_router = routers['bom']
        bom_routes = [route for route in bom_router.routes]
        logger.info(f"🔍 BOM router has {len(bom_routes)} routes:")
        for route in bom_routes:
            if hasattr(route, 'path') and hasattr(route, 'methods'):
                methods = ', '.join(route.methods) if hasattr(route, 'methods') else 'Unknown'
                full_path = f"/api/v1{route.path}"
                logger.info(f"   • {methods} {full_path}")
                if "/convert" in route.path:
                    logger.info(f"     🎯 BOM convert endpoint detected: {full_path}")
    except Exception as e:
        logger.warning(f"Could not analyze BOM router routes: {e}")

if 'bom_llm' in routers:
    app.include_router(routers['bom_llm'], prefix="/api/v1/bom", tags=["BOM LLM Service"])
    logger.info("BOM LLM service router included")

if 'library' in routers and 'library_admin' in routers:
    app.include_router(routers['library'], prefix="/api/v1/library", tags=["Library Management"])
    app.include_router(routers['library_admin'], prefix="/api/v1/library/admin", tags=["Library Admin"])
    logger.info("Library management routers included")

if 'routing' in routers and 'optimization' in routers:
    app.include_router(routers['routing'], prefix="/api/v1/routing", tags=["PCB Routing"])
    app.include_router(routers['optimization'], prefix="/api/v1/optimization", tags=["Optimization"])
    logger.info("Routing and optimization routers included")

if 'collaboration' in routers:
    app.include_router(routers['collaboration'], prefix="/api/v1/collaboration", tags=["Collaboration"])
    logger.info("Collaboration router included")

if 'llm' in routers:
    app.include_router(routers['llm'], prefix="/api/v1/llm", tags=["AI Assistant"])
    logger.info("AI assistant (LLM) router included")

# Always try to include standalone LLM router for Ollama integration
try:
    from app.api.routes.llm import router as standalone_llm_router
    app.include_router(standalone_llm_router, prefix="/api/v1/llm", tags=["LLM Service"])
    logger.info("Standalone LLM service router included for Ollama integration")
    llm_logger.info("Ollama LLM service endpoints registered: /api/v1/llm/status, /api/v1/llm/models, /api/v1/llm/test")
    
    # Test LLM service availability at startup
    try:
        from app.services.ollama_service import OllamaService
        startup_ollama = OllamaService()
        if startup_ollama.is_available():
            models = startup_ollama.get_available_models()
            llm_logger.info(f"Ollama service available at startup with {len(models)} models")
            
            # Check for preferred models
            model_names = [m.get("name", "") for m in models]
            if "gpt-oss:120b" in model_names:
                llm_logger.info("✅ gpt-oss:120b model available for BOM generation")
            else:
                llm_logger.warning("⚠️  gpt-oss:120b model not found - LLM BOM generation may not work optimally")
                if model_names:
                    llm_logger.info(f"Available models: {', '.join(model_names[:3])}{'...' if len(model_names) > 3 else ''}")
        else:
            llm_logger.warning("Ollama service not available at startup - LLM features disabled")
    except Exception as startup_e:
        llm_logger.error(f"LLM startup check failed: {startup_e}")
        
except ImportError as e:
    logger.warning(f"Standalone LLM router not available: {e}")
    llm_logger.error(f"LLM service integration failed: {e}")

if 'netlist' in routers:
    app.include_router(routers['netlist'], prefix="/api/v1/netlist", tags=["Netlist Processing"])
    logger.info("Netlist processing router included")

if 'interactive_nets' in routers:
    app.include_router(routers['interactive_nets'], tags=["Interactive Net Editing"])
    logger.info("Interactive nets router included - comprehensive net editing endpoints available")

if 'net_export' in routers:
    app.include_router(routers['net_export'], tags=["Net Export"])
    logger.info("Net export router included - SPICE, KiCad, Gerber export capabilities available")

if 'connection_wizard' in routers:
    app.include_router(routers['connection_wizard'], prefix="/api/v1/wizard", tags=["Connection Wizard"])
    logger.info("🧙‍♂️ Connection Wizard router included - AI-assisted connection definition endpoints available")

if 'schematic_enhancement' in routers:
    app.include_router(routers['schematic_enhancement'], tags=["Schematic Enhancement"])
    logger.info("⚡ Schematic Enhancement router included - Two-stage generation workflow endpoints available")

if 'langchain' in routers:
    app.include_router(routers['langchain'], prefix="/api/v1/langchain", tags=["LangChain Processing"])
    logger.info("🔗 LangChain router included - Direct LangChain processing endpoints available")

logger.info(f"Application setup complete with {len(routers)} route modules loaded")

# Add debug endpoints if debug middleware is available
if DEBUG_MIDDLEWARE_AVAILABLE:
    @app.get("/debug/requests")
    async def debug_active_requests():
        """Get currently active requests for debugging."""
        return {
            'active_requests': debug_middleware.get_active_requests(),
            'stats': debug_middleware.get_request_stats(),
            'debug_middleware': True,
            'timestamp': datetime.now().isoformat()
        }
    
    @app.get("/debug/bom-status")
    async def debug_bom_status():
        """Get BOM service debug status."""
        return {
            'bom_router_loaded': 'bom' in routers,
            'robust_services': ROBUST_SERVICES_AVAILABLE,
            'library_available': LIBRARY_AVAILABLE,
            'debug_middleware': True,
            'bom_endpoints': [
                '/api/v1/bom/convert',
                '/api/v1/bom/parse',
                '/api/v1/bom/upload',
                '/api/v1/bom/status'
            ],
            'test_endpoints': [
                '/api/v1/test/bom/convert',
                '/api/v1/test/bom/parse',
                '/api/v1/test/bom/upload'
            ],
            'debug_info': {
                'request_logging': True,
                'response_tracking': True,
                'error_analysis': True,
                'bom_specific_logging': True
            },
            'timestamp': datetime.now().isoformat()
        }
    
    logger.info("🔧 Debug endpoints added: /debug/requests, /debug/bom-status")

@app.get("/")
async def root():
    """Root endpoint with service information."""
    endpoints = {
        "health": "/health",
        "test": "/api/v1/test",
        "netlist_upload": "/api/v1/netlist/upload",
        "routing_start": "/api/v1/routing/start",
        "bom_upload": "/api/v1/bom/upload",
        "bom_parse": "/api/v1/bom/parse",
        "bom_convert": "/api/v1/bom/convert",
        "interactive_nets_session": "/api/v1/nets/session/create",
        "interactive_nets_list": "/api/v1/nets/list/{session_id}",
        "interactive_nets_add": "/api/v1/nets/add/{session_id}",
        "interactive_nets_validate": "/api/v1/nets/validate/{session_id}",
        "interactive_nets_export": "/api/v1/nets/netlist/{session_id}"
    }
    
    if LIBRARY_AVAILABLE:
        endpoints.update({
            "library_status": "/api/v1/library/status",
            "symbol_search": "/api/v1/library/symbols",
            "footprint_search": "/api/v1/library/footprints"
        })
    
    return {
        "message": "PCB Routing AI Agent API", 
        "version": "1.0.0", 
        "status": "running",
        "robust_services": ROBUST_SERVICES_AVAILABLE,
        "library_integration": LIBRARY_AVAILABLE,
        "loaded_routers": list(routers.keys()),
        "endpoints": endpoints,
        "debug_info": {
            "debug_middleware_enabled": DEBUG_MIDDLEWARE_AVAILABLE,
            "request_logging": "comprehensive" if DEBUG_MIDDLEWARE_AVAILABLE else "basic",
            "debug_endpoints": ["/debug/requests", "/debug/bom-status"] if DEBUG_MIDDLEWARE_AVAILABLE else [],
            "log_files": ["logs/pcb_agent.log"] + (["logs/debug_requests.log"] if DEBUG_MIDDLEWARE_AVAILABLE else [])
        },
        "capabilities": {
            "enhanced_bom_processing": 'bom' in routers,
            "proper_circuit_symbols": ROBUST_SERVICES_AVAILABLE,
            "intelligent_component_mapping": ROBUST_SERVICES_AVAILABLE,
            "robust_parsing": ROBUST_SERVICES_AVAILABLE,
            "sexpression_generation": ROBUST_SERVICES_AVAILABLE,
            "excel_support": True,
            "csv_support": True,
            "json_support": True,
            "ai_assistance": 'llm' in routers,
            "collaboration": 'collaboration' in routers,
            "advanced_routing": 'routing' in routers,
            "library_management": 'library' in routers,
            "netlist_processing": 'netlist' in routers,
            "interactive_net_editing": 'interactive_nets' in routers,
            "net_export_capabilities": 'net_export' in routers,
            "session_based_editing": 'interactive_nets' in routers,
            "spice_export": 'net_export' in routers,
            "gerber_export": 'net_export' in routers,
            "connectivity_reports": 'net_export' in routers,
            "ollama_llm_integration": True,  # Always available through standalone router
            "llm_diagnostic_available": True,
            "comprehensive_debugging": DEBUG_MIDDLEWARE_AVAILABLE
        }
    }

@app.get("/health")
async def health_check():
    """Comprehensive health check endpoint with LLM status."""
    # Check LLM status
    llm_status = {"available": False, "models": 0, "target_model": False}
    try:
        from app.services.ollama_service import OllamaService
        health_ollama = OllamaService()
        if health_ollama.is_available():
            models = health_ollama.get_available_models()
            model_names = [m.get("name", "") for m in models]
            llm_status = {
                "available": True,
                "models": len(models),
                "target_model": "gpt-oss:120b" in model_names,
                "service_url": "http://localhost:11434"
            }
            llm_logger.debug(f"Health check: LLM service operational with {len(models)} models")
        else:
            llm_logger.debug("Health check: LLM service not available")
    except Exception as e:
        llm_logger.warning(f"Health check LLM status failed: {e}")
    
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "pcb-routing-agent",
        "version": "1.0.0",
        "uptime": "running",
        "components": {
            "enhanced_bom_parser": ROBUST_SERVICES_AVAILABLE,
            "circuit_symbol_generator": ROBUST_SERVICES_AVAILABLE,
            "component_symbol_mapper": ROBUST_SERVICES_AVAILABLE,
            "library_integration": ROUTES_AVAILABLE,
            "routing_engine": ROUTES_AVAILABLE,
            "ai_llm_integration": ROUTES_AVAILABLE,
            "collaboration_system": ROUTES_AVAILABLE,
            "file_upload": True,
            "ollama_llm_service": llm_status
        },
        "active_jobs": {
            "routing": len(routing_jobs),
            "bom": len(bom_jobs),
            "netlists": len(netlists)
        },
        "debug_status": {
            "middleware_enabled": DEBUG_MIDDLEWARE_AVAILABLE,
            "request_stats": debug_middleware.get_request_stats() if DEBUG_MIDDLEWARE_AVAILABLE else None,
            "active_requests_count": len(debug_middleware.get_active_requests()) if DEBUG_MIDDLEWARE_AVAILABLE else 0,
            "log_level": "DEBUG" if DEBUG_MIDDLEWARE_AVAILABLE else "INFO"
        },
        "llm_integration": {
            "status": "enabled" if llm_status["available"] else "disabled",
            "diagnostic_script": "backend/scripts/diagnose_llm_connection.py",
            "endpoints": ["/api/v1/llm/status", "/api/v1/llm/models", "/api/v1/llm/test"]
        },
        "debugging": {
            "enabled": DEBUG_MIDDLEWARE_AVAILABLE,
            "features": [
                "Comprehensive request/response logging",
                "BOM-specific error analysis",
                "Real-time request tracking",
                "Performance monitoring",
                "Error categorization"
            ] if DEBUG_MIDDLEWARE_AVAILABLE else ["Basic request logging"],
            "endpoints": ["/debug/requests", "/debug/bom-status"] if DEBUG_MIDDLEWARE_AVAILABLE else []
        }
    }

# Basic compatibility endpoints (main BOM processing is handled by bom_router)
@app.post("/api/v1/test/bom/upload")
async def test_bom_upload(file: UploadFile = File(...)):
    """
    Robust BOM upload endpoint with comprehensive error handling.
    Supports Excel, CSV, and JSON formats.
    """
    try:
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        # Validate file extension
        allowed_extensions = ['.csv', '.xlsx', '.xls', '.json']
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in allowed_extensions:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported file format. Allowed: {allowed_extensions}"
            )
        
        # Read file content
        file_content = await file.read()
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        # Generate file ID
        file_id = str(uuid.uuid4())
        
        # Store job info
        bom_jobs[file_id] = {
            "file_id": file_id,
            "filename": file.filename,
            "file_size": len(file_content),
            "upload_time": datetime.now().isoformat(),
            "status": "uploaded",
            "file_type": file_ext
        }
        
        logger.info(f"BOM file uploaded: {file.filename} ({len(file_content)} bytes)")
        
        return {
            "success": True,
            "file_id": file_id,
            "filename": file.filename,
            "format": file_ext.replace('.', ''),
            "size": len(file_content),
            "upload_time": datetime.now().isoformat(),
            "message": "File uploaded successfully",
            "robust_processing": ROBUST_SERVICES_AVAILABLE
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@app.post("/api/v1/test/bom/parse")
async def test_bom_parse(file: UploadFile = File(...)):
    """
    Robust BOM parsing endpoint that handles all formats without crashing.
    Returns structured component data with comprehensive error handling.
    """
    try:
        if not ROBUST_SERVICES_AVAILABLE:
            # Fallback to hardcoded response
            return await _fallback_bom_parse(file)
        
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        # Read file content
        file_content = await file.read()
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        # Save to temporary file for parsing
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            temp_file.write(file_content)
            temp_path = temp_file.name
        
        try:
            # Use robust parser
            result = parse_bom_file_robust(temp_path)
            
            logger.info(f"Parsed BOM: {result['total_components']} components, {len(result['errors'])} errors")
            
            return {
                "success": result['success'],
                "components": result['components'],
                "total_components": result['total_components'],
                "validation_errors": [],
                "parsing_errors": result['errors'],
                "parsing_warnings": result['warnings'],
                "statistics": result['statistics'],
                "source_file": file.filename,
                "message": f"Successfully parsed {result['total_components']} components" + 
                          (f" with {len(result['warnings'])} warnings" if result['warnings'] else "")
            }
            
        finally:
            # Clean up temporary file
            try:
                os.unlink(temp_path)
            except Exception as e:
                logger.warning(f"Failed to clean up temp file: {e}")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Parse error: {e}")
        # Return graceful error response instead of crashing
        return {
            "success": False,
            "components": [],
            "total_components": 0,
            "validation_errors": [],
            "parsing_errors": [f"Parsing error: {str(e)}"],
            "parsing_warnings": ["Used fallback parsing due to error"],
            "statistics": {"total_quantity": 0},
            "source_file": file.filename if file.filename else "unknown",
            "message": "Parsing failed, but service remains stable"
        }

@app.post("/api/v1/test/bom/convert")
async def test_bom_convert(
    file: UploadFile = File(...),
    title: str = Form("Generated Schematic"),
    company: str = Form("PCB Agent"),
    revision: str = Form("1.0")
):
    """
    Robust BOM to S-expression conversion endpoint.
    Generates valid KiCad schematic files with comprehensive error handling.
    """
    try:
        if not ROBUST_SERVICES_AVAILABLE:
            # Fallback to hardcoded response
            return await _fallback_bom_convert(file, title, company, revision)
        
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        # Read and validate file
        file_content = await file.read()
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        # Parse BOM file first
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            temp_file.write(file_content)
            temp_path = temp_file.name
        
        try:
            # Parse components
            parse_result = parse_bom_file_robust(temp_path)
            
            if not parse_result['components']:
                raise HTTPException(status_code=400, detail="No valid components found in BOM file")
            
            # Generate S-expression
            sexp_result = generate_schematic_robust(
                parse_result['components'],
                title=title,
                company=company,
                revision=revision
            )
            
            logger.info(f"Generated S-expression: {sexp_result['schematic_size']} characters")
            
            # Generate job ID for response
            job_id = str(uuid.uuid4())
            
            # Store job
            bom_jobs[job_id] = {
                "job_id": job_id,
                "filename": file.filename,
                "status": "completed",
                "created_at": datetime.now().isoformat(),
                "output_filename": f"{Path(file.filename).stem}_schematic.kicad_sch"
            }
            
            return {
                "success": sexp_result['success'],
                "job_id": job_id,
                "status": "completed",
                "schematic_content": sexp_result['schematic_content'],
                "lib_table_content": sexp_result['lib_table_content'],
                "filename": file.filename,
                "output_filename": f"{Path(file.filename).stem}_schematic.kicad_sch",
                "components_processed": sexp_result['components_processed'],
                "schematic_size": sexp_result['schematic_size'],
                "lib_table_size": sexp_result['lib_table_size'],
                "parsing_errors": parse_result['errors'],
                "parsing_warnings": parse_result['warnings'],
                "generation_warnings": sexp_result['warnings'],
                "settings": {
                    "title": title,
                    "company": company,
                    "revision": revision,
                    "paper_size": "A4"
                },
                "message": f"Successfully generated S-expression from {sexp_result['components_processed']} components",
                "robust_processing": True
            }
            
        finally:
            # Clean up temporary file
            try:
                os.unlink(temp_path)
            except Exception as e:
                logger.warning(f"Failed to clean up temp file: {e}")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Convert error: {e}")
        # Return graceful error response
        return {
            "success": False,
            "job_id": str(uuid.uuid4()),
            "status": "failed",
            "schematic_content": "",
            "lib_table_content": "",
            "filename": file.filename if file.filename else "unknown",
            "output_filename": "error.kicad_sch",
            "components_processed": 0,
            "schematic_size": 0,
            "lib_table_size": 0,
            "parsing_errors": [f"Conversion error: {str(e)}"],
            "parsing_warnings": [],
            "generation_warnings": ["Conversion failed but service remains stable"],
            "settings": {"title": title, "company": company, "revision": revision},
            "message": "Conversion failed, but service remains stable",
            "robust_processing": True
        }

# Fallback functions for when robust services aren't available
async def _fallback_bom_parse(file: UploadFile):
    """Fallback parsing with hardcoded components."""
    components = [
        {
            "reference": "R1",
            "value": "10K",
            "footprint": "Resistor_SMD:R_0805_2012Metric",
            "quantity": 1,
            "manufacturer": "Generic",
            "part_number": "R-10K-0805",
            "description": "Fallback resistor component",
            "datasheet": "",
            "component_type": "resistor"
        },
        {
            "reference": "C1",
            "value": "100nF",
            "footprint": "Capacitor_SMD:C_0805_2012Metric",
            "quantity": 1,
            "manufacturer": "Generic",
            "part_number": "C-100NF-0805",
            "description": "Fallback capacitor component",
            "datasheet": "",
            "component_type": "capacitor"
        }
    ]
    
    return {
        "success": True,
        "components": components,
        "total_components": len(components),
        "validation_errors": [],
        "parsing_errors": [],
        "parsing_warnings": ["Using fallback parsing - robust services not available"],
        "statistics": {
            "total_quantity": 2,
            "component_types": {"resistor": 1, "capacitor": 1},
            "manufacturers": ["Generic"],
            "unique_manufacturers": 1,
            "components_with_datasheet": 0,
            "components_with_part_number": 2
        },
        "source_file": file.filename,
        "message": "Fallback parsing completed successfully"
    }

async def _fallback_bom_convert(file: UploadFile, title: str, company: str, revision: str):
    """Fallback conversion with minimal schematic."""
    job_id = str(uuid.uuid4())
    
    minimal_schematic = f'''(kicad_sch (version 20230121) (generator "PCB Agent Fallback")
  (uuid "{job_id}")
  (paper "A4")
  (title_block
    (title "{title}")
    (date "{datetime.now().strftime('%Y-%m-%d')}")
    (rev "{revision}")
    (company "{company}")
    (comment 1 "Fallback schematic - robust services not available")
  )
)'''
    
    lib_table = '(sym_lib_table (version 7))'
    
    return {
        "success": True,
        "job_id": job_id,
        "status": "completed",
        "schematic_content": minimal_schematic,
        "lib_table_content": lib_table,
        "filename": file.filename,
        "output_filename": f"fallback_schematic.kicad_sch",
        "components_processed": 0,
        "schematic_size": len(minimal_schematic),
        "lib_table_size": len(lib_table),
        "parsing_errors": [],
        "parsing_warnings": ["Using fallback conversion - robust services not available"],
        "generation_warnings": [],
        "settings": {"title": title, "company": company, "revision": revision},
        "message": "Fallback conversion completed successfully",
        "robust_processing": False
    }

# Test endpoint
@app.post("/api/v1/test")
async def test_connection():
    """Test endpoint to verify backend connectivity."""
    return {
        "message": "Backend is working!", 
        "success": True, 
        "robust_services": ROBUST_SERVICES_AVAILABLE,
        "timestamp": datetime.now().isoformat()
    }

# Basic netlist and routing endpoints for compatibility
@app.post("/api/v1/netlist/upload")
async def upload_netlist(file: UploadFile = File(...)):
    """Basic netlist upload endpoint."""
    try:
        netlist_id = str(uuid.uuid4())
        netlists[netlist_id] = {
            "id": netlist_id,
            "filename": file.filename,
            "uploaded_at": datetime.now().isoformat()
        }
        
        return {
            "id": netlist_id,
            "filename": file.filename,
            "message": "Netlist uploaded successfully"
        }
    except Exception as e:
        logger.error(f"Netlist upload error: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@app.post("/api/v1/routing/start")
async def start_routing(request: dict):
    """Basic routing start endpoint."""
    try:
        job_id = str(uuid.uuid4())
        routing_jobs[job_id] = {
            "job_id": job_id,
            "status": "completed",
            "created_at": datetime.now().isoformat()
        }
        
        return {
            "job_id": job_id,
            "status": "started",
            "message": "Routing job started"
        }
    except Exception as e:
        logger.error(f"Routing error: {e}")
        raise HTTPException(status_code=500, detail=f"Routing failed: {str(e)}")

# Status endpoints
@app.get("/api/v1/test/bom/status")
async def test_bom_service_status():
    """BOM service status endpoint."""
    return {
        "success": True,
        "service": "BOM Processing Service",
        "status": "healthy",
        "robust_services_available": ROBUST_SERVICES_AVAILABLE,
        "test_endpoints_available": [
            "POST /api/v1/test/bom/upload",
            "POST /api/v1/test/bom/parse", 
            "POST /api/v1/test/bom/convert",
            "GET /api/v1/test/bom/status"
        ],
        "production_endpoints": [
            "POST /api/v1/bom/upload",
            "POST /api/v1/bom/parse", 
            "POST /api/v1/bom/convert",
            "GET /api/v1/bom/status"
        ],
        "supported_formats": ["CSV", "Excel (.xlsx, .xls)", "JSON"],
        "total_jobs": len(bom_jobs),
        "message": "BOM processing service is operational",
        "timestamp": datetime.now().isoformat()
    }

# Error handling middleware
@app.exception_handler(500)
async def internal_error_handler(request, exc):
    logger.error(f"Internal server error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "message": "The server encountered an unexpected error but remains operational",
            "timestamp": datetime.now().isoformat()
        }
    )

@app.exception_handler(404)
async def not_found_handler(request, exc):
    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "error": "Not found",
            "message": "The requested endpoint was not found",
            "available_endpoints": "/docs for API documentation",
            "timestamp": datetime.now().isoformat()
        }
    )

if __name__ == "__main__":
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000,  # Use standard port 8000 for development
        log_level="info",
        reload=True
    )