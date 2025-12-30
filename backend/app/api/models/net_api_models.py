"""
API Models for Interactive Net Editing and Validation

Defines request/response models for the interactive net editing API endpoints.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from enum import Enum
import uuid

class NetModificationAction(str, Enum):
    """Actions that can be performed on nets"""
    ADD_CONNECTION = "add_connection"
    REMOVE_CONNECTION = "remove_connection"
    MODIFY_ROUTING = "modify_routing"
    CHANGE_NET_CLASS = "change_net_class"
    UPDATE_CONSTRAINTS = "update_constraints"

class ValidationSeverity(str, Enum):
    """Validation issue severity levels"""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    SUGGESTION = "suggestion"

class ExportFormat(str, Enum):
    """Supported export formats"""
    SPICE = "spice"
    KICAD_SCH = "kicad_sch"
    ALTIUM = "altium"
    EAGLE = "eagle"
    GERBER = "gerber"
    JSON = "json"
    CSV = "csv"

# Request Models

class WirePointRequest(BaseModel):
    """Wire point for API requests"""
    x: float = Field(..., description="X coordinate in mm")
    y: float = Field(..., description="Y coordinate in mm")

class WireRequest(BaseModel):
    """Wire definition for API requests"""
    points: List[WirePointRequest] = Field(..., description="Wire path points")
    width: Optional[float] = Field(None, description="Wire width in mm")
    layer: Optional[int] = Field(None, description="Layer number")

class NetConnectionRequest(BaseModel):
    """Request to add/modify net connections"""
    net_name: str = Field(..., description="Name of the net")
    component_pins: List[str] = Field(..., description="List of component.pin connections (e.g., 'U1.1', 'R1.2')")
    net_class: Optional[str] = Field("default", description="Net class for routing constraints")
    custom_routing: Optional[List[WireRequest]] = Field(None, description="Custom wire routing")

class NetModificationRequest(BaseModel):
    """Request to modify existing net"""
    net_id: str = Field(..., description="ID of net to modify")
    action: NetModificationAction = Field(..., description="Modification action")
    parameters: Dict[str, Any] = Field(..., description="Action-specific parameters")

class NetValidationRequest(BaseModel):
    """Request for net validation"""
    net_ids: Optional[List[str]] = Field(None, description="Specific nets to validate (None for all)")
    validation_rules: Optional[List[str]] = Field(None, description="Specific validation rules to apply")
    include_suggestions: bool = Field(True, description="Include optimization suggestions")

class NetOptimizationRequest(BaseModel):
    """Request for net optimization"""
    net_ids: Optional[List[str]] = Field(None, description="Nets to optimize (None for all)")
    optimization_goals: List[str] = Field(["minimize_length", "reduce_vias", "improve_signal_integrity"])
    constraints: Optional[Dict[str, Any]] = Field(None, description="Optimization constraints")

class ExportRequest(BaseModel):
    """Request for netlist export"""
    format: ExportFormat = Field(..., description="Export format")
    include_components: bool = Field(True, description="Include component information")
    include_routing: bool = Field(True, description="Include routing information")
    export_options: Optional[Dict[str, Any]] = Field(None, description="Format-specific options")

# Response Models

class WirePointResponse(BaseModel):
    """Wire point in API responses"""
    x: float
    y: float

class WireResponse(BaseModel):
    """Wire information in API responses"""
    wire_id: str
    points: List[WirePointResponse]
    width: float
    layer: int
    net_name: str

class JunctionResponse(BaseModel):
    """Junction information in API responses"""
    junction_id: str
    position: WirePointResponse
    diameter: float
    connected_wires: List[str]

class NetResponse(BaseModel):
    """Net information in API responses"""
    net_id: str
    name: str
    net_type: str
    net_class: str
    component_pins: List[str]
    wires: List[WireResponse]
    junctions: List[JunctionResponse]
    is_power_net: bool
    is_ground_net: bool
    routing_priority: int
    signal_integrity: Optional[Dict[str, Any]] = None

class NetListResponse(BaseModel):
    """Response for net listing"""
    schematic_id: str
    total_nets: int
    nets: List[NetResponse]
    statistics: Dict[str, int]

class ValidationIssue(BaseModel):
    """Validation issue details"""
    issue_id: str
    severity: ValidationSeverity
    message: str
    net_id: Optional[str] = None
    component_pin: Optional[str] = None
    location: Optional[WirePointResponse] = None
    suggested_fix: Optional[str] = None

class NetValidationResponse(BaseModel):
    """Net validation results"""
    validation_id: str
    timestamp: str
    total_issues: int
    issues_by_severity: Dict[ValidationSeverity, int]
    issues: List[ValidationIssue]
    overall_status: str  # "pass", "warning", "error"
    suggestions: List[str]

class CircuitAnalysis(BaseModel):
    """Circuit analysis results"""
    total_components: int
    total_nets: int
    net_type_distribution: Dict[str, int]
    connectivity_matrix: Dict[str, List[str]]
    critical_paths: List[Dict[str, Any]]
    power_analysis: Dict[str, Any]
    signal_integrity_report: Dict[str, Any]

class NetAnalysisResponse(BaseModel):
    """Net analysis results"""
    analysis_id: str
    timestamp: str
    circuit_analysis: CircuitAnalysis
    recommendations: List[str]
    optimization_opportunities: List[Dict[str, Any]]

class OptimizationResult(BaseModel):
    """Result of net optimization"""
    net_id: str
    original_metrics: Dict[str, float]
    optimized_metrics: Dict[str, float]
    improvements: Dict[str, float]
    changes_made: List[str]

class NetOptimizationResponse(BaseModel):
    """Net optimization results"""
    optimization_id: str
    timestamp: str
    optimized_nets: List[OptimizationResult]
    overall_improvements: Dict[str, float]
    summary: str

class ExportResponse(BaseModel):
    """Export operation response"""
    export_id: str
    format: ExportFormat
    file_size: int
    download_url: Optional[str] = None
    content: Optional[str] = None  # For small exports
    metadata: Dict[str, Any]

class NetOperationResponse(BaseModel):
    """Generic response for net operations"""
    success: bool
    message: str
    operation_id: str
    timestamp: str
    affected_nets: List[str]
    details: Optional[Dict[str, Any]] = None

# Session Management Models

class SchematicSession(BaseModel):
    """Active schematic editing session"""
    session_id: str
    schematic_id: str
    user_id: Optional[str] = None
    created_at: str
    last_modified: str
    is_active: bool
    components_count: int
    nets_count: int
    modifications_count: int

class SessionListResponse(BaseModel):
    """List of active sessions"""
    sessions: List[SchematicSession]
    total_active: int

# Error Models

class NetAPIError(BaseModel):
    """Standard error response"""
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    suggestions: Optional[List[str]] = None