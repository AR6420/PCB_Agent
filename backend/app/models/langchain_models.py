"""
Pydantic models for LangChain schematic modification system.

These models provide type safety and validation for the AI-assisted
schematic modification workflow.
"""

from typing import Dict, List, Optional, Any, Union
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum

class ProcessingStatus(str, Enum):
    """Processing status for schematic modification sessions."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    ERROR = "error"

class QualityLevel(str, Enum):
    """Quality assessment levels for modified schematics."""
    EXCELLENT = "EXCELLENT"
    GOOD = "GOOD" 
    ACCEPTABLE = "ACCEPTABLE"
    NEEDS_WORK = "NEEDS_WORK"
    FAILED = "FAILED"

class ComponentInfo(BaseModel):
    """Information about a schematic component."""
    reference: str = Field(..., description="Component reference designator (e.g., R1, U1)")
    value: Optional[str] = Field(None, description="Component value (e.g., 10K, ATmega328P)")
    footprint: Optional[str] = Field(None, description="Component footprint")
    library: Optional[str] = Field(None, description="Component library")
    position: Dict[str, float] = Field(default_factory=dict, description="X,Y position")
    properties: Dict[str, Any] = Field(default_factory=dict, description="Additional properties")

class NetInfo(BaseModel):
    """Information about a schematic net."""
    name: str = Field(..., description="Net name")
    connections: List[str] = Field(default_factory=list, description="Connected component pins")
    labels: List[str] = Field(default_factory=list, description="Net labels")
    is_power: bool = Field(False, description="Whether this is a power net")
    is_ground: bool = Field(False, description="Whether this is a ground net")

class CircuitPattern(BaseModel):
    """Identified circuit pattern in the schematic."""
    pattern_type: str = Field(..., description="Type of circuit pattern")
    components: List[str] = Field(..., description="Components involved in pattern")
    nets: List[str] = Field(default_factory=list, description="Nets involved in pattern")
    description: str = Field(..., description="Human-readable pattern description")
    confidence: float = Field(0.0, ge=0.0, le=1.0, description="Pattern detection confidence")

class DesignIssue(BaseModel):
    """Identified design or electrical issue."""
    severity: str = Field(..., description="Issue severity (ERROR, WARNING, INFO)")
    category: str = Field(..., description="Issue category (electrical, mechanical, etc.)")
    description: str = Field(..., description="Issue description")
    affected_components: List[str] = Field(default_factory=list)
    suggested_fix: Optional[str] = Field(None, description="Suggested resolution")
    location: Optional[Dict[str, Any]] = Field(None, description="Issue location in schematic")

class SchematicAnalysisResult(BaseModel):
    """Result of schematic analysis chain."""
    components: List[ComponentInfo] = Field(default_factory=list)
    nets: List[NetInfo] = Field(default_factory=list)
    patterns: List[CircuitPattern] = Field(default_factory=list)
    issues: List[DesignIssue] = Field(default_factory=list)
    topology: Dict[str, Any] = Field(default_factory=dict, description="Circuit topology analysis")
    complexity_score: float = Field(0.0, ge=0.0, le=1.0, description="Schematic complexity")
    analysis_timestamp: datetime = Field(default_factory=datetime.now)

class ModificationRequest(BaseModel):
    """User request for schematic modifications."""
    type: str = Field(..., description="Modification type (connection, component, optimization)")
    description: str = Field(..., description="Natural language description")
    priority: str = Field("MEDIUM", description="Modification priority")
    constraints: List[str] = Field(default_factory=list, description="Design constraints")
    target_components: List[str] = Field(default_factory=list, description="Target components")

class ModificationPlan(BaseModel):
    """Detailed plan for schematic modifications."""
    steps: List[Dict[str, Any]] = Field(default_factory=list, description="Modification steps")
    estimated_complexity: float = Field(0.0, ge=0.0, le=1.0)
    pre_checks: List[str] = Field(default_factory=list, description="Pre-modification validations")
    post_checks: List[str] = Field(default_factory=list, description="Post-modification validations")
    risk_assessment: Dict[str, Any] = Field(default_factory=dict)

class ModificationResult(BaseModel):
    """Result of schematic modification."""
    modified_schematic: str = Field(..., description="Modified S-expression content")
    modifications_applied: List[Dict[str, Any]] = Field(default_factory=list)
    success: bool = Field(False, description="Whether modification succeeded")
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    performance_metrics: Dict[str, Any] = Field(default_factory=dict)

class ValidationResult(BaseModel):
    """Result of schematic validation."""
    syntax_valid: bool = Field(False, description="S-expression syntax validity")
    electrical_issues: List[DesignIssue] = Field(default_factory=list)
    design_violations: List[DesignIssue] = Field(default_factory=list)
    requirements_met: bool = Field(False, description="Whether user requirements were met")
    compatibility_score: float = Field(0.0, ge=0.0, le=1.0, description="KiCad compatibility")
    recommendations: List[str] = Field(default_factory=list)
    overall_quality: QualityLevel = Field(QualityLevel.NEEDS_WORK)

class SchematicModificationSession(BaseModel):
    """Complete schematic modification session."""
    session_id: str = Field(..., description="Unique session identifier")
    original_schematic: str = Field(..., description="Original schematic content")
    user_requirements: str = Field(..., description="User modification requirements")
    
    # Processing stages
    status: ProcessingStatus = Field(ProcessingStatus.PENDING)
    analysis_result: Optional[SchematicAnalysisResult] = None
    modification_requests: List[ModificationRequest] = Field(default_factory=list)
    modification_plan: Optional[ModificationPlan] = None
    modification_result: Optional[ModificationResult] = None
    validation_result: Optional[ValidationResult] = None
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    processing_time_seconds: Optional[float] = None
    error_message: Optional[str] = None
    
    # Configuration
    model_used: str = Field("gpt-oss:120b", description="LLM model used for processing")
    langchain_version: str = Field("0.1.0", description="LangChain service version")
    
    class Config:
        arbitrary_types_allowed = True
        use_enum_values = True

class LangChainConfig(BaseModel):
    """Configuration for LangChain schematic service."""
    primary_model: str = Field("gpt-oss:120b")
    fallback_models: List[str] = Field(["codellama:7b", "llama3.1:latest"])
    ollama_base_url: str = Field("http://localhost:11434")
    temperature: float = Field(0.1, ge=0.0, le=1.0)
    top_p: float = Field(0.9, ge=0.0, le=1.0)
    max_tokens: int = Field(32000, gt=0)
    chunk_size: int = Field(4000, gt=0)
    chunk_overlap: int = Field(200, ge=0)
    enable_memory: bool = Field(True)
    memory_token_limit: int = Field(32000, gt=0)
    enable_agent_tools: bool = Field(True)
    validation_enabled: bool = Field(True)
    verbose_logging: bool = Field(True)

class ProcessingMetrics(BaseModel):
    """Metrics for LangChain processing performance."""
    session_id: str
    total_processing_time: float
    analysis_time: float
    modification_time: float
    validation_time: float
    token_usage: Dict[str, int] = Field(default_factory=dict)
    model_calls: int = Field(0)
    success_rate: float = Field(0.0, ge=0.0, le=1.0)
    quality_score: float = Field(0.0, ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=datetime.now)

class ChainResult(BaseModel):
    """Generic result from LangChain processing."""
    success: bool = Field(False)
    data: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    processing_time: float = Field(0.0)
    tokens_used: int = Field(0)