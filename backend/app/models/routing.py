from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Union, Literal
from enum import Enum
import uuid
from datetime import datetime

class RoutingStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class RoutingAlgorithm(str, Enum):
    ASTAR = "astar"
    DIJKSTRA = "dijkstra"
    GENETIC = "genetic"
    HYBRID = "hybrid"

class Point(BaseModel):
    x: float = Field(..., description="X coordinate in mm")
    y: float = Field(..., description="Y coordinate in mm")
    layer: int = Field(ge=0, le=15, description="PCB layer (0=top, 15=bottom)")
    cost: float = Field(default=0.0, ge=0.0, description="Additional pathfinding cost")
    
    class Config:
        schema_extra = {
            "example": {
                "x": 10.5,
                "y": 20.3,
                "layer": 0,
                "cost": 0.0
            }
        }

class Via(BaseModel):
    x: float = Field(..., description="X coordinate in mm")
    y: float = Field(..., description="Y coordinate in mm")
    from_layer: int = Field(ge=0, le=15, description="Starting layer")
    to_layer: int = Field(ge=0, le=15, description="Ending layer")
    size: float = Field(default=0.2, gt=0.0, description="Via size in mm")
    drill_size: float = Field(default=0.1, gt=0.0, description="Drill size in mm")
    plated: bool = Field(default=True, description="Whether via is plated")
    
    @validator('to_layer')
    def validate_layer_change(cls, v, values):
        if 'from_layer' in values and v == values['from_layer']:
            raise ValueError('Via must connect different layers')
        return v
    
    @validator('drill_size')
    def validate_drill_size(cls, v, values):
        if 'size' in values and v >= values['size']:
            raise ValueError('Drill size must be smaller than via size')
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "x": 15.0,
                "y": 25.0,
                "from_layer": 0,
                "to_layer": 1,
                "size": 0.2,
                "drill_size": 0.1,
                "plated": True
            }
        }

class Segment(BaseModel):
    start: Point = Field(..., description="Starting point of segment")
    end: Point = Field(..., description="Ending point of segment")
    width: float = Field(gt=0.0, description="Trace width in mm")
    layer: int = Field(ge=0, le=15, description="PCB layer")
    length: float = Field(ge=0.0, description="Segment length in mm")
    net_class: str = Field(default="default", description="Net class for DRC")
    
    @validator('layer')
    def validate_layer_consistency(cls, v, values):
        if 'start' in values and 'end' in values:
            if values['start'].layer != v or values['end'].layer != v:
                raise ValueError('Segment layer must match start and end point layers')
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "start": {"x": 10.0, "y": 10.0, "layer": 0},
                "end": {"x": 20.0, "y": 10.0, "layer": 0},
                "width": 0.1,
                "layer": 0,
                "length": 10.0,
                "net_class": "signal"
            }
        }

class RouteQuality(BaseModel):
    """Quality metrics for a single route"""
    efficiency: float = Field(ge=0.0, le=1.0, description="Routing efficiency (0-1)")
    congestion: float = Field(ge=0.0, description="Local congestion score")
    drc_violations: int = Field(ge=0, description="Design rule violations")
    total_cost: float = Field(ge=0.0, description="Total routing cost")

class Route(BaseModel):
    route_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    net_id: str = Field(..., description="Associated net ID")
    net_name: str = Field(..., description="Human-readable net name")
    segments: List[Segment] = Field(..., description="Route segments")
    vias: List[Via] = Field(default=[], description="Vias in route")
    total_length: float = Field(ge=0.0, description="Total route length in mm")
    via_count: int = Field(ge=0, description="Number of vias")
    layer_changes: int = Field(ge=0, description="Number of layer changes")
    start_pin: str = Field(..., description="Starting pin ID")
    end_pin: str = Field(..., description="Ending pin ID")
    priority: int = Field(default=1, ge=1, le=10, description="Routing priority")
    quality: Optional[RouteQuality] = Field(None, description="Route quality metrics")
    
    class Config:
        schema_extra = {
            "example": {
                "net_id": "net_001",
                "net_name": "VCC",
                "segments": [],
                "vias": [],
                "total_length": 25.5,
                "via_count": 2,
                "layer_changes": 2,
                "start_pin": "pin_001",
                "end_pin": "pin_002",
                "priority": 5
            }
        }

class AvoidArea(BaseModel):
    """Area to avoid during routing"""
    x: float = Field(..., description="X coordinate in mm")
    y: float = Field(..., description="Y coordinate in mm") 
    width: float = Field(gt=0.0, description="Width in mm")
    height: float = Field(gt=0.0, description="Height in mm")
    layers: List[int] = Field(default=[], description="Layers where area is avoided")
    reason: str = Field(default="obstacle", description="Reason for avoidance")

