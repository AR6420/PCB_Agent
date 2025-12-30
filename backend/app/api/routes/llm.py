"""
API routes for LLM-powered PCB design assistance and Ollama integration
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

try:
    from ...services.ollama_service import OllamaService
    OLLAMA_SERVICE_AVAILABLE = True
except ImportError:
    OLLAMA_SERVICE_AVAILABLE = False
    logging.warning("Ollama service not available - falling back to basic LLM routes")

try:
    from ...services.llm_service import (
        OllamaLLMService, 
        LLMQuery, 
        QueryType, 
        LLMModel, 
        PCBDesignContext,
        LLMResponse
    )
    LLM_SERVICE_AVAILABLE = True
except ImportError:
    LLM_SERVICE_AVAILABLE = False

try:
    from ...services.bom_analyzer import (
        LLMBOMAnalyzer,
        BOMAnalysisRequest,
        BOMAnalysisResult,
        AnalysisType
    )
    BOM_ANALYZER_AVAILABLE = True
except ImportError:
    BOM_ANALYZER_AVAILABLE = False

logger = logging.getLogger(__name__)

router = APIRouter()

# Global service instances
llm_service: Optional[OllamaLLMService] = None
ollama_service: Optional[OllamaService] = None

async def get_ollama_service() -> OllamaService:
    """Get or create Ollama service instance with proper initialization"""
    global ollama_service
    if ollama_service is None and OLLAMA_SERVICE_AVAILABLE:
        try:
            ollama_service = OllamaService()
            logger.info("✅ Ollama service instance created successfully")
        except Exception as e:
            logger.error(f"❌ Failed to create Ollama service: {e}")
            ollama_service = None
    return ollama_service

async def get_llm_service() -> OllamaLLMService:
    """Get or create LLM service instance"""
    global llm_service
    if llm_service is None and LLM_SERVICE_AVAILABLE:
        llm_service = OllamaLLMService()
        await llm_service.initialize()
    return llm_service


# Request/Response models
class LLMQueryRequest(BaseModel):
    """Request model for LLM queries"""
    query: str = Field(..., description="The user's query")
    query_type: QueryType = Field(default=QueryType.GENERAL_ASSISTANCE, description="Type of query")
    context: Optional[Dict[str, Any]] = Field(default=None, description="Additional context")
    pcb_context: Optional[Dict[str, Any]] = Field(default=None, description="PCB design context")
    model: LLMModel = Field(default=LLMModel.GPT_OSS_120B, description="LLM model to use")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Temperature for response generation")
    max_tokens: int = Field(default=1000, ge=100, le=4000, description="Maximum tokens in response")


class ComponentRecommendationRequest(BaseModel):
    """Request model for component recommendations"""
    component_type: str = Field(..., description="Type of component needed")
    specifications: Dict[str, Any] = Field(..., description="Component specifications")
    pcb_context: Optional[Dict[str, Any]] = Field(default=None, description="PCB design context")


class RoutingOptimizationRequest(BaseModel):
    """Request model for routing optimization"""
    routing_constraints: Dict[str, Any] = Field(..., description="Routing constraints and requirements")
    pcb_context: Optional[Dict[str, Any]] = Field(default=None, description="PCB design context")


class DesignRuleCheckRequest(BaseModel):
    """Request model for design rule checking"""
    design_data: Dict[str, Any] = Field(..., description="Design data to check")
    pcb_context: Optional[Dict[str, Any]] = Field(default=None, description="PCB design context")


class LLMHealthResponse(BaseModel):
    """Health check response for LLM service"""
    status: str
    ollama_connected: bool
    available_models: List[str]
    service_version: str


# Status endpoints (compatible with frontend expectations)
@router.get("/status")
async def llm_status():
    """
    Get comprehensive LLM service status for frontend compatibility.
    Matches the frontend endpoint expectations: /api/v1/llm/status
    """
    try:
        if not OLLAMA_SERVICE_AVAILABLE:
            return {
                "success": False,
                "service": "LLM Service",
                "timestamp": datetime.now().isoformat(),
                "error": "Ollama service not available - missing dependencies",
                "connection": {
                    "host": "localhost",
                    "port": 11434,
                    "base_url": "http://localhost:11434",
                    "available": False
                },
                "models": {
                    "available_count": 0,
                    "all_models": [],
                    "gpt_oss_120b": {
                        "available": False
                    }
                }
            }
        
        service = await get_ollama_service()
        if not service:
            raise Exception("Could not initialize Ollama service")
        
        # Check Ollama connection
        is_available = service.is_available()
        connection_status = {
            "available": is_available,
            "host": service.host,
            "port": service.port,
            "base_url": service.base_url
        }
        
        # Get available models
        models_info = {"available_count": 0, "all_models": [], "gpt_oss_120b": {"available": False}}
        
        if is_available:
            try:
                models = service.get_available_models()
                models_info["available_count"] = len(models)
                models_info["all_models"] = models
                
                # Check for gpt-oss:120b specifically
                gpt_oss_120b = next((m for m in models if m["name"] == "gpt-oss:120b"), None)
                if gpt_oss_120b:
                    models_info["gpt_oss_120b"] = {
                        "available": True,
                        "info": gpt_oss_120b
                    }
            except Exception as e:
                logger.warning(f"Failed to get models: {e}")
        
        # Test generation if gpt-oss:120b is available
        test_results = None
        if models_info["gpt_oss_120b"]["available"]:
            try:
                success, response_text, metadata = service.generate_response(
                    model_name="gpt-oss:120b",
                    prompt="Test: What is a resistor?",
                    temperature=0.3,
                    max_tokens=50
                )
                if success:
                    test_results = {
                        "success": True,
                        "response_preview": response_text[:100] + "..." if len(response_text) > 100 else response_text,
                        "generation_time": metadata.get("generation_time", 0)
                    }
                else:
                    test_results = {
                        "success": False,
                        "error": response_text
                    }
            except Exception as e:
                logger.warning(f"LLM test generation failed: {e}")
                test_results = {
                    "success": False,
                    "error": str(e)
                }
        
        return {
            "success": connection_status["available"] and models_info["gpt_oss_120b"]["available"],
            "service": "Ollama LLM Service",
            "timestamp": datetime.now().isoformat(),
            "connection": connection_status,
            "models": models_info,
            "test_results": test_results
        }
        
    except Exception as e:
        logger.error(f"LLM status check failed: {e}")
        return {
            "success": False,
            "service": "LLM Service",
            "timestamp": datetime.now().isoformat(),
            "error": str(e),
            "connection": {
                "host": "localhost",
                "port": 11434,
                "base_url": "http://localhost:11434",
                "available": False
            },
            "models": {
                "available_count": 0,
                "all_models": [],
                "gpt_oss_120b": {
                    "available": False
                }
            }
        }


# Health and status endpoints
@router.get("/health", response_model=LLMHealthResponse)
async def health_check():
    """Check LLM service health"""
    try:
        if not LLM_SERVICE_AVAILABLE:
            return LLMHealthResponse(
                status="unavailable",
                ollama_connected=False,
                available_models=[],
                service_version="1.0.0"
            )
        
        service = await get_llm_service()
        
        return LLMHealthResponse(
            status="healthy",
            ollama_connected=True,
            available_models=service.available_models,
            service_version="1.0.0"
        )
    except Exception as e:
        logger.error(f"LLM health check failed: {e}")
        return LLMHealthResponse(
            status="unhealthy",
            ollama_connected=False,
            available_models=[],
            service_version="1.0.0"
        )


@router.get("/models")
async def get_available_models():
    """Get list of available LLM models"""
    try:
        if not OLLAMA_SERVICE_AVAILABLE:
            return {
                "success": False,
                "available_models": [],
                "default_model": "llama4:scout",
                "error": "Ollama service not available"
            }
        
        service = await get_ollama_service()
        if not service:
            raise Exception("Could not initialize Ollama service")
        
        models = service.get_available_models()
        model_names = [model["name"] for model in models]
        
        return {
            "success": True,
            "available_models": model_names,
            "default_model": "gpt-oss:120b" if "gpt-oss:120b" in model_names else (model_names[0] if model_names else None),
            "models_info": models
        }
    except Exception as e:
        logger.error(f"Failed to get models: {e}")
        return {
            "success": False,
            "available_models": [],
            "default_model": "gpt-oss:120b",
            "error": str(e)
        }


# General LLM query endpoint
@router.post("/query", response_model=LLMResponse)
async def llm_query(request: LLMQueryRequest):
    """Process general LLM query"""
    try:
        service = await get_llm_service()
        
        # Create PCB design context if provided
        pcb_context = None
        if request.pcb_context:
            pcb_context = PCBDesignContext(
                project_name=request.pcb_context.get("project_name", "Unknown"),
                board_dimensions=request.pcb_context.get("board_dimensions", {}),
                layer_count=request.pcb_context.get("layer_count", 2),
                component_count=request.pcb_context.get("component_count", 0),
                net_count=request.pcb_context.get("net_count", 0),
                design_rules=request.pcb_context.get("design_rules", {}),
                frequency_range=request.pcb_context.get("frequency_range"),
                power_requirements=request.pcb_context.get("power_requirements"),
                environmental_constraints=request.pcb_context.get("environmental_constraints")
            )
        
        # Create LLM query
        query = LLMQuery(
            query_type=request.query_type,
            user_query=request.query,
            context=request.context,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens
        )
        
        # Generate response
        response = await service.generate_response(query, pcb_context)
        
        return response
        
    except Exception as e:
        logger.error(f"LLM query failed: {e}")
        raise HTTPException(status_code=500, detail=f"Query processing failed: {str(e)}")


# Component recommendation endpoint
@router.post("/components/recommend", response_model=LLMResponse)
async def recommend_components(request: ComponentRecommendationRequest):
    """Get component recommendations"""
    try:
        service = await get_llm_service()
        
        # Create PCB design context if provided
        pcb_context = None
        if request.pcb_context:
            pcb_context = PCBDesignContext(
                project_name=request.pcb_context.get("project_name", "Unknown"),
                board_dimensions=request.pcb_context.get("board_dimensions", {}),
                layer_count=request.pcb_context.get("layer_count", 2),
                component_count=request.pcb_context.get("component_count", 0),
                net_count=request.pcb_context.get("net_count", 0),
                design_rules=request.pcb_context.get("design_rules", {})
            )
        
        response = await service.get_component_recommendations(
            component_type=request.component_type,
            specifications=request.specifications,
            context=pcb_context
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Component recommendation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Component recommendation failed: {str(e)}")


# Routing optimization endpoint
@router.post("/routing/optimize", response_model=LLMResponse)
async def optimize_routing(request: RoutingOptimizationRequest):
    """Get routing optimization suggestions"""
    try:
        service = await get_llm_service()
        
        # Create PCB design context if provided
        pcb_context = None
        if request.pcb_context:
            pcb_context = PCBDesignContext(
                project_name=request.pcb_context.get("project_name", "Unknown"),
                board_dimensions=request.pcb_context.get("board_dimensions", {}),
                layer_count=request.pcb_context.get("layer_count", 2),
                component_count=request.pcb_context.get("component_count", 0),
                net_count=request.pcb_context.get("net_count", 0),
                design_rules=request.pcb_context.get("design_rules", {})
            )
        
        response = await service.get_routing_suggestions(
            routing_constraints=request.routing_constraints,
            context=pcb_context
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Routing optimization failed: {e}")
        raise HTTPException(status_code=500, detail=f"Routing optimization failed: {str(e)}")


# Design rule check endpoint
@router.post("/design/check", response_model=LLMResponse)
async def check_design_rules(request: DesignRuleCheckRequest):
    """Check design against manufacturing rules"""
    try:
        service = await get_llm_service()
        
        # Create PCB design context if provided
        pcb_context = None
        if request.pcb_context:
            pcb_context = PCBDesignContext(
                project_name=request.pcb_context.get("project_name", "Unknown"),
                board_dimensions=request.pcb_context.get("board_dimensions", {}),
                layer_count=request.pcb_context.get("layer_count", 2),
                component_count=request.pcb_context.get("component_count", 0),
                net_count=request.pcb_context.get("net_count", 0),
                design_rules=request.pcb_context.get("design_rules", {})
            )
        
        response = await service.check_design_rules(
            design_data=request.design_data,
            context=pcb_context
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Design rule check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Design rule check failed: {str(e)}")


# Layout optimization endpoint
@router.post("/layout/optimize", response_model=LLMResponse)
async def optimize_layout(request: Dict[str, Any]):
    """Get layout optimization suggestions"""
    try:
        service = await get_llm_service()
        
        # Create PCB design context if provided
        pcb_context = None
        if request.get("pcb_context"):
            context_data = request["pcb_context"]
            pcb_context = PCBDesignContext(
                project_name=context_data.get("project_name", "Unknown"),
                board_dimensions=context_data.get("board_dimensions", {}),
                layer_count=context_data.get("layer_count", 2),
                component_count=context_data.get("component_count", 0),
                net_count=context_data.get("net_count", 0),
                design_rules=context_data.get("design_rules", {})
            )
        
        response = await service.optimize_layout(
            layout_data=request.get("layout_data", {}),
            context=pcb_context
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Layout optimization failed: {e}")
        raise HTTPException(status_code=500, detail=f"Layout optimization failed: {str(e)}")


# Documentation generation endpoint
@router.post("/documentation/generate", response_model=LLMResponse)
async def generate_documentation(request: Dict[str, Any]):
    """Generate technical documentation"""
    try:
        service = await get_llm_service()
        
        # Create PCB design context if provided
        pcb_context = None
        if request.get("pcb_context"):
            context_data = request["pcb_context"]
            pcb_context = PCBDesignContext(
                project_name=context_data.get("project_name", "Unknown"),
                board_dimensions=context_data.get("board_dimensions", {}),
                layer_count=context_data.get("layer_count", 2),
                component_count=context_data.get("component_count", 0),
                net_count=context_data.get("net_count", 0),
                design_rules=context_data.get("design_rules", {})
            )
        
        response = await service.generate_documentation(
            design_data=request.get("design_data", {}),
            doc_type=request.get("doc_type", "assembly_instructions"),
            context=pcb_context
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Documentation generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Documentation generation failed: {str(e)}")


# BOM Analysis endpoints
@router.post("/bom/analyze", response_model=Dict[str, Any])
async def analyze_bom(request: BOMAnalysisRequest):
    """Analyze BOM using LLM"""
    try:
        async with LLMBOMAnalyzer() as analyzer:
            result = await analyzer.analyze_bom(request)
            
            # Convert dataclass to dict for JSON response
            return {
                "analysis_id": result.analysis_id,
                "timestamp": result.timestamp.isoformat(),
                "total_components": result.total_components,
                "analyzed_components": result.analyzed_components,
                "overall_risk_level": result.overall_risk_level.value,
                "overall_score": result.overall_score,
                "summary": result.summary,
                "recommendations": result.recommendations,
                "missing_components": result.missing_components,
                "supply_chain_risks": result.supply_chain_risks,
                "cost_analysis": result.cost_analysis,
                "component_analyses": [
                    {
                        "component_id": analysis.component_id,
                        "component_name": analysis.component_name,
                        "analysis_type": analysis.analysis_type.value,
                        "risk_level": analysis.risk_level.value,
                        "issues": analysis.issues,
                        "recommendations": analysis.recommendations,
                        "alternative_parts": analysis.alternative_parts,
                        "compatibility_score": analysis.compatibility_score,
                        "confidence": analysis.confidence
                    }
                    for analysis in result.component_analyses
                ]
            }
        
    except Exception as e:
        logger.error(f"BOM analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"BOM analysis failed: {str(e)}")


@router.post("/bom/quick-check")
async def quick_bom_check(request: Dict[str, Any]):
    """Quick BOM compatibility check"""
    try:
        components = request.get("components", [])
        if not components:
            raise HTTPException(status_code=400, detail="No components provided")
        
        # Create simplified analysis request
        analysis_request = BOMAnalysisRequest(
            components=components,
            analysis_types=[AnalysisType.COMPATIBILITY_CHECK, AnalysisType.MISSING_COMPONENTS],
            pcb_context=request.get("pcb_context")
        )
        
        async with LLMBOMAnalyzer() as analyzer:
            result = await analyzer.analyze_bom(analysis_request)
            
            return {
                "status": "completed",
                "overall_risk_level": result.overall_risk_level.value,
                "overall_score": result.overall_score,
                "issues_found": len([a for a in result.component_analyses if a.issues]),
                "missing_components": len(result.missing_components),
                "summary": result.summary[:500] + "..." if len(result.summary) > 500 else result.summary,
                "key_recommendations": result.recommendations[:5]
            }
        
    except Exception as e:
        logger.error(f"Quick BOM check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Quick BOM check failed: {str(e)}")


# Test endpoints
@router.post("/test")
async def test_llm_connection():
    """Test LLM connectivity and model availability"""
    try:
        if not OLLAMA_SERVICE_AVAILABLE:
            return {
                "success": False,
                "status": "failed",
                "service": "Ollama",
                "error": "Ollama service not available - missing dependencies",
                "message": "Install required dependencies to enable LLM features"
            }
        
        service = await get_ollama_service()
        if not service:
            raise Exception("Could not initialize Ollama service")
        
        # Test connection
        is_available = service.is_available()
        
        if not is_available:
            return {
                "success": False,
                "status": "failed",
                "service": "Ollama",
                "error": "Ollama service not running",
                "message": "Start Ollama service with 'ollama serve'",
                "connection": {
                    "available": False,
                    "host": service.host,
                    "port": service.port,
                    "base_url": service.base_url
                }
            }
        
        # Test model availability
        models = service.get_available_models()
        model_names = [model["name"] for model in models]
        
        # Test generation with gpt-oss:120b if available
        test_result = None
        if "gpt-oss:120b" in model_names:
            try:
                success, response_text, metadata = service.generate_response(
                    model_name="gpt-oss:120b",
                    prompt="Test prompt: What is PCB?",
                    temperature=0.3,
                    max_tokens=100
                )
                test_result = {
                    "success": success,
                    "response_length": len(response_text) if success else 0,
                    "generation_time": metadata.get("generation_time", 0) if success else 0,
                    "error": response_text if not success else None
                }
            except Exception as e:
                test_result = {
                    "success": False,
                    "error": str(e)
                }
        
        return {
            "success": True,
            "status": "connected",
            "service": "Ollama",
            "available_models": model_names,
            "gpt_oss_120b_available": "gpt-oss:120b" in model_names,
            "test_result": test_result,
            "message": "Successfully connected to Ollama service"
        }
        
    except Exception as e:
        logger.error(f"Connection test failed: {e}")
        return {
            "success": False,
            "status": "failed",
            "service": "Ollama",
            "error": str(e),
            "message": "Failed to connect to Ollama service"
        }


@router.post("/test/connection")
async def test_connection():
    """Legacy test connection endpoint"""
    return await test_llm_connection()


@router.post("/test/query")
async def test_query():
    """Test LLM query with sample data"""
    try:
        service = await get_llm_service()
        
        # Create a test query
        query = LLMQuery(
            query_type=QueryType.GENERAL_ASSISTANCE,
            user_query="What are the key considerations for PCB layout design?",
            model=LLMModel.GPT_OSS_120B,
            temperature=0.7,
            max_tokens=500
        )
        
        response = await service.generate_response(query)
        
        return {
            "status": "success",
            "test_query": query.user_query,
            "response_length": len(response.response),
            "confidence": response.confidence,
            "suggestions_count": len(response.suggestions),
            "sample_response": response.response[:200] + "..." if len(response.response) > 200 else response.response
        }
        
    except Exception as e:
        logger.error(f"Test query failed: {e}")
        return {
            "status": "failed",
            "error": str(e),
            "message": "Failed to process test query"
        }


# Cleanup function
async def cleanup_llm_service():
    """Cleanup LLM service resources"""
    global llm_service
    if llm_service:
        await llm_service.client.aclose()
        llm_service = None