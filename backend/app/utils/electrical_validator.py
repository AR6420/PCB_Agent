"""
Electrical rule validation for LangChain schematic modification system.

Provides comprehensive electrical rule checking for AI-modified schematics
to ensure compliance with standard electrical design practices.
"""

import logging
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class ViolationSeverity(str, Enum):
    """Severity levels for electrical violations."""
    ERROR = "ERROR"       # Critical violations that prevent proper operation
    WARNING = "WARNING"   # Issues that may cause problems
    INFO = "INFO"         # Best practice recommendations

class ViolationType(str, Enum):
    """Types of electrical violations."""
    FLOATING_PIN = "FLOATING_PIN"
    SHORT_CIRCUIT = "SHORT_CIRCUIT"
    POWER_CONNECTION = "POWER_CONNECTION"
    SIGNAL_INTEGRITY = "SIGNAL_INTEGRITY"
    IMPEDANCE_MISMATCH = "IMPEDANCE_MISMATCH"
    CURRENT_CAPACITY = "CURRENT_CAPACITY"
    VOLTAGE_COMPATIBILITY = "VOLTAGE_COMPATIBILITY"
    TIMING_VIOLATION = "TIMING_VIOLATION"
    EMC_ISSUE = "EMC_ISSUE"
    THERMAL_ISSUE = "THERMAL_ISSUE"

@dataclass
class ElectricalViolation:
    """Represents an electrical design rule violation."""
    type: ViolationType
    severity: ViolationSeverity
    description: str
    affected_components: List[str]
    affected_nets: List[str]
    suggested_fix: Optional[str] = None
    location: Optional[Dict[str, Any]] = None
    rule_reference: Optional[str] = None

class ElectricalRuleValidator:
    """
    Comprehensive electrical rule validator for schematic modifications.
    
    Validates schematics against standard electrical design rules including:
    - Power integrity checking
    - Signal integrity validation
    - Component compatibility verification
    - Electrical connection verification
    - Design best practices
    """
    
    def __init__(self):
        # Standard voltage levels for compatibility checking
        self.standard_voltages = {
            '5V': 5.0,
            '3V3': 3.3,
            '1V8': 1.8,
            '12V': 12.0,
            'VBAT': None,  # Variable
            'VCC': None,   # Variable
            'VDD': None    # Variable
        }
        
        # Component-specific rules
        self.component_rules = {
            'led': {
                'max_forward_current': 0.02,  # 20mA typical
                'forward_voltage': 2.0,       # Typical
                'requires_current_limiting': True
            },
            'integrated_circuit': {
                'requires_decoupling': True,
                'power_pin_check': True,
                'unused_pin_handling': True
            },
            'transistor': {
                'base_current_limit': True,
                'collector_emitter_protection': True
            }
        }
        
        # Net naming conventions
        self.power_net_patterns = ['VCC', 'VDD', '+5V', '+3V3', '+12V', 'VBAT', 'PWR']
        self.ground_net_patterns = ['GND', 'VSS', 'AGND', 'DGND', 'PGND']
        
    def validate_schematic(self, schematic_data: Dict[str, Any]) -> List[ElectricalViolation]:
        """
        Perform comprehensive electrical validation of schematic.
        
        Args:
            schematic_data: Parsed schematic data from KiCadSchematicParser
            
        Returns:
            List of electrical violations found
        """
        violations = []
        
        try:
            logger.info("Starting electrical rule validation")
            
            components = schematic_data.get('components', [])
            nets = schematic_data.get('nets', [])
            labels = schematic_data.get('labels', [])
            connections = schematic_data.get('connections', [])
            
            # Power integrity checks
            violations.extend(self._validate_power_integrity(components, nets, labels))
            
            # Pin connection validation
            violations.extend(self._validate_pin_connections(components, nets))
            
            # Component-specific validations
            violations.extend(self._validate_component_rules(components, nets))
            
            # Signal integrity checks
            violations.extend(self._validate_signal_integrity(components, nets, connections))
            
            # Design best practices
            violations.extend(self._validate_best_practices(components, nets, labels))
            
            # Net naming convention checks
            violations.extend(self._validate_net_naming(nets, labels))
            
            logger.info(f"Validation completed: {len(violations)} violations found")
            return violations
            
        except Exception as e:
            logger.error(f"Error during electrical validation: {e}")
            return [ElectricalViolation(
                type=ViolationType.SIGNAL_INTEGRITY,
                severity=ViolationSeverity.ERROR,
                description=f"Validation error: {str(e)}",
                affected_components=[],
                affected_nets=[]
            )]
    
    def _validate_power_integrity(self, components: List[Dict], nets: List[Dict], labels: List[Dict]) -> List[ElectricalViolation]:
        """Validate power distribution and integrity."""
        violations = []
        
        # Check for power and ground nets
        power_nets = self._find_power_nets(nets, labels)
        ground_nets = self._find_ground_nets(nets, labels)
        
        if not power_nets:
            violations.append(ElectricalViolation(
                type=ViolationType.POWER_CONNECTION,
                severity=ViolationSeverity.ERROR,
                description="No power supply nets found in schematic",
                affected_components=[],
                affected_nets=[],
                suggested_fix="Add power supply connections (VCC, VDD, etc.)"
            ))
        
        if not ground_nets:
            violations.append(ElectricalViolation(
                type=ViolationType.POWER_CONNECTION,
                severity=ViolationSeverity.ERROR,
                description="No ground nets found in schematic",
                affected_components=[],
                affected_nets=[],
                suggested_fix="Add ground connections (GND, VSS, etc.)"
            ))
        
        # Check power supply decoupling for ICs
        ics = [c for c in components if c.get('type') == 'integrated_circuit']
        for ic in ics:
            if not self._has_decoupling_capacitor(ic, components):
                violations.append(ElectricalViolation(
                    type=ViolationType.POWER_CONNECTION,
                    severity=ViolationSeverity.WARNING,
                    description=f"IC {ic.get('reference')} may need decoupling capacitor",
                    affected_components=[ic.get('reference', '')],
                    affected_nets=[],
                    suggested_fix="Add decoupling capacitor (0.1µF ceramic) near IC power pins"
                ))
        
        return violations
    
    def _validate_pin_connections(self, components: List[Dict], nets: List[Dict]) -> List[ElectricalViolation]:
        """Validate component pin connections."""
        violations = []
        
        # This is simplified - in practice you'd need detailed pin information
        for component in components:
            comp_type = component.get('type', '')
            reference = component.get('reference', '')
            
            if comp_type == 'integrated_circuit':
                # Check for floating inputs (simplified check)
                violations.extend(self._check_ic_pin_connections(component))
            
            elif comp_type == 'led':
                # Check LED current limiting
                if not self._has_current_limiting_resistor(component, components):
                    violations.append(ElectricalViolation(
                        type=ViolationType.CURRENT_CAPACITY,
                        severity=ViolationSeverity.ERROR,
                        description=f"LED {reference} missing current limiting resistor",
                        affected_components=[reference],
                        affected_nets=[],
                        suggested_fix="Add series resistor to limit LED current"
                    ))
        
        return violations
    
    def _validate_component_rules(self, components: List[Dict], nets: List[Dict]) -> List[ElectricalViolation]:
        """Validate component-specific electrical rules."""
        violations = []
        
        for component in components:
            comp_type = component.get('type', '')
            reference = component.get('reference', '')
            
            if comp_type in self.component_rules:
                rules = self.component_rules[comp_type]
                
                # LED-specific rules
                if comp_type == 'led' and rules.get('requires_current_limiting'):
                    if not self._validate_led_current_limiting(component, components):
                        violations.append(ElectricalViolation(
                            type=ViolationType.CURRENT_CAPACITY,
                            severity=ViolationSeverity.ERROR,
                            description=f"LED {reference} current limiting validation failed",
                            affected_components=[reference],
                            affected_nets=[],
                            suggested_fix="Verify current limiting resistor value"
                        ))
                
                # IC-specific rules
                elif comp_type == 'integrated_circuit':
                    if rules.get('requires_decoupling') and not self._has_adequate_decoupling(component, components):
                        violations.append(ElectricalViolation(
                            type=ViolationType.POWER_CONNECTION,
                            severity=ViolationSeverity.WARNING,
                            description=f"IC {reference} may need additional decoupling",
                            affected_components=[reference],
                            affected_nets=[],
                            suggested_fix="Add decoupling capacitors close to IC power pins"
                        ))
        
        return violations
    
    def _validate_signal_integrity(self, components: List[Dict], nets: List[Dict], connections: List[Dict]) -> List[ElectricalViolation]:
        """Validate signal integrity considerations."""
        violations = []
        
        # Check for high-speed signal considerations
        high_speed_nets = self._identify_high_speed_nets(nets)
        
        for net in high_speed_nets:
            net_name = net.get('name', '')
            
            # Check for termination requirements
            if self._requires_termination(net) and not self._has_termination(net, components):
                violations.append(ElectricalViolation(
                    type=ViolationType.SIGNAL_INTEGRITY,
                    severity=ViolationSeverity.WARNING,
                    description=f"High-speed net {net_name} may require termination",
                    affected_components=[],
                    affected_nets=[net_name],
                    suggested_fix="Consider adding termination resistors for signal integrity"
                ))
        
        return violations
    
    def _validate_best_practices(self, components: List[Dict], nets: List[Dict], labels: List[Dict]) -> List[ElectricalViolation]:
        """Validate against design best practices."""
        violations = []
        
        # Check for proper pull-up/pull-down resistors on digital inputs
        digital_inputs = self._find_digital_inputs(components)
        for input_pin in digital_inputs:
            if not self._has_pull_resistor(input_pin, components):
                violations.append(ElectricalViolation(
                    type=ViolationType.SIGNAL_INTEGRITY,
                    severity=ViolationSeverity.INFO,
                    description=f"Digital input {input_pin} may benefit from pull-up/pull-down resistor",
                    affected_components=[input_pin],
                    affected_nets=[],
                    suggested_fix="Consider adding pull-up or pull-down resistor"
                ))
        
        # Check for ESD protection on external interfaces
        external_interfaces = self._find_external_interfaces(components)
        for interface in external_interfaces:
            if not self._has_esd_protection(interface, components):
                violations.append(ElectricalViolation(
                    type=ViolationType.EMC_ISSUE,
                    severity=ViolationSeverity.INFO,
                    description=f"External interface {interface} may need ESD protection",
                    affected_components=[interface],
                    affected_nets=[],
                    suggested_fix="Consider adding ESD protection diodes"
                ))
        
        return violations
    
    def _validate_net_naming(self, nets: List[Dict], labels: List[Dict]) -> List[ElectricalViolation]:
        """Validate net naming conventions."""
        violations = []
        
        # Check for ambiguous or unclear net names
        for net in nets:
            net_name = net.get('name', '')
            
            if not net_name or net_name.startswith('Net-'):
                violations.append(ElectricalViolation(
                    type=ViolationType.SIGNAL_INTEGRITY,
                    severity=ViolationSeverity.INFO,
                    description=f"Net has generic name: {net_name}",
                    affected_components=[],
                    affected_nets=[net_name],
                    suggested_fix="Use descriptive net names for better documentation"
                ))
        
        return violations
    
    # Helper methods
    
    def _find_power_nets(self, nets: List[Dict], labels: List[Dict]) -> List[Dict]:
        """Find power supply nets."""
        power_nets = []
        
        for net in nets:
            net_name = net.get('name', '').upper()
            if any(pattern in net_name for pattern in self.power_net_patterns):
                power_nets.append(net)
        
        for label in labels:
            label_text = label.get('text', '').upper()
            if any(pattern in label_text for pattern in self.power_net_patterns):
                # Find corresponding net
                matching_net = next((n for n in nets if n.get('name') == label.get('text')), None)
                if matching_net and matching_net not in power_nets:
                    power_nets.append(matching_net)
        
        return power_nets
    
    def _find_ground_nets(self, nets: List[Dict], labels: List[Dict]) -> List[Dict]:
        """Find ground nets."""
        ground_nets = []
        
        for net in nets:
            net_name = net.get('name', '').upper()
            if any(pattern in net_name for pattern in self.ground_net_patterns):
                ground_nets.append(net)
        
        for label in labels:
            label_text = label.get('text', '').upper()
            if any(pattern in label_text for pattern in self.ground_net_patterns):
                matching_net = next((n for n in nets if n.get('name') == label.get('text')), None)
                if matching_net and matching_net not in ground_nets:
                    ground_nets.append(matching_net)
        
        return ground_nets
    
    def _has_decoupling_capacitor(self, ic: Dict, components: List[Dict]) -> bool:
        """Check if IC has nearby decoupling capacitor."""
        # Simplified check - look for capacitors near the IC
        ic_pos = ic.get('position', {})
        
        capacitors = [c for c in components if c.get('type') == 'capacitor']
        for cap in capacitors:
            cap_pos = cap.get('position', {})
            
            # Calculate distance
            if ic_pos and cap_pos:
                distance = ((ic_pos.get('x', 0) - cap_pos.get('x', 0))**2 + 
                           (ic_pos.get('y', 0) - cap_pos.get('y', 0))**2)**0.5
                
                if distance < 10.0:  # Arbitrary proximity threshold
                    return True
        
        return False
    
    def _has_current_limiting_resistor(self, led: Dict, components: List[Dict]) -> bool:
        """Check if LED has current limiting resistor."""
        # Simplified check - look for nearby resistor
        led_pos = led.get('position', {})
        
        resistors = [c for c in components if c.get('type') == 'resistor']
        for resistor in resistors:
            resistor_pos = resistor.get('position', {})
            
            if led_pos and resistor_pos:
                distance = ((led_pos.get('x', 0) - resistor_pos.get('x', 0))**2 + 
                           (led_pos.get('y', 0) - resistor_pos.get('y', 0))**2)**0.5
                
                if distance < 15.0:  # Proximity threshold
                    return True
        
        return False
    
    def _check_ic_pin_connections(self, ic: Dict) -> List[ElectricalViolation]:
        """Check IC pin connections for floating inputs."""
        violations = []
        
        # This would require detailed IC pin information
        # Simplified implementation
        reference = ic.get('reference', '')
        
        # Generic check for common IC issues
        violations.append(ElectricalViolation(
            type=ViolationType.FLOATING_PIN,
            severity=ViolationSeverity.INFO,
            description=f"Verify all pins of {reference} are properly connected",
            affected_components=[reference],
            affected_nets=[],
            suggested_fix="Check datasheet for required pin connections"
        ))
        
        return violations
    
    def _validate_led_current_limiting(self, led: Dict, components: List[Dict]) -> bool:
        """Validate LED current limiting design."""
        # This would involve calculating actual current flow
        # Simplified implementation
        return self._has_current_limiting_resistor(led, components)
    
    def _has_adequate_decoupling(self, ic: Dict, components: List[Dict]) -> bool:
        """Check for adequate decoupling capacitors."""
        return self._has_decoupling_capacitor(ic, components)
    
    def _identify_high_speed_nets(self, nets: List[Dict]) -> List[Dict]:
        """Identify nets that may have high-speed signals."""
        high_speed_nets = []
        
        high_speed_indicators = ['CLK', 'CLOCK', 'XTAL', 'OSC', 'SPI', 'I2C']
        
        for net in nets:
            net_name = net.get('name', '').upper()
            if any(indicator in net_name for indicator in high_speed_indicators):
                high_speed_nets.append(net)
        
        return high_speed_nets
    
    def _requires_termination(self, net: Dict) -> bool:
        """Check if net requires termination."""
        # Simplified check based on net name
        net_name = net.get('name', '').upper()
        return 'CLK' in net_name or 'CLOCK' in net_name
    
    def _has_termination(self, net: Dict, components: List[Dict]) -> bool:
        """Check if net has proper termination."""
        # This would require detailed connection analysis
        return False  # Conservative assumption
    
    def _find_digital_inputs(self, components: List[Dict]) -> List[str]:
        """Find digital input pins that may need pull resistors."""
        # Simplified implementation
        return []
    
    def _has_pull_resistor(self, input_pin: str, components: List[Dict]) -> bool:
        """Check if input has pull-up or pull-down resistor."""
        return False  # Conservative assumption
    
    def _find_external_interfaces(self, components: List[Dict]) -> List[str]:
        """Find external interface components."""
        external_components = []
        
        for component in components:
            if component.get('type') == 'connector':
                external_components.append(component.get('reference', ''))
        
        return external_components
    
    def _has_esd_protection(self, interface: str, components: List[Dict]) -> bool:
        """Check if interface has ESD protection."""
        return False  # Conservative assumption