class RoutingConstraints(BaseModel):
    max_via_count: Optional[int] = Field(None, ge=0, description="Maximum vias per route")
    preferred_layers: List[int] = Field(default=[], description="Preferred routing layers")
    avoid_areas: List[AvoidArea] = Field(default=[], description="Areas to avoid")
    max_length: Optional[float] = Field(None, gt=0.0, description="Maximum route length in mm")
    min_bend_radius: float = Field(default=0.0, ge=0.0, description="Minimum bend radius in mm")
    max_stub_length: float = Field(default=0.1, ge=0.0, description="Maximum stub length in mm")
    min_clearance: float = Field(default=0.1, gt=0.0, description="Minimum clearance in mm")
    differential_pair: Optional[str] = Field(None, description="Differential pair net ID")
    impedance_target: Optional[float] = Field(None, gt=0.0, description="Target impedance in ohms")
    
    class Config:
        schema_extra = {
            "example": {
                "max_via_count": 5,
                "preferred_layers": [0, 2],
                "avoid_areas": [],
                "max_length": 100.0,
                "min_bend_radius": 0.1,
                "max_stub_length": 0.1,
                "min_clearance": 0.1
            }
        }

class OptimizationSettings(BaseModel):
    algorithm: RoutingAlgorithm = Field(default=RoutingAlgorithm.ASTAR, description="Primary routing algorithm")
    max_iterations: int = Field(default=1000, ge=1, le=10000, description="Maximum optimization iterations")
    population_size: int = Field(default=50, ge=10, le=200, description="Genetic algorithm population size")
    mutation_rate: float = Field(default=0.1, ge=0.0, le=1.0, description="Mutation rate for genetic algorithm")
    crossover_rate: float = Field(default=0.8, ge=0.0, le=1.0, description="Crossover rate for genetic algorithm")
    via_penalty: float = Field(default=10.0, ge=0.0, description="Cost penalty for using vias")
    length_weight: float = Field(default=1.0, ge=0.0, description="Weight for route length optimization")
    congestion_weight: float = Field(default=2.0, ge=0.0, description="Weight for congestion avoidance")
    enable_multi_threading: bool = Field(default=True, description="Enable parallel processing")
    max_threads: int = Field(default=4, ge=1, le=16, description="Maximum threads for parallel processing")
    convergence_threshold: float = Field(default=0.001, gt=0.0, description="Convergence threshold for optimization")
    elite_ratio: float = Field(default=0.1, ge=0.0, le=0.5, description="Elite selection ratio for genetic algorithm")
    
    class Config:
        schema_extra = {
            "example": {
                "algorithm": "astar",
                "max_iterations": 1000,
                "population_size": 50,
                "mutation_rate": 0.1,
                "crossover_rate": 0.8,
                "via_penalty": 10.0,
                "length_weight": 1.0,
                "congestion_weight": 2.0,
                "enable_multi_threading": True,
                "max_threads": 4
            }
        }

class LayerMetrics(BaseModel):
    """Metrics for individual PCB layers"""
    layer_id: int = Field(ge=0, le=15, description="Layer ID")
    utilization: float = Field(ge=0.0, le=1.0, description="Layer utilization percentage")
    trace_length: float = Field(ge=0.0, description="Total trace length on layer in mm")
    via_count: int = Field(ge=0, description="Number of vias on layer")
    congestion_score: float = Field(ge=0.0, description="Layer congestion score")

class RoutingMetrics(BaseModel):
    total_length: float = Field(ge=0.0, description="Total route length in mm")
    via_count: int = Field(ge=0, description="Total number of vias")
    routing_efficiency: float = Field(ge=0.0, le=1.0, description="Overall routing efficiency")
    congestion_score: float = Field(ge=0.0, description="Overall congestion score")
    completion_rate: float = Field(ge=0.0, le=1.0, description="Percentage of nets successfully routed")
    failed_nets: int = Field(ge=0, description="Number of nets that failed to route")
    avg_route_length: float = Field(ge=0.0, description="Average route length in mm")
    max_route_length: float = Field(ge=0.0, description="Maximum route length in mm")
    min_route_length: float = Field(ge=0.0, description="Minimum route length in mm")
    layer_utilization: Dict[int, float] = Field(default={}, description="Utilization per layer")
    layer_metrics: List[LayerMetrics] = Field(default=[], description="Detailed layer metrics")
    design_rule_violations: int = Field(ge=0, description="Total DRC violations")
    routing_time: float = Field(ge=0.0, description="Total routing time in seconds")
    algorithm_used: str = Field(default="unknown", description="Algorithm used for routing")
    optimization_iterations: int = Field(ge=0, description="Number of optimization iterations")
    convergence_achieved: bool = Field(default=False, description="Whether optimization converged")
    
    class Config:
        schema_extra = {
            "example": {
                "total_length": 1250.5,
                "via_count": 45,
                "routing_efficiency": 0.87,
                "congestion_score": 0.23,
                "completion_rate": 0.95,
                "failed_nets": 2,
                "avg_route_length": 25.3,
                "max_route_length": 78.2,
                "min_route_length": 5.1,
                "layer_utilization": {"0": 0.65, "1": 0.42},
                "design_rule_violations": 3,
                "routing_time": 12.45,
                "algorithm_used": "hybrid",
                "optimization_iterations": 250,
                "convergence_achieved": True
            }
        }

class RoutingProgress(BaseModel):
    """Detailed progress information for routing job"""
    current_net: Optional[str] = Field(None, description="Currently routing net")
    completed_nets: int = Field(ge=0, description="Number of completed nets")
    total_nets: int = Field(ge=0, description="Total number of nets to route")
    current_phase: str = Field(default="initialization", description="Current routing phase")
    phase_progress: float = Field(default=0.0, ge=0.0, le=1.0, description="Progress within current phase")
    estimated_time_remaining: Optional[float] = Field(None, ge=0.0, description="Estimated time remaining in seconds")

class RoutingJob(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    netlist_id: str = Field(..., description="Associated netlist ID")
    status: RoutingStatus = Field(default=RoutingStatus.PENDING, description="Current job status")
    progress: float = Field(default=0.0, ge=0.0, le=1.0, description="Overall progress (0-1)")
    detailed_progress: Optional[RoutingProgress] = Field(None, description="Detailed progress information")
    routes: List[Route] = Field(default=[], description="Generated routes")
    metrics: Optional[RoutingMetrics] = Field(None, description="Routing performance metrics")
    settings: OptimizationSettings = Field(..., description="Optimization settings used")
    constraints: RoutingConstraints = Field(default_factory=RoutingConstraints, description="Routing constraints")
    created_at: Optional[str] = Field(None, description="Job creation timestamp")
    started_at: Optional[str] = Field(None, description="Job start timestamp")
    completed_at: Optional[str] = Field(None, description="Job completion timestamp")
    error_message: Optional[str] = Field(None, description="Error message if job failed")
    logs: List[str] = Field(default=[], description="Detailed routing logs")
    priority: int = Field(default=1, ge=1, le=10, description="Job priority")
    user_id: Optional[str] = Field(None, description="User who created the job")
    
    class Config:
        schema_extra = {
            "example": {
                "netlist_id": "netlist_123",
                "status": "in_progress", 
                "progress": 0.45,
                "detailed_progress": {
                    "current_net": "VCC",
                    "completed_nets": 15,
                    "total_nets": 33,
                    "current_phase": "routing",
                    "phase_progress": 0.7
                },
                "routes": [],
                "settings": {},
                "constraints": {},
                "priority": 5
            }
        }

class RoutingRequest(BaseModel):
    netlist_id: str = Field(..., description="Netlist ID to route")
    settings: OptimizationSettings = Field(default_factory=OptimizationSettings, description="Optimization settings")
    constraints: RoutingConstraints = Field(default_factory=RoutingConstraints, description="Routing constraints")
    priority: int = Field(default=1, ge=1, le=10, description="Job priority")
    user_id: Optional[str] = Field(None, description="User requesting the routing")
    
    class Config:
        schema_extra = {
            "example": {
                "netlist_id": "netlist_123",
                "settings": {
                    "algorithm": "hybrid",
                    "max_iterations": 1000
                },
                "constraints": {
                    "max_via_count": 10,
                    "preferred_layers": [0, 2]
                },
                "priority": 5
            }
        }

class RoutingResponse(BaseModel):
    job_id: str = Field(..., description="Unique job identifier")
    status: RoutingStatus = Field(..., description="Current job status")
    message: str = Field(default="Routing job created successfully", description="Response message")
    estimated_completion_time: Optional[float] = Field(None, ge=0.0, description="Estimated completion time in seconds")
    queue_position: Optional[int] = Field(None, ge=0, description="Position in job queue")
    
    class Config:
        schema_extra = {
            "example": {
                "job_id": "job_456",
                "status": "pending",
                "message": "Routing job created successfully",
                "estimated_completion_time": 120.5,
                "queue_position": 3
            }
        }

class RoutingResultExport(BaseModel):
    """Export format for routing results"""
    format: Literal["json", "gerber", "kicad", "altium"] = Field(..., description="Export format")
    include_metrics: bool = Field(default=True, description="Include performance metrics")
    include_logs: bool = Field(default=False, description="Include routing logs")
    layer_filter: Optional[List[int]] = Field(None, description="Filter specific layers")
    
class RoutingBatchRequest(BaseModel):
    """Request for batch routing multiple netlists"""
    netlist_ids: List[str] = Field(..., min_items=1, description="List of netlist IDs")
    settings: OptimizationSettings = Field(default_factory=OptimizationSettings)
    constraints: RoutingConstraints = Field(default_factory=RoutingConstraints)
    batch_name: Optional[str] = Field(None, description="Name for the batch job")
    priority: int = Field(default=1, ge=1, le=10, description="Batch priority")

class RoutingBatchResponse(BaseModel):
    """Response for batch routing request"""
    batch_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    job_ids: List[str] = Field(..., description="Individual job IDs in batch")
    status: RoutingStatus = Field(default=RoutingStatus.PENDING)
    message: str = Field(default="Batch routing jobs created successfully")