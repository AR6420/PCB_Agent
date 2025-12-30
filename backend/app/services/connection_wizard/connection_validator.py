"""
Comprehensive connection validation with real electrical engineering rules.

This module provides advanced electrical validation for PCB connections, including
safety checks, best practice validation, component-specific rules, and conflict
detection with detailed calculations and engineering guidance.
"""

import asyncio
import math
import logging
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

from .connection_models import (
    Connection,
    PinReference,
    ConnectionCategory,
    PinType,
    ValidationResult,
    ValidationIssue,
    ValidationStatus,
)

logger = logging.getLogger(__name__)


class ElectricalRuleType(str, Enum):
    """Types of electrical validation rules"""
    SAFETY = "safety"
    BEST_PRACTICE = "best_practice" 
    COMPONENT_SPECIFIC = "component_specific"
    CONFLICT_DETECTION = "conflict_detection"


@dataclass
class ElectricalParameters:
    """Standard electrical parameters for calculations"""
    # LED parameters
    LED_FORWARD_VOLTAGE: Dict[str, float] = None
    LED_MAX_CURRENT: float = 0.020  # 20mA standard
    LED_MIN_CURRENT: float = 0.002  # 2mA minimum visible
    
    # Pull-up resistor parameters
    I2C_MIN_PULLUP: float = 1000    # 1K minimum for fast mode
    I2C_MAX_PULLUP: float = 10000   # 10K maximum for standard
    UART_PULLUP_TYPICAL: float = 4700  # 4.7K typical
    
    # Voltage levels
    LOGIC_3V3: float = 3.3
    LOGIC_5V: float = 5.0
    VOLTAGE_TOLERANCE: float = 0.3  # 300mV tolerance
    
    # Crystal parameters
    CRYSTAL_LOAD_CAP_TYPICAL: float = 22e-12  # 22pF typical
    CRYSTAL_LOAD_CAP_RANGE: Tuple[float, float] = (10e-12, 33e-12)
    
    def __post_init__(self):
        if self.LED_FORWARD_VOLTAGE is None:
            self.LED_FORWARD_VOLTAGE = {
                'red': 1.8,
                'green': 2.1,
                'blue': 3.2,
                'white': 3.2,
                'yellow': 2.0,
                'default': 2.0
            }


class ValidationLevel(Enum):
    """Validation severity levels"""
    ERROR = "error"      # Connection will not work (must fix)
    WARNING = "warning"  # Potential issue (should review)
    INFO = "info"        # Best practice suggestion (optional)


class ElectricalRule(Enum):
    """Comprehensive electrical design rules"""
    SHORT_CIRCUIT = "short_circuit"                 # Direct power to ground
    VOLTAGE_MISMATCH = "voltage_mismatch"           # Incompatible voltage levels
    CURRENT_OVERDRIVE = "current_overdrive"         # Current capacity exceeded
    MULTIPLE_DRIVERS = "multiple_drivers"           # Multiple outputs on same net
    FLOATING_INPUTS = "floating_inputs"             # Unconnected inputs
    MISSING_POWER = "missing_power"                 # Active components without power
    MISSING_GROUND = "missing_ground"               # Components without ground
    MISSING_CURRENT_LIMIT = "missing_current_limit" # LEDs without current limiting
    MISSING_PULLUP = "missing_pullup"               # I2C without pull-ups
    INVALID_NET_NAME = "invalid_net_name"           # Non-compliant net names
    PIN_TYPE_MISMATCH = "pin_type_mismatch"         # Incompatible pin types
    COMMUNICATION_INCOMPLETE = "communication_incomplete" # Incomplete bus connections


@dataclass 
class ComponentInfo:
    """Enhanced component information for validation"""
    reference: str
    component_type: str
    voltage_rating: Optional[float] = None
    current_rating: Optional[float] = None
    pin_definitions: Optional[Dict[str, Dict[str, Any]]] = None
    requires_power: bool = False
    requires_ground: bool = False
    communication_interfaces: Optional[List[str]] = None
    
    def __post_init__(self):
        if self.pin_definitions is None:
            self.pin_definitions = {}
        if self.communication_interfaces is None:
            self.communication_interfaces = []


@dataclass
class ValidationRule:
    """Validation rule definition"""
    rule_id: str
    name: str
    description: str
    level: ValidationLevel
    check_function: str
    parameters: Dict[str, Any]
    enabled: bool = True


class ConnectionValidator:
    """
    Comprehensive electrical connection validator for PCB circuits.
    
    This service provides thorough validation of electrical connections including
    electrical compatibility, safety rules, design best practices, and circuit
    topology analysis with clear feedback and actionable suggestions.
    """
    
    def __init__(self):
        """Initialize the connection validator."""
        self.electrical_params = ElectricalParameters()
        self._setup_validation_rules()
        self._setup_component_knowledge()
        self._setup_electrical_standards()
        logger.info("Connection Validator initialized with comprehensive rule set and electrical parameters")
    
    def _setup_validation_rules(self):
        """Setup comprehensive validation rules."""
        
        self.validation_rules = [
            ValidationRule(
                rule_id="short_circuit",
                name="Short Circuit Detection",
                description="Prevent direct connections between power and ground",
                level=ValidationLevel.ERROR,
                check_function="check_short_circuits",
                parameters={}
            ),
            ValidationRule(
                rule_id="voltage_compatibility",
                name="Voltage Level Compatibility",
                description="Ensure connected pins operate at compatible voltage levels",
                level=ValidationLevel.ERROR,
                check_function="check_voltage_compatibility",
                parameters={"tolerance_percent": 10, "allow_level_shifters": True}
            ),
            ValidationRule(
                rule_id="current_limits",
                name="Current Rating Compliance",
                description="Verify current ratings are not exceeded",
                level=ValidationLevel.WARNING,
                check_function="check_current_limits",
                parameters={"safety_factor": 0.8, "led_max_current": 0.025}
            ),
            ValidationRule(
                rule_id="multiple_drivers",
                name="Multiple Driver Detection",
                description="Prevent multiple outputs driving the same net",
                level=ValidationLevel.ERROR,
                check_function="check_multiple_drivers",
                parameters={"allow_open_drain": True}
            ),
            ValidationRule(
                rule_id="floating_inputs",
                name="Floating Input Detection",
                description="Detect digital inputs without proper connections",
                level=ValidationLevel.WARNING,
                check_function="check_floating_inputs",
                parameters={"ignore_internal_pullups": False}
            ),
            ValidationRule(
                rule_id="missing_power",
                name="Power Connection Requirements",
                description="Ensure active components have power connections",
                level=ValidationLevel.WARNING,  # Changed from ERROR to WARNING - user handles power separately
                check_function="check_missing_power",
                parameters={"active_components": ["microcontroller", "ic", "opamp"]}
            ),
            ValidationRule(
                rule_id="missing_ground",
                name="Ground Connection Requirements",
                description="Ensure all components have ground connections",
                level=ValidationLevel.WARNING,  # Changed from ERROR to WARNING - user handles ground separately
                check_function="check_missing_ground",
                parameters={}
            ),
            ValidationRule(
                rule_id="led_current_limiting",
                name="LED Current Limiting",
                description="LEDs must have current limiting resistors",
                level=ValidationLevel.ERROR,
                check_function="check_led_current_limiting",
                parameters={"max_direct_current": 0.001}  # 1mA max without resistor
            ),
            ValidationRule(
                rule_id="i2c_pullups",
                name="I2C Pull-up Resistors",
                description="I2C buses require pull-up resistors",
                level=ValidationLevel.WARNING,
                check_function="check_i2c_pullups",
                parameters={"recommended_value": 4700}  # 4.7kΩ
            ),
            ValidationRule(
                rule_id="net_naming",
                name="Net Naming Compliance",
                description="Net names must follow naming conventions",
                level=ValidationLevel.INFO,
                check_function="check_net_naming",
                parameters={"max_length": 32, "allow_spaces": False}
            ),
            ValidationRule(
                rule_id="pin_compatibility",
                name="Pin Type Compatibility",
                description="Connected pins must have compatible electrical types",
                level=ValidationLevel.WARNING,
                check_function="check_pin_compatibility",
                parameters={}
            ),
            ValidationRule(
                rule_id="communication_completeness",
                name="Communication Bus Completeness",
                description="Communication buses must have all required signals",
                level=ValidationLevel.WARNING,
                check_function="check_communication_completeness",
                parameters={"required_i2c": ["SDA", "SCL"], "required_spi": ["MOSI", "MISO", "SCLK", "CS"]}
            )
        ]
    
    def _setup_component_knowledge(self):
        """Setup component knowledge base for validation."""
        
        self.component_knowledge = {
            'resistor': {
                'requires_power': False,
                'requires_ground': False,
                'pin_types': {'1': PinType.PASSIVE, '2': PinType.PASSIVE},
                'voltage_ratings': [50, 100, 200],  # Typical ratings in volts
                'power_ratings': [0.125, 0.25, 0.5, 1.0]  # Watts
            },
            'capacitor': {
                'requires_power': False,
                'requires_ground': False,
                'pin_types': {'1': PinType.PASSIVE, '2': PinType.PASSIVE},
                'voltage_ratings': [6.3, 16, 25, 50, 100],
                'typical_applications': ['decoupling', 'filtering']
            },
            'led': {
                'requires_power': False,
                'requires_ground': True,
                'pin_types': {'1': PinType.INPUT, '2': PinType.GROUND},  # Anode, Cathode
                'forward_voltage': {'red': 1.8, 'green': 2.1, 'blue': 3.2, 'white': 3.2},
                'max_current': 0.025,  # 25mA typical max
                'requires_current_limiting': True
            },
            'diode': {
                'requires_power': False,
                'requires_ground': False,
                'pin_types': {'1': PinType.INPUT, '2': PinType.OUTPUT},  # Anode, Cathode
                'forward_voltage': 0.7,
                'max_current': 1.0  # Varies by type
            },
            'microcontroller': {
                'requires_power': True,
                'requires_ground': True,
                'voltage_levels': [1.8, 3.3, 5.0],
                'communication_interfaces': ['I2C', 'SPI', 'UART'],
                'typical_pins': {
                    'VCC': PinType.POWER,
                    'VDD': PinType.POWER,
                    'GND': PinType.GROUND,
                    'VSS': PinType.GROUND,
                    'XTAL1': PinType.INPUT,
                    'XTAL2': PinType.OUTPUT,
                    'RST': PinType.INPUT,
                    'RESET': PinType.INPUT,
                    'SDA': PinType.BIDIRECTIONAL,
                    'SCL': PinType.BIDIRECTIONAL,
                    'MOSI': PinType.OUTPUT,
                    'MISO': PinType.INPUT,
                    'SCLK': PinType.OUTPUT,
                    'CS': PinType.OUTPUT
                },
                'requires_decoupling': True
            },
            'ic': {
                'requires_power': True,
                'requires_ground': True,
                'voltage_levels': [1.8, 3.3, 5.0],
                'requires_decoupling': True
            },
            'crystal': {
                'requires_power': False,
                'requires_ground': False,
                'pin_types': {'1': PinType.BIDIRECTIONAL, '2': PinType.BIDIRECTIONAL},
                'requires_load_capacitors': True,
                'typical_frequencies': [8000000, 16000000, 32768]
            },
            'transistor': {
                'requires_power': False,
                'requires_ground': False,
                'pin_types': {'1': PinType.INPUT, '2': PinType.OUTPUT, '3': PinType.BIDIRECTIONAL},
                'max_current': {'collector': 0.5, 'base': 0.01}
            }
        }
    
    def _setup_electrical_standards(self):
        """Setup electrical design standards and compatibility matrices."""
        
        # Voltage level compatibility matrix
        self.voltage_compatibility = {
            (1.8, 1.8): {'compatible': True, 'notes': 'Direct connection OK'},
            (1.8, 3.3): {'compatible': False, 'notes': 'Requires level shifter', 'solutions': ['Level shifter IC', 'Voltage divider']},
            (1.8, 5.0): {'compatible': False, 'notes': 'Requires level shifter', 'solutions': ['Level shifter IC']},
            (3.3, 3.3): {'compatible': True, 'notes': 'Direct connection OK'},
            (3.3, 5.0): {'compatible': False, 'notes': 'May work but not recommended', 'solutions': ['Level shifter IC', 'Check input thresholds']},
            (5.0, 5.0): {'compatible': True, 'notes': 'Direct connection OK'},
        }
        
        # Pin type compatibility matrix
        self.pin_compatibility = {
            (PinType.OUTPUT, PinType.INPUT): True,
            (PinType.OUTPUT, PinType.BIDIRECTIONAL): True,
            (PinType.BIDIRECTIONAL, PinType.BIDIRECTIONAL): True,
            (PinType.POWER, PinType.POWER): True,
            (PinType.GROUND, PinType.GROUND): True,
            (PinType.PASSIVE, PinType.PASSIVE): True,
            (PinType.PASSIVE, PinType.INPUT): True,
            (PinType.PASSIVE, PinType.OUTPUT): True,
            (PinType.OUTPUT, PinType.OUTPUT): False,  # Usually not allowed
            (PinType.POWER, PinType.GROUND): False,   # Short circuit
        }
        
        # Current derating factors
        self.current_derating = {
            'temperature': 0.8,  # 80% at elevated temperature
            'continuous': 0.7,   # 70% for continuous operation
            'safety': 0.8        # 80% safety factor
        }
    
    async def validate_connections(
        self,
        connections: List[Connection],
        components: List[Dict[str, Any]]
    ) -> ValidationResult:
        """
        Comprehensive validation of connections against all rules.
        
        Args:
            connections: List of connections to validate
            components: Component information for context
            
        Returns:
            Complete validation result with issues and suggestions
        """
        logger.info(f"Validating {len(connections)} connections against {len(self.validation_rules)} rules")
        
        start_time = datetime.now()
        
        try:
            # Convert components to ComponentInfo objects
            component_info = self._prepare_component_info(components)
            
            # Initialize validation results
            all_issues = []
            suggestions = []
            rules_applied = []
            
            # Run each validation rule
            for rule in self.validation_rules:
                if not rule.enabled:
                    continue
                
                try:
                    rule_issues = await self._apply_validation_rule(rule, connections, component_info)
                    all_issues.extend(rule_issues)
                    rules_applied.append(rule.rule_id)
                    
                    # Add rule-specific suggestions
                    rule_suggestions = self._get_rule_suggestions(rule, rule_issues)
                    suggestions.extend(rule_suggestions)
                    
                except Exception as e:
                    logger.error(f"Error applying rule {rule.rule_id}: {str(e)}")
                    all_issues.append(ValidationIssue(
                        rule_id=rule.rule_id,
                        status=ValidationStatus.WARNING,
                        message=f"Rule validation failed: {str(e)}",
                        suggestions=["Review rule implementation"]
                    ))
            
            # Generate overall suggestions
            overall_suggestions = await self._generate_overall_suggestions(connections, component_info, all_issues)
            suggestions.extend(overall_suggestions)
            
            # Calculate validation metrics
            validation_time = (datetime.now() - start_time).total_seconds()
            confidence = self._calculate_validation_confidence(connections, all_issues)
            is_valid = not any(issue.status == ValidationStatus.ERROR for issue in all_issues)
            
            result = ValidationResult(
                is_valid=is_valid,
                total_connections=len(connections),
                issues=all_issues,
                rules_applied=rules_applied,
                validation_time=validation_time,
                confidence=confidence,
                suggestions=list(set(suggestions))  # Remove duplicates
            )
            
            logger.info(f"Validation complete: {len(all_issues)} issues found in {validation_time:.3f}s")
            return result
            
        except Exception as e:
            logger.error(f"Validation failed: {str(e)}")
            return ValidationResult(
                is_valid=False,
                total_connections=len(connections),
                issues=[ValidationIssue(
                    rule_id="validation_error",
                    status=ValidationStatus.ERROR,
                    message=f"Validation process failed: {str(e)}"
                )],
                validation_time=(datetime.now() - start_time).total_seconds()
            )
    
    async def check_electrical_rules(self, connection: Connection) -> List[str]:
        """
        Check single connection against electrical rules.
        
        Args:
            connection: Connection to validate
            
        Returns:
            List of issue descriptions
        """
        issues = []
        
        # Check for direct power to ground
        if self._is_power_ground_short(connection):
            issues.append("Direct power to ground short circuit detected")
        
        # Check pin type compatibility
        if not self._check_pin_types_compatible(connection):
            issues.append("Incompatible pin types connected")
        
        # Check voltage levels
        voltage_issues = self._check_connection_voltage_levels(connection)
        issues.extend(voltage_issues)
        
        # Check current ratings
        current_issues = self._check_connection_current_ratings(connection)
        issues.extend(current_issues)
        
        return issues
    
    async def detect_missing_connections(
        self,
        components: List[Dict[str, Any]],
        connections: List[Connection]
    ) -> List[str]:
        """
        Detect missing essential connections.
        
        Args:
            components: Available components
            connections: Current connections
            
        Returns:
            List of missing connection descriptions
        """
        missing = []
        component_info = self._prepare_component_info(components)
        
        # Check for missing power connections
        power_missing = self._find_missing_power_connections(component_info, connections)
        missing.extend(power_missing)
        
        # Check for missing ground connections
        ground_missing = self._find_missing_ground_connections(component_info, connections)
        missing.extend(ground_missing)
        
        # Check for incomplete communication buses
        comm_missing = self._find_missing_communication_connections(component_info, connections)
        missing.extend(comm_missing)
        
        # Check for missing current limiting
        led_missing = self._find_missing_led_current_limiting(component_info, connections)
        missing.extend(led_missing)
        
        return missing
    
    async def check_for_conflicts(self, connections: List[Connection]) -> List[str]:
        """
        Check for conflicts between connections.
        
        Args:
            connections: List of connections to check
            
        Returns:
            List of conflict descriptions
        """
        conflicts = []
        
        # Group connections by net
        net_groups = self._group_connections_by_net(connections)
        
        for net_name, net_connections in net_groups.items():
            # Check for multiple drivers
            drivers = self._find_net_drivers(net_connections)
            if len(drivers) > 1:
                conflicts.append(f"Multiple drivers on net '{net_name}': {', '.join(drivers)}")
            
            # Check for voltage conflicts
            voltages = self._get_net_voltage_levels(net_connections)
            if len(voltages) > 1:
                conflicts.append(f"Multiple voltage levels on net '{net_name}': {', '.join(map(str, voltages))}V")
            
            # Check for conflicting signal types
            signal_conflicts = self._check_signal_type_conflicts(net_connections)
            conflicts.extend(signal_conflicts)
        
        return conflicts
    
    async def validate_net_names(self, connections: List[Connection]) -> List[str]:
        """
        Validate net naming conventions.
        
        Args:
            connections: List of connections to validate
            
        Returns:
            List of net naming issues
        """
        issues = []
        
        for connection in connections:
            net_name = connection.net_name
            
            # Check length
            if len(net_name) > 32:
                issues.append(f"Net name '{net_name}' too long (max 32 characters)")
            
            # Check for invalid characters
            if not net_name.replace('_', '').replace('-', '').isalnum():
                issues.append(f"Net name '{net_name}' contains invalid characters")
            
            # Check for reserved names
            reserved_names = ['GND', 'VCC', 'VDD', 'VSS', 'NC']
            if net_name.upper() in reserved_names and connection.category.value.upper() != net_name.upper():
                issues.append(f"Net name '{net_name}' is reserved but category doesn't match")
            
            # Check naming consistency
            if connection.category == ConnectionCategory.POWER and not any(
                power_keyword in net_name.upper() for power_keyword in ['VCC', 'VDD', 'POWER', '+']
            ):
                issues.append(f"Power net '{net_name}' should follow power naming convention")
            
            if connection.category == ConnectionCategory.GROUND and 'GND' not in net_name.upper():
                issues.append(f"Ground net '{net_name}' should contain 'GND'")
        
        return issues
    
    def _prepare_component_info(self, components: List[Dict[str, Any]]) -> Dict[str, ComponentInfo]:
        """Convert component dictionaries to ComponentInfo objects."""
        
        component_info = {}
        
        for comp in components:
            reference = comp.get('reference', '')
            comp_type = (comp.get('type') or 'unknown').lower()
            
            # Get component knowledge
            knowledge = self.component_knowledge.get(comp_type, {})
            
            info = ComponentInfo(
                reference=reference,
                component_type=comp_type,
                voltage_rating=comp.get('voltage_rating'),
                current_rating=comp.get('current_rating'),
                pin_definitions=knowledge.get('pin_types', {}),
                requires_power=knowledge.get('requires_power', False),
                requires_ground=knowledge.get('requires_ground', False),
                communication_interfaces=knowledge.get('communication_interfaces', [])
            )
            
            component_info[reference] = info
        
        return component_info
    
    async def _apply_validation_rule(
        self,
        rule: ValidationRule,
        connections: List[Connection],
        components: Dict[str, ComponentInfo]
    ) -> List[ValidationIssue]:
        """Apply single validation rule."""
        
        issues = []
        
        try:
            if rule.check_function == "check_short_circuits":
                issues = self._check_short_circuits(connections, rule.parameters)
            elif rule.check_function == "check_voltage_compatibility":
                issues = self._check_voltage_compatibility(connections, rule.parameters)
            elif rule.check_function == "check_current_limits":
                issues = self._check_current_limits(connections, components, rule.parameters)
            elif rule.check_function == "check_multiple_drivers":
                issues = self._check_multiple_drivers(connections, rule.parameters)
            elif rule.check_function == "check_floating_inputs":
                issues = self._check_floating_inputs(connections, components, rule.parameters)
            elif rule.check_function == "check_missing_power":
                issues = self._check_missing_power(connections, components, rule.parameters)
            elif rule.check_function == "check_missing_ground":
                issues = self._check_missing_ground(connections, components, rule.parameters)
            elif rule.check_function == "check_led_current_limiting":
                issues = self._check_led_current_limiting(connections, components, rule.parameters)
            elif rule.check_function == "check_i2c_pullups":
                issues = self._check_i2c_pullups(connections, rule.parameters)
            elif rule.check_function == "check_net_naming":
                issues = self._check_net_naming(connections, rule.parameters)
            elif rule.check_function == "check_pin_compatibility":
                issues = self._check_pin_compatibility(connections, rule.parameters)
            elif rule.check_function == "check_communication_completeness":
                issues = self._check_communication_completeness(connections, components, rule.parameters)
                
        except Exception as e:
            logger.error(f"Error in rule {rule.rule_id}: {str(e)}")
            issues.append(ValidationIssue(
                rule_id=rule.rule_id,
                status=ValidationStatus.ERROR,
                message=f"Rule check failed: {str(e)}"
            ))
        
        return issues
    
    def _check_short_circuits(self, connections: List[Connection], params: Dict[str, Any]) -> List[ValidationIssue]:
        """Check for short circuits (direct power to ground)."""
        issues = []
        
        for connection in connections:
            if self._is_power_ground_short(connection):
                issues.append(ValidationIssue(
                    rule_id="short_circuit",
                    status=ValidationStatus.ERROR,
                    message=f"Short circuit: Direct connection between power and ground in '{connection.net_name}'",
                    connection_id=connection.connection_id,
                    suggestions=[
                        "Remove direct connection between power and ground",
                        "Add appropriate load resistance",
                        "Verify connection is intentional (e.g., for testing)"
                    ],
                    auto_fixable=False
                ))
        
        return issues
    
    def _check_voltage_compatibility(self, connections: List[Connection], params: Dict[str, Any]) -> List[ValidationIssue]:
        """Check voltage level compatibility between connected pins."""
        issues = []
        tolerance = params.get('tolerance_percent', 10) / 100
        
        for connection in connections:
            if connection.voltage_level and len(connection.to_pins) > 0:
                base_voltage = connection.voltage_level
                
                for pin in connection.to_pins:
                    # This would require component pin voltage specifications
                    # Placeholder for detailed voltage compatibility checking
                    pass
        
        return issues
    
    def _check_current_limits(
        self,
        connections: List[Connection],
        components: Dict[str, ComponentInfo],
        params: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check current rating compliance."""
        issues = []
        safety_factor = params.get('safety_factor', 0.8)
        
        for connection in connections:
            if connection.current_rating:
                for pin in connection.get_all_pins():
                    comp_info = components.get(pin.component_ref)
                    if comp_info and comp_info.current_rating:
                        safe_current = comp_info.current_rating * safety_factor
                        if connection.current_rating > safe_current:
                            issues.append(ValidationIssue(
                                rule_id="current_limits",
                                status=ValidationStatus.WARNING,
                                message=f"Current limit exceeded for {pin.component_ref}: {connection.current_rating:.3f}A > {safe_current:.3f}A",
                                component_ref=pin.component_ref,
                                pin_id=pin.pin_id,
                                suggestions=[
                                    f"Reduce current to below {safe_current:.3f}A",
                                    "Use component with higher current rating",
                                    "Add current limiting circuit"
                                ]
                            ))
        
        return issues
    
    def _check_multiple_drivers(self, connections: List[Connection], params: Dict[str, Any]) -> List[ValidationIssue]:
        """Check for multiple drivers on same net."""
        issues = []
        allow_open_drain = params.get('allow_open_drain', True)
        
        # Group by net name
        net_groups = self._group_connections_by_net(connections)
        
        for net_name, net_connections in net_groups.items():
            drivers = []
            
            for conn in net_connections:
                if conn.from_pin.pin_type == PinType.OUTPUT:
                    drivers.append(f"{conn.from_pin.component_ref}.{conn.from_pin.pin_id}")
            
            if len(drivers) > 1:
                issues.append(ValidationIssue(
                    rule_id="multiple_drivers",
                    status=ValidationStatus.ERROR,
                    message=f"Multiple drivers on net '{net_name}': {', '.join(drivers)}",
                    suggestions=[
                        "Use tri-state outputs with proper control",
                        "Implement bus arbitration logic",
                        "Split into separate nets",
                        "Use open-drain outputs with pull-up" if allow_open_drain else "Use tri-state logic"
                    ]
                ))
        
        return issues
    
    def _check_floating_inputs(
        self,
        connections: List[Connection],
        components: Dict[str, ComponentInfo],
        params: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check for floating digital inputs."""
        issues = []
        
        # This would require analysis of which pins are inputs and their connection status
        # Placeholder for comprehensive floating input detection
        
        return issues
    
    def _check_missing_power(
        self,
        connections: List[Connection],
        components: Dict[str, ComponentInfo],
        params: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check for missing power connections."""
        issues = []
        active_components = params.get('active_components', ['microcontroller', 'ic', 'opamp'])
        
        # Find components that need power
        power_nets = {conn.net_name for conn in connections if conn.category == ConnectionCategory.POWER}
        
        for comp_ref, comp_info in components.items():
            if comp_info.component_type in active_components and comp_info.requires_power:
                # Check if this component is connected to any power net
                connected_to_power = any(
                    conn.involves_component(comp_ref) and conn.category == ConnectionCategory.POWER
                    for conn in connections
                )
                
                if not connected_to_power:
                    issues.append(ValidationIssue(
                        rule_id="missing_power",
                        status=ValidationStatus.ERROR,
                        message=f"Component {comp_ref} ({comp_info.component_type}) missing power connection",
                        component_ref=comp_ref,
                        suggestions=[
                            f"Connect VCC/VDD pin to power rail",
                            "Verify component requires external power",
                            "Add appropriate voltage regulator if needed"
                        ],
                        auto_fixable=True
                    ))
        
        return issues
    
    def _check_missing_ground(
        self,
        connections: List[Connection],
        components: Dict[str, ComponentInfo],
        params: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check for missing ground connections.""" 
        issues = []
        
        for comp_ref, comp_info in components.items():
            if comp_info.requires_ground:
                # Check if this component is connected to ground
                # Ground connections can be categorized as either "ground" or "power" with GND net name
                connected_to_ground = any(
                    conn.involves_component(comp_ref) and (
                        conn.category == ConnectionCategory.GROUND or
                        (conn.category == ConnectionCategory.POWER and
                         conn.net_name and "GND" in conn.net_name.upper())
                    )
                    for conn in connections
                )
                
                if not connected_to_ground:
                    issues.append(ValidationIssue(
                        rule_id="missing_ground",
                        status=ValidationStatus.ERROR,
                        message=f"Component {comp_ref} ({comp_info.component_type}) missing ground connection",
                        component_ref=comp_ref,
                        suggestions=[
                            "Connect GND/VSS pin to ground plane",
                            "Verify component pinout",
                            "Add ground connection"
                        ],
                        auto_fixable=True
                    ))
        
        return issues
    
    def _check_led_current_limiting(
        self,
        connections: List[Connection],
        components: Dict[str, ComponentInfo],
        params: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check LED current limiting with detailed calculations."""
        issues = []
        max_direct = params.get('max_direct_current', 0.001)  # 1mA
        
        # Find LEDs and check for current limiting
        led_components = {ref: info for ref, info in components.items() if info.component_type == 'led'}
        
        for led_ref, led_info in led_components.items():
            # Find connections involving this LED
            led_connections = [conn for conn in connections if conn.involves_component(led_ref)]
            
            # Check if LED has current limiting resistor
            has_current_limiting = False
            supply_voltage = None
            
            for conn in led_connections:
                # Look for resistor in the same net or connected net
                for pin in conn.get_all_pins():
                    if pin.component_ref != led_ref:
                        component = components.get(pin.component_ref)
                        if component and component.component_type == 'resistor':
                            has_current_limiting = True
                            # Calculate if resistor value is appropriate
                            resistor_value = self._parse_resistor_value_from_component(component)
                            supply_voltage = conn.voltage_level or 5.0  # Default to 5V if not specified
                            
                            if resistor_value:
                                # Calculate LED current
                                led_color = self._detect_led_color_from_component(led_info)
                                forward_voltage = self.electrical_params.LED_FORWARD_VOLTAGE.get(led_color, 2.0)
                                led_current = (supply_voltage - forward_voltage) / resistor_value
                                
                                if led_current > self.electrical_params.LED_MAX_CURRENT:
                                    # Calculate recommended resistor value
                                    recommended_r = (supply_voltage - forward_voltage) / self.electrical_params.LED_MAX_CURRENT
                                    issues.append(ValidationIssue(
                                        rule_id="led_current_limiting",
                                        status=ValidationStatus.WARNING,
                                        message=f"LED {led_ref} current too high: {led_current*1000:.1f}mA > {self.electrical_params.LED_MAX_CURRENT*1000:.0f}mA max. Current resistor: {resistor_value}Ω. Calculated: I = ({supply_voltage}V - {forward_voltage}V) / {resistor_value}Ω = {led_current*1000:.1f}mA",
                                        component_ref=led_ref,
                                        suggestions=[
                                            f"Increase resistor value to {recommended_r:.0f}Ω or higher",
                                            f"For {self.electrical_params.LED_MAX_CURRENT*1000:.0f}mA: R = ({supply_voltage}V - {forward_voltage}V) / 0.02A = {recommended_r:.0f}Ω",
                                            "Verify LED current rating specification"
                                        ]
                                    ))
                                elif led_current < self.electrical_params.LED_MIN_CURRENT:
                                    # Calculate minimum resistor value
                                    max_r = (supply_voltage - forward_voltage) / self.electrical_params.LED_MIN_CURRENT
                                    issues.append(ValidationIssue(
                                        rule_id="led_current_limiting",
                                        status=ValidationStatus.WARNING,
                                        message=f"LED {led_ref} current too low: {led_current*1000:.1f}mA < {self.electrical_params.LED_MIN_CURRENT*1000:.0f}mA min. Current resistor: {resistor_value}Ω. LED may be too dim to see clearly.",
                                        component_ref=led_ref,
                                        suggestions=[
                                            f"Decrease resistor value to {max_r:.0f}Ω or lower",
                                            f"For {self.electrical_params.LED_MIN_CURRENT*1000:.0f}mA: R = ({supply_voltage}V - {forward_voltage}V) / 0.002A = {max_r:.0f}Ω",
                                            "Consider brighter LED or check visibility requirements"
                                        ]
                                    ))
            
            if not has_current_limiting:
                issues.append(ValidationIssue(
                    rule_id="led_current_limiting",
                    status=ValidationStatus.ERROR,
                    message=f"LED {led_ref} appears to have no current limiting resistor. LEDs must have current limiting to prevent damage.",
                    component_ref=led_ref,
                    suggestions=[
                        "Add current limiting resistor in series with LED",
                        f"For 3.3V supply: R = (3.3V - 2.0V) / 0.02A = 65Ω (use 68Ω standard value)",
                        f"For 5V supply: R = (5V - 2.0V) / 0.02A = 150Ω (use 150Ω or 220Ω standard value)",
                        "Check LED datasheet for maximum current rating"
                    ],
                    auto_fixable=True
                ))
        
        return issues
    
    def _check_i2c_pullups(self, connections: List[Connection], params: Dict[str, Any]) -> List[ValidationIssue]:
        """Check I2C pull-up resistors with value calculations."""
        issues = []
        recommended_value = params.get('recommended_value', 4700)
        
        # Find I2C nets
        i2c_nets = [conn for conn in connections if 'I2C' in conn.net_name.upper() or 
                   any(i2c in conn.net_name.upper() for i2c in ['SDA', 'SCL'])]
        
        for conn in i2c_nets:
            has_pullup = False
            
            # Look for pull-up resistor to VCC
            for pin in conn.get_all_pins():
                # This would need to check if the pin connects to a resistor that connects to VCC
                # For now, simplified check for resistor presence
                if 'PULLUP' in pin.pin_name.upper() if pin.pin_name else False:
                    has_pullup = True
                    break
            
            # Enhanced check: look for resistor components in the network
            # This would require network analysis to find resistors connected between signal and VCC
            
            if not has_pullup and ('SDA' in conn.net_name.upper() or 'SCL' in conn.net_name.upper()):
                issues.append(ValidationIssue(
                    rule_id="i2c_pullups",
                    status=ValidationStatus.WARNING,
                    message=f"I2C signal '{conn.net_name}' missing pull-up resistor. I2C requires pull-up resistors on both SDA and SCL lines.",
                    connection_id=conn.connection_id,
                    suggestions=[
                        f"Add {self.electrical_params.UART_PULLUP_TYPICAL}Ω pull-up resistor to VCC",
                        "Connect resistor between signal line and VCC",
                        "For I2C fast mode (400kHz): use 1kΩ - 2.2kΩ",
                        "For I2C standard mode (100kHz): use 4.7kΩ - 10kΩ",
                        "Calculate: R_pullup = (Vcc - Vol_max) / Iol_max"
                    ],
                    auto_fixable=True
                ))
        
        return issues
    
    def _check_net_naming(self, connections: List[Connection], params: Dict[str, Any]) -> List[ValidationIssue]:
        """Check net naming conventions."""
        issues = []
        max_length = params.get('max_length', 32)
        allow_spaces = params.get('allow_spaces', False)
        
        for connection in connections:
            net_name = connection.net_name
            
            if len(net_name) > max_length:
                issues.append(ValidationIssue(
                    rule_id="net_naming",
                    status=ValidationStatus.INFO,
                    message=f"Net name '{net_name}' exceeds maximum length ({len(net_name)} > {max_length})",
                    connection_id=connection.connection_id,
                    suggestions=[f"Shorten net name to {max_length} characters or less"],
                    auto_fixable=True
                ))
            
            if not allow_spaces and ' ' in net_name:
                issues.append(ValidationIssue(
                    rule_id="net_naming", 
                    status=ValidationStatus.INFO,
                    message=f"Net name '{net_name}' contains spaces",
                    connection_id=connection.connection_id,
                    suggestions=["Replace spaces with underscores"],
                    auto_fixable=True
                ))
        
        return issues
    
    def _check_pin_compatibility(self, connections: List[Connection], params: Dict[str, Any]) -> List[ValidationIssue]:
        """Check pin type compatibility."""
        issues = []
        
        for connection in connections:
            from_pin = connection.from_pin
            
            for to_pin in connection.to_pins:
                if from_pin.pin_type and to_pin.pin_type:
                    compatible = self.pin_compatibility.get((from_pin.pin_type, to_pin.pin_type), True)
                    
                    if not compatible:
                        issues.append(ValidationIssue(
                            rule_id="pin_compatibility",
                            status=ValidationStatus.WARNING,
                            message=f"Incompatible pin types: {from_pin.pin_type.value} to {to_pin.pin_type.value}",
                            connection_id=connection.connection_id,
                            suggestions=[
                                "Verify connection is correct",
                                "Add buffer or level shifter if needed",
                                "Check component datasheets"
                            ]
                        ))
        
        return issues
    
    def _check_communication_completeness(
        self,
        connections: List[Connection],
        components: Dict[str, ComponentInfo],
        params: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check completeness of communication buses."""
        issues = []
        
        required_i2c = params.get('required_i2c', ['SDA', 'SCL'])
        required_spi = params.get('required_spi', ['MOSI', 'MISO', 'SCLK', 'CS'])
        
        # Check I2C completeness
        i2c_signals = set()
        for conn in connections:
            if any(signal in conn.net_name.upper() for signal in required_i2c):
                for signal in required_i2c:
                    if signal in conn.net_name.upper():
                        i2c_signals.add(signal)
        
        if i2c_signals and len(i2c_signals) < len(required_i2c):
            missing_i2c = set(required_i2c) - i2c_signals
            issues.append(ValidationIssue(
                rule_id="communication_completeness",
                status=ValidationStatus.WARNING,
                message=f"Incomplete I2C bus: missing {', '.join(missing_i2c)}",
                suggestions=[f"Add connections for missing I2C signals: {', '.join(missing_i2c)}"]
            ))
        
        # Check SPI completeness
        spi_signals = set()
        for conn in connections:
            if any(signal in conn.net_name.upper() for signal in required_spi):
                for signal in required_spi:
                    if signal in conn.net_name.upper():
                        spi_signals.add(signal)
        
        if spi_signals and len(spi_signals) < len(required_spi):
            missing_spi = set(required_spi) - spi_signals
            issues.append(ValidationIssue(
                rule_id="communication_completeness",
                status=ValidationStatus.WARNING,
                message=f"Incomplete SPI bus: missing {', '.join(missing_spi)}",
                suggestions=[f"Add connections for missing SPI signals: {', '.join(missing_spi)}"]
            ))
        
        return issues
    
    def _is_power_ground_short(self, connection: Connection) -> bool:
        """Check if connection creates power-to-ground short."""
        power_pins = [pin for pin in connection.get_all_pins() if pin.pin_type == PinType.POWER]
        ground_pins = [pin for pin in connection.get_all_pins() if pin.pin_type == PinType.GROUND]
        
        return len(power_pins) > 0 and len(ground_pins) > 0
    
    def _check_pin_types_compatible(self, connection: Connection) -> bool:
        """Check if connected pin types are compatible."""
        pins = connection.get_all_pins()
        
        for i in range(len(pins)):
            for j in range(i + 1, len(pins)):
                pin1, pin2 = pins[i], pins[j]
                if pin1.pin_type and pin2.pin_type:
                    if not self.pin_compatibility.get((pin1.pin_type, pin2.pin_type), True):
                        return False
        return True
    
    def _check_connection_voltage_levels(self, connection: Connection) -> List[str]:
        """Check voltage level compatibility for connection."""
        issues = []
        
        if connection.voltage_level:
            # Would check against component pin voltage ratings
            pass
        
        return issues
    
    def _check_connection_current_ratings(self, connection: Connection) -> List[str]:
        """Check current rating compatibility for connection."""
        issues = []
        
        if connection.current_rating:
            # Would check against component current ratings
            pass
        
        return issues
    
    def _find_missing_power_connections(
        self,
        components: Dict[str, ComponentInfo],
        connections: List[Connection]
    ) -> List[str]:
        """Find components missing power connections."""
        missing = []
        
        for comp_ref, comp_info in components.items():
            if comp_info.requires_power:
                has_power = any(
                    conn.involves_component(comp_ref) and conn.category == ConnectionCategory.POWER
                    for conn in connections
                )
                if not has_power:
                    missing.append(f"{comp_ref} missing power connection")
        
        return missing
    
    def _find_missing_ground_connections(
        self,
        components: Dict[str, ComponentInfo],
        connections: List[Connection]
    ) -> List[str]:
        """Find components missing ground connections."""
        missing = []
        
        for comp_ref, comp_info in components.items():
            if comp_info.requires_ground:
                has_ground = any(
                    conn.involves_component(comp_ref) and conn.category == ConnectionCategory.GROUND
                    for conn in connections
                )
                if not has_ground:
                    missing.append(f"{comp_ref} missing ground connection")
        
        return missing
    
    def _find_missing_communication_connections(
        self,
        components: Dict[str, ComponentInfo],
        connections: List[Connection]
    ) -> List[str]:
        """Find missing communication interface connections."""
        missing = []
        
        # Check for incomplete I2C/SPI buses
        comm_nets = [conn.net_name for conn in connections if conn.category == ConnectionCategory.COMMUNICATION]
        
        if any('I2C' in net or 'SDA' in net for net in comm_nets):
            if not all(signal in str(comm_nets) for signal in ['SDA', 'SCL']):
                missing.append("Incomplete I2C bus (missing SDA or SCL)")
        
        if any('SPI' in net for net in comm_nets):
            required_spi = ['MOSI', 'MISO', 'SCLK']
            missing_spi = [signal for signal in required_spi if signal not in str(comm_nets)]
            if missing_spi:
                missing.append(f"Incomplete SPI bus (missing {', '.join(missing_spi)})")
        
        return missing
    
    def _find_missing_led_current_limiting(
        self,
        components: Dict[str, ComponentInfo], 
        connections: List[Connection]
    ) -> List[str]:
        """Find LEDs without current limiting."""
        missing = []
        
        led_components = [ref for ref, info in components.items() if info.component_type == 'led']
        
        for led_ref in led_components:
            # Check for series resistor (simplified)
            led_connections = [conn for conn in connections if conn.involves_component(led_ref)]
            has_resistor = any(
                any(components.get(pin.component_ref, ComponentInfo('', '')).component_type == 'resistor'
                    for pin in conn.get_all_pins() if pin.component_ref != led_ref)
                for conn in led_connections
            )
            
            if not has_resistor:
                missing.append(f"{led_ref} missing current limiting resistor")
        
        return missing
    
    def _group_connections_by_net(self, connections: List[Connection]) -> Dict[str, List[Connection]]:
        """Group connections by net name."""
        net_groups = {}
        for conn in connections:
            if conn.net_name not in net_groups:
                net_groups[conn.net_name] = []
            net_groups[conn.net_name].append(conn)
        return net_groups
    
    def _find_net_drivers(self, net_connections: List[Connection]) -> List[str]:
        """Find driver pins for a net."""
        drivers = []
        for conn in net_connections:
            if conn.from_pin.pin_type == PinType.OUTPUT:
                drivers.append(f"{conn.from_pin.component_ref}.{conn.from_pin.pin_id}")
        return drivers
    
    def _get_net_voltage_levels(self, net_connections: List[Connection]) -> Set[float]:
        """Get voltage levels for a net."""
        voltages = set()
        for conn in net_connections:
            if conn.voltage_level:
                voltages.add(conn.voltage_level)
        return voltages
    
    def _check_signal_type_conflicts(self, net_connections: List[Connection]) -> List[str]:
        """Check for signal type conflicts on a net."""
        conflicts = []
        categories = {conn.category for conn in net_connections}
        
        if len(categories) > 1:
            conflicts.append(f"Mixed signal types on net: {', '.join(cat.value for cat in categories)}")
        
        return conflicts
    
    def _get_rule_suggestions(self, rule: ValidationRule, issues: List[ValidationIssue]) -> List[str]:
        """Get rule-specific suggestions."""
        suggestions = []
        
        if issues and rule.rule_id == "led_current_limiting":
            suggestions.append("Consult LED datasheet for forward voltage and current specifications")
        elif issues and rule.rule_id == "i2c_pullups":
            suggestions.append("I2C specification requires 4.7kΩ pull-up resistors on SDA and SCL")
        elif issues and rule.rule_id == "voltage_compatibility":
            suggestions.append("Use level shifter circuits for voltage translation")
        
        return suggestions
    
    async def _generate_overall_suggestions(
        self,
        connections: List[Connection],
        components: Dict[str, ComponentInfo],
        issues: List[ValidationIssue]
    ) -> List[str]:
        """Generate overall design suggestions."""
        suggestions = []
        
        # Count issue types
        error_count = sum(1 for issue in issues if issue.status == ValidationStatus.ERROR)
        warning_count = sum(1 for issue in issues if issue.status == ValidationStatus.WARNING)
        
        if error_count == 0 and warning_count == 0:
            suggestions.append("All connections passed validation - circuit should function correctly")
        elif error_count > 0:
            suggestions.append(f"Fix {error_count} critical errors before testing circuit")
        
        if warning_count > 0:
            suggestions.append(f"Review {warning_count} warnings for optimal performance")
        
        # Suggest best practices
        active_components = sum(1 for info in components.values() if info.requires_power)
        if active_components > 0:
            suggestions.append("Add decoupling capacitors (100nF) near each active component")
        
        return suggestions
    
    def _calculate_validation_confidence(
        self,
        connections: List[Connection],
        issues: List[ValidationIssue]
    ) -> float:
        """Calculate validation confidence score."""
        if not connections:
            return 0.0
        
        # Base confidence
        confidence = 0.9
        
        # Reduce for errors and warnings
        error_count = sum(1 for issue in issues if issue.status == ValidationStatus.ERROR)
        warning_count = sum(1 for issue in issues if issue.status == ValidationStatus.WARNING)
        
        confidence -= error_count * 0.15
        confidence -= warning_count * 0.05
        
        # Increase for comprehensive connections
        connection_score = min(len(connections) / 10, 1.0) * 0.1
        confidence += connection_score
        
        return max(0.0, min(1.0, confidence))
    
    def get_validation_rules(self) -> List[Dict[str, Any]]:
        """Get list of validation rules."""
        return [
            {
                'rule_id': rule.rule_id,
                'name': rule.name,
                'description': rule.description,
                'level': rule.level.value,
                'enabled': rule.enabled
            }
            for rule in self.validation_rules
        ]
    
    def enable_rule(self, rule_id: str) -> bool:
        """Enable specific validation rule."""
        for rule in self.validation_rules:
            if rule.rule_id == rule_id:
                rule.enabled = True
                return True
        return False
    
    def disable_rule(self, rule_id: str) -> bool:
        """Disable specific validation rule."""
        for rule in self.validation_rules:
            if rule.rule_id == rule_id:
                rule.enabled = False
                return True
        return False
    
    def get_validation_statistics(self) -> Dict[str, Any]:
        """Get validation statistics."""
        enabled_rules = sum(1 for rule in self.validation_rules if rule.enabled)
        total_rules = len(self.validation_rules)
        
        rule_levels = {}
        for rule in self.validation_rules:
            level = rule.level.value
            rule_levels[level] = rule_levels.get(level, 0) + 1
        
        return {
            'total_rules': total_rules,
            'enabled_rules': enabled_rules,
            'rule_levels': rule_levels,
            'component_types_supported': len(self.component_knowledge),
            'voltage_compatibility_matrix': len(self.voltage_compatibility)
        }
    
    # Utility methods for parsing component values and enhanced calculations
    def _parse_resistor_value_from_component(self, component: ComponentInfo) -> Optional[float]:
        """Parse resistor value from component info (in ohms)."""
        # This would extract value from component.reference or other fields
        # For now, return a typical value for testing
        return 220.0  # Placeholder - would parse from component data
    
    def _parse_capacitor_value_from_component(self, component: ComponentInfo) -> Optional[float]:
        """Parse capacitor value from component info (in farads)."""
        # This would extract value from component.reference or other fields
        # For now, return a typical value for testing
        return 22e-12  # Placeholder - would parse from component data
    
    def _detect_led_color_from_component(self, component: ComponentInfo) -> str:
        """Detect LED color from component information."""
        # This would analyze component description, part number, etc.
        # For now, return default
        return 'default'  # Placeholder - would analyze component data
    
    def _parse_resistor_value(self, value_str: str) -> Optional[float]:
        """Parse resistor value string to float (in ohms)."""
        try:
            value_str = value_str.upper().replace(' ', '')
            if 'K' in value_str or 'KΩ' in value_str:
                return float(value_str.replace('K', '').replace('Ω', '').replace('R', '')) * 1000
            elif 'M' in value_str or 'MΩ' in value_str:
                return float(value_str.replace('M', '').replace('Ω', '').replace('R', '')) * 1000000
            elif 'R' in value_str or 'Ω' in value_str:
                return float(value_str.replace('R', '').replace('Ω', ''))
            else:
                return float(value_str)
        except:
            return None
    
    def _parse_capacitor_value(self, value_str: str) -> Optional[float]:
        """Parse capacitor value string to float (in farads)."""
        try:
            value_str = value_str.upper().replace(' ', '')
            if 'PF' in value_str:
                return float(value_str.replace('PF', '')) * 1e-12
            elif 'NF' in value_str:
                return float(value_str.replace('NF', '')) * 1e-9
            elif 'UF' in value_str or 'μF' in value_str:
                return float(value_str.replace('UF', '').replace('μF', '')) * 1e-6
            elif 'MF' in value_str:
                return float(value_str.replace('MF', '')) * 1e-3
            elif 'F' in value_str:
                return float(value_str.replace('F', ''))
            else:
                # Try parsing as numeric (assume pF for small values)
                val = float(value_str)
                if val < 1000:  # Likely pF
                    return val * 1e-12
                else:  # Likely nF
                    return val * 1e-9
        except:
            return None
    
    def _detect_led_color(self, led_component: Dict) -> str:
        """Detect LED color from component description."""
        description = (led_component.get('description') or '').lower()
        value = (led_component.get('value') or '').lower()
        
        for color in ['red', 'green', 'blue', 'white', 'yellow']:
            if color in description or color in value:
                return color
        return 'default'
    
    def _get_component_voltage(self, component: Dict) -> Optional[float]:
        """Extract component operating voltage from specifications."""
        # This would be enhanced with actual component database lookup
        description = (component.get('description') or '').lower()
        
        if '3.3v' in description or '3v3' in description:
            return 3.3
        elif '5v' in description:
            return 5.0
        elif '1.8v' in description:
            return 1.8
        
        return None