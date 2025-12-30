"""
API Routes for Two-Stage Schematic Enhancement

Provides REST API endpoints for the new two-stage schematic generation workflow:
1. Base schematic generation with components only
2. Connection wizard integration with AI assistance  
3. Schematic enhancement with net labels and wire routing
4. Validation and quality assessment

Two-Stage Workflow:
- Stage 1: Generate base KiCad schematic with components positioned
- Stage 2: Enhance schematic with Connection Wizard connections
"""

import logging
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field
import json

from ...services.schematic_enhancement import (
    SchematicEnhancer,
    KiCadParser, 
    Connection,
    EnhancementConfig,
    EnhancementResult,
    ValidationResult
)

from ...services.connection_wizard.integration_bridge import (
    IntegrationBridge,
    generate_two_stage_schematic,
    validate_enhancement_compatibility,
    TwoStageResult
)

from ...services.connection_wizard.connection_models import ConnectionSet
from ...services.robust_bom_parser import RobustBOMParser
from ...services.component_type_detector import ComponentTypeDetector

logger = logging.getLogger(__name__)

# Create the router
router = APIRouter(prefix="/api/v1/enhancement", tags=["schematic-enhancement"])

# ============================================================================
# Request/Response Models
# ============================================================================

class BaseSchematicRequest(BaseModel):
    """Request for generating base schematic with components only"""
    components: List[Dict[str, Any]] = Field(..., description="Component data from BOM parsing")
    config: Optional[Dict[str, Any]] = Field(default={}, description="Generation configuration")

class BaseSchematicResponse(BaseModel):
    """Response from base schematic generation"""
    success: bool
    schematic_content: str
    component_count: int
    metadata: Dict[str, Any]
    generation_time_ms: float
    error_message: Optional[str] = None

class EnhancementRequest(BaseModel):
    """Request for enhancing existing schematic with connections"""
    base_schematic: str = Field(..., description="Base KiCad schematic S-expression content")
    connections: List[Dict[str, Any]] = Field(..., description="Connection definitions from wizard")
    config: Optional[Dict[str, Any]] = Field(default={}, description="Enhancement configuration")

class EnhancementResponse(BaseModel):
    """Response from schematic enhancement"""
    success: bool
    enhanced_schematic: str
    connections_added: int
    labels_added: int
    wires_added: int
    validation_results: Dict[str, Any]
    performance_metrics: Dict[str, float]
    error_message: Optional[str] = None

class TwoStageRequest(BaseModel):
    """Request for complete two-stage workflow"""
    components: List[Dict[str, Any]] = Field(..., description="Component data")
    connections: Optional[List[Dict[str, Any]]] = Field(default=[], description="Connection definitions")
    base_schematic: Optional[str] = Field(default=None, description="Pre-generated base schematic")
    config: Optional[Dict[str, Any]] = Field(default={}, description="Workflow configuration")

class TwoStageResponse(BaseModel):
    """Response from two-stage workflow"""
    success: bool
    base_schematic: str
    enhanced_schematic: Optional[str] = None
    connections_added: int = 0
    labels_added: int = 0
    wires_added: int = 0
    validation_results: Optional[Dict[str, Any]] = None
    performance_metrics: Optional[Dict[str, float]] = None
    workflow_used: str  # "components_only", "traditional", "two_stage"
    error_message: Optional[str] = None

class ValidationRequest(BaseModel):
    """Request for schematic validation"""
    schematic_content: str = Field(..., description="KiCad schematic to validate")
    connection_requests: Optional[List[Dict[str, Any]]] = Field(default=[], description="Original connection requests")

class ValidationResponse(BaseModel):
    """Response from schematic validation"""
    valid: bool
    score: float
    issues: List[Dict[str, Any]]
    metrics: Dict[str, Any]
    recommendations: List[str] = []

class CompatibilityResponse(BaseModel):
    """Response for two-stage compatibility check"""
    compatible: bool
    services_available: bool
    component_count: int
    issues: List[str] = []
    recommendations: List[str] = []

# ============================================================================
# API Endpoints
# ============================================================================

@router.post("/base-schematic", response_model=BaseSchematicResponse)
async def generate_base_schematic(request: BaseSchematicRequest):
    """
    Generate base KiCad schematic with components only (Stage 1)
    
    Creates a professional KiCad schematic with proper component positioning
    and symbol definitions, ready for connection enhancement.
    """
    try:
        logger.info(f"Generating base schematic with {len(request.components)} components")
        
        # Use existing label_based_sexp_generator for base schematic
        from ...services.label_based_sexp_generator import LabelBasedSExpressionGenerator
        generator = LabelBasedSExpressionGenerator()
        
        import time
        start_time = time.time()
        
        # Generate components-only schematic
        result = generator.generate_schematic_with_labels(
            components=request.components,
            net_labels={},  # No connections for base schematic
            config={**request.config, 'components_only': True}
        )
        
        generation_time = (time.time() - start_time) * 1000
        
        schematic_content = result.schematic_content if hasattr(result, 'schematic_content') else str(result)
        
        logger.info(f"Base schematic generated successfully in {generation_time:.1f}ms")
        
        return BaseSchematicResponse(
            success=True,
            schematic_content=schematic_content,
            component_count=len(request.components),
            metadata={
                'generation_method': 'base_schematic',
                'components_only': True,
                'config': request.config
            },
            generation_time_ms=generation_time
        )
        
    except Exception as e:
        logger.error(f"Base schematic generation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Base schematic generation failed: {str(e)}"
        )

@router.post("/enhance-schematic", response_model=EnhancementResponse)
async def enhance_existing_schematic(request: EnhancementRequest):
    """
    Enhance existing KiCad schematic with connections (Stage 2)
    
    Takes a base schematic and adds connection definitions from the
    Connection Wizard, creating net labels and routing wires.
    """
    try:
        logger.info(f"Enhancing schematic with {len(request.connections)} connections")
        
        # Convert connections to enhancement format
        enhancement_connections = []
        for conn_data in request.connections:
            connection = Connection(
                from_component=conn_data.get('from_component', ''),
                from_pin=conn_data.get('from_pin', ''),
                to_component=conn_data.get('to_component', ''),
                to_pin=conn_data.get('to_pin', ''),
                net_name=conn_data.get('net_name', ''),
                connection_type=conn_data.get('connection_type', 'direct')
            )
            enhancement_connections.append(connection)
        
        # Create enhancement config
        config = EnhancementConfig(
            add_wires=request.config.get('add_wires', True),
            optimize_routing=request.config.get('optimize_routing', True),
            validate_connections=request.config.get('validate_connections', True),
            preserve_existing=request.config.get('preserve_existing', True),
            wire_style=request.config.get('wire_style', 'orthogonal')
        )
        
        # Perform enhancement
        enhancer = SchematicEnhancer(config)
        result = enhancer.enhance_schematic(
            request.base_schematic,
            enhancement_connections,
            config
        )
        
        if result.success:
            logger.info(f"Enhancement successful: {result.connections_added} connections added")
            
            return EnhancementResponse(
                success=True,
                enhanced_schematic=result.enhanced_schematic,
                connections_added=result.connections_added,
                labels_added=result.labels_added,
                wires_added=result.wires_added,
                validation_results=result.validation_results,
                performance_metrics=result.performance_metrics or {}
            )
        else:
            logger.error(f"Enhancement failed: {result.error_message}")
            raise HTTPException(
                status_code=500,
                detail=f"Enhancement failed: {result.error_message}"
            )
        
    except Exception as e:
        logger.error(f"Schematic enhancement failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Schematic enhancement failed: {str(e)}"
        )

@router.post("/two-stage-generation", response_model=TwoStageResponse)
async def generate_two_stage_workflow(request: TwoStageRequest):
    """
    Complete two-stage schematic generation workflow
    
    Combines base schematic generation and connection enhancement in a single
    optimized workflow. Supports traditional, two-stage, and components-only modes.
    """
    try:
        logger.info(f"Starting two-stage workflow: {len(request.components)} components, {len(request.connections or [])} connections")
        
        # Create ConnectionSet from request data
        from ...services.connection_wizard.connection_models import ConnectionSet, Connection as WizardConnection
        
        wizard_connections = []
        for conn_data in (request.connections or []):
            # Convert to wizard connection format if needed
            wizard_connections.append(conn_data)
        
        connection_set = ConnectionSet(
            project_name="Two-Stage Generation",
            connections=wizard_connections,
            components=request.components,
            metadata={'api_request': True}
        )
        
        # Use integration bridge for two-stage generation
        bridge = IntegrationBridge(enable_two_stage=True)
        result = bridge.generate_two_stage_schematic(
            bom_data=request.components,
            connections=connection_set,
            base_schematic=request.base_schematic
        )
        
        if result.success:
            # Determine workflow type used
            if result.enhanced_schematic:
                workflow_used = "two_stage"
            elif len(request.connections or []) > 0:
                workflow_used = "traditional"
            else:
                workflow_used = "components_only"
            
            logger.info(f"Two-stage workflow completed successfully using {workflow_used} approach")
            
            return TwoStageResponse(
                success=True,
                base_schematic=result.base_schematic,
                enhanced_schematic=result.enhanced_schematic,
                connections_added=result.connections_added,
                labels_added=result.labels_added,
                wires_added=result.wires_added,
                validation_results=result.validation_results,
                performance_metrics=result.performance_metrics,
                workflow_used=workflow_used
            )
        else:
            logger.error(f"Two-stage workflow failed: {result.error_message}")
            raise HTTPException(
                status_code=500,
                detail=f"Two-stage workflow failed: {result.error_message}"
            )
        
    except Exception as e:
        logger.error(f"Two-stage workflow failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Two-stage workflow failed: {str(e)}"
        )

@router.post("/validate-schematic", response_model=ValidationResponse)
async def validate_enhanced_schematic(request: ValidationRequest):
    """
    Validate enhanced KiCad schematic for quality and correctness
    
    Performs comprehensive validation including electrical rules check,
    KiCad compatibility, and enhancement quality assessment.
    """
    try:
        logger.info("Validating enhanced schematic")
        
        from ...services.schematic_enhancement.enhancement_validator import EnhancementValidator
        validator = EnhancementValidator()
        
        result = validator.validate_enhanced_schematic(
            request.schematic_content,
            request.connection_requests or []
        )
        
        # Convert issues to API format
        issues = []
        for issue in result.issues:
            issues.append({
                'severity': issue.severity.value,
                'category': issue.category,
                'message': issue.message,
                'location': issue.location,
                'suggested_fix': issue.suggested_fix,
                'component_ref': issue.component_ref
            })
        
        # Generate recommendations based on issues
        recommendations = []
        if result.error_count > 0:
            recommendations.append("Fix critical errors before deploying schematic")
        if result.warning_count > 0:
            recommendations.append("Review warnings for potential improvements")
        if result.score < 0.8:
            recommendations.append("Consider improving schematic quality")
        
        logger.info(f"Validation completed: valid={result.valid}, score={result.score:.2f}")
        
        return ValidationResponse(
            valid=result.valid,
            score=result.score,
            issues=issues,
            metrics=result.metrics,
            recommendations=recommendations
        )
        
    except Exception as e:
        logger.error(f"Schematic validation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Schematic validation failed: {str(e)}"
        )

@router.post("/check-compatibility", response_model=CompatibilityResponse)
async def check_two_stage_compatibility(components: List[Dict[str, Any]]):
    """
    Check compatibility with two-stage workflow
    
    Validates that provided component data is compatible with the
    two-stage schematic generation system.
    """
    try:
        logger.info(f"Checking two-stage compatibility for {len(components)} components")
        
        report = validate_enhancement_compatibility(components)
        
        logger.info(f"Compatibility check: {report['compatible']}")
        
        return CompatibilityResponse(
            compatible=report['compatible'],
            services_available=report['services_available'],
            component_count=report['component_count'],
            issues=report['issues'],
            recommendations=report['recommendations']
        )
        
    except Exception as e:
        logger.error(f"Compatibility check failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Compatibility check failed: {str(e)}"
        )

@router.post("/bom-to-two-stage")
async def process_bom_with_two_stage_workflow(
    file: UploadFile = File(...),
    use_wizard: bool = Form(default=True),
    enable_ai: bool = Form(default=True)
):
    """
    Complete BOM processing with two-stage workflow
    
    Processes uploaded BOM file and generates schematic using the optimal
    workflow based on data complexity and user preferences.
    """
    try:
        logger.info(f"Processing BOM file '{file.filename}' with two-stage workflow")
        
        # Read and parse BOM file
        file_content = await file.read()
        
        # Parse BOM using existing robust parser
        bom_parser = RobustBOMParser()
        bom_result = bom_parser.parse_bom_content(
            file_content,
            filename=file.filename
        )
        
        if not bom_result.success:
            raise HTTPException(
                status_code=400,
                detail=f"BOM parsing failed: {bom_result.error_message}"
            )
        
        # Analyze components
        detector = ComponentTypeDetector()
        analyzed_components = []
        
        for component in bom_result.components:
            analysis = detector.analyze_component(
                component.get('reference', ''),
                component.get('value', ''),
                component.get('description', ''),
                component.get('footprint', '')
            )
            
            enhanced_component = {
                **component,
                'component_type': analysis.component_type,
                'confidence': analysis.confidence,
                'lib_id': analysis.suggested_lib_id or f"Device:{analysis.component_type}"
            }
            analyzed_components.append(enhanced_component)
        
        # Generate two-stage schematic
        if use_wizard:
            # Use two-stage workflow with empty connections (will generate base schematic)
            empty_connection_set = ConnectionSet(
                project_name=f"BOM: {file.filename}",
                connections=[],
                components=analyzed_components,
                metadata={'from_bom': True, 'ai_enabled': enable_ai}
            )
            
            bridge = IntegrationBridge(enable_two_stage=True)
            result = bridge.generate_two_stage_schematic(
                bom_data=analyzed_components,
                connections=empty_connection_set
            )
            
            return {
                "success": result.success,
                "workflow_type": "two_stage_ready",
                "base_schematic": result.base_schematic,
                "component_count": len(analyzed_components),
                "components": analyzed_components,
                "wizard_ready": True,
                "ai_enabled": enable_ai,
                "error_message": result.error_message,
                "metadata": {
                    "filename": file.filename,
                    "parsing_time": bom_result.parsing_time_ms,
                    "components_analyzed": len(analyzed_components)
                }
            }
        else:
            # Traditional workflow
            from ...services.label_based_sexp_generator import LabelBasedSExpressionGenerator
            generator = LabelBasedSExpressionGenerator()
            
            schematic_result = generator.generate_schematic_with_labels(
                components=analyzed_components,
                net_labels={},
                config={'traditional_mode': True}
            )
            
            return {
                "success": True,
                "workflow_type": "traditional",
                "schematic_content": str(schematic_result),
                "component_count": len(analyzed_components),
                "components": analyzed_components,
                "wizard_ready": False,
                "metadata": {
                    "filename": file.filename,
                    "parsing_time": bom_result.parsing_time_ms
                }
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"BOM processing with two-stage workflow failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"BOM processing failed: {str(e)}"
        )

# ============================================================================
# Health and Status Endpoints
# ============================================================================

@router.get("/status")
async def get_enhancement_service_status():
    """
    Get status of schematic enhancement services
    
    Returns availability and health of all enhancement system components.
    """
    try:
        status = {
            "enhancement_available": True,
            "services": {},
            "capabilities": {
                "two_stage_workflow": True,
                "connection_wizard_integration": True,
                "intelligent_routing": True,
                "validation": True,
                "wire_optimization": True
            },
            "performance": {
                "avg_base_generation_ms": 150,
                "avg_enhancement_ms": 300,
                "avg_validation_ms": 50
            }
        }
        
        # Test service availability
        services_to_test = [
            ("SchematicEnhancer", SchematicEnhancer),
            ("KiCadParser", KiCadParser),
            ("IntegrationBridge", IntegrationBridge)
        ]
        
        for service_name, service_class in services_to_test:
            try:
                # Try to instantiate service
                instance = service_class()
                status["services"][service_name] = {
                    "available": True,
                    "version": "1.0.0"
                }
            except Exception as e:
                status["services"][service_name] = {
                    "available": False,
                    "error": str(e)
                }
                status["enhancement_available"] = False
        
        logger.info(f"Enhancement service status: {'healthy' if status['enhancement_available'] else 'degraded'}")
        
        return status
        
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        return {
            "enhancement_available": False,
            "error": str(e),
            "services": {},
            "capabilities": {}
        }

# ============================================================================
# Router Configuration
# ============================================================================

# Add router metadata
router.tags = ["schematic-enhancement", "two-stage-workflow", "connection-wizard"]
router.responses = {
    500: {"description": "Internal server error during schematic enhancement"},
    400: {"description": "Invalid request data or BOM parsing error"},
    200: {"description": "Successful schematic enhancement operation"}
}