"""
Net Label Assignment Engine for KiCad Schematic Generation

This service generates intelligent net labels for schematic connectivity,
replacing physical wire routing with clean, professional label-based connections.
"""

import logging
import re
from typing import List, Dict, Set, Optional, Tuple, Any
from collections import defaultdict, Counter

try:
    from ..models.net_labels import (
        NetLabel, NetAssignmentRule, LabelPositionCalculator, 
        ComponentPinInfo, CircuitPattern, CircuitPatternType,
        NetPriority, LabelOrientation, Position, LabelAssignmentResult
    )
    from ..services.circuit_pattern_detector import (
        PatternMatcher, ComponentInfo
    )
except ImportError:
    from app.models.net_labels import (
        NetLabel, NetAssignmentRule, LabelPositionCalculator,
        ComponentPinInfo, CircuitPattern, CircuitPatternType, 
        NetPriority, LabelOrientation, Position, LabelAssignmentResult
    )
    from app.services.circuit_pattern_detector import (
        PatternMatcher, ComponentInfo
    )

logger = logging.getLogger(__name__)

class LabelNameGenerator:
    """Generates meaningful, unique net names following standard conventions"""
    
    def __init__(self):
        self.used_names = set()
        self.name_counters = defaultdict(int)
        
        # Standard net name patterns
        self.power_names = {
            'vcc': 'VCC', 'vdd': 'VDD', 'v+': 'VCC', '+5v': '5V', '5v': '5V',
            '+3v3': '+3V3', '3v3': '+3V3', '+12v': '+12V', '12v': '+12V', 
            'vbat': 'VBAT', 'power_in': 'POWER_IN', 'vin': 'POWER_IN'
        }
        self.ground_names = {
            'gnd': 'GND', 'vss': 'VSS', 'ground': 'GND', 'dgnd': 'DGND', 
            'agnd': 'AGND', 'v-': 'GND'
        }
    
    def generate_power_net_name(self, voltage_level: Optional[str] = None) -> str:
        """Generate standardized power net name"""
        if voltage_level:
            voltage = voltage_level.lower().strip()
            if voltage in self.power_names:
                name = self.power_names[voltage]
            elif 'v' in voltage and any(c.isdigit() for c in voltage):
                # Extract voltage like "3.3V" -> "+3V3"
                clean_voltage = re.sub(r'[^\d\.]', '', voltage)
                name = f"+{clean_voltage.replace('.', 'V')}"
            else:
                name = "VCC"
        else:
            name = "VCC"
            
        return self._ensure_unique_name(name)
    
    def generate_ground_net_name(self, ground_type: Optional[str] = None) -> str:
        """Generate standardized ground net name"""
        if ground_type:
            gnd_type = ground_type.lower().strip()
            if gnd_type in self.ground_names:
                name = self.ground_names[gnd_type]
            else:
                name = "GND"
        else:
            name = "GND"
            
        return self._ensure_unique_name(name)
    
    def generate_signal_net_name(self, pattern_type: CircuitPatternType, 
                                components: List[str],
                                base_name: Optional[str] = None) -> str:
        """Generate meaningful signal net name based on pattern"""
        
        if base_name:
            name = base_name
        else:
            # Generate name based on pattern type
            name_patterns = {
                CircuitPatternType.LED_DRIVER: lambda: f"LED_DRIVE_{self._extract_number(components[0])}",
                CircuitPatternType.RC_FILTER: lambda: f"RC_FILT_{self._extract_number(components[0])}",
                CircuitPatternType.CRYSTAL_OSCILLATOR: lambda: "XTAL1",
                CircuitPatternType.VOLTAGE_DIVIDER: lambda: f"VDIV_{self._extract_number(components[0])}",
                CircuitPatternType.COMMUNICATION_BUS: lambda: "BUS_SIG",
                CircuitPatternType.RESET_CIRCUIT: lambda: "RESET",
                CircuitPatternType.GENERIC_CONNECTION: lambda: f"NET_{self._extract_number(components[0])}"
            }
            
            generator = name_patterns.get(pattern_type, 
                                        lambda: f"SIG_{self._extract_number(components[0])}")
            name = generator()
        
        return self._ensure_unique_name(name)
    
    def generate_bus_net_names(self, bus_type: str, bit_count: int) -> List[str]:
        """Generate standardized bus net names"""
        bus_patterns = {
            'i2c': ['I2C_SDA', 'I2C_SCL'],
            'spi': ['SPI_MOSI', 'SPI_MISO', 'SPI_SCK', 'SPI_CS'],
            'isp': ['ISP_MOSI', 'ISP_MISO', 'ISP_SCK'],  # ISP programming
            'uart': ['UART_TX', 'UART_RX'],
            'data': [f"DATA_{i}" for i in range(bit_count)],
            'address': [f"ADDR_{i}" for i in range(bit_count)]
        }
        
        if bus_type.lower() in bus_patterns:
            names = bus_patterns[bus_type.lower()]
        else:
            names = [f"{bus_type.upper()}_{i}" for i in range(bit_count)]
        
        return [self._ensure_unique_name(name) for name in names]
    
    def _extract_number(self, reference: str) -> str:
        """Extract number from component reference like 'R1' -> '1'"""
        match = re.search(r'\d+', reference)
        return match.group() if match else "1"
    
    def _ensure_unique_name(self, base_name: str) -> str:
        """Ensure net name is unique by adding suffix if needed"""
        if base_name not in self.used_names:
            self.used_names.add(base_name)
            return base_name
        
        # Add numeric suffix for uniqueness
        counter = self.name_counters[base_name] + 1
        self.name_counters[base_name] = counter
        
        unique_name = f"{base_name}_{counter}"
        self.used_names.add(unique_name)
        return unique_name
    
    def reset(self):
        """Reset generator state for new schematic"""
        self.used_names.clear()
        self.name_counters.clear()

class PinLabelMapper:
    """Maps component pins to appropriate net labels based on patterns"""
    
    def __init__(self, name_generator: LabelNameGenerator):
        self.name_generator = name_generator
        
        # Standard pin mappings for common components
        self.power_pin_patterns = {
            'vcc': ['vcc', 'vdd', 'v+', 'power', 'pwr'],
            'gnd': ['gnd', 'vss', 'v-', 'ground', 'gnd']
        }
        
        # MCU pin name patterns
        self.mcu_pin_functions = {
            'power': r'(vcc|vdd|avcc|avdd)',
            'ground': r'(gnd|vss|agnd|avss)',
            'crystal': r'(xtal|osc|clk)',
            'reset': r'(reset|rst|mclr)',
            'i2c': r'(sda|scl)',
            'spi': r'(mosi|miso|sck|ss|cs)',
            'uart': r'(tx|rx|txd|rxd)',
            'digital': r'(p[a-z]\d+|gpio\d+|d\d+)',
            'analog': r'(a\d+|adc\d+|an\d+)'
        }
    
    def map_pins_to_labels(self, pin_info: List[ComponentPinInfo], 
                          patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map component pins to net labels based on detected patterns"""
        labels = []
        
        # Create pattern lookup by component
        pattern_by_component = self._create_pattern_lookup(patterns)
        
        # Group pins by component for processing
        pins_by_component = defaultdict(list)
        for pin in pin_info:
            pins_by_component[pin.component_ref].append(pin)
        
        for comp_ref, pins in pins_by_component.items():
            comp_patterns = pattern_by_component.get(comp_ref, [])
            comp_labels = self._map_component_pins(pins, comp_patterns)
            labels.extend(comp_labels)
        
        return labels
    
    def _create_pattern_lookup(self, patterns: List[CircuitPattern]) -> Dict[str, List[CircuitPattern]]:
        """Create lookup of patterns by component reference"""
        lookup = defaultdict(list)
        
        for pattern in patterns:
            for comp_ref in pattern.components:
                lookup[comp_ref].append(pattern)
                
        return lookup
    
    def _map_component_pins(self, pins: List[ComponentPinInfo], 
                           patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map pins for a single component based on its patterns"""
        labels = []
        
        if not pins:
            return labels
            
        comp_ref = pins[0].component_ref
        comp_type = pins[0].component_type
        
        # Handle different component types
        if comp_type == 'microcontroller':
            labels.extend(self._map_mcu_pins(pins, patterns))
        elif comp_type in ['resistor', 'capacitor', 'inductor']:
            labels.extend(self._map_passive_component_pins(pins, patterns))
        elif comp_type == 'led':
            labels.extend(self._map_led_pins(pins, patterns))
        elif comp_type in ['ic', 'opamp']:
            labels.extend(self._map_ic_pins(pins, patterns))
        elif comp_type == 'connector':
            labels.extend(self._map_connector_pins(pins, patterns))
        else:
            # Generic component mapping
            labels.extend(self._map_generic_pins(pins, patterns))
        
        return labels
    
    def _map_mcu_pins(self, pins: List[ComponentPinInfo], 
                     patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map microcontroller pins based on function and patterns"""
        labels = []
        
        for pin in pins:
            pin_name = pin.pin_name.lower()
            net_name = None
            priority = NetPriority.MEDIUM
            pattern_type = CircuitPatternType.GENERIC_CONNECTION
            
            # Determine pin function and assign appropriate net
            if re.search(self.mcu_pin_functions['power'], pin_name):
                net_name = self.name_generator.generate_power_net_name()
                priority = NetPriority.CRITICAL
                pattern_type = CircuitPatternType.POWER_RAIL
                
            elif re.search(self.mcu_pin_functions['ground'], pin_name):
                net_name = self.name_generator.generate_ground_net_name()
                priority = NetPriority.CRITICAL
                pattern_type = CircuitPatternType.POWER_RAIL
                
            elif re.search(self.mcu_pin_functions['crystal'], pin_name):
                # Check if part of crystal pattern
                crystal_pattern = self._find_pattern_by_type(patterns, CircuitPatternType.CRYSTAL_OSCILLATOR)
                if crystal_pattern:
                    net_name = "XTAL1" if "1" in pin_name else "XTAL2"
                else:
                    net_name = f"OSC_{pin.pin_number}"
                priority = NetPriority.HIGH
                pattern_type = CircuitPatternType.CRYSTAL_OSCILLATOR
                
            elif re.search(self.mcu_pin_functions['reset'], pin_name):
                net_name = "RESET"
                priority = NetPriority.HIGH
                pattern_type = CircuitPatternType.RESET_CIRCUIT
                
            elif re.search(self.mcu_pin_functions['i2c'], pin_name):
                net_name = "I2C_SDA" if "sda" in pin_name else "I2C_SCL"
                priority = NetPriority.HIGH
                pattern_type = CircuitPatternType.COMMUNICATION_BUS
                
            elif re.search(self.mcu_pin_functions['spi'], pin_name):
                spi_names = {"mosi": "SPI_MOSI", "miso": "SPI_MISO", 
                            "sck": "SPI_SCK", "ss": "SPI_CS", "cs": "SPI_CS"}
                for key, name in spi_names.items():
                    if key in pin_name:
                        net_name = name
                        break
                if not net_name:
                    net_name = f"SPI_{pin.pin_number}"
                priority = NetPriority.HIGH
                pattern_type = CircuitPatternType.COMMUNICATION_BUS
                
            elif re.search(self.mcu_pin_functions['uart'], pin_name):
                net_name = "UART_TX" if "tx" in pin_name else "UART_RX"
                priority = NetPriority.HIGH
                pattern_type = CircuitPatternType.COMMUNICATION_BUS
                
            else:
                # Digital I/O pin - check patterns for specific assignment
                assigned_pattern = self._find_pin_assignment_in_patterns(pin, patterns)
                if assigned_pattern:
                    net_name = assigned_pattern[0]  # Use first net from pattern
                    pattern_type = assigned_pattern[1]
                else:
                    net_name = f"GPIO_{pin.pin_number}"
                    
            if net_name:
                label = NetLabel(
                    name=net_name,
                    component_ref=pin.component_ref,
                    pin_number=pin.pin_number,
                    position=pin.position,
                    priority=priority,
                    pattern_type=pattern_type
                )
                labels.append(label)
        
        return labels
    
    def _map_passive_component_pins(self, pins: List[ComponentPinInfo],
                                   patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map passive component pins (R, L, C) based on circuit patterns"""
        labels = []
        
        # Find what patterns this component participates in
        comp_patterns = [p for p in patterns if pins[0].component_ref in p.components]
        
        if comp_patterns:
            # Use pattern-specific net names
            pattern = comp_patterns[0]  # Use first (highest priority) pattern
            
            if pattern.pattern_type == CircuitPatternType.LED_DRIVER:
                # LED driver: one end to power/GPIO, other to LED
                net_names = pattern.nets + ["VCC"] if len(pattern.nets) == 1 else pattern.nets
            elif pattern.pattern_type == CircuitPatternType.RC_FILTER:
                # RC filter: input, output, ground
                net_names = pattern.nets + ["GND"] if len(pattern.nets) == 1 else pattern.nets
            elif pattern.pattern_type == CircuitPatternType.VOLTAGE_DIVIDER:
                # Voltage divider: input, output, ground
                net_names = ["VCC"] + pattern.nets
            elif pattern.pattern_type == CircuitPatternType.POWER_RAIL:
                # Power connection
                net_names = pattern.nets
            else:
                net_names = pattern.nets
        else:
            # No specific pattern - use generic names
            comp_ref = pins[0].component_ref
            net_names = [f"NET_{comp_ref}_1", f"NET_{comp_ref}_2"]
        
        # Assign net names to pins
        for i, pin in enumerate(pins):
            if i < len(net_names):
                net_name = net_names[i]
            else:
                net_name = f"NET_{pin.component_ref}_{pin.pin_number}"
            
            # Determine priority based on net name
            if any(power in net_name for power in ['VCC', 'VDD', 'VBAT']):
                priority = NetPriority.CRITICAL
            elif 'GND' in net_name:
                priority = NetPriority.CRITICAL
            else:
                priority = NetPriority.MEDIUM
            
            label = NetLabel(
                name=net_name,
                component_ref=pin.component_ref,
                pin_number=pin.pin_number,
                position=pin.position,
                priority=priority,
                pattern_type=comp_patterns[0].pattern_type if comp_patterns else CircuitPatternType.GENERIC_CONNECTION
            )
            labels.append(label)
        
        return labels
    
    def _map_led_pins(self, pins: List[ComponentPinInfo], 
                     patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map LED pins (anode/cathode)"""
        labels = []
        
        # Find LED driver pattern
        led_pattern = self._find_pattern_by_type(patterns, CircuitPatternType.LED_DRIVER)
        
        for pin in pins:
            if pin.pin_name.lower() in ['a', 'anode', '2']:
                # Anode - connects to current limiting resistor or power
                if led_pattern and led_pattern.nets:
                    net_name = led_pattern.nets[0]  # Use pattern net name
                else:
                    net_name = f"LED_DRIVE_{self.name_generator._extract_number(pin.component_ref)}"
            else:
                # Cathode - typically to ground
                net_name = "GND"
            
            priority = NetPriority.MEDIUM if "GND" not in net_name else NetPriority.CRITICAL
            
            label = NetLabel(
                name=net_name,
                component_ref=pin.component_ref,
                pin_number=pin.pin_number,
                position=pin.position,
                priority=priority,
                pattern_type=CircuitPatternType.LED_DRIVER
            )
            labels.append(label)
        
        return labels
    
    def _map_ic_pins(self, pins: List[ComponentPinInfo],
                    patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map IC pins with power/ground and signal assignments"""
        labels = []
        
        for pin in pins:
            pin_name_lower = pin.pin_name.lower()
            comp_value_lower = pin.component_value.lower()
            
            # Check for voltage regulator (7805, LM7805, etc.)
            is_regulator = any(reg in comp_value_lower for reg in ['7805', '7812', '7824', 'lm78', 'reg'])
            
            # Check for power pins
            if any(power in pin_name_lower for power in ['vcc', 'vdd', 'v+', 'power']):
                net_name = self.name_generator.generate_power_net_name()
                priority = NetPriority.CRITICAL
                pattern_type = CircuitPatternType.POWER_RAIL
            elif any(gnd in pin_name_lower for gnd in ['gnd', 'vss', 'v-', 'ground']):
                net_name = self.name_generator.generate_ground_net_name()
                priority = NetPriority.CRITICAL
                pattern_type = CircuitPatternType.POWER_RAIL
            elif is_regulator:
                # Voltage regulator specific mapping
                if pin.pin_number == '1' or 'in' in pin_name_lower:
                    net_name = "POWER_IN"  # Input voltage
                elif pin.pin_number == '3' or 'out' in pin_name_lower:
                    net_name = "5V"  # 5V output for 7805
                elif pin.pin_number == '2' or 'common' in pin_name_lower:
                    net_name = "GND"  # Ground/common
                else:
                    net_name = f"REG_{pin.component_ref}_{pin.pin_number}"
                priority = NetPriority.CRITICAL
                pattern_type = CircuitPatternType.POWER_RAIL
            else:
                # Signal pin - check patterns
                assigned = self._find_pin_assignment_in_patterns(pin, patterns)
                if assigned:
                    net_name, pattern_type = assigned
                else:
                    net_name = f"IC_{pin.component_ref}_{pin.pin_number}"
                    pattern_type = CircuitPatternType.GENERIC_CONNECTION
                priority = NetPriority.MEDIUM
            
            label = NetLabel(
                name=net_name,
                component_ref=pin.component_ref,
                pin_number=pin.pin_number,
                position=pin.position,
                priority=priority,
                pattern_type=pattern_type
            )
            labels.append(label)
        
        return labels
    
    def _map_generic_pins(self, pins: List[ComponentPinInfo],
                         patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map pins for generic/unknown components"""
        labels = []
        
        for pin in pins:
            # Check if pin is assigned in any pattern
            assigned = self._find_pin_assignment_in_patterns(pin, patterns)
            if assigned:
                net_name, pattern_type = assigned
                priority = NetPriority.MEDIUM
            else:
                net_name = f"NET_{pin.component_ref}_{pin.pin_number}"
                pattern_type = CircuitPatternType.GENERIC_CONNECTION
                priority = NetPriority.LOW
            
            label = NetLabel(
                name=net_name,
                component_ref=pin.component_ref,
                pin_number=pin.pin_number,
                position=pin.position,
                priority=priority,
                pattern_type=pattern_type
            )
            labels.append(label)
        
        return labels
    
    def _map_connector_pins(self, pins: List[ComponentPinInfo],
                           patterns: List[CircuitPattern]) -> List[NetLabel]:
        """Map connector pins based on connector type and function"""
        labels = []
        
        if not pins:
            return labels
            
        comp_ref = pins[0].component_ref
        comp_value_lower = pins[0].component_value.lower()
        
        # Determine connector type from value/description
        is_power_connector = any(power in comp_value_lower for power in 
                               ['power', 'jack', 'barrel', 'dc_jack', 'power_jack'])
        is_isp_connector = any(isp in comp_value_lower for isp in 
                              ['isp', 'icsp', 'prog', 'programming', 'header'])
        
        for pin in pins:
            pin_name_lower = pin.pin_name.lower()
            
            if is_power_connector:
                # Power connector mapping
                if pin.pin_number in ['1', '2'] or 'tip' in pin_name_lower or '+' in pin_name_lower:
                    net_name = "POWER_IN"  # Positive terminal
                    priority = NetPriority.CRITICAL
                elif pin.pin_number in ['2', '3'] or 'sleeve' in pin_name_lower or '-' in pin_name_lower or 'gnd' in pin_name_lower:
                    net_name = "GND"  # Negative/ground terminal
                    priority = NetPriority.CRITICAL
                else:
                    net_name = f"PWR_{comp_ref}_{pin.pin_number}"
                    priority = NetPriority.HIGH
                pattern_type = CircuitPatternType.POWER_RAIL
                
            elif is_isp_connector:
                # ISP programming connector mapping
                pin_mappings = {
                    '1': 'ISP_MISO',  # MISO
                    '2': 'VCC',       # VCC
                    '3': 'ISP_SCK',   # SCK
                    '4': 'ISP_MOSI',  # MOSI
                    '5': 'RESET',     # RESET
                    '6': 'GND'        # GND
                }
                net_name = pin_mappings.get(pin.pin_number, f"ISP_{pin.pin_number}")
                priority = NetPriority.HIGH
                pattern_type = CircuitPatternType.COMMUNICATION_BUS
                
            else:
                # Generic connector
                net_name = f"CONN_{comp_ref}_{pin.pin_number}"
                priority = NetPriority.MEDIUM
                pattern_type = CircuitPatternType.GENERIC_CONNECTION
            
            label = NetLabel(
                name=net_name,
                component_ref=pin.component_ref,
                pin_number=pin.pin_number,
                position=pin.position,
                priority=priority,
                pattern_type=pattern_type
            )
            labels.append(label)
        
        return labels
    
    def _find_pattern_by_type(self, patterns: List[CircuitPattern], 
                             pattern_type: CircuitPatternType) -> Optional[CircuitPattern]:
        """Find first pattern of specified type"""
        for pattern in patterns:
            if pattern.pattern_type == pattern_type:
                return pattern
        return None
    
    def _find_pin_assignment_in_patterns(self, pin: ComponentPinInfo, 
                                        patterns: List[CircuitPattern]) -> Optional[Tuple[str, CircuitPatternType]]:
        """Find net assignment for pin in patterns"""
        for pattern in patterns:
            if pin.component_ref in pattern.components and pattern.nets:
                # Simple assignment - use first net from pattern
                return pattern.nets[0], pattern.pattern_type
        return None

class NetLabelGenerator:
    """Main service for generating net labels from BOM components"""
    
    # Pin offset data for common components (in mm from component center)
    PIN_OFFSETS = {
        "ATtiny85": {
            "1": (15.24, -5.08, "right"),   # ~RESET/PB5
            "2": (15.24, -2.54, "right"),   # XTAL1/PB3
            "3": (15.24, 0, "right"),       # XTAL2/PB4
            "4": (0, -15.24, "down"),       # GND
            "5": (15.24, 5.08, "right"),    # AREF/PB0
            "6": (15.24, 2.54, "right"),    # PB1
            "7": (15.24, 7.62, "right"),    # PB2
            "8": (0, 15.24, "up"),          # VCC
        },
        "ATmega328P": {
            "1": (-7.62, 17.78, "left"),    # PC6/RESET
            "7": (-7.62, 2.54, "left"),     # VCC
            "8": (-7.62, 0, "left"),        # GND
            "20": (7.62, 0, "right"),       # AVCC
            "22": (7.62, -2.54, "right"),   # GND
            "9": (7.62, 12.7, "right"),     # PB6/XTAL1
            "10": (7.62, 10.16, "right"),   # PB7/XTAL2
        },
        "LED": {
            "1": (-3.81, 0, "left"),        # Cathode (K)
            "2": (3.81, 0, "right"),        # Anode (A)
        },
        "R": {  # Resistor
            "1": (0, 3.81, "up"),           # Top pin
            "2": (0, -3.81, "down"),        # Bottom pin
        },
        "C": {  # Capacitor
            "1": (0, 3.81, "up"),           # Top pin
            "2": (0, -3.81, "down"),        # Bottom pin
        },
        "L": {  # Inductor
            "1": (0, 3.81, "up"),           # Top pin
            "2": (0, -3.81, "down"),        # Bottom pin
        },
        "D": {  # Diode
            "1": (-3.81, 0, "left"),        # Cathode
            "2": (3.81, 0, "right"),        # Anode
        },
        "SW": {  # Switch
            "1": (-5.08, 0, "left"),        # Left terminal
            "2": (5.08, 0, "right"),        # Right terminal
        },
        "J": {  # Connector (2-pin)
            "1": (-5.08, 1.27, "left"),     # Pin 1
            "2": (-5.08, -1.27, "left"),    # Pin 2
        },
        "Y": {  # Crystal
            "1": (-3.81, 0, "left"),        # Pin 1
            "2": (3.81, 0, "right"),        # Pin 2
        },
        "BT": {  # Battery
            "1": (0, 5.08, "up"),           # Positive
            "2": (0, -2.54, "down"),        # Negative
        }
    }
    
    def __init__(self):
        self.pattern_matcher = PatternMatcher()
        self.name_generator = LabelNameGenerator()
        self.pin_mapper = PinLabelMapper(self.name_generator)
        self.position_calculator = LabelPositionCalculator()
    
    def calculate_label_position(self, component_pos: Tuple[float, float], 
                                pin_offset: Tuple[float, float],
                                pin_orientation: str) -> Tuple[float, float]:
        """
        Calculate label position adjacent to a component pin.
        
        Args:
            component_pos: (x, y) position of component
            pin_offset: (x, y) offset of pin from component center
            pin_orientation: Direction pin faces (left, right, up, down)
        
        Returns:
            (x, y) position for the net label
        """
        # Calculate actual pin position
        pin_x = component_pos[0] + pin_offset[0]
        pin_y = component_pos[1] + pin_offset[1]
        
        # Offset label based on pin orientation
        label_offset = 5.0  # 5mm offset from pin
        
        if pin_orientation == "left":
            label_x = pin_x - label_offset
            label_y = pin_y
        elif pin_orientation == "right":
            label_x = pin_x + label_offset
            label_y = pin_y
        elif pin_orientation == "up":
            label_x = pin_x
            label_y = pin_y - label_offset
        elif pin_orientation == "down":
            label_x = pin_x
            label_y = pin_y + label_offset
        else:
            # Default to right
            label_x = pin_x + label_offset
            label_y = pin_y
        
        # Snap to KiCad grid (2.54mm increments)
        grid_size = 2.54
        label_x = round(label_x / grid_size) * grid_size
        label_y = round(label_y / grid_size) * grid_size
        
        return (label_x, label_y)
    
    def _get_component_key(self, component_type: str, reference: str) -> str:
        """
        Map component type and reference to PIN_OFFSETS key.
        
        Args:
            component_type: Component type (resistor, led, microcontroller, etc.)
            reference: Component reference (R1, U1, D1, etc.)
            
        Returns:
            Key for PIN_OFFSETS dictionary
        """
        # Map component types to PIN_OFFSETS keys
        type_mapping = {
            'resistor': 'R',
            'capacitor': 'C', 
            'inductor': 'L',
            'led': 'LED',
            'diode': 'D',
            'switch': 'SW',
            'connector': 'J',
            'crystal': 'Y',
            'battery': 'BT',
            'microcontroller': 'ATtiny85',  # Default microcontroller
            'ic': 'R',  # Generic IC fallback to resistor layout
            'opamp': 'R',  # Op-amp fallback to resistor layout
        }
        
        # Check if reference indicates specific component
        if reference.startswith('U') and 'atmega328' in component_type.lower():
            return 'ATmega328P'
        elif reference.startswith('U') and ('attiny85' in component_type.lower() or 
                                            'microcontroller' in component_type.lower()):
            return 'ATtiny85'
        else:
            return type_mapping.get(component_type, 'R')
    
    def generate_labels_from_bom(self, bom_components: List[Dict[str, Any]], 
                                component_positions: Optional[Dict[str, Position]] = None) -> LabelAssignmentResult:
        """
        Generate net labels from BOM component data.
        
        Args:
            bom_components: List of component dictionaries from BOM
            component_positions: Optional component position overrides
            
        Returns:
            LabelAssignmentResult with generated labels and patterns
        """
        result = LabelAssignmentResult()
        
        try:
            # Reset generators for new schematic
            self.name_generator.reset()
            
            # Convert BOM components to ComponentInfo for pattern detection
            component_infos = self._convert_bom_to_component_info(bom_components, component_positions)
            logger.info(f"Processing {len(component_infos)} components for label generation")
            
            # Detect circuit patterns
            patterns = self.pattern_matcher.detect_patterns(component_infos)
            resolved_patterns = self.pattern_matcher.resolve_pattern_conflicts(patterns)
            result.patterns = resolved_patterns
            
            # Generate pin information
            pin_infos = self._generate_pin_info(component_infos)
            
            # Map pins to net labels
            labels = self.pin_mapper.map_pins_to_labels(pin_infos, resolved_patterns)
            
            # Calculate optimal label positions
            positioned_labels = self._calculate_label_positions(labels)
            result.labels = positioned_labels
            
            # Add statistics
            result.add_statistics()
            
            logger.info(f"Generated {len(result.labels)} labels for {len(result.patterns)} patterns")
            
        except Exception as e:
            error_msg = f"Label generation failed: {str(e)}"
            logger.error(error_msg)
            result.errors.append(error_msg)
        
        return result
    
    def _convert_bom_to_component_info(self, bom_components: List[Dict[str, Any]], 
                                      component_positions: Optional[Dict[str, Position]]) -> List[ComponentInfo]:
        """Convert BOM components to ComponentInfo for pattern detection"""
        component_infos = []
        
        for i, comp in enumerate(bom_components):
            try:
                # Handle both dict and ComponentInfo objects
                if hasattr(comp, 'reference'):
                    # ComponentInfo dataclass object
                    reference = getattr(comp, 'reference', f'U{i+1}')
                    component_type = getattr(comp, 'component_type', 'generic')
                    value = getattr(comp, 'value', '')
                    description = getattr(comp, 'description', '')
                    footprint = getattr(comp, 'footprint', '')
                else:
                    # Dictionary object
                    reference = comp.get('reference', f'U{i+1}')
                    component_type = comp.get('component_type', 'generic')
                    value = comp.get('value', '')
                    description = comp.get('description', '')
                    footprint = comp.get('footprint', '')
                
                # Use provided position or generate grid position
                if component_positions and reference in component_positions:
                    position = component_positions[reference]
                else:
                    # Generate grid position matching schematic generator (CRITICAL FIX)
                    row = i // 4  # 4 components per row to match schematic generator
                    col = i % 4
                    position = Position(
                        x=50 + col * 50,  # Start at 50mm, 50mm spacing to match schematic
                        y=50 + row * 50   # Start at 50mm, 50mm spacing to match schematic
                    )
                
                comp_info = ComponentInfo(
                    reference=reference,
                    component_type=component_type,
                    value=value,
                    description=description,
                    position=position,
                    footprint=footprint
                )
                component_infos.append(comp_info)
                
            except Exception as e:
                logger.warning(f"Failed to process component {i}: {e}")
                continue
        
        return component_infos
    
    def _generate_pin_info(self, component_infos: List[ComponentInfo]) -> List[ComponentPinInfo]:
        """Generate pin information for components"""
        pin_infos = []
        
        # Standard pin layouts for common components
        pin_layouts = {
            'resistor': [('1', '~'), ('2', '~')],
            'capacitor': [('1', '~'), ('2', '~')],
            'inductor': [('1', '~'), ('2', '~')],
            'led': [('1', 'K'), ('2', 'A')],  # Cathode, Anode
            'diode': [('1', 'K'), ('2', 'A')],
            'crystal': [('1', '~'), ('2', '~')],
            'switch': [('1', '~'), ('2', '~')],
            'battery': [('1', '+'), ('2', '-')],
            'microcontroller': [
                ('1', 'PB5/RESET'), ('2', 'PB3/XTAL1'), ('3', 'PB4/XTAL2'),
                ('4', 'GND'), ('5', 'PB0/AREF'), ('6', 'PB1'), 
                ('7', 'PB2'), ('8', 'VCC')
            ],
            'ic': [('1', 'IN'), ('2', 'GND'), ('3', 'VCC'), ('4', 'OUT')],
            'opamp': [('1', '-'), ('2', '+'), ('3', 'OUT'), ('4', 'V-'), ('5', 'V+')]
        }
        
        for comp_info in component_infos:
            layout = pin_layouts.get(comp_info.component_type, [('1', '~'), ('2', '~')])
            
            for pin_num, pin_name in layout:
                # Get pin offset and orientation from PIN_OFFSETS data
                component_key = self._get_component_key(comp_info.component_type, comp_info.reference)
                pin_data = self.PIN_OFFSETS.get(component_key, {}).get(pin_num)
                
                if pin_data:
                    # Use precise pin offset data
                    pin_offset_x, pin_offset_y, pin_orientation = pin_data
                else:
                    # Fallback to simple left/right layout
                    pin_offset_x = -2.54 if pin_num == '1' else 2.54
                    pin_offset_y = 0
                    pin_orientation = "left" if pin_num == '1' else "right"
                
                # Calculate actual pin position
                pin_x = comp_info.position.x + pin_offset_x
                pin_y = comp_info.position.y + pin_offset_y
                
                # Calculate label position using new method
                label_pos = self.calculate_label_position(
                    (comp_info.position.x, comp_info.position.y),
                    (pin_offset_x, pin_offset_y),
                    pin_orientation
                )
                
                # Use label position for the pin position (labels will be placed at these coordinates)
                pin_position = Position(x=label_pos[0], y=label_pos[1])
                
                pin_info = ComponentPinInfo(
                    component_ref=comp_info.reference,
                    pin_number=pin_num,
                    pin_name=pin_name,
                    component_type=comp_info.component_type,
                    component_value=comp_info.value,
                    position=pin_position
                )
                pin_infos.append(pin_info)
        
        return pin_infos
    
    def _calculate_label_positions(self, labels: List[NetLabel]) -> List[NetLabel]:
        """Calculate optimal positions for all labels with proper 5-10mm offset"""
        positioned_labels = []
        
        # Group labels by priority to avoid overlaps
        critical_labels = [l for l in labels if l.priority == NetPriority.CRITICAL]
        other_labels = [l for l in labels if l.priority != NetPriority.CRITICAL]
        
        # Process critical labels first (power/ground) with reasonable offset (CRITICAL FIX)
        for i, label in enumerate(critical_labels):
            orig_pos = label.position
            new_pos = Position(
                x=label.position.x + 10,  # 10mm offset from component
                y=label.position.y + 5 + (i * 5)   # Stagger vertically to avoid overlap
            ).snap_to_grid()
            
            positioned_label = NetLabel(
                uuid=label.uuid,
                name=label.name,
                component_ref=label.component_ref,
                pin_number=label.pin_number,
                position=new_pos,
                orientation=LabelOrientation.HORIZONTAL,
                priority=label.priority,
                pattern_type=label.pattern_type,
                auto_generated=label.auto_generated
            )
            positioned_labels.append(positioned_label)
        
        # Process other labels with smaller offset
        for i, label in enumerate(other_labels):
            orig_pos = label.position
            new_pos = Position(
                x=label.position.x + 8,  # 8mm offset from component
                y=label.position.y - 5 - (i * 3)   # Stagger downward to avoid overlap
            ).snap_to_grid()
            
            positioned_label = NetLabel(
                uuid=label.uuid,
                name=label.name,
                component_ref=label.component_ref,
                pin_number=label.pin_number,
                position=new_pos,
                orientation=LabelOrientation.HORIZONTAL,
                priority=label.priority,
                pattern_type=label.pattern_type,
                auto_generated=label.auto_generated
            )
            positioned_labels.append(positioned_label)
        
        return positioned_labels