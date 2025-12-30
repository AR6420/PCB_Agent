"""
Direct LLM Routes - NO PARSING
Completely bypasses parsing - just direct user input to LLM.
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(tags=["Direct LLM - No Parsing"])

@router.post("/process-connection-input")
async def process_connection_input(
    user_instructions: str = Form(..., description="Direct user input - NO PARSING"),
    base_schematic: str = Form("", description="Optional base schematic"),
    components: str = Form("[]", description="Optional components"),
    model: str = Form("tngtech/deepseek-r1t2-chimera:free", description="LLM model to use (OpenRouter API)")
) -> JSONResponse:
    """
    Direct user input to LLM - NO PARSING WHATSOEVER.
    """
    try:
        logger.info(f"Direct LLM processing - NO PARSING: {user_instructions[:50]}...")

        # Get direct LangChain service (for connection analysis only, not schematic generation)
        from app.services.langchain_schematic_service import get_langchain_service
        service = get_langchain_service()

        if not service:
            return JSONResponse(content={
                "success": False,
                "response": "LLM service not available",
                "ai_reasoning": "Service unavailable",
                "enhanced_schematic": None,
                "session_id": None,
                "validation": {"status": "failed", "issues": ["LLM service not available"]}
            })

        # DIRECT processing - NO PARSING
        result = service.process_connection_input(
            user_instructions=user_instructions,
            base_schematic=base_schematic,
            components=[],  # Ignore components - NO PARSING
            model=model
        )

        return JSONResponse(content=result)

    except Exception as e:
        logger.error(f"Error in direct LLM processing: {e}")
        return JSONResponse(content={
            "success": False,
            "response": f"Direct processing failed: {str(e)}",
            "ai_reasoning": "Error during direct processing",
            "enhanced_schematic": None,
            "session_id": None,
            "validation": {"status": "failed", "issues": [str(e)]}
        })

@router.post("/analyze-schematic")
async def analyze_schematic(
    schematic_content: str = Form(..., description="Direct schematic input - NO PARSING")
) -> JSONResponse:
    """
    Direct schematic analysis - NO PARSING.
    """
    try:
        from app.services.langchain_schematic_service import get_langchain_service
        service = get_langchain_service()

        if not service:
            return JSONResponse(content={
                "success": False,
                "error": "LLM service not available"
            })

        # DIRECT analysis - NO PARSING
        result = service.analyze_schematic(schematic_content)
        return JSONResponse(content=result)

    except Exception as e:
        logger.error(f"Error in direct analysis: {e}")
        return JSONResponse(content={
            "success": False,
            "error": str(e)
        })

@router.post("/enhance-schematic")
async def enhance_schematic(
    schematic_content: str = Form(..., description="Direct schematic input - NO PARSING"),
    enhancement_instructions: str = Form(..., description="Direct instructions - NO PARSING")
) -> JSONResponse:
    """
    Direct schematic enhancement - NO PARSING.
    """
    try:
        from app.services.langchain_schematic_service import get_langchain_service
        service = get_langchain_service()

        if not service:
            return JSONResponse(content={
                "success": False,
                "error": "LLM service not available"
            })

        # DIRECT enhancement - NO PARSING
        result = service.enhance_schematic(schematic_content, enhancement_instructions)
        return JSONResponse(content=result)

    except Exception as e:
        logger.error(f"Error in direct enhancement: {e}")
        return JSONResponse(content={
            "success": False,
            "error": str(e)
        })

@router.post("/enhance-base-schematic")
async def enhance_base_schematic(
    session_id: str = Form(None, description="Wizard session ID for Supabase retrieval (NEW - preferred)"),
    base_schematic: str = Form(None, description="Auto-generated base schematic from BOM (legacy - optional)"),
    user_connections: str = Form(..., description="User connection instructions"),
    model: str = Form("tngtech/deepseek-r1t2-chimera:free", description="LLM model to use (OpenRouter API)")
) -> JSONResponse:
    """
    LLM-BASED COMPLETE SCHEMATIC GENERATION (UPDATED - Supabase Integration):
    Base Schematic + User Connection Instructions → LLM → Complete Enhanced Schematic with Wires

    NEW WORKFLOW (Supabase-based - PREFERRED):
    1. Frontend stores base schematic in Supabase after BOM processing
    2. Frontend sends session_id to this endpoint
    3. Backend retrieves base schematic from Supabase using session_id
    4. LLM receives COMPLETE base schematic as context (can be 29KB+)
    5. LLM generates COMPLETE enhanced schematic with ALL components preserved

    LEGACY WORKFLOW (Direct schematic - Backward Compatible):
    1. Frontend sends complete base_schematic directly in request
    2. LLM processes as before

    BENEFITS OF SUPABASE APPROACH:
    - Reduces frontend state management complexity
    - Prevents loss of base schematic on page refresh
    - Persistent storage with 24-hour TTL
    - Enables debugging and recovery workflows
    - Smaller HTTP requests (session_id vs 29KB schematic)

    EXAMPLE NEW REQUEST:
    - session_id: "wizard_1738368000000_abc123" (from BOMProcessor)
    - user_connections: "Connect LED D1 to MCU U1 pin 5 through resistor R2"
    - model: "gpt-oss:120b"

    EXAMPLE LEGACY REQUEST (still supported):
    - base_schematic: "(kicad_sch ...)" (complete 29KB base schematic)
    - user_connections: "Connect LED D1 to MCU U1 pin 5 through resistor R2"
    - model: "gpt-oss:120b"

    EXAMPLE RESPONSE:
    {
      "success": true,
      "enhanced_schematic": "(kicad_sch ...)",
      "wires_added": 3,
      "validation": {
        "component_preservation": "success",
        "original_component_count": 8,
        "enhanced_component_count": 8
      },
      "session_id": "wizard_1738368000000_abc123"
    }
    """
    try:
        # Determine base schematic source
        resolved_base_schematic = None

        if session_id:
            # NEW: Retrieve from Supabase using session_id
            logger.info(f"🔍 Retrieving base schematic from Supabase for session: {session_id}")

            from app.services.supabase_service import BaseSchematicStorage
            storage = BaseSchematicStorage()

            resolved_base_schematic = await storage.retrieve_base_schematic(session_id=session_id)

            if not resolved_base_schematic:
                logger.error(f"❌ Base schematic not found in Supabase for session: {session_id}")
                return JSONResponse(
                    status_code=404,
                    content={
                        "success": False,
                        "response": f"Base schematic not found for session {session_id}. It may have expired.",
                        "enhanced_schematic": None,
                        "ai_reasoning": "Session not found in Supabase",
                        "validation": {"status": "failed", "issues": ["Session not found or expired"]}
                    }
                )

            logger.info(f"✅ Retrieved base schematic from Supabase: {len(resolved_base_schematic)} bytes")

        elif base_schematic:
            # LEGACY: Use directly provided base schematic
            logger.info(f"⚠️  Using legacy direct base schematic: {len(base_schematic)} bytes")
            resolved_base_schematic = base_schematic

        else:
            # ERROR: Neither session_id nor base_schematic provided
            logger.error("❌ Neither session_id nor base_schematic provided")
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "response": "Either session_id (preferred) or base_schematic (legacy) must be provided",
                    "enhanced_schematic": None,
                    "ai_reasoning": "Missing required parameters",
                    "validation": {"status": "failed", "issues": ["Missing session_id or base_schematic"]}
                }
            )

        logger.info(f"📝 Enhanced workflow: Base schematic ({len(resolved_base_schematic)} bytes) + user connections via {model}")
        logger.info(f"📄 User instructions: {user_connections[:100]}...")

        # Use FIXED LangChain service (preserves ALL components + adds connections only)
        from app.services.langchain_schematic_service_fixed import get_fixed_langchain_service
        service = get_fixed_langchain_service()

        if not service:
            logger.error("❌ LangChain service not available")
            return JSONResponse(content={
                "success": False,
                "response": "LLM service not available",
                "enhanced_schematic": None,
                "ai_reasoning": "Service unavailable",
                "validation": {"status": "failed", "issues": ["LLM service not available"]},
                "session_id": session_id
            })

        # Process with FIXED workflow (preserves ALL components)
        result = service.enhance_base_schematic_with_connections(
            base_schematic=resolved_base_schematic,
            user_connections=user_connections,
            model=model
        )

        # Add session_id to response for frontend tracking
        if session_id:
            result["session_id"] = session_id

        logger.info(f"✅ Successfully enhanced schematic for session: {session_id or 'legacy'}")
        return JSONResponse(content=result)

    except Exception as e:
        logger.error(f"❌ Error in base schematic enhancement: {e}", exc_info=True)
        return JSONResponse(content={
            "success": False,
            "response": f"Enhancement failed: {str(e)}",
            "enhanced_schematic": None,
            "ai_reasoning": f"Error: {str(e)}",
            "validation": {"status": "failed", "issues": [str(e)]},
            "session_id": session_id if session_id else None
        })

@router.get("/status")
async def langchain_status() -> JSONResponse:
    """
    Get direct LLM service status - NO PARSING.
    """
    try:
        from app.services.langchain_schematic_service import get_langchain_service
        service = get_langchain_service()

        if service:
            return JSONResponse(content={
                "success": True,
                "status": "available",
                "service": "Direct LLM Service - NO PARSING",
                "timestamp": datetime.now().isoformat()
            })
        else:
            return JSONResponse(content={
                "success": False,
                "status": "unavailable",
                "service": "Direct LLM Service - NO PARSING",
                "error": "Service not available",
                "timestamp": datetime.now().isoformat()
            })

    except Exception as e:
        logger.error(f"Error checking direct LLM status: {e}")
        return JSONResponse(content={
            "success": False,
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        })