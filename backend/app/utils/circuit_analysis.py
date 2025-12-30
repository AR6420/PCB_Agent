"""
Circuit Analysis Utilities for PCB Agent

This module provides utilities for analyzing circuit patterns and suggesting
optimal net routing based on component relationships and circuit topology.
"""

from typing import List, Dict, Tuple, Set, Optional
from dataclasses import dataclass
from enum import Enum
import math

try:
    from ..models.netlist import Component, ComponentType
    from ..services.net_generator import PinInfo, ComponentPosition
except ImportError:
    from app.models.netlist import Component, ComponentType
    from app.services.net_generator import PinInfo, ComponentPosition

class CircuitPattern(Enum):
    """Common circuit patterns for analysis"""
    POWER_DISTRIBUTION = "power_distribution"
    SERIES_RESISTOR_LED = "series_resistor_led"
    RC_FILTER = "rc_filter"
    RC_LOW_PASS_FILTER = "rc_low_pass_filter"
    RC_HIGH_PASS_FILTER = "rc_high_pass_filter"
    VOLTAGE_DIVIDER = "voltage_divider"
    VOLTAGE_DIVIDER_NETWORK = "voltage_divider_network"
    DECOUPLING_CAPACITOR = "decoupling_capacitor"
    DECOUPLING_NETWORK = "decoupling_network"
    CRYSTAL_OSCILLATOR = "crystal_oscillator"
    CRYSTAL_WITH_LOAD_CAPS = "crystal_with_load_caps"
    PULL_UP_RESISTOR = "pull_up_resistor"
    PULL_DOWN_RESISTOR = "pull_down_resistor"
    CURRENT_LIMITING = "current_limiting"
    LED_DRIVER_CIRCUIT = "led_driver_circuit"
    BYPASS_CAPACITOR = "bypass_capacitor"
    CASCADED_AMPLIFIER = "cascaded_amplifier"
    SENSOR_INTERFACE = "sensor_interface"
    POWER_REGULATION_CHAIN = "power_regulation_chain"
    MULTIPLE_VOLTAGE_RAILS = "multiple_voltage_rails"
    STAR_GROUNDING = "star_grounding"
    DIGITAL_LOGIC_PULLUP = "digital_logic_pullup"

@dataclass
class CircuitNode:
    """Represents a node in the circuit graph"""
    node_id: str
    components: List[str]  # Component references connected to this node
    pins: List[str]        # Pin identifiers
    net_name: Optional[str] = None
    is_power_node: bool = False
    is_ground_node: bool = False

@dataclass
class CircuitConnection:
    """Represents a connection between circuit nodes"""
    from_node: str
    to_node: str
    connection_type: str  # wire, trace, etc.
    impedance: Optional[float] = None
    current_rating: Optional[float] = None

class CircuitAnalyzer:
    """Analyzes circuit topology and suggests optimal routing"""
    
    def __init__(self):
        self.patterns = {
            CircuitPattern.SERIES_RESISTOR_LED: self.detect_series_resistor_led,
            CircuitPattern.RC_FILTER: self.detect_rc_filter,
            CircuitPattern.RC_LOW_PASS_FILTER: self.detect_rc_low_pass_filter,
            CircuitPattern.RC_HIGH_PASS_FILTER: self.detect_rc_high_pass_filter,
            CircuitPattern.VOLTAGE_DIVIDER: self.detect_voltage_divider,
            CircuitPattern.VOLTAGE_DIVIDER_NETWORK: self.detect_voltage_divider_network,
            CircuitPattern.DECOUPLING_CAPACITOR: self.detect_decoupling_capacitor,
            CircuitPattern.DECOUPLING_NETWORK: self.detect_decoupling_network,
            CircuitPattern.CRYSTAL_OSCILLATOR: self.detect_crystal_oscillator,
            CircuitPattern.CRYSTAL_WITH_LOAD_CAPS: self.detect_crystal_with_load_caps,
            CircuitPattern.LED_DRIVER_CIRCUIT: self.detect_led_driver_circuit,
            CircuitPattern.PULL_UP_RESISTOR: self.detect_pull_up_resistor,
            CircuitPattern.PULL_DOWN_RESISTOR: self.detect_pull_down_resistor,
            CircuitPattern.CASCADED_AMPLIFIER: self.detect_cascaded_amplifier,
            CircuitPattern.SENSOR_INTERFACE: self.detect_sensor_interface,
            CircuitPattern.POWER_REGULATION_CHAIN: self.detect_power_regulation_chain,
            CircuitPattern.MULTIPLE_VOLTAGE_RAILS: self.detect_multiple_voltage_rails,
            CircuitPattern.DIGITAL_LOGIC_PULLUP: self.detect_digital_logic_pullup,
        }
        
        # Component value parsers for enhanced analysis
        self.value_parsers = {
            'resistor': self._parse_resistor_value,
            'capacitor': self._parse_capacitor_value,
            'inductor': self._parse_inductor_value,
        }
    
    def analyze_components(self, components: List[Component], 
                         positions: List[ComponentPosition]) -> Dict[str, any]:
        """
        Analyze components and suggest circuit patterns and routing
        
        Returns:
            Dictionary containing analysis results and routing suggestions
        """
        analysis = {
            'components': len(components),
            'patterns': [],
            'routing_suggestions': [],
            'power_domains': [],
            'critical_nets': [],
            'warnings': []
        }
        
        # Group components by type
        by_type = self.group_components_by_type(components)
        
        # Detect circuit patterns
        detected_patterns = self.detect_circuit_patterns(components, by_type)
        analysis['patterns'] = detected_patterns
        
        # Analyze power distribution
        power_analysis = self.analyze_power_distribution(components, by_type)
        analysis['power_domains'] = power_analysis
        
        # Generate routing suggestions
        routing_suggestions = self.generate_routing_suggestions(
            components, positions, detected_patterns
        )
        analysis['routing_suggestions'] = routing_suggestions
        
        # Identify critical nets
        critical_nets = self.identify_critical_nets(components, detected_patterns)
        analysis['critical_nets'] = critical_nets
        
        # Generate warnings
        warnings = self.generate_circuit_warnings(components, detected_patterns)
        analysis['warnings'] = warnings
        
        return analysis
    
    # =========== VALUE PARSING UTILITIES ===========
    
    def _parse_resistor_value(self, value_str: str) -> float:
        """Parse resistor value string to ohms"""
        try:
            value_str = value_str.upper().replace(' ', '').replace('Ω', '').replace('OHM', '')
            if 'K' in value_str:
                return float(value_str.replace('K', '')) * 1000
            elif 'M' in value_str:
                return float(value_str.replace('M', '')) * 1000000
            else:
                return float(value_str)
        except:
            return 0.0
    
    def _parse_capacitor_value(self, value_str: str) -> float:
        """Parse capacitor value string to farads"""
        try:
            value_str = value_str.upper().replace(' ', '').replace('F', '')
            if 'PF' in value_str:
                return float(value_str.replace('PF', '')) * 1e-12
            elif 'NF' in value_str:
                return float(value_str.replace('NF', '')) * 1e-9
            elif 'UF' in value_str or 'µF' in value_str:
                return float(value_str.replace('UF', '').replace('µF', '')) * 1e-6
            else:
                # Assume microfarads if no unit
                return float(value_str) * 1e-6
        except:
            return 0.0
    
    def _parse_inductor_value(self, value_str: str) -> float:
        """Parse inductor value string to henries"""
        try:
            value_str = value_str.upper().replace(' ', '').replace('H', '')
            if 'NH' in value_str:
                return float(value_str.replace('NH', '')) * 1e-9
            elif 'UH' in value_str or 'µH' in value_str:
                return float(value_str.replace('UH', '').replace('µH', '')) * 1e-6
            elif 'MH' in value_str:
                return float(value_str.replace('MH', '')) * 1e-3
            else:
                return float(value_str)
        except:
            return 0.0
    
    def _calculate_rc_frequency(self, r_value: float, c_value: float) -> float:
        """Calculate RC filter cutoff frequency"""
        if r_value > 0 and c_value > 0:
            return 1.0 / (2 * math.pi * r_value * c_value)
        return 0.0
    
    def _is_in_value_range(self, value: float, target: float, tolerance: float = 0.2) -> bool:
        """Check if value is within tolerance range of target"""
        return abs(value - target) / target <= tolerance if target > 0 else False
    
    def group_components_by_type(self, components: List[Component]) -> Dict[ComponentType, List[Component]]:
        """Group components by their type"""
        by_type = {}
        for comp in components:
            if comp.type not in by_type:
                by_type[comp.type] = []
            by_type[comp.type].append(comp)
        return by_type
    
    def detect_circuit_patterns(self, components: List[Component], 
                               by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect common circuit patterns"""
        patterns = []
        
        # Run pattern detection algorithms
        for pattern_type, detector_func in self.patterns.items():
            detected = detector_func(components, by_type)
            if detected:
                patterns.extend(detected)
        
        return patterns
    
    def detect_series_resistor_led(self, components: List[Component], 
                                  by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect series resistor-LED combinations"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        leds = by_type.get(ComponentType.LED, [])
        
        if not resistors or not leds:
            return patterns
        
        # Simple pairing based on proximity (would be enhanced with actual netlist analysis)
        for resistor in resistors:
            for led in leds:
                # In a real implementation, we'd check if they're actually connected
                pattern = {
                    'type': CircuitPattern.SERIES_RESISTOR_LED.value,
                    'components': [resistor.reference, led.reference],
                    'description': f"Current limiting resistor {resistor.reference} for LED {led.reference}",
                    'routing_priority': 'medium',
                    'suggested_trace_width': 0.15  # mm
                }
                patterns.append(pattern)
                break  # One-to-one pairing for simplicity
        
        return patterns
    
    def detect_rc_filter(self, components: List[Component], 
                        by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect RC filter circuits"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        
        if not resistors or not capacitors:
            return patterns
        
        # Look for R-C combinations (simplified)
        for resistor in resistors:
            for capacitor in capacitors:
                pattern = {
                    'type': CircuitPattern.RC_FILTER.value,
                    'components': [resistor.reference, capacitor.reference],
                    'description': f"RC filter: {resistor.reference} and {capacitor.reference}",
                    'routing_priority': 'high',  # Sensitive to parasitic inductance
                    'suggested_trace_width': 0.1,  # Narrow for low noise
                    'keep_traces_short': True
                }
                patterns.append(pattern)
                break
        
        return patterns
    
    def detect_voltage_divider(self, components: List[Component], 
                              by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect voltage divider circuits"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        
        # Need at least 2 resistors for a voltage divider
        if len(resistors) < 2:
            return patterns
        
        # Simplified detection - look for pairs of similar value resistors
        for i, r1 in enumerate(resistors):
            for r2 in resistors[i+1:]:
                pattern = {
                    'type': CircuitPattern.VOLTAGE_DIVIDER.value,
                    'components': [r1.reference, r2.reference],
                    'description': f"Potential voltage divider: {r1.reference} and {r2.reference}",
                    'routing_priority': 'medium',
                    'suggested_trace_width': 0.12
                }
                patterns.append(pattern)
                break  # Only detect one for simplicity
        
        return patterns
    
    def detect_decoupling_capacitor(self, components: List[Component], 
                                   by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect decoupling capacitor placement"""
        patterns = []
        
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        ics = by_type.get(ComponentType.IC, [])
        
        if not capacitors or not ics:
            return patterns
        
        # Assume capacitors near ICs are decoupling capacitors
        for ic in ics:
            for cap in capacitors:
                # Check if capacitor value suggests decoupling (0.1uF, 1uF, etc.)
                if any(val in cap.value.lower() for val in ['0.1uf', '100nf', '1uf']):
                    pattern = {
                        'type': CircuitPattern.DECOUPLING_CAPACITOR.value,
                        'components': [cap.reference, ic.reference],
                        'description': f"Decoupling capacitor {cap.reference} for {ic.reference}",
                        'routing_priority': 'high',
                        'suggested_trace_width': 0.2,  # Wider for low impedance
                        'keep_traces_short': True,
                        'minimize_via_count': True
                    }
                    patterns.append(pattern)
                    break
        
        return patterns
    
    def detect_crystal_oscillator(self, components: List[Component], 
                                 by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect crystal oscillator circuits"""
        patterns = []
        
        crystals = by_type.get(ComponentType.CRYSTAL, [])
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        
        if not crystals:
            return patterns
        
        for crystal in crystals:
            # Look for load capacitors (typically 2 small capacitors)
            load_caps = [cap for cap in capacitors 
                        if any(val in cap.value.lower() for val in ['pf', '22pf', '18pf'])]
            
            if len(load_caps) >= 2:
                pattern = {
                    'type': CircuitPattern.CRYSTAL_OSCILLATOR.value,
                    'components': [crystal.reference] + [cap.reference for cap in load_caps[:2]],
                    'description': f"Crystal oscillator: {crystal.reference} with load capacitors",
                    'routing_priority': 'critical',
                    'suggested_trace_width': 0.1,  # Very narrow, controlled impedance
                    'keep_traces_short': True,
                    'avoid_other_signals': True,
                    'ground_guard_traces': True
                }
                patterns.append(pattern)
        
        return patterns
    
    # =========== ADVANCED PATTERN DETECTION METHODS ===========
    
    def detect_rc_low_pass_filter(self, components: List[Component], 
                                 by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect RC low-pass filter circuits"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        
        if not resistors or not capacitors:
            return patterns
        
        # Look for R-C combinations with appropriate values for filtering
        for resistor in resistors:
            r_value = self._parse_resistor_value(resistor.value)
            if r_value == 0:
                continue
                
            for capacitor in capacitors:
                c_value = self._parse_capacitor_value(capacitor.value)
                if c_value == 0:
                    continue
                
                # Calculate cutoff frequency
                fc = self._calculate_rc_frequency(r_value, c_value)
                
                # Check if values suggest filtering application (1Hz - 100kHz range)
                if 1.0 <= fc <= 100000.0:
                    pattern = {
                        'type': CircuitPattern.RC_LOW_PASS_FILTER.value,
                        'components': [resistor.reference, capacitor.reference],
                        'description': f"RC low-pass filter: {resistor.reference} ({resistor.value}) and {capacitor.reference} ({capacitor.value}), fc≈{fc:.1f}Hz",
                        'cutoff_frequency': fc,
                        'r_value': r_value,
                        'c_value': c_value,
                        'routing_priority': 'high',
                        'suggested_trace_width': 0.1,
                        'keep_traces_short': True,
                        'minimize_parasitic_inductance': True
                    }
                    patterns.append(pattern)
                    break  # One capacitor per resistor for simplicity
        
        return patterns
    
    def detect_rc_high_pass_filter(self, components: List[Component], 
                                  by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect RC high-pass filter circuits"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        
        if not resistors or not capacitors:
            return patterns
        
        # Look for C-R combinations (capacitor first in signal path)
        for capacitor in capacitors:
            c_value = self._parse_capacitor_value(capacitor.value)
            if c_value == 0:
                continue
                
            # Small capacitors (< 1uF) more likely for high-pass filtering
            if c_value >= 1e-6:  # Skip large capacitors (>1uF)
                continue
                
            for resistor in resistors:
                r_value = self._parse_resistor_value(resistor.value)
                if r_value == 0:
                    continue
                
                # Calculate cutoff frequency
                fc = self._calculate_rc_frequency(r_value, c_value)
                
                # Check if values suggest high-pass filtering (10Hz - 10kHz range)
                if 10.0 <= fc <= 10000.0:
                    pattern = {
                        'type': CircuitPattern.RC_HIGH_PASS_FILTER.value,
                        'components': [capacitor.reference, resistor.reference],
                        'description': f"RC high-pass filter: {capacitor.reference} ({capacitor.value}) and {resistor.reference} ({resistor.value}), fc≈{fc:.1f}Hz",
                        'cutoff_frequency': fc,
                        'r_value': r_value,
                        'c_value': c_value,
                        'routing_priority': 'high',
                        'suggested_trace_width': 0.1,
                        'keep_traces_short': True,
                        'minimize_parasitic_capacitance': True
                    }
                    patterns.append(pattern)
                    break  # One resistor per capacitor for simplicity
        
        return patterns
    
    def detect_voltage_divider_network(self, components: List[Component], 
                                      by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect voltage divider networks with multiple resistors"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        
        # Need at least 2 resistors for a voltage divider
        if len(resistors) < 2:
            return patterns
        
        # Look for pairs of resistors that form voltage dividers
        for i, r1 in enumerate(resistors):
            r1_value = self._parse_resistor_value(r1.value)
            if r1_value == 0:
                continue
                
            for r2 in resistors[i+1:]:
                r2_value = self._parse_resistor_value(r2.value)
                if r2_value == 0:
                    continue
                
                # Calculate voltage division ratio
                total_resistance = r1_value + r2_value
                v_out_ratio = r2_value / total_resistance if total_resistance > 0 else 0
                
                # Check for common voltage division ratios
                common_ratios = [0.5, 0.33, 0.67, 0.25, 0.75]  # 1/2, 1/3, 2/3, 1/4, 3/4
                is_common_ratio = any(self._is_in_value_range(v_out_ratio, ratio, 0.1) for ratio in common_ratios)
                
                if is_common_ratio or abs(r1_value - r2_value) / max(r1_value, r2_value) < 0.2:  # Similar values
                    pattern = {
                        'type': CircuitPattern.VOLTAGE_DIVIDER_NETWORK.value,
                        'components': [r1.reference, r2.reference],
                        'description': f"Voltage divider: {r1.reference} ({r1.value}) and {r2.reference} ({r2.value}), Vout/Vin≈{v_out_ratio:.2f}",
                        'r1_value': r1_value,
                        'r2_value': r2_value,
                        'voltage_ratio': v_out_ratio,
                        'routing_priority': 'medium',
                        'suggested_trace_width': 0.12,
                        'keep_high_impedance_traces_short': True
                    }
                    patterns.append(pattern)
                    break  # Only detect one divider per R1
        
        return patterns
    
    def detect_decoupling_network(self, components: List[Component], 
                                 by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect decoupling capacitor networks"""
        patterns = []
        
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        ics = by_type.get(ComponentType.IC, [])
        microcontrollers = by_type.get(ComponentType.MICROCONTROLLER, [])
        
        # Combine ICs and microcontrollers
        all_ics = ics + microcontrollers
        
        if not capacitors or not all_ics:
            return patterns
        
        # Identify decoupling capacitors by value
        decoupling_caps = []
        for cap in capacitors:
            cap_value = self._parse_capacitor_value(cap.value)
            # Common decoupling values: 100nF, 1uF, 10uF, 22uF, 47uF
            decoupling_values = [100e-9, 1e-6, 10e-6, 22e-6, 47e-6]  # In farads
            
            if any(self._is_in_value_range(cap_value, val, 0.2) for val in decoupling_values):
                decoupling_caps.append(cap)
        
        if len(decoupling_caps) >= 2:  # Multiple decoupling capacitors suggest a network
            # Group by IC (simplified - assume all caps are for all ICs)
            for ic in all_ics:
                if len(decoupling_caps) >= 2:
                    pattern = {
                        'type': CircuitPattern.DECOUPLING_NETWORK.value,
                        'components': [ic.reference] + [cap.reference for cap in decoupling_caps],
                        'description': f"Decoupling network for {ic.reference}: {', '.join([cap.reference + '(' + cap.value + ')' for cap in decoupling_caps])}",
                        'ic_reference': ic.reference,
                        'capacitor_count': len(decoupling_caps),
                        'routing_priority': 'high',
                        'suggested_trace_width': 0.2,
                        'keep_traces_short': True,
                        'minimize_via_count': True,
                        'star_connection_recommended': True
                    }
                    patterns.append(pattern)
                    break  # Only one pattern for all ICs
        
        return patterns
    
    def detect_crystal_with_load_caps(self, components: List[Component], 
                                     by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect crystal circuits with precisely matched load capacitors"""
        patterns = []
        
        crystals = by_type.get(ComponentType.CRYSTAL, [])
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        
        if not crystals or len(capacitors) < 2:
            return patterns
        
        for crystal in crystals:
            # Parse crystal frequency for load capacitor estimation
            crystal_freq_str = crystal.value.lower().replace('mhz', '').replace('khz', '').replace('hz', '')
            try:
                crystal_freq = float(crystal_freq_str)
                if 'mhz' in crystal.value.lower():
                    crystal_freq *= 1e6
                elif 'khz' in crystal.value.lower():
                    crystal_freq *= 1e3
            except:
                crystal_freq = 0
            
            # Look for matching load capacitors (typically 15-33pF for most crystals)
            load_caps = []
            for cap in capacitors:
                cap_value = self._parse_capacitor_value(cap.value)
                # Load capacitors are typically 10-50pF
                if 10e-12 <= cap_value <= 50e-12:  # 10pF to 50pF
                    load_caps.append((cap, cap_value))
            
            # Look for pairs of similar-value load capacitors
            for i, (cap1, val1) in enumerate(load_caps):
                for cap2, val2 in load_caps[i+1:]:
                    # Check if capacitors have similar values (within 20%)
                    if self._is_in_value_range(val1, val2, 0.2):
                        pattern = {
                            'type': CircuitPattern.CRYSTAL_WITH_LOAD_CAPS.value,
                            'components': [crystal.reference, cap1.reference, cap2.reference],
                            'description': f"Crystal {crystal.reference} ({crystal.value}) with matched load capacitors {cap1.reference}, {cap2.reference} ({cap1.value} each)",
                            'crystal_frequency': crystal_freq,
                            'load_capacitance': val1,
                            'routing_priority': 'critical',
                            'suggested_trace_width': 0.08,  # Very narrow
                            'keep_traces_short': True,
                            'controlled_impedance': True,
                            'ground_guard_required': True,
                            'avoid_switching_signals': True
                        }
                        patterns.append(pattern)
                        break
                break
        
        return patterns
    
    def detect_led_driver_circuit(self, components: List[Component], 
                                 by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect LED driver circuits with current limiting"""
        patterns = []
        
        leds = by_type.get(ComponentType.LED, [])
        diodes = by_type.get(ComponentType.DIODE, [])  # LEDs might be classified as diodes
        resistors = by_type.get(ComponentType.RESISTOR, [])
        
        all_leds = leds + [d for d in diodes if 'led' in d.value.lower()]
        
        if not all_leds or not resistors:
            return patterns
        
        # Look for current limiting resistors with LEDs
        for led in all_leds:
            for resistor in resistors:
                r_value = self._parse_resistor_value(resistor.value)
                if r_value == 0:
                    continue
                
                # Typical LED current limiting resistors: 220-10k ohms
                if 220 <= r_value <= 10000:
                    # Estimate LED current (assuming 3.3V supply, 2V LED drop)
                    estimated_current = (3.3 - 2.0) / r_value * 1000  # mA
                    
                    pattern = {
                        'type': CircuitPattern.LED_DRIVER_CIRCUIT.value,
                        'components': [resistor.reference, led.reference],
                        'description': f"LED driver: {resistor.reference} ({resistor.value}) limiting current for {led.reference}, I≈{estimated_current:.1f}mA",
                        'current_limiting_resistor': resistor.reference,
                        'led_reference': led.reference,
                        'estimated_current_ma': estimated_current,
                        'resistor_value': r_value,
                        'routing_priority': 'medium',
                        'suggested_trace_width': 0.15,
                        'current_rating_important': True
                    }
                    patterns.append(pattern)
                    break  # One resistor per LED
        
        return patterns
    
    def detect_pull_up_resistor(self, components: List[Component], 
                               by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect pull-up resistor circuits"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        switches = by_type.get(ComponentType.SWITCH, [])
        ics = by_type.get(ComponentType.IC, [])
        microcontrollers = by_type.get(ComponentType.MICROCONTROLLER, [])
        
        all_digital_components = switches + ics + microcontrollers
        
        if not resistors or not all_digital_components:
            return patterns
        
        # Look for pull-up resistor values (typically 1k-100k)
        for resistor in resistors:
            r_value = self._parse_resistor_value(resistor.value)
            if r_value == 0:
                continue
            
            # Typical pull-up range: 1k to 100k ohms
            if 1000 <= r_value <= 100000:
                # Common pull-up values: 10k, 4.7k, 2.2k
                common_pullup_values = [10000, 4700, 2200, 1000, 22000, 47000]
                is_common_pullup = any(self._is_in_value_range(r_value, val, 0.1) for val in common_pullup_values)
                
                if is_common_pullup:
                    # Try to associate with a digital component
                    associated_component = all_digital_components[0] if all_digital_components else None
                    
                    pattern = {
                        'type': CircuitPattern.PULL_UP_RESISTOR.value,
                        'components': [resistor.reference] + ([associated_component.reference] if associated_component else []),
                        'description': f"Pull-up resistor: {resistor.reference} ({resistor.value}){' for ' + associated_component.reference if associated_component else ''}",
                        'resistor_value': r_value,
                        'associated_component': associated_component.reference if associated_component else None,
                        'routing_priority': 'medium',
                        'suggested_trace_width': 0.1,
                        'connect_to_vcc': True
                    }
                    patterns.append(pattern)
        
        return patterns
    
    def detect_pull_down_resistor(self, components: List[Component], 
                                 by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect pull-down resistor circuits"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        switches = by_type.get(ComponentType.SWITCH, [])
        ics = by_type.get(ComponentType.IC, [])
        microcontrollers = by_type.get(ComponentType.MICROCONTROLLER, [])
        
        all_digital_components = switches + ics + microcontrollers
        
        if not resistors or not all_digital_components:
            return patterns
        
        # Look for pull-down resistor values (typically 1k-100k, but often higher than pull-ups)
        for resistor in resistors:
            r_value = self._parse_resistor_value(resistor.value)
            if r_value == 0:
                continue
            
            # Typical pull-down range: 10k to 100k ohms (higher than pull-ups)
            if 10000 <= r_value <= 100000:
                # Common pull-down values: 10k, 22k, 47k, 100k
                common_pulldown_values = [10000, 22000, 47000, 100000]
                is_common_pulldown = any(self._is_in_value_range(r_value, val, 0.1) for val in common_pulldown_values)
                
                if is_common_pulldown:
                    # Try to associate with a digital component
                    associated_component = all_digital_components[0] if all_digital_components else None
                    
                    pattern = {
                        'type': CircuitPattern.PULL_DOWN_RESISTOR.value,
                        'components': [resistor.reference] + ([associated_component.reference] if associated_component else []),
                        'description': f"Pull-down resistor: {resistor.reference} ({resistor.value}){' for ' + associated_component.reference if associated_component else ''}",
                        'resistor_value': r_value,
                        'associated_component': associated_component.reference if associated_component else None,
                        'routing_priority': 'medium',
                        'suggested_trace_width': 0.1,
                        'connect_to_gnd': True
                    }
                    patterns.append(pattern)
        
        return patterns
    
    def detect_cascaded_amplifier(self, components: List[Component], 
                                 by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect cascaded amplifier stages"""
        patterns = []
        
        transistors = by_type.get(ComponentType.TRANSISTOR, [])
        mosfets = by_type.get(ComponentType.MOSFET, [])
        opamps = by_type.get(ComponentType.OPAMP, [])
        ics = by_type.get(ComponentType.IC, [])
        
        # Look for amplifier ICs in the IC category
        amplifier_ics = [ic for ic in ics if any(amp_type in ic.value.lower() 
                                               for amp_type in ['lm358', 'op', 'amp', 'tl0'])]
        
        all_amplifiers = transistors + mosfets + opamps + amplifier_ics
        
        if len(all_amplifiers) < 2:
            return patterns
        
        # Look for multiple amplifier stages
        resistors = by_type.get(ComponentType.RESISTOR, [])
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        
        # If we have multiple amplifiers with supporting components, it's likely cascaded
        if len(all_amplifiers) >= 2 and len(resistors) >= 2:
            pattern = {
                'type': CircuitPattern.CASCADED_AMPLIFIER.value,
                'components': [amp.reference for amp in all_amplifiers[:3]],  # Limit to first 3
                'description': f"Cascaded amplifier stages: {', '.join([amp.reference for amp in all_amplifiers[:3]])}",
                'amplifier_count': len(all_amplifiers),
                'amplifier_types': [amp.type.value for amp in all_amplifiers[:3]],
                'routing_priority': 'high',
                'suggested_trace_width': 0.12,
                'minimize_noise_coupling': True,
                'separate_analog_digital': True,
                'proper_grounding_critical': True
            }
            patterns.append(pattern)
        
        return patterns
    
    def detect_sensor_interface(self, components: List[Component], 
                               by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect sensor interface circuits with filtering"""
        patterns = []
        
        # Look for sensor-like components (connectors, ICs with sensor keywords)
        connectors = by_type.get(ComponentType.CONNECTOR, [])
        ics = by_type.get(ComponentType.IC, [])
        
        # Identify potential sensors
        sensor_components = []
        for conn in connectors:
            if any(sensor_type in conn.value.lower() for sensor_type in ['sensor', 'temp', 'pressure', 'accel']):
                sensor_components.append(conn)
        
        for ic in ics:
            if any(sensor_type in ic.value.lower() for sensor_type in ['sensor', 'adc', 'temp', 'pressure', 'accel', 'gyro']):
                sensor_components.append(ic)
        
        if not sensor_components:
            return patterns
        
        # Look for interface circuitry (resistors, capacitors for filtering)
        resistors = by_type.get(ComponentType.RESISTOR, [])
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        
        # If we have sensors with R-C filtering components
        if resistors and capacitors:
            for sensor in sensor_components:
                # Look for small capacitors that might be for filtering
                filter_caps = [cap for cap in capacitors 
                             if self._parse_capacitor_value(cap.value) <= 1e-6]  # <= 1uF
                
                if filter_caps:
                    pattern = {
                        'type': CircuitPattern.SENSOR_INTERFACE.value,
                        'components': [sensor.reference] + [cap.reference for cap in filter_caps[:2]] + [resistors[0].reference],
                        'description': f"Sensor interface: {sensor.reference} with filtering components",
                        'sensor_reference': sensor.reference,
                        'filter_components': len(filter_caps),
                        'routing_priority': 'high',
                        'suggested_trace_width': 0.1,
                        'minimize_noise': True,
                        'separate_analog_digital': True,
                        'guard_traces_recommended': True
                    }
                    patterns.append(pattern)
                    break  # One pattern per sensor
        
        return patterns
    
    def detect_power_regulation_chain(self, components: List[Component], 
                                     by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect power regulation chains"""
        patterns = []
        
        # Look for voltage regulators
        ics = by_type.get(ComponentType.IC, [])
        regulators = [ic for ic in ics if any(reg_type in ic.value.lower() 
                                            for reg_type in ['1117', 'reg', 'ldo', '78', '79', 'lm317'])]
        
        if not regulators:
            return patterns
        
        # Look for supporting components (capacitors, resistors)
        capacitors = by_type.get(ComponentType.CAPACITOR, [])
        resistors = by_type.get(ComponentType.RESISTOR, [])
        
        # Power regulation typically needs input/output capacitors
        if len(capacitors) >= 2:
            for regulator in regulators:
                # Identify input and output capacitors
                input_caps = [cap for cap in capacitors 
                            if self._parse_capacitor_value(cap.value) >= 1e-6]  # >= 1uF for input
                output_caps = [cap for cap in capacitors 
                             if self._parse_capacitor_value(cap.value) >= 1e-7]  # >= 100nF for output
                
                if input_caps and output_caps:
                    components_list = [regulator.reference] + [cap.reference for cap in input_caps[:1]] + [cap.reference for cap in output_caps[:1]]
                    if resistors:  # Add feedback resistors if present
                        components_list.append(resistors[0].reference)
                    
                    pattern = {
                        'type': CircuitPattern.POWER_REGULATION_CHAIN.value,
                        'components': components_list,
                        'description': f"Power regulation: {regulator.reference} with input/output filtering",
                        'regulator_reference': regulator.reference,
                        'input_capacitors': len(input_caps),
                        'output_capacitors': len(output_caps),
                        'routing_priority': 'high',
                        'suggested_trace_width': 0.3,  # Wide for power
                        'minimize_via_count': True,
                        'thermal_considerations': True,
                        'ground_plane_critical': True
                    }
                    patterns.append(pattern)
        
        return patterns
    
    def detect_multiple_voltage_rails(self, components: List[Component], 
                                     by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect multiple voltage rail systems"""
        patterns = []
        
        # Look for voltage regulators and power components
        ics = by_type.get(ComponentType.IC, [])
        connectors = by_type.get(ComponentType.CONNECTOR, [])
        
        # Identify power-related components
        regulators = [ic for ic in ics if any(reg_type in ic.value.lower() 
                                            for reg_type in ['1117', 'reg', 'ldo', '78', '79'])]
        power_connectors = [conn for conn in connectors 
                          if any(pwr_type in conn.value.lower() for pwr_type in ['power', 'vcc', 'battery'])]
        
        # If we have multiple regulators or power sources, we likely have multiple rails
        if len(regulators) >= 2 or (len(regulators) >= 1 and len(power_connectors) >= 1):
            all_power_components = regulators + power_connectors
            
            # Try to identify voltage levels from component values
            voltage_rails = []
            for comp in all_power_components:
                if '3.3' in comp.value:
                    voltage_rails.append('3.3V')
                elif '5' in comp.value or '5.0' in comp.value:
                    voltage_rails.append('5V')
                elif '12' in comp.value:
                    voltage_rails.append('12V')
                elif '1.8' in comp.value:
                    voltage_rails.append('1.8V')
                else:
                    voltage_rails.append('Unknown')
            
            pattern = {
                'type': CircuitPattern.MULTIPLE_VOLTAGE_RAILS.value,
                'components': [comp.reference for comp in all_power_components],
                'description': f"Multiple voltage rails: {', '.join(set(voltage_rails))}",
                'rail_count': len(all_power_components),
                'identified_voltages': list(set(voltage_rails)),
                'routing_priority': 'critical',
                'suggested_trace_width': 0.4,  # Wide for power distribution
                'star_topology_recommended': True,
                'separate_power_planes': True,
                'isolation_required': True
            }
            patterns.append(pattern)
        
        return patterns
    
    def detect_digital_logic_pullup(self, components: List[Component], 
                                   by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Detect digital logic circuits with pull-up resistors"""
        patterns = []
        
        resistors = by_type.get(ComponentType.RESISTOR, [])
        ics = by_type.get(ComponentType.IC, [])
        microcontrollers = by_type.get(ComponentType.MICROCONTROLLER, [])
        switches = by_type.get(ComponentType.SWITCH, [])
        
        # Look for digital logic ICs
        logic_ics = [ic for ic in ics if any(logic_type in ic.value.lower() 
                                           for logic_type in ['74', 'cd4', 'hc', 'hct', 'ls'])]
        
        all_digital = logic_ics + microcontrollers + switches
        
        if not resistors or not all_digital:
            return patterns
        
        # Look for pull-up resistors in digital circuits
        pullup_resistors = []
        for resistor in resistors:
            r_value = self._parse_resistor_value(resistor.value)
            # Pull-up range for digital logic: 1k-47k
            if 1000 <= r_value <= 47000:
                pullup_resistors.append(resistor)
        
        if pullup_resistors and len(all_digital) >= 1:
            pattern = {
                'type': CircuitPattern.DIGITAL_LOGIC_PULLUP.value,
                'components': [comp.reference for comp in all_digital[:2]] + [res.reference for res in pullup_resistors[:2]],
                'description': f"Digital logic with pull-ups: {', '.join([comp.reference for comp in all_digital[:2]])} with {', '.join([res.reference for res in pullup_resistors[:2]])}",
                'digital_component_count': len(all_digital),
                'pullup_resistor_count': len(pullup_resistors),
                'routing_priority': 'medium',
                'suggested_trace_width': 0.1,
                'logic_level_consistency': True,
                'minimize_crosstalk': True
            }
            patterns.append(pattern)
        
        return patterns
    
    def analyze_power_distribution(self, components: List[Component], 
                                  by_type: Dict[ComponentType, List[Component]]) -> List[Dict]:
        """Analyze power distribution requirements"""
        power_domains = []
        
        # Identify power sources
        power_sources = []
        if ComponentType.CONNECTOR in by_type:
            power_sources.extend([comp for comp in by_type[ComponentType.CONNECTOR] 
                                if 'power' in comp.value.lower() or 'battery' in comp.value.lower()])
        
        # Identify power consumers
        power_consumers = []
        if ComponentType.IC in by_type:
            power_consumers.extend(by_type[ComponentType.IC])
        if ComponentType.LED in by_type:
            power_consumers.extend(by_type[ComponentType.LED])
        
        # Create power domain analysis
        if power_sources or power_consumers:
            domain = {
                'name': 'Primary Power Domain',
                'voltage': '3.3V',  # Default assumption
                'sources': [comp.reference for comp in power_sources],
                'consumers': [comp.reference for comp in power_consumers],
                'estimated_current': self.estimate_domain_current(power_consumers),
                'suggested_trace_width': self.suggest_power_trace_width(power_consumers),
                'decoupling_required': len(power_consumers) > 0
            }
            power_domains.append(domain)
        
        return power_domains
    
    def estimate_domain_current(self, consumers: List[Component]) -> float:
        """Estimate current consumption for a power domain"""
        total_current = 0.0
        
        for consumer in consumers:
            if consumer.type == ComponentType.IC:
                total_current += 50.0  # Assume 50mA per IC
            elif consumer.type == ComponentType.LED:
                total_current += 20.0  # Assume 20mA per LED
        
        return total_current
    
    def suggest_power_trace_width(self, consumers: List[Component]) -> float:
        """Suggest power trace width based on current requirements"""
        estimated_current = self.estimate_domain_current(consumers)
        
        # Rule of thumb: 1A per mm of trace width for external layers
        if estimated_current < 100:  # mA
            return 0.2  # mm
        elif estimated_current < 500:
            return 0.4
        else:
            return 0.8
    
    def generate_routing_suggestions(self, components: List[Component], 
                                   positions: List[ComponentPosition],
                                   patterns: List[Dict]) -> List[Dict]:
        """Generate specific routing suggestions"""
        suggestions = []
        
        # Power routing suggestions
        suggestions.append({
            'type': 'power_routing',
            'description': 'Route power nets with wide traces and star topology',
            'priority': 'high',
            'details': [
                'Use at least 0.3mm trace width for power nets',
                'Minimize via count on power paths',
                'Place decoupling capacitors close to IC power pins'
            ]
        })
        
        # Ground routing suggestions
        suggestions.append({
            'type': 'ground_routing',
            'description': 'Create solid ground plane or wide ground traces',
            'priority': 'high',
            'details': [
                'Use ground plane if possible',
                'Keep ground paths short and wide',
                'Create single ground reference point'
            ]
        })
        
        # Signal routing suggestions based on patterns
        for pattern in patterns:
            if pattern['type'] == CircuitPattern.CRYSTAL_OSCILLATOR.value:
                suggestions.append({
                    'type': 'crystal_routing',
                    'description': 'Special care for crystal oscillator routing',
                    'priority': 'critical',
                    'details': [
                        'Keep crystal traces as short as possible',
                        'Use controlled impedance if above 10MHz',
                        'Add ground guard traces around crystal signals',
                        'Avoid routing other signals near crystal'
                    ]
                })
        
        return suggestions
    
    def identify_critical_nets(self, components: List[Component], 
                              patterns: List[Dict]) -> List[Dict]:
        """Identify nets that require special routing attention"""
        critical_nets = []
        
        # Power and ground are always critical
        critical_nets.extend([
            {'name': 'VCC', 'type': 'power', 'priority': 'critical'},
            {'name': 'GND', 'type': 'ground', 'priority': 'critical'}
        ])
        
        # Add critical nets from pattern analysis
        for pattern in patterns:
            if pattern.get('routing_priority') == 'critical':
                critical_nets.append({
                    'name': f"Net_{pattern['components'][0]}",
                    'type': pattern['type'],
                    'priority': 'critical',
                    'components': pattern['components']
                })
        
        return critical_nets
    
    def generate_circuit_warnings(self, components: List[Component], 
                                 patterns: List[Dict]) -> List[str]:
        """Generate warnings about potential circuit issues"""
        warnings = []
        
        # Check for missing decoupling capacitors
        ics = [comp for comp in components if comp.type == ComponentType.IC]
        capacitors = [comp for comp in components if comp.type == ComponentType.CAPACITOR]
        
        if ics and not capacitors:
            warnings.append("Warning: ICs detected but no decoupling capacitors found")
        
        # Check for LEDs without current limiting resistors
        leds = [comp for comp in components if comp.type == ComponentType.LED]
        resistors = [comp for comp in components if comp.type == ComponentType.RESISTOR]
        
        if leds and not resistors:
            warnings.append("Warning: LEDs detected but no current limiting resistors found")
        
        # Check for high-frequency circuits without proper grounding
        crystal_patterns = [p for p in patterns if p['type'] == CircuitPattern.CRYSTAL_OSCILLATOR.value]
        if crystal_patterns and not any('ground' in comp.value.lower() for comp in components):
            warnings.append("Warning: Crystal oscillator detected - ensure proper ground plane")
        
        return warnings

def analyze_circuit_from_bom(components: List[Component], 
                           positions: List[ComponentPosition]) -> Dict:
    """
    Convenience function to analyze circuit from BOM components
    
    Args:
        components: List of Component objects
        positions: List of ComponentPosition objects
        
    Returns:
        Complete circuit analysis dictionary
    """
    analyzer = CircuitAnalyzer()
    return analyzer.analyze_components(components, positions)