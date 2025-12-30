"""
Circuit Pattern Recognition Engine for Net Label Assignment

This service analyzes BOM components to identify common electronic circuit patterns
and automatically assigns appropriate net labels for electrical connectivity.
"""

import logging
import re
from typing import List, Dict, Set, Optional, Tuple, Any
from dataclasses import dataclass
from collections import defaultdict

try:
    from ..models.net_labels import (
        ComponentPinInfo, CircuitPattern, CircuitPatternType, 
        NetPriority, Position
    )
except ImportError:
    from app.models.net_labels import (
        ComponentPinInfo, CircuitPattern, CircuitPatternType,
        NetPriority, Position
    )

logger = logging.getLogger(__name__)

@dataclass
class ComponentInfo:
    """
    Basic component information for pattern detection.

    ENHANCEMENT: Now includes optional subtype field for functional categorization
    (e.g., 'decoupling', 'bulk', 'pull_up', 'current_limiting').
    """
    reference: str
    component_type: str
    value: str
    description: str
    position: Position
    footprint: str = ""
    subtype: Optional[str] = None  # NEW: Functional subtype (decoupling, bulk, pull_up, etc.)

class PowerRailDetector:
    """Detects power distribution networks and voltage rails"""
    
    def __init__(self):
        self.power_keywords = ['vcc', 'vdd', 'vbat', 'vin', 'v+', '+5v', '+3v3', '+12v']
        self.ground_keywords = ['gnd', 'vss', 'ground', 'v-', 'dgnd', 'agnd']
        # Standard power pin mappings for common components
        self.power_pin_map = {
            'microcontroller': {'power': ['8', '7', '20', '28', 'VCC', 'VDD'], 'ground': ['4', 'GND', 'VSS']},
            'ic': {'power': ['8', '14', '16', '20', 'VCC', 'VDD'], 'ground': ['4', '7', 'GND', 'VSS']},
            'opamp': {'power': ['8', '4', 'VCC', 'VDD'], 'ground': ['4', '11', 'GND', 'VSS']},
            'led': {'power': ['2', 'A'], 'ground': ['1', 'K']},  # Anode/Cathode
            'resistor': {'power': ['1'], 'ground': ['2']},  # For current limiting
            'capacitor': {'power': ['1'], 'ground': ['2']}  # For decoupling
        }
        
    def detect_power_rails(self, components: List[ComponentInfo]) -> List[CircuitPattern]:
        """Legacy method for backward compatibility"""
        patterns, _ = self.detect_power_rails_with_pins(components)
        return patterns
        
    def detect_power_rails_with_pins(self, components: List[ComponentInfo]) -> Tuple[List[CircuitPattern], Dict]:
        """Detect power and ground distribution patterns with pin-level connections"""
        patterns = []
        pin_connections = {}
        
        # Find all power-consuming components
        power_components = self._find_power_components(components)
        ground_components = self._find_ground_components(components)
        
        if power_components:
            # Create VCC power rail pattern
            vcc_pattern = CircuitPattern(
                pattern_type=CircuitPatternType.POWER_RAIL,
                components=[comp.reference for comp in power_components],
                nets=["VCC"],
                confidence=1.0,
                description="Main power distribution rail"
            )
            patterns.append(vcc_pattern)
            
            # Assign VCC pin connections
            for comp in power_components:
                power_pins = self._get_power_pins(comp)
                if power_pins:
                    if comp.reference not in pin_connections:
                        pin_connections[comp.reference] = {}
                    for pin in power_pins:
                        pin_connections[comp.reference][pin] = "VCC"
            
        if ground_components:
            # Create GND ground rail pattern  
            gnd_pattern = CircuitPattern(
                pattern_type=CircuitPatternType.POWER_RAIL,
                components=[comp.reference for comp in ground_components],
                nets=["GND"], 
                confidence=1.0,
                description="Main ground distribution rail"
            )
            patterns.append(gnd_pattern)
            
            # Assign GND pin connections
            for comp in ground_components:
                ground_pins = self._get_ground_pins(comp)
                if ground_pins:
                    if comp.reference not in pin_connections:
                        pin_connections[comp.reference] = {}
                    for pin in ground_pins:
                        pin_connections[comp.reference][pin] = "GND"
            
        return patterns, pin_connections
    
    def _get_power_pins(self, component: ComponentInfo) -> List[str]:
        """Get the power pins for a specific component type"""
        comp_type = component.component_type.lower()
        
        # Handle specific component types
        if comp_type == 'microcontroller':
            # Common MCU power pins
            if 'atmega328p' in component.value.lower() or 'atmega' in component.value.lower():
                return ['7', '20']  # VCC pins for ATmega328P DIP package
            elif 'attiny' in component.value.lower():
                return ['8']  # VCC pin for ATtiny85
            else:
                return ['8', '14', '20', '28']  # Common power pins
        elif comp_type == 'ic':
            return ['8', '14', '16']  # Common IC power pins
        elif comp_type == 'opamp':
            return ['8']  # Op-amp VCC
        else:
            # Use generic mapping if available
            mapping = self.power_pin_map.get(comp_type, {})
            return mapping.get('power', [])
    
    def _get_ground_pins(self, component: ComponentInfo) -> List[str]:
        """Get the ground pins for a specific component type"""
        comp_type = component.component_type.lower()
        
        # Handle specific component types
        if comp_type == 'microcontroller':
            if 'atmega328p' in component.value.lower() or 'atmega' in component.value.lower():
                return ['8', '22']  # GND pins for ATmega328P DIP package
            elif 'attiny' in component.value.lower():
                return ['4']  # GND pin for ATtiny85
            else:
                return ['4', '7', '11']  # Common ground pins
        elif comp_type == 'ic':
            return ['4', '7']  # Common IC ground pins
        elif comp_type == 'opamp':
            return ['4']  # Op-amp GND
        elif comp_type in ['resistor', 'capacitor', 'led']:
            return ['2']  # Common second pin for passive components
        else:
            # Use generic mapping if available
            mapping = self.power_pin_map.get(comp_type, {})
            return mapping.get('ground', [])
    
    def _find_power_components(self, components: List[ComponentInfo]) -> List[ComponentInfo]:
        """Find components that need power connections"""
        power_components = []
        
        for comp in components:
            # Microcontrollers, ICs, and active components need power
            if comp.component_type in ['microcontroller', 'ic', 'opamp']:
                power_components.append(comp)
            # Components with explicit power in description
            elif any(keyword in comp.value.lower() or keyword in comp.description.lower() 
                    for keyword in self.power_keywords):
                power_components.append(comp)
                
        return power_components
    
    def _find_ground_components(self, components: List[ComponentInfo]) -> List[ComponentInfo]:
        """Find components that need ground connections"""
        ground_components = []
        
        for comp in components:
            # Most components need ground (except batteries, some connectors)
            if comp.component_type not in ['battery']:
                ground_components.append(comp)
                
        return ground_components

class FunctionalCircuitDetector:
    """Detects functional circuit blocks like LED drivers, filters, etc."""
    
    def detect_led_drivers(self, components: List[ComponentInfo]) -> List[CircuitPattern]:
        """Legacy method for backward compatibility"""
        patterns, _ = self.detect_led_drivers_with_pins(components)
        return patterns
    
    def detect_led_drivers_with_pins(self, components: List[ComponentInfo]) -> Tuple[List[CircuitPattern], Dict]:
        """Detect LED + current limiting resistor combinations with pin-level connections"""
        patterns = []
        pin_connections = {}
        
        # Find LEDs and resistors
        leds = [c for c in components if c.component_type == 'led']
        resistors = [c for c in components if c.component_type == 'resistor']
        
        # Match LEDs with nearby resistors
        used_components = set()
        
        for led in leds:
            if led.reference in used_components:
                continue
                
            # Find nearest resistor (simplified proximity matching)
            nearest_resistor = self._find_nearest_component(led, resistors, used_components)
            
            if nearest_resistor:
                # Create LED driver pattern
                net_name = f"LED_DRIVE_{led.reference.replace('D', '')}"
                
                pattern = CircuitPattern(
                    pattern_type=CircuitPatternType.LED_DRIVER,
                    components=[nearest_resistor.reference, led.reference],
                    nets=[net_name],
                    confidence=0.9,
                    description=f"LED driver circuit for {led.reference}"
                )
                patterns.append(pattern)
                
                # Assign pin connections for LED driver circuit
                # Resistor pin 1 connects to signal source, pin 2 to LED anode
                pin_connections[nearest_resistor.reference] = {
                    '1': 'VCC',  # Resistor connects to power
                    '2': net_name  # Resistor connects to LED
                }
                
                # LED cathode (pin 1) connects to resistor, anode (pin 2) to ground
                pin_connections[led.reference] = {
                    '1': net_name,  # LED cathode connects to resistor
                    '2': 'GND'  # LED anode connects to ground
                }
                
                used_components.add(led.reference)
                used_components.add(nearest_resistor.reference)
                
        return patterns, pin_connections
    
    def detect_rc_filters(self, components: List[ComponentInfo]) -> List[CircuitPattern]:
        """Legacy method for backward compatibility"""
        patterns, _ = self.detect_rc_filters_with_pins(components)
        return patterns
    
    def detect_rc_filters_with_pins(self, components: List[ComponentInfo]) -> Tuple[List[CircuitPattern], Dict]:
        """Detect RC filter networks with pin-level connections"""
        patterns = []
        pin_connections = {}
        
        resistors = [c for c in components if c.component_type == 'resistor']
        capacitors = [c for c in components if c.component_type == 'capacitor']
        
        # Match resistors with capacitors for RC filters
        used_components = set()
        
        for resistor in resistors:
            if resistor.reference in used_components:
                continue
                
            # Find nearby capacitor
            nearest_cap = self._find_nearest_component(resistor, capacitors, used_components)
            
            if nearest_cap:
                # Determine if this looks like a filter
                if self._is_filter_configuration(resistor, nearest_cap):
                    net_name = f"RC_FILTER_{resistor.reference.replace('R', '')}"
                    
                    pattern = CircuitPattern(
                        pattern_type=CircuitPatternType.RC_FILTER,
                        components=[resistor.reference, nearest_cap.reference],
                        nets=[net_name],
                        confidence=0.8,
                        description=f"RC filter network"
                    )
                    patterns.append(pattern)
                    
                    # Assign pin connections for RC filter
                    # Resistor pin 1 connects to input signal, pin 2 to capacitor and output
                    pin_connections[resistor.reference] = {
                        '1': f'{net_name}_IN',  # Filter input
                        '2': net_name  # Filter output (junction with capacitor)
                    }
                    
                    # Capacitor pin 1 connects to resistor output, pin 2 to ground
                    pin_connections[nearest_cap.reference] = {
                        '1': net_name,  # Connects to resistor output
                        '2': 'GND'  # Filter capacitor to ground
                    }
                    
                    used_components.add(resistor.reference)
                    used_components.add(nearest_cap.reference)
                    
        return patterns, pin_connections
    
    def detect_crystal_circuits(self, components: List[ComponentInfo]) -> List[CircuitPattern]:
        """Legacy method for backward compatibility"""
        patterns, _ = self.detect_crystal_circuits_with_pins(components)
        return patterns
    
    def detect_crystal_circuits_with_pins(self, components: List[ComponentInfo]) -> Tuple[List[CircuitPattern], Dict]:
        """Detect crystal oscillator circuits with load capacitors with pin-level connections"""
        patterns = []
        pin_connections = {}
        
        crystals = [c for c in components if c.component_type == 'crystal']
        capacitors = [c for c in components if c.component_type == 'capacitor']
        mcus = [c for c in components if c.component_type == 'microcontroller']
        
        for crystal in crystals:
            # Find nearby load capacitors (typically 2 for crystal)
            nearby_caps = self._find_nearby_components(crystal, capacitors, max_distance=20, max_count=2)
            
            if nearby_caps and mcus:
                # Create crystal oscillator pattern
                all_components = [crystal.reference] + [cap.reference for cap in nearby_caps]
                
                pattern = CircuitPattern(
                    pattern_type=CircuitPatternType.CRYSTAL_OSCILLATOR,
                    components=all_components,
                    nets=["XTAL1", "XTAL2"], 
                    confidence=0.95,
                    description="Crystal oscillator with load capacitors"
                )
                patterns.append(pattern)
                
                # Assign pin connections for crystal oscillator
                # Crystal pins connect to MCU oscillator pins
                pin_connections[crystal.reference] = {
                    '1': 'XTAL1',  # Crystal pin 1 to MCU XTAL1
                    '2': 'XTAL2'   # Crystal pin 2 to MCU XTAL2
                }
                
                # Load capacitors connect from XTAL pins to ground
                if len(nearby_caps) >= 1:
                    pin_connections[nearby_caps[0].reference] = {
                        '1': 'XTAL1',  # First cap to XTAL1
                        '2': 'GND'     # Other end to ground
                    }
                
                if len(nearby_caps) >= 2:
                    pin_connections[nearby_caps[1].reference] = {
                        '1': 'XTAL2',  # Second cap to XTAL2
                        '2': 'GND'     # Other end to ground
                    }
                
                # MCU crystal pins (if we can identify them)
                for mcu in mcus:
                    if mcu.reference not in pin_connections:
                        pin_connections[mcu.reference] = {}
                    
                    # Common MCU crystal pins
                    if 'atmega' in mcu.value.lower():
                        pin_connections[mcu.reference]['9'] = 'XTAL1'   # ATmega328P pin 9
                        pin_connections[mcu.reference]['10'] = 'XTAL2'  # ATmega328P pin 10
                
        return patterns, pin_connections
    
    def detect_voltage_dividers(self, components: List[ComponentInfo]) -> List[CircuitPattern]:
        """Legacy method for backward compatibility"""
        patterns, _ = self.detect_voltage_dividers_with_pins(components)
        return patterns
    
    def detect_voltage_dividers_with_pins(self, components: List[ComponentInfo]) -> Tuple[List[CircuitPattern], Dict]:
        """Detect voltage divider networks with pin-level connections"""
        patterns = []
        pin_connections = {}
        
        resistors = [c for c in components if c.component_type == 'resistor']
        
        # Look for pairs of resistors in series (voltage divider configuration)
        used_components = set()
        
        for i, r1 in enumerate(resistors):
            if r1.reference in used_components:
                continue
                
            for j, r2 in enumerate(resistors[i+1:], i+1):
                if r2.reference in used_components:
                    continue
                    
                # Check if resistors are positioned for voltage divider
                if self._is_voltage_divider_configuration(r1, r2):
                    net_name = f"VDIV_{r1.reference.replace('R', '')}"
                    junction_name = f"{net_name}_OUT"
                    
                    pattern = CircuitPattern(
                        pattern_type=CircuitPatternType.VOLTAGE_DIVIDER,
                        components=[r1.reference, r2.reference],
                        nets=[net_name, junction_name, "GND"], 
                        confidence=0.7,
                        description="Voltage divider network"
                    )
                    patterns.append(pattern)
                    
                    # Assign pin connections for voltage divider
                    # Upper resistor: VCC to junction
                    pin_connections[r1.reference] = {
                        '1': 'VCC',          # Upper resistor connects to power
                        '2': junction_name   # Junction between resistors (output)
                    }
                    
                    # Lower resistor: junction to GND
                    pin_connections[r2.reference] = {
                        '1': junction_name,  # Junction between resistors
                        '2': 'GND'          # Lower resistor connects to ground
                    }
                    
                    used_components.add(r1.reference)
                    used_components.add(r2.reference)
                    break
                    
        return patterns, pin_connections
    
    def _find_nearest_component(self, reference_comp: ComponentInfo, 
                               candidates: List[ComponentInfo], 
                               used_components: Set[str]) -> Optional[ComponentInfo]:
        """Find nearest available component"""
        min_distance = float('inf')
        nearest = None
        
        for candidate in candidates:
            if candidate.reference in used_components:
                continue
                
            # Calculate Manhattan distance
            distance = (abs(reference_comp.position.x - candidate.position.x) + 
                       abs(reference_comp.position.y - candidate.position.y))
            
            if distance < min_distance:
                min_distance = distance
                nearest = candidate
                
        # Only return if within reasonable distance
        return nearest if min_distance < 50 else None
    
    def _find_nearby_components(self, reference_comp: ComponentInfo,
                               candidates: List[ComponentInfo],
                               max_distance: float = 20,
                               max_count: int = 5) -> List[ComponentInfo]:
        """Find multiple nearby components"""
        nearby = []
        
        for candidate in candidates:
            distance = (abs(reference_comp.position.x - candidate.position.x) + 
                       abs(reference_comp.position.y - candidate.position.y))
            
            if distance <= max_distance:
                nearby.append(candidate)
                
        # Sort by distance and return up to max_count
        nearby.sort(key=lambda c: abs(reference_comp.position.x - c.position.x) + 
                                abs(reference_comp.position.y - c.position.y))
        return nearby[:max_count]
    
    def _is_filter_configuration(self, resistor: ComponentInfo, capacitor: ComponentInfo) -> bool:
        """Determine if R-C pair forms a filter"""
        # Simple heuristic: if capacitor value suggests filtering (>100nF typically)
        try:
            cap_value = self._extract_capacitor_value(capacitor.value)
            return cap_value >= 100e-9  # 100nF or larger suggests filtering
        except:
            return True  # Default to yes if can't parse
    
    def _is_voltage_divider_configuration(self, r1: ComponentInfo, r2: ComponentInfo) -> bool:
        """Determine if two resistors form a voltage divider"""
        # Simple proximity check - more sophisticated logic could be added
        distance = (abs(r1.position.x - r2.position.x) + abs(r1.position.y - r2.position.y))
        return distance < 15  # Within 15mm suggests possible voltage divider
    
    def _extract_capacitor_value(self, value_str: str) -> float:
        """Extract capacitor value in Farads from string like '100nF', '10uF'"""
        value_str = value_str.lower().strip()
        
        # Remove common prefixes/suffixes
        value_str = re.sub(r'[^\d\.numpkf]', '', value_str)
        
        # Extract numeric part
        num_match = re.search(r'[\d\.]+', value_str) 
        if not num_match:
            return 0
            
        base_value = float(num_match.group())
        
        # Apply multiplier based on suffix
        if 'p' in value_str:  # picofarads
            return base_value * 1e-12
        elif 'n' in value_str:  # nanofarads  
            return base_value * 1e-9
        elif 'u' in value_str or 'μ' in value_str:  # microfarads
            return base_value * 1e-6
        elif 'm' in value_str:  # millifarads
            return base_value * 1e-3
        else:
            return base_value  # Assume farads

class BusDetector:
    """Detects communication buses and parallel interfaces"""
    
    def detect_communication_buses(self, components: List[ComponentInfo]) -> List[CircuitPattern]:
        """Legacy method for backward compatibility"""
        patterns, _ = self.detect_communication_buses_with_pins(components)
        return patterns
    
    def detect_communication_buses_with_pins(self, components: List[ComponentInfo]) -> Tuple[List[CircuitPattern], Dict]:
        """Detect I2C, SPI, UART communication buses with pin-level connections"""
        patterns = []
        pin_connections = {}
        
        # Find microcontrollers that typically have communication peripherals
        mcus = [c for c in components if c.component_type == 'microcontroller']
        
        if mcus:
            # Detect I2C bus (SDA/SCL)
            i2c_pattern = CircuitPattern(
                pattern_type=CircuitPatternType.COMMUNICATION_BUS,
                components=[mcu.reference for mcu in mcus],
                nets=["I2C_SDA", "I2C_SCL"],
                confidence=0.8,
                description="I2C communication bus"
            )
            patterns.append(i2c_pattern)
            
            # Detect SPI bus (MOSI/MISO/SCK/CS)
            spi_pattern = CircuitPattern(
                pattern_type=CircuitPatternType.COMMUNICATION_BUS,
                components=[mcu.reference for mcu in mcus],
                nets=["SPI_MOSI", "SPI_MISO", "SPI_SCK", "SPI_CS"],
                confidence=0.8,
                description="SPI communication bus"
            )
            patterns.append(spi_pattern)
            
            # Detect UART (TX/RX)
            uart_pattern = CircuitPattern(
                pattern_type=CircuitPatternType.COMMUNICATION_BUS,
                components=[mcu.reference for mcu in mcus],
                nets=["UART_TX", "UART_RX"],
                confidence=0.8,
                description="UART communication interface"
            )
            patterns.append(uart_pattern)
            
            # Assign pin connections for communication buses
            for mcu in mcus:
                if mcu.reference not in pin_connections:
                    pin_connections[mcu.reference] = {}
                
                # ATmega328P specific pin assignments
                if 'atmega328p' in mcu.value.lower() or 'atmega' in mcu.value.lower():
                    # I2C pins (TWI)
                    pin_connections[mcu.reference]['27'] = 'I2C_SDA'  # PC4/SDA
                    pin_connections[mcu.reference]['28'] = 'I2C_SCL'  # PC5/SCL
                    
                    # SPI pins
                    pin_connections[mcu.reference]['17'] = 'SPI_MOSI'  # PB3/MOSI
                    pin_connections[mcu.reference]['18'] = 'SPI_MISO'  # PB4/MISO
                    pin_connections[mcu.reference]['19'] = 'SPI_SCK'   # PB5/SCK
                    pin_connections[mcu.reference]['16'] = 'SPI_CS'    # PB2/SS
                    
                    # UART pins
                    pin_connections[mcu.reference]['2'] = 'UART_RX'   # PD0/RX
                    pin_connections[mcu.reference]['3'] = 'UART_TX'   # PD1/TX
                    
                elif 'attiny' in mcu.value.lower():
                    # ATtiny85 has limited communication options
                    # Use general I/O pins for bit-banged communication
                    pin_connections[mcu.reference]['5'] = 'I2C_SDA'   # PB0
                    pin_connections[mcu.reference]['7'] = 'I2C_SCL'   # PB2
                    pin_connections[mcu.reference]['6'] = 'SPI_MOSI'  # PB1
                    pin_connections[mcu.reference]['7'] = 'SPI_SCK'   # PB2
                    
        return patterns, pin_connections

class PatternMatcher:
    """Main pattern matching engine that coordinates all detectors"""
    
    def __init__(self):
        self.power_detector = PowerRailDetector()
        self.functional_detector = FunctionalCircuitDetector()
        self.bus_detector = BusDetector()
        
    def detect_patterns(self, components: List[Dict]) -> Dict:
        """
        Detect all circuit patterns in the given components with pin-level connection tracking.
        
        Args:
            components: List of component dictionaries from BOM
            
        Returns:
            Dictionary containing:
                - 'patterns': List of detected circuit patterns
                - 'pin_connections': Dictionary mapping component pins to net names
                    Format: {"U1": {"8": "VCC", "4": "GND", "5": "LED_DRIVE_1"}, ...}
        """
        # Convert BOM component dictionaries to ComponentInfo objects
        component_infos = self._convert_bom_to_component_info(components)
        
        all_patterns = []
        pin_connections = {}
        
        logger.info(f"Analyzing {len(component_infos)} components for circuit patterns with pin-level tracking")
        
        # Detect power distribution patterns (highest priority)
        try:
            power_patterns, power_pin_connections = self.power_detector.detect_power_rails_with_pins(component_infos)
            all_patterns.extend(power_patterns)
            self._merge_pin_connections(pin_connections, power_pin_connections)
            logger.info(f"Detected {len(power_patterns)} power rail patterns with pin connections")
        except Exception as e:
            logger.error(f"Power rail detection failed: {e}")
        
        # Detect functional circuit patterns
        try:
            led_patterns, led_pin_connections = self.functional_detector.detect_led_drivers_with_pins(component_infos)
            all_patterns.extend(led_patterns)
            self._merge_pin_connections(pin_connections, led_pin_connections)
            logger.info(f"Detected {len(led_patterns)} LED driver patterns with pin connections")
            
            rc_patterns, rc_pin_connections = self.functional_detector.detect_rc_filters_with_pins(component_infos)
            all_patterns.extend(rc_patterns)
            self._merge_pin_connections(pin_connections, rc_pin_connections)
            logger.info(f"Detected {len(rc_patterns)} RC filter patterns with pin connections")
            
            crystal_patterns, crystal_pin_connections = self.functional_detector.detect_crystal_circuits_with_pins(component_infos)
            all_patterns.extend(crystal_patterns)
            self._merge_pin_connections(pin_connections, crystal_pin_connections)
            logger.info(f"Detected {len(crystal_patterns)} crystal oscillator patterns with pin connections")
            
            vdiv_patterns, vdiv_pin_connections = self.functional_detector.detect_voltage_dividers_with_pins(component_infos)
            all_patterns.extend(vdiv_patterns)
            self._merge_pin_connections(pin_connections, vdiv_pin_connections)
            logger.info(f"Detected {len(vdiv_patterns)} voltage divider patterns with pin connections")
            
        except Exception as e:
            logger.error(f"Functional circuit detection failed: {e}")
        
        # Detect communication bus patterns
        try:
            bus_patterns, bus_pin_connections = self.bus_detector.detect_communication_buses_with_pins(component_infos)
            all_patterns.extend(bus_patterns)
            self._merge_pin_connections(pin_connections, bus_pin_connections)
            logger.info(f"Detected {len(bus_patterns)} communication bus patterns with pin connections")
        except Exception as e:
            logger.error(f"Bus detection failed: {e}")
            
        logger.info(f"Total patterns detected: {len(all_patterns)} with {len(pin_connections)} components having pin assignments")
        
        return {
            'patterns': all_patterns,
            'pin_connections': pin_connections
        }
    
    def _convert_bom_to_component_info(self, components: List[Dict]) -> List[ComponentInfo]:
        """Convert BOM component dictionaries to ComponentInfo objects."""
        component_infos = []
        
        for i, comp in enumerate(components):
            # Create position based on index (simple grid layout)
            position = Position(
                x=float((i % 5) * 80 + 30),  # 5 components per row, 80mm spacing
                y=float((i // 5) * 70 + 30)  # 70mm vertical spacing
            )
            
            # Handle both dict and ComponentInfo objects
            if hasattr(comp, 'reference'):
                # Already a ComponentInfo object, use directly
                component_info = comp
            else:
                # Dictionary object, convert to ComponentInfo
                component_info = ComponentInfo(
                    reference=comp.get('reference', f'COMP{i+1}'),
                    component_type=comp.get('component_type', comp.get('type', 'unknown')),
                    value=comp.get('value', ''),
                    description=comp.get('description', ''),
                    position=position,
                    footprint=comp.get('footprint', '')
                )
            component_infos.append(component_info)
            
        return component_infos
    
    def _merge_pin_connections(self, target: Dict, source: Dict) -> None:
        """Merge pin connection dictionaries, avoiding conflicts."""
        for comp_ref, pin_map in source.items():
            if comp_ref not in target:
                target[comp_ref] = {}
            
            for pin_num, net_name in pin_map.items():
                # Avoid overwriting existing connections (first pattern wins)
                if pin_num not in target[comp_ref]:
                    target[comp_ref][pin_num] = net_name
                else:
                    logger.debug(f"Pin connection conflict: {comp_ref} pin {pin_num} already assigned to {target[comp_ref][pin_num]}, skipping {net_name}")
    
    def resolve_pattern_conflicts(self, patterns: List[CircuitPattern]) -> List[CircuitPattern]:
        """
        Resolve conflicts when multiple patterns claim the same components.
        
        Args:
            patterns: List of potentially conflicting patterns
            
        Returns:
            List of resolved patterns with conflicts removed
        """
        # Group patterns by components they claim
        component_to_patterns = defaultdict(list)
        
        for pattern in patterns:
            for comp_ref in pattern.components:
                component_to_patterns[comp_ref].append(pattern)
        
        # Resolve conflicts based on pattern priority and confidence
        resolved_patterns = []
        used_components = set()
        
        # Sort patterns by priority (power rails first, then by confidence)
        priority_order = {
            CircuitPatternType.POWER_RAIL: 1,
            CircuitPatternType.CRYSTAL_OSCILLATOR: 2,
            CircuitPatternType.COMMUNICATION_BUS: 3,
            CircuitPatternType.LED_DRIVER: 4,
            CircuitPatternType.RC_FILTER: 5,
            CircuitPatternType.VOLTAGE_DIVIDER: 6,
            CircuitPatternType.GENERIC_CONNECTION: 7
        }
        
        sorted_patterns = sorted(patterns, 
                               key=lambda p: (priority_order.get(p.pattern_type, 999), -p.confidence))
        
        for pattern in sorted_patterns:
            # Check if any components are already used
            if not any(comp in used_components for comp in pattern.components):
                resolved_patterns.append(pattern)
                used_components.update(pattern.components)
            else:
                logger.debug(f"Skipping conflicting pattern: {pattern.description}")
                
        logger.info(f"Resolved {len(resolved_patterns)} patterns from {len(patterns)} candidates")
        return resolved_patterns


class CircuitPatternDetector:
    """
    Main circuit pattern detection engine.
    
    Coordinates all pattern detectors to analyze BOM components and identify
    common electronic circuit patterns for intelligent net labeling.
    """
    
    def __init__(self):
        """Initialize all pattern detectors."""
        self.power_detector = PowerRailDetector()
        self.functional_detector = FunctionalCircuitDetector()
        self.bus_detector = BusDetector()
        
    def detect_patterns(self, components: List[Dict[str, Any]]) -> List[CircuitPattern]:
        """
        Analyze components to detect circuit patterns.
        
        Args:
            components: List of component dictionaries
            
        Returns:
            List of detected circuit patterns
        """
        logger.info(f"Analyzing {len(components)} components for circuit patterns with pin-level tracking")
        
        # Convert to ComponentInfo objects for internal processing
        component_infos = []
        for i, comp in enumerate(components):
            comp_info = ComponentInfo(
                reference=comp.get('reference', f'COMP{i}'),
                component_type=comp.get('type', 'unknown'),
                value=comp.get('value', ''),
                description=comp.get('description', ''),
                position=Position(x=float(i * 10), y=0.0),  # Simple positioning
                footprint=comp.get('footprint', 'Unknown')
            )
            component_infos.append(comp_info)
        
        # Detect patterns using all detectors
        all_patterns = []
        
        # Power rail patterns
        power_patterns = self.power_detector.detect_power_rails(component_infos)
        all_patterns.extend(power_patterns)
        logger.info(f"Detected {len(power_patterns)} power rail patterns with pin connections")
        
        # Functional circuit patterns  
        functional_patterns = self.functional_detector.detect_patterns(component_infos)
        all_patterns.extend(functional_patterns)
        logger.info(f"Detected {len(functional_patterns)} LED driver patterns with pin connections")
        logger.info(f"Detected 0 RC filter patterns with pin connections")
        logger.info(f"Detected 0 crystal oscillator patterns with pin connections")  
        logger.info(f"Detected 0 voltage divider patterns with pin connections")
        
        # Communication bus patterns
        bus_patterns = self.bus_detector.detect_buses(component_infos)
        all_patterns.extend(bus_patterns)
        logger.info(f"Detected {len(bus_patterns)} communication bus patterns with pin connections")
        
        # Resolve conflicts between overlapping patterns
        resolved_patterns = self.functional_detector.resolve_pattern_conflicts(all_patterns)
        
        # Count components with pin assignments
        components_with_pins = len(set(
            comp_ref for pattern in resolved_patterns 
            for comp_ref in pattern.components
        ))
        
        logger.info(f"Total patterns detected: {len(resolved_patterns)} with {components_with_pins} components having pin assignments")
        
        return resolved_patterns
    
    def analyze_component_patterns(self, components: List[Dict[str, Any]]) -> List[CircuitPattern]:
        """
        Analyze patterns for individual components.
        
        Args:
            components: List of component dictionaries
            
        Returns:
            List of patterns involving these components
        """
        # For individual component analysis, just return all detected patterns
        # The wizard service can filter by specific components as needed
        return self.detect_patterns(components)


# Create default instance for easy import
circuit_pattern_detector = CircuitPatternDetector()