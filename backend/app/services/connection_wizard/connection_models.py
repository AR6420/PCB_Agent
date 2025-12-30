"""
Comprehensive Pydantic models for Connection Wizard data structures

This module defines all data models used throughout the connection wizard system,
providing the foundation for all connection-related operations including AI suggestions,
validation, session management, and API request/response handling.
"""

from enum import Enum
from typing import Dict, List, Optional, Any, Union, Set
from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime
import uuid


# ========================================
# Core Enums
# ========================================

class ConnectionMode(str, Enum):
    """Connection wizard operating modes"""
    AI_ASSISTED = "AI_ASSISTED"  # Use LLM for suggestions and parsing
    SKIP = "SKIP"               # No connections (components only)


class ConnectionAction(str, Enum):
    """Connection manipulation actions"""
    CONNECT = "connect"          # Create new connection
    DISCONNECT = "disconnect"    # Remove existing connection
    MODIFY = "modify"           # Modify existing connection
    CLEAR = "clear"             # Clear all connections


class ConnectionCategory(str, Enum):
    """Connection category types for organization"""
    POWER = "power"             # Power supply connections (VCC, VDD)
    GROUND = "ground"           # Ground connections (GND, VSS)
    SIGNAL = "signal"           # General data/signal connections
    COMMUNICATION = "communication"  # I2C, SPI, UART buses
    CLOCK = "clock"             # Clock and timing signals
    ANALOG = "analog"           # Analog signals and references
    SPECIAL = "special"         # Reset, enable, control signals


class ConnectionType(str, Enum):
    """Physical connection implementation types"""
    NET_LABEL = "net_label"     # Connection via net labels (preferred)
    DIRECT_WIRE = "direct_wire" # Direct wire connection
    BUS = "bus"                 # Bus connection (multiple signals)
    POWER_RAIL = "power_rail"   # Power distribution
    GROUND_PLANE = "ground_plane"  # Ground plane connection


class ValidationStatus(str, Enum):
    """Connection validation status levels"""
    VALID = "valid"             # No issues found
    WARNING = "warning"         # Minor issues, connection usable
    ERROR = "error"             # Critical issues, connection invalid


class PinType(str, Enum):
    """Electrical pin function types"""
    INPUT = "input"             # Input pin
    OUTPUT = "output"           # Output pin  
    BIDIRECTIONAL = "bidirectional"  # Bidirectional I/O
    POWER = "power"             # Power supply pin
    GROUND = "ground"           # Ground pin
    ANALOG = "analog"           # Analog pin
    DIGITAL = "digital"         # Digital pin
    CLOCK = "clock"             # Clock input/output
    RESET = "reset"             # Reset pin
    PASSIVE = "passive"         # Passive component pin


class ComponentType(str, Enum):
    """Component category types"""
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    INDUCTOR = "inductor"
    LED = "led"
    DIODE = "diode"
    TRANSISTOR = "transistor"
    IC = "ic"
    MICROCONTROLLER = "microcontroller"
    CRYSTAL = "crystal"
    CONNECTOR = "connector"
    SWITCH = "switch"
    BATTERY = "battery"
    FUSE = "fuse"
    UNKNOWN = "unknown"


# ========================================
# Core Data Models
# ========================================

class PinReference(BaseModel):
    """Reference to a specific component pin"""
    component_ref: str = Field(..., description="Component reference designator (e.g., 'R1', 'U1')")
    pin_id: str = Field(..., description="Pin number or identifier (e.g., '1', 'VCC', 'GND')")
    pin_name: Optional[str] = Field(None, description="Human-readable pin name or function")
    pin_type: Optional[PinType] = Field(None, description="Electrical pin type")
    electrical_type: Optional[str] = Field(None, description="Detailed electrical characteristics")
    
    @field_validator('component_ref')
    @classmethod
    def validate_component_ref(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("Component reference cannot be empty")
        return v.strip().upper()
    
    @field_validator('pin_id')
    @classmethod
    def validate_pin_id(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("Pin ID cannot be empty")
        return str(v).strip()
    
    def __hash__(self):
        return hash((self.component_ref, self.pin_id))
    
    def __eq__(self, other):
        if not isinstance(other, PinReference):
            return False
        return self.component_ref == other.component_ref and self.pin_id == other.pin_id
    
    class Config:
        example = {
            "component_ref": "R1",
            "pin_id": "1",
            "pin_name": "Anode",
            "pin_type": "passive",
            "electrical_type": "passive"
        }


class Connection(BaseModel):
    """Represents a single electrical connection between pins"""
    connection_id: str = Field(default_factory=lambda: f"conn_{uuid.uuid4().hex[:8]}", 
                              description="Unique connection identifier")
    net_name: str = Field(..., description="Net name for this connection")
    from_pin: PinReference = Field(..., description="Source pin reference")
    to_pins: List[PinReference] = Field(..., min_items=1, description="Destination pin references")
    connection_type: ConnectionType = Field(default=ConnectionType.NET_LABEL)
    category: ConnectionCategory = Field(default=ConnectionCategory.SIGNAL)
    properties: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Connection properties")
    voltage_level: Optional[float] = Field(None, ge=0, description="Operating voltage level (V)")
    current_rating: Optional[float] = Field(None, ge=0, description="Current rating (A)")
    description: Optional[str] = Field(None, description="Human-readable description")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    @field_validator('to_pins')
    @classmethod
    def validate_to_pins(cls, v):
        if not v or len(v) == 0:
            raise ValueError("Connection must have at least one destination pin")
        return v
    
    @field_validator('net_name')
    @classmethod
    def validate_net_name(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("Net name cannot be empty")
        # Ensure net name is valid for KiCad
        cleaned = v.strip().replace(' ', '_').replace('-', '_')
        return cleaned
    
    @model_validator(mode='after')
    def validate_connection(self):
        from_pin = self.from_pin
        to_pins = self.to_pins
        
        if from_pin:
            # Ensure from_pin is not in to_pins
            for to_pin in to_pins:
                if from_pin == to_pin:
                    raise ValueError("From pin cannot be the same as to pin")
        
        return self
    
    def get_all_pins(self) -> List[PinReference]:
        """Get all pins involved in this connection"""
        return [self.from_pin] + self.to_pins
    
    def involves_component(self, component_ref: str) -> bool:
        """Check if connection involves a specific component"""
        component_ref = component_ref.upper()
        if self.from_pin.component_ref == component_ref:
            return True
        return any(pin.component_ref == component_ref for pin in self.to_pins)
    
    class Config:
        example = {
            "connection_id": "conn_abc123",
            "net_name": "VCC_3V3",
            "from_pin": {"component_ref": "U1", "pin_id": "VCC"},
            "to_pins": [{"component_ref": "C1", "pin_id": "1"}],
            "category": "power",
            "voltage_level": 3.3,
            "description": "3.3V power supply"
        }


class ConnectionIntent(BaseModel):
    """Parsed natural language intent for connections"""
    intent_id: str = Field(default_factory=lambda: f"intent_{uuid.uuid4().hex[:8]}")
    action: ConnectionAction = Field(..., description="Intended action")
    components: List[str] = Field(..., description="Components mentioned in intent")
    pins: Optional[List[str]] = Field(default_factory=list, description="Specific pins mentioned")
    pattern: Optional[str] = Field(None, description="Detected circuit pattern")
    category: Optional[ConnectionCategory] = Field(None, description="Inferred connection category")
    parameters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Extracted parameters")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Parsing confidence")
    raw_input: Optional[str] = Field(None, description="Original user input")
    net_name: Optional[str] = Field(None, description="Suggested net name for connection")
    description: Optional[str] = Field(None, description="Human-readable description of connection")
    
    @field_validator('components')
    @classmethod
    def validate_components(cls, v):
        if not v or len(v) == 0:
            raise ValueError("Intent must specify at least one component")
        return [comp.strip().upper() for comp in v]
    
    class Config:
        example = {
            "action": "connect",
            "components": ["R1", "LED1"],
            "pins": ["1", "2"],
            "pattern": "led_driver",
            "category": "signal",
            "confidence": 0.85,
            "raw_input": "Connect R1 to LED1 for current limiting"
        }


class ConnectionSuggestion(BaseModel):
    """AI-generated connection suggestion with reasoning"""
    suggestion_id: str = Field(default_factory=lambda: f"sugg_{uuid.uuid4().hex[:8]}")
    connection: Connection = Field(..., description="Suggested connection")
    reasoning: str = Field(..., description="AI reasoning for this suggestion")
    confidence: float = Field(..., ge=0.0, le=1.0, description="AI confidence score")
    alternatives: List[Connection] = Field(default_factory=list, description="Alternative connections")
    circuit_pattern: Optional[str] = Field(None, description="Identified circuit pattern")
    prerequisites: List[str] = Field(default_factory=list, description="Required conditions")
    warnings: List[str] = Field(default_factory=list, description="Potential issues")
    estimated_benefit: Optional[float] = Field(None, ge=0.0, le=1.0, description="Expected improvement")
    
    class Config:
        example = {
            "suggestion_id": "sugg_abc123",
            "connection": {},
            "reasoning": "Standard LED driver circuit requires current limiting resistor",
            "confidence": 0.89,
            "circuit_pattern": "led_driver",
            "prerequisites": ["LED and resistor components present"],
            "warnings": ["Verify current rating"]
        }


# ========================================
# Validation Models
# ========================================

class ConnectionRule(BaseModel):
    """Define electrical rules for connection validation"""
    rule_id: str = Field(..., description="Unique rule identifier")
    rule_name: str = Field(..., description="Human-readable rule name")
    rule_type: str = Field(..., description="Type of rule (electrical, logical, etc.)")
    description: str = Field(..., description="Rule description")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Rule parameters")
    severity: ValidationStatus = Field(default=ValidationStatus.ERROR)
    is_enabled: bool = Field(default=True)
    
    # Common electrical rules
    @classmethod
    def create_voltage_compatibility_rule(cls) -> 'ConnectionRule':
        return cls(
            rule_id="voltage_compat",
            rule_name="Voltage Compatibility",
            rule_type="electrical",
            description="Verify voltage levels are compatible",
            parameters={"tolerance_percent": 10},
            severity=ValidationStatus.ERROR
        )
    
    @classmethod
    def create_current_limit_rule(cls) -> 'ConnectionRule':
        return cls(
            rule_id="current_limit",
            rule_name="Current Limit",
            rule_type="electrical",
            description="Verify current doesn't exceed component ratings",
            parameters={"safety_factor": 0.8},
            severity=ValidationStatus.WARNING
        )
    
    class Config:
        example = {
            "rule_id": "no_output_to_output",
            "rule_name": "No Output to Output",
            "rule_type": "electrical",
            "description": "Output pins should not be connected directly",
            "severity": "error"
        }


class ValidationIssue(BaseModel):
    """Individual validation issue or warning"""
    issue_id: str = Field(default_factory=lambda: f"issue_{uuid.uuid4().hex[:8]}")
    rule_id: str = Field(..., description="Rule that triggered this issue")
    status: ValidationStatus = Field(..., description="Issue severity level")
    message: str = Field(..., description="Human-readable issue description")
    connection_id: Optional[str] = Field(None, description="Related connection ID")
    component_ref: Optional[str] = Field(None, description="Related component reference")
    pin_id: Optional[str] = Field(None, description="Related pin ID")
    suggestions: List[str] = Field(default_factory=list, description="Fix suggestions")
    auto_fixable: bool = Field(default=False, description="Can be automatically fixed")
    
    class Config:
        example = {
            "rule_id": "voltage_compat",
            "status": "error",
            "message": "Voltage mismatch: 3.3V signal connected to 5V input",
            "connection_id": "conn_abc123",
            "component_ref": "U1",
            "suggestions": ["Add level shifter", "Use compatible voltage levels"]
        }


class ValidationResult(BaseModel):
    """Results of connection validation"""
    validation_id: str = Field(default_factory=lambda: f"val_{uuid.uuid4().hex[:8]}")
    is_valid: bool = Field(..., description="Overall validation result")
    total_connections: int = Field(..., ge=0, description="Total connections validated")
    issues: List[ValidationIssue] = Field(default_factory=list, description="All validation issues")
    rules_applied: List[str] = Field(default_factory=list, description="Rules that were checked")
    validation_time: float = Field(..., ge=0, description="Validation time in seconds")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="Validation confidence")
    suggestions: List[str] = Field(default_factory=list, description="General improvement suggestions")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    @property
    def error_count(self) -> int:
        return len([issue for issue in self.issues if issue.status == ValidationStatus.ERROR])
    
    @property
    def warning_count(self) -> int:
        return len([issue for issue in self.issues if issue.status == ValidationStatus.WARNING])
    
    @model_validator(mode='after')
    def determine_validity(self):
        has_errors = any(issue.status == ValidationStatus.ERROR for issue in self.issues)
        self.is_valid = not has_errors
        return self
    
    class Config:
        example = {
            "is_valid": True,
            "total_connections": 5,
            "issues": [],
            "validation_time": 0.123,
            "confidence": 0.95,
            "suggestions": ["Consider adding decoupling capacitors"]
        }


# ========================================
# Session Management Models
# ========================================

class WizardSession(BaseModel):
    """Tracks the entire wizard session state"""
    session_id: str = Field(default_factory=lambda: f"session_{uuid.uuid4().hex[:8]}")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    mode: ConnectionMode = Field(..., description="Current wizard mode")
    components: List[Dict[str, Any]] = Field(..., description="Session components from BOM")
    current_connections: List[Connection] = Field(default_factory=list)
    connection_history: List[Dict[str, Any]] = Field(default_factory=list, description="Connection change history")
    user_interactions: List[Dict[str, Any]] = Field(default_factory=list, description="User interaction log")
    ai_suggestions: List[ConnectionSuggestion] = Field(default_factory=list)
    validation_results: List[ValidationResult] = Field(default_factory=list)
    is_complete: bool = Field(default=False)
    completion_time: Optional[datetime] = Field(None)
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Session metadata")
    
    @field_validator('updated_at')
    @classmethod
    def set_updated_at(cls, v):
        return datetime.utcnow()
    
    def add_connection(self, connection: Connection) -> None:
        """Add a connection to the session"""
        self.current_connections.append(connection)
        self.connection_history.append({
            'action': 'add',
            'connection_id': connection.connection_id,
            'timestamp': datetime.utcnow().isoformat()
        })
    
    def remove_connection(self, connection_id: str) -> bool:
        """Remove a connection from the session"""
        for i, conn in enumerate(self.current_connections):
            if conn.connection_id == connection_id:
                del self.current_connections[i]
                self.connection_history.append({
                    'action': 'remove',
                    'connection_id': connection_id,
                    'timestamp': datetime.utcnow().isoformat()
                })
                return True
        return False
    
    def get_connections_for_component(self, component_ref: str) -> List[Connection]:
        """Get all connections involving a specific component"""
        return [conn for conn in self.current_connections if conn.involves_component(component_ref)]
    
    class Config:
        example = {
            "session_id": "session_abc123",
            "mode": "ai_assisted",
            "components": [{"reference": "R1", "type": "resistor"}],
            "current_connections": [],
            "is_complete": False
        }


class ConnectionSet(BaseModel):
    """Collection of all connections for a project"""
    set_id: str = Field(default_factory=lambda: f"set_{uuid.uuid4().hex[:8]}")
    project_name: Optional[str] = Field(None, description="Associated project name")
    connections: List[Connection] = Field(default_factory=list, description="All project connections")
    components: List[Dict[str, Any]] = Field(default_factory=list, description="Project components")
    validation_result: Optional[ValidationResult] = Field(None, description="Latest validation result")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    version: int = Field(default=1, description="Version number for change tracking")
    tags: List[str] = Field(default_factory=list, description="Organization tags")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    @field_validator('updated_at')
    @classmethod
    def set_updated_at(cls, v):
        return datetime.utcnow()
    
    def get_nets(self) -> Set[str]:
        """Get all unique net names in this connection set"""
        return {conn.net_name for conn in self.connections}
    
    def get_components(self) -> Set[str]:
        """Get all components involved in connections"""
        components = set()
        for conn in self.connections:
            for pin in conn.get_all_pins():
                components.add(pin.component_ref)
        return components
    
    def get_connection_count_by_category(self) -> Dict[ConnectionCategory, int]:
        """Get connection counts by category"""
        counts = {}
        for conn in self.connections:
            category = conn.category
            counts[category] = counts.get(category, 0) + 1
        return counts
    
    class Config:
        example = {
            "set_id": "set_abc123",
            "project_name": "LED Driver Circuit",
            "connections": [],
            "components": [],
            "version": 1
        }


# ========================================
# API Request/Response Models
# ========================================

class ComponentData(BaseModel):
    """Flexible component data model with optional fields"""
    reference: str = Field(..., description="Component reference designator (e.g., 'R1', 'U1')")
    value: Optional[str] = Field(None, description="Component value (e.g., '10K', '100nF', 'ATmega328P')")
    description: Optional[str] = Field(None, description="Component description")
    footprint: Optional[str] = Field(None, description="Component footprint")
    manufacturer: Optional[str] = Field(None, description="Manufacturer name")
    part_number: Optional[str] = Field(None, description="Manufacturer part number")
    type: Optional[str] = Field(None, description="Component type (e.g., 'resistor', 'capacitor')")
    category: Optional[str] = Field(None, description="Component category")
    pins: Optional[List[Dict[str, Any]]] = Field(None, description="Pin information")
    
    @field_validator('reference')
    @classmethod
    def validate_reference(cls, v):
        if not v or not v.strip():
            raise ValueError("Component reference cannot be empty")
        return v.strip().upper()
    
    @field_validator('value')
    @classmethod
    def normalize_value(cls, v):
        if v is None:
            return "Unknown"
        if isinstance(v, str) and v.strip() == "":
            return "Unknown"
        return str(v).strip()
    
    @field_validator('description')
    @classmethod
    def normalize_description(cls, v):
        if v is None:
            return "Unknown"
        if isinstance(v, str) and v.strip() == "":
            return "Unknown"
        return str(v).strip()
    
    @field_validator('footprint')
    @classmethod
    def normalize_footprint(cls, v):
        if v is None:
            return "Unknown"
        if isinstance(v, str) and v.strip() == "":
            return "Unknown"
        return str(v).strip()
    
    @model_validator(mode='after')
    def ensure_essential_fields(self):
        # Ensure we have essential fields with defaults
        if not self.value or self.value.strip() == "":
            self.value = "Unknown"
        if not self.description or self.description.strip() == "":
            self.description = "Unknown"
        if not self.footprint or self.footprint.strip() == "":
            self.footprint = "Unknown"
        return self


class WizardInitRequest(BaseModel):
    """Initialize wizard with BOM data - flexible and forgiving model"""
    bom_data: Union[List[Dict[str, Any]], List[ComponentData]] = Field(..., description="BOM component data")
    mode: Union[ConnectionMode, str] = Field(default=ConnectionMode.AI_ASSISTED, description="Connection wizard mode")
    project_name: Optional[str] = Field(None, description="Optional project name")
    preferences: Optional[Dict[str, Any]] = Field(default_factory=dict, description="User preferences")
    validation_rules: Optional[List[Union[str, ConnectionRule, Dict[str, Any]]]] = Field(default_factory=list, description="Custom validation rules")
    
    @field_validator('bom_data')
    @classmethod
    def validate_bom_data(cls, v):
        if not v or len(v) == 0:
            raise ValueError({
                "field": "bom_data",
                "message": "BOM data cannot be empty",
                "suggestion": "Please provide at least one component",
                "example": [{"reference": "R1", "type": "resistor", "value": "10K"}]
            })
        
        # Normalize and validate each component
        normalized_data = []
        for i, component in enumerate(v):
            try:
                if isinstance(component, dict):
                    # Ensure required fields exist with defaults
                    normalized_component = {
                        "reference": component.get("reference", f"COMP_{i+1}"),
                        "value": component.get("value") or "Unknown",
                        "description": component.get("description") or "Unknown",
                        "footprint": component.get("footprint") or "Unknown",
                        "manufacturer": component.get("manufacturer"),
                        "part_number": component.get("part_number"),
                        "type": component.get("type"),
                        "category": component.get("category"),
                        "pins": component.get("pins")
                    }
                    
                    # Clean up None values
                    for key, value in normalized_component.items():
                        if value is None and key in ["value", "description", "footprint"]:
                            normalized_component[key] = "Unknown"
                    
                    normalized_data.append(normalized_component)
                else:
                    # Convert ComponentData objects to dict
                    normalized_data.append(component)
            except Exception as e:
                raise ValueError({
                    "field": "bom_data",
                    "message": f"Invalid component at index {i}: {str(e)}",
                    "suggestion": "Check component data format",
                    "component_index": i,
                    "component_data": component
                })
        
        return normalized_data
    
    @field_validator('mode')
    @classmethod
    def validate_mode(cls, v):
        """Accept various mode formats and normalize them"""
        if isinstance(v, ConnectionMode):
            return v
        
        if isinstance(v, str):
            # Handle case variations
            mode_str = v.lower().strip()
            mode_mappings = {
                "ai_assisted": ConnectionMode.AI_ASSISTED,
                "ai-assisted": ConnectionMode.AI_ASSISTED,
                "ai assisted": ConnectionMode.AI_ASSISTED,
                "assisted": ConnectionMode.AI_ASSISTED,
                "guided": ConnectionMode.AI_ASSISTED,
                "auto": ConnectionMode.AI_ASSISTED,
                "skip": ConnectionMode.SKIP,
                "none": ConnectionMode.SKIP
            }
            
            if mode_str in mode_mappings:
                return mode_mappings[mode_str]
            else:
                raise ValueError({
                    "field": "mode",
                    "message": f"Unknown mode: {v}",
                    "suggestion": "Use one of: ai_assisted, skip",
                    "valid_modes": list(mode_mappings.keys())
                })
        
        raise ValueError({
            "field": "mode",
            "message": f"Mode must be string or ConnectionMode, got: {type(v)}",
            "suggestion": "Use string mode like 'ai_assisted'",
            "example": "ai_assisted"
        })
    
    @field_validator('validation_rules')
    @classmethod
    def validate_validation_rules(cls, v):
        """Convert various rule formats to ConnectionRule objects"""
        if not v:
            return []
        
        result = []
        for i, rule in enumerate(v):
            try:
                if isinstance(rule, str):
                    # Convert string rule ID to ConnectionRule object
                    result.append(cls._create_rule_from_string(rule))
                elif isinstance(rule, ConnectionRule):
                    result.append(rule)
                elif isinstance(rule, dict):
                    # Convert dict to ConnectionRule
                    result.append(ConnectionRule(**rule))
                else:
                    # Create a generic rule for unknown types
                    result.append(ConnectionRule(
                        rule_id=f"custom_rule_{i}",
                        rule_name=f"Custom Rule {i}",
                        rule_type="custom",
                        description=f"Custom validation rule: {str(rule)}",
                        parameters={"original_value": str(rule)},
                        severity=ValidationStatus.WARNING
                    ))
            except Exception as e:
                # Don't fail on validation rules - just add a warning rule
                result.append(ConnectionRule(
                    rule_id=f"invalid_rule_{i}",
                    rule_name=f"Invalid Rule {i}",
                    rule_type="custom",
                    description=f"Invalid validation rule (ignored): {str(e)}",
                    parameters={"error": str(e)},
                    severity=ValidationStatus.WARNING,
                    is_enabled=False
                ))
        
        return result
    
    @staticmethod
    def _create_rule_from_string(rule_id: str) -> ConnectionRule:
        """Create ConnectionRule from string identifier"""
        rule_mappings = {
            "strict_voltage_check": ConnectionRule(
                rule_id="strict_voltage_check",
                rule_name="Strict Voltage Check",
                rule_type="electrical",
                description="Strict voltage level compatibility checking",
                parameters={"tolerance_percent": 5},
                severity=ValidationStatus.ERROR
            ),
            "require_current_limiting": ConnectionRule(
                rule_id="require_current_limiting",
                rule_name="Require Current Limiting",
                rule_type="electrical", 
                description="Require current limiting resistors for LEDs",
                parameters={"led_check": True},
                severity=ValidationStatus.WARNING
            ),
            "i2c_pullup_check": ConnectionRule(
                rule_id="i2c_pullup_check",
                rule_name="I2C Pull-up Check",
                rule_type="communication",
                description="Check for I2C pull-up resistors",
                parameters={"bus_type": "i2c"},
                severity=ValidationStatus.WARNING
            ),
            "power_decoupling": ConnectionRule(
                rule_id="power_decoupling",
                rule_name="Power Decoupling",
                rule_type="power",
                description="Check for power supply decoupling capacitors",
                parameters={"capacitor_check": True},
                severity=ValidationStatus.WARNING
            ),
            "default": ConnectionRule(
                rule_id="default_validation",
                rule_name="Default Validation",
                rule_type="general",
                description="General electrical validation",
                parameters={},
                severity=ValidationStatus.WARNING
            )
        }
        
        if rule_id in rule_mappings:
            return rule_mappings[rule_id]
        else:
            # Create a generic rule for unknown IDs
            return ConnectionRule(
                rule_id=rule_id or "unknown_rule",
                rule_name=f"Custom Rule: {rule_id or 'Unknown'}",
                rule_type="custom",
                description=f"Custom validation rule: {rule_id or 'Unknown rule'}",
                parameters={"original_id": rule_id},
                severity=ValidationStatus.WARNING
            )
    
    @model_validator(mode='after')
    def normalize_request(self):
        """Final normalization and cleanup"""
        # Ensure project_name is not empty string
        if self.project_name is not None and self.project_name.strip() == "":
            self.project_name = None
        
        # Ensure preferences is not None
        if self.preferences is None:
            self.preferences = {}
        
        # Add default preferences if not specified
        default_preferences = {
            "auto_apply_high_confidence": True,
            "minimum_confidence": 0.7,
            "enable_pattern_detection": True,
            "create_power_rails": True
        }
        
        for key, value in default_preferences.items():
            if key not in self.preferences:
                self.preferences[key] = value
        
        return self
    
    class Config:
        example = {
            "bom_data": [
                {"reference": "R1", "type": "resistor", "value": "220"},
                {"reference": "LED1", "type": "LED"}
            ],
            "mode": "ai_assisted",
            "project_name": "Test Circuit",
            "preferences": {"voltage": 3.3, "auto_power_rails": True}
        }


class ConnectionRequest(BaseModel):
    """Request to create/modify connections"""
    session_id: str = Field(..., description="Wizard session ID")
    action: ConnectionAction = Field(..., description="Action to perform")
    user_input: Optional[str] = Field(None, description="Natural language input")
    connections: List[Connection] = Field(default_factory=list, description="Explicit connections to add/modify")
    component_filter: Optional[List[str]] = Field(None, description="Limit to specific components")
    run_validation: bool = Field(default=True, description="Run validation after changes")
    
    class Config:
        example = {
            "session_id": "session_abc123",
            "action": "connect",
            "user_input": "Connect R1 pin 1 to LED1 pin 2",
            "validate": True
        }


class WizardResponse(BaseModel):
    """Complete wizard results"""
    success: bool = Field(..., description="Operation success status")
    session_id: Optional[str] = Field(None, description="Session ID if applicable")
    mode_used: ConnectionMode = Field(..., description="Mode used for processing")
    connections: List[Connection] = Field(default_factory=list, description="Generated/modified connections")
    suggestions: List[ConnectionSuggestion] = Field(default_factory=list, description="AI suggestions")
    validation_result: Optional[ValidationResult] = Field(None, description="Validation results")
    intents_parsed: List[ConnectionIntent] = Field(default_factory=list, description="Parsed user intents")
    processing_time: float = Field(..., ge=0, description="Processing time in seconds")
    message: Optional[str] = Field(None, description="Status or error message")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional response data")
    
    @property
    def has_errors(self) -> bool:
        """Check if response contains validation errors"""
        if not self.validation_result:
            return False
        return self.validation_result.error_count > 0
    
    @property
    def has_warnings(self) -> bool:
        """Check if response contains validation warnings"""
        if not self.validation_result:
            return False
        return self.validation_result.warning_count > 0
    
    class Config:
        example = {
            "success": True,
            "session_id": "session_abc123",
            "mode_used": "ai_assisted",
            "connections": [],
            "suggestions": [],
            "processing_time": 1.234,
            "message": "Connections processed successfully"
        }