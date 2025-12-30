"""
Component Type Mapper and Symbol Library
Maps component reference designators to appropriate KiCad symbols and footprints.
"""

import re
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass
from enum import Enum


class ComponentType(Enum):
    """Standard electronic component types"""
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    INDUCTOR = "inductor"
    DIODE = "diode"
    LED = "led"
    TRANSISTOR = "transistor"
    IC = "ic"
    MICROCONTROLLER = "microcontroller"
    REGULATOR = "regulator"
    CONNECTOR = "connector"
    SWITCH = "switch"
    CRYSTAL = "crystal"
    FUSE = "fuse"
    RELAY = "relay"
    TRANSFORMER = "transformer"
    BATTERY = "battery"
    SPEAKER = "speaker"
    MOTOR = "motor"
    SENSOR = "sensor"
    TEST_POINT = "test_point"
    MOUNTING_HOLE = "mounting_hole"
    FERRITE_BEAD = "ferrite_bead"
    VARISTOR = "varistor"
    THERMISTOR = "thermistor"
    PHOTORESISTOR = "photoresistor"
    JUMPER = "jumper"
    ANTENNA = "antenna"
    UNKNOWN = "unknown"


@dataclass
class ComponentMapping:
    """Component mapping configuration"""
    component_type: ComponentType
    kicad_library: str
    kicad_symbol: str
    default_footprint: str
    description: str
    pin_count: int = 2
    alternative_symbols: List[str] = None


class ComponentMapper:
    """
    Maps component reference designators to KiCad symbols and footprints.
    Provides intelligent detection based on reference prefixes and values.
    """
    
    def __init__(self):
        self.component_mappings = self._initialize_component_mappings()
        self.reference_patterns = self._initialize_reference_patterns()
        self.value_patterns = self._initialize_value_patterns()
    
    def _initialize_component_mappings(self) -> Dict[ComponentType, ComponentMapping]:
        """Initialize component type mappings to KiCad symbols"""
        return {
            ComponentType.RESISTOR: ComponentMapping(
                component_type=ComponentType.RESISTOR,
                kicad_library="Device",
                kicad_symbol="R",
                default_footprint="Resistor_SMD:R_0805_2012Metric",
                description="Resistor",
                pin_count=2,
                alternative_symbols=["R_Variable", "R_Potentiometer"]
            ),
            ComponentType.CAPACITOR: ComponentMapping(
                component_type=ComponentType.CAPACITOR,
                kicad_library="Device",
                kicad_symbol="C",
                default_footprint="Capacitor_SMD:C_0805_2012Metric",
                description="Capacitor",
                pin_count=2,
                alternative_symbols=["C_Polarized", "C_Variable"]
            ),
            ComponentType.INDUCTOR: ComponentMapping(
                component_type=ComponentType.INDUCTOR,
                kicad_library="Device",
                kicad_symbol="L",
                default_footprint="Inductor_SMD:L_0805_2012Metric",
                description="Inductor",
                pin_count=2
            ),
            ComponentType.DIODE: ComponentMapping(
                component_type=ComponentType.DIODE,
                kicad_library="Device",
                kicad_symbol="D",
                default_footprint="Diode_SMD:D_SOD-123",
                description="Diode",
                pin_count=2,
                alternative_symbols=["D_Zener", "D_Schottky"]
            ),
            ComponentType.LED: ComponentMapping(
                component_type=ComponentType.LED,
                kicad_library="Device",
                kicad_symbol="LED",
                default_footprint="LED_SMD:LED_0805_2012Metric",
                description="Light Emitting Diode",
                pin_count=2,
                alternative_symbols=["LED_RGB", "LED_Dual"]
            ),
            ComponentType.TRANSISTOR: ComponentMapping(
                component_type=ComponentType.TRANSISTOR,
                kicad_library="Device",
                kicad_symbol="Q_NPN_BCE",
                default_footprint="Package_TO_SOT_SMD:SOT-23",
                description="NPN Transistor",
                pin_count=3,
                alternative_symbols=["Q_PNP_BCE", "Q_NMOS_GSD", "Q_PMOS_GSD"]
            ),
            ComponentType.IC: ComponentMapping(
                component_type=ComponentType.IC,
                kicad_library="Device",
                kicad_symbol="U",
                default_footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                description="Integrated Circuit",
                pin_count=8
            ),
            ComponentType.MICROCONTROLLER: ComponentMapping(
                component_type=ComponentType.MICROCONTROLLER,
                kicad_library="MCU_Module",
                kicad_symbol="Arduino_UNO_R3",
                default_footprint="Package_QFP:LQFP-32_7x7mm_P0.8mm",
                description="Microcontroller",
                pin_count=32,
                alternative_symbols=["ESP32-WROOM-32", "STM32F103C8Tx"]
            ),
            ComponentType.REGULATOR: ComponentMapping(
                component_type=ComponentType.REGULATOR,
                kicad_library="Regulator_Linear",
                kicad_symbol="AMS1117-3.3",
                default_footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2",
                description="Voltage Regulator",
                pin_count=3,
                alternative_symbols=["LM317_3PinPackage", "L7805"]
            ),
            ComponentType.CONNECTOR: ComponentMapping(
                component_type=ComponentType.CONNECTOR,
                kicad_library="Connector",
                kicad_symbol="Conn_01x02_Pin",
                default_footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
                description="Connector",
                pin_count=2,
                alternative_symbols=["USB_C_Receptacle_USB2.0", "Conn_01x04_Pin", "Conn_02x04_Odd_Even"]
            ),
            ComponentType.SWITCH: ComponentMapping(
                component_type=ComponentType.SWITCH,
                kicad_library="Switch",
                kicad_symbol="SW_Push",
                default_footprint="Button_Switch_SMD:SW_SPST_SKQG_WithStem",
                description="Push Button Switch",
                pin_count=2,
                alternative_symbols=["SW_SPDT", "SW_DIP_x02"]
            ),
            ComponentType.CRYSTAL: ComponentMapping(
                component_type=ComponentType.CRYSTAL,
                kicad_library="Device",
                kicad_symbol="Crystal",
                default_footprint="Crystal:Crystal_SMD_HC49-SD",
                description="Crystal Oscillator",
                pin_count=2,
                alternative_symbols=["Crystal_GND24", "Resonator_3Pin"]
            ),
            ComponentType.FUSE: ComponentMapping(
                component_type=ComponentType.FUSE,
                kicad_library="Device",
                kicad_symbol="Fuse",
                default_footprint="Fuse:Fuse_1206_3216Metric",
                description="Fuse",
                pin_count=2
            ),
            ComponentType.RELAY: ComponentMapping(
                component_type=ComponentType.RELAY,
                kicad_library="Relay",
                kicad_symbol="Relay_SPDT",
                default_footprint="Relay_THT:Relay_SPDT_SANYOU_SRD_Series_Form_C",
                description="Relay",
                pin_count=5
            ),
            ComponentType.TRANSFORMER: ComponentMapping(
                component_type=ComponentType.TRANSFORMER,
                kicad_library="Device",
                kicad_symbol="Transformer_1P_1S",
                default_footprint="Transformer_THT:Transformer_Breve_TEZ-22x24",
                description="Transformer",
                pin_count=4
            ),
            ComponentType.BATTERY: ComponentMapping(
                component_type=ComponentType.BATTERY,
                kicad_library="Device",
                kicad_symbol="Battery_Cell",
                default_footprint="Battery:BatteryHolder_Keystone_3000_1x12mm",
                description="Battery",
                pin_count=2
            ),
            ComponentType.FERRITE_BEAD: ComponentMapping(
                component_type=ComponentType.FERRITE_BEAD,
                kicad_library="Device",
                kicad_symbol="Ferrite_Bead",
                default_footprint="Inductor_SMD:L_0603_1608Metric",
                description="Ferrite Bead",
                pin_count=2
            ),
            ComponentType.TEST_POINT: ComponentMapping(
                component_type=ComponentType.TEST_POINT,
                kicad_library="Connector",
                kicad_symbol="TestPoint",
                default_footprint="TestPoint:TestPoint_Pad_D1.0mm",
                description="Test Point",
                pin_count=1
            ),
            ComponentType.MOUNTING_HOLE: ComponentMapping(
                component_type=ComponentType.MOUNTING_HOLE,
                kicad_library="Mechanical",
                kicad_symbol="MountingHole",
                default_footprint="MountingHole:MountingHole_3.2mm_M3",
                description="Mounting Hole",
                pin_count=0
            ),
            ComponentType.VARISTOR: ComponentMapping(
                component_type=ComponentType.VARISTOR,
                kicad_library="Device",
                kicad_symbol="Varistor",
                default_footprint="Varistor:RV_Disc_D7mm_W3.4mm_P5mm",
                description="Varistor",
                pin_count=2
            ),
            ComponentType.THERMISTOR: ComponentMapping(
                component_type=ComponentType.THERMISTOR,
                kicad_library="Device",
                kicad_symbol="Thermistor",
                default_footprint="Resistor_SMD:R_0805_2012Metric",
                description="Thermistor",
                pin_count=2
            ),
            ComponentType.PHOTORESISTOR: ComponentMapping(
                component_type=ComponentType.PHOTORESISTOR,
                kicad_library="Device",
                kicad_symbol="R_Photo",
                default_footprint="OptoDevice:R_LDR_5.1x5.2mm_P3.4mm_Vertical",
                description="Photoresistor",
                pin_count=2
            ),
            ComponentType.JUMPER: ComponentMapping(
                component_type=ComponentType.JUMPER,
                kicad_library="Connector",
                kicad_symbol="Jumper_2_Open",
                default_footprint="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
                description="Jumper",
                pin_count=2
            ),
            ComponentType.ANTENNA: ComponentMapping(
                component_type=ComponentType.ANTENNA,
                kicad_library="Device",
                kicad_symbol="Antenna",
                default_footprint="Connector_Coaxial:SMA_Amphenol_901-144_Vertical",
                description="Antenna",
                pin_count=1
            ),
            ComponentType.UNKNOWN: ComponentMapping(
                component_type=ComponentType.UNKNOWN,
                kicad_library="Device",
                kicad_symbol="R",
                default_footprint="Resistor_SMD:R_0805_2012Metric",
                description="Unknown Component",
                pin_count=2
            )
        }
    
    def _initialize_reference_patterns(self) -> Dict[str, ComponentType]:
        """Initialize reference designator patterns"""
        return {
            # Standard patterns
            'R': ComponentType.RESISTOR,
            'RV': ComponentType.RESISTOR,  # Variable resistor
            'VR': ComponentType.RESISTOR,  # Variable resistor
            'RT': ComponentType.THERMISTOR,  # Thermistor
            'RN': ComponentType.RESISTOR,  # Resistor network
            'RP': ComponentType.RESISTOR,  # Potentiometer
            'POT': ComponentType.RESISTOR,  # Potentiometer
            'LDR': ComponentType.PHOTORESISTOR,  # Light dependent resistor
            'PH': ComponentType.PHOTORESISTOR,  # Photoresistor
            
            'C': ComponentType.CAPACITOR,
            'CV': ComponentType.CAPACITOR,  # Variable capacitor
            'CP': ComponentType.CAPACITOR,  # Polarized capacitor
            
            'L': ComponentType.INDUCTOR,
            'FB': ComponentType.FERRITE_BEAD,  # Ferrite bead
            'FL': ComponentType.FERRITE_BEAD,  # Filter
            
            'D': ComponentType.DIODE,
            'LED': ComponentType.LED,
            'DL': ComponentType.LED,  # LED alternative
            
            'Q': ComponentType.TRANSISTOR,
            'QN': ComponentType.TRANSISTOR,  # NPN transistor
            'QP': ComponentType.TRANSISTOR,  # PNP transistor
            'T': ComponentType.TRANSISTOR,  # Transistor alternative
            
            'U': ComponentType.IC,
            'IC': ComponentType.IC,
            'MCU': ComponentType.MICROCONTROLLER,
            'CPU': ComponentType.MICROCONTROLLER,
            'uC': ComponentType.MICROCONTROLLER,
            'UC': ComponentType.MICROCONTROLLER,
            
            'REG': ComponentType.REGULATOR,
            'VR': ComponentType.REGULATOR,  # Voltage regulator (context dependent)
            'VREG': ComponentType.REGULATOR,
            
            'J': ComponentType.CONNECTOR,
            'P': ComponentType.CONNECTOR,  # Plug/Pin
            'CON': ComponentType.CONNECTOR,
            'CONN': ComponentType.CONNECTOR,
            'USB': ComponentType.CONNECTOR,
            'HDR': ComponentType.CONNECTOR,  # Header
            
            'SW': ComponentType.SWITCH,
            'S': ComponentType.SWITCH,
            'BTN': ComponentType.SWITCH,  # Button
            'BUTTON': ComponentType.SWITCH,
            
            'Y': ComponentType.CRYSTAL,
            'X': ComponentType.CRYSTAL,  # Crystal alternative
            'XTAL': ComponentType.CRYSTAL,
            'OSC': ComponentType.CRYSTAL,  # Oscillator
            
            'F': ComponentType.FUSE,
            'FUSE': ComponentType.FUSE,
            'PTC': ComponentType.FUSE,  # PTC fuse
            'PS': ComponentType.FUSE,  # Polyfuse
            
            'K': ComponentType.RELAY,
            'RLY': ComponentType.RELAY,
            'RELAY': ComponentType.RELAY,
            
            'T': ComponentType.TRANSFORMER,  # Context dependent
            'TR': ComponentType.TRANSFORMER,
            'XFMR': ComponentType.TRANSFORMER,
            
            'BT': ComponentType.BATTERY,
            'BAT': ComponentType.BATTERY,
            'BATT': ComponentType.BATTERY,
            
            'TP': ComponentType.TEST_POINT,
            'TEST': ComponentType.TEST_POINT,
            
            'H': ComponentType.MOUNTING_HOLE,
            'MH': ComponentType.MOUNTING_HOLE,
            'HOLE': ComponentType.MOUNTING_HOLE,
            
            'Z': ComponentType.VARISTOR,
            'MOV': ComponentType.VARISTOR,  # Metal oxide varistor
            
            'TH': ComponentType.THERMISTOR,
            'NTC': ComponentType.THERMISTOR,  # NTC thermistor
            
            'JP': ComponentType.JUMPER,
            'JUMP': ComponentType.JUMPER,
            'SJ': ComponentType.JUMPER,  # Solder jumper
            
            'AE': ComponentType.ANTENNA,
            'ANT': ComponentType.ANTENNA,
            'ANTENNA': ComponentType.ANTENNA,
        }
    
    def _initialize_value_patterns(self) -> Dict[str, ComponentType]:
        """Initialize value-based component detection patterns"""
        return {
            # Resistor values
            r'^\d+[kKmM]?[Ω]?$': ComponentType.RESISTOR,  # 10k, 1M, 100Ω
            r'^\d+[rR]\d*$': ComponentType.RESISTOR,  # 10r, 1r5
            r'^\d+[.]?\d*[kKmM]?ohm$': ComponentType.RESISTOR,  # 10kohm, 1.5ohm
            
            # Capacitor values
            r'^\d+[.]?\d*[pnumkM]?F$': ComponentType.CAPACITOR,  # 100pF, 10uF, 1mF
            r'^\d+[.]?\d*[pnum]$': ComponentType.CAPACITOR,  # 100p, 10u, 1n
            
            # Inductor values
            r'^\d+[.]?\d*[pnumkM]?H$': ComponentType.INDUCTOR,  # 100nH, 10uH, 1mH
            
            # Crystal frequencies
            r'^\d+[.]?\d*[kKmM]?Hz$': ComponentType.CRYSTAL,  # 8MHz, 32.768kHz
            r'^\d+[.]?\d*MHz$': ComponentType.CRYSTAL,  # 16MHz
            r'^\d+[.]?\d*kHz$': ComponentType.CRYSTAL,  # 32kHz
            
            # LED colors
            r'^(red|green|blue|yellow|white|amber|orange)$': ComponentType.LED,
            r'^LED_(red|green|blue|yellow|white|amber|orange)$': ComponentType.LED,
            
            # Common IC names
            r'^(STM32|ATMEGA|ESP32|PIC|ARM)': ComponentType.MICROCONTROLLER,
            r'^(LM\d+|AMS\d+|LP\d+)': ComponentType.REGULATOR,
            r'^(74|CD|MC)\d+': ComponentType.IC,
        }
    
    def detect_component_type(self, reference: str, value: str = "", 
                            footprint: str = "", description: str = "") -> ComponentType:
        """
        Detect component type from reference designator and other attributes.
        
        Args:
            reference: Component reference designator (e.g., "R1", "U2")
            value: Component value (e.g., "10k", "100nF")
            footprint: Component footprint
            description: Component description
            
        Returns:
            ComponentType enum value
        """
        if not reference:
            return ComponentType.UNKNOWN
        
        # Clean reference designator
        ref_clean = reference.strip().upper()
        
        # Extract prefix from reference
        ref_match = re.match(r'^([A-Z]+)', ref_clean)
        if ref_match:
            prefix = ref_match.group(1)
            
            # Check direct prefix mapping
            if prefix in self.reference_patterns:
                component_type = self.reference_patterns[prefix]
                
                # Additional validation based on value/description
                return self._validate_component_type(component_type, value, footprint, description)
        
        # Try value-based detection if reference fails
        if value:
            for pattern, comp_type in self.value_patterns.items():
                if re.match(pattern, value.strip(), re.IGNORECASE):
                    return comp_type
        
        # Try description-based detection
        if description:
            desc_lower = description.lower()
            for keyword, comp_type in {
                'resistor': ComponentType.RESISTOR,
                'capacitor': ComponentType.CAPACITOR,
                'inductor': ComponentType.INDUCTOR,
                'diode': ComponentType.DIODE,
                'led': ComponentType.LED,
                'transistor': ComponentType.TRANSISTOR,
                'microcontroller': ComponentType.MICROCONTROLLER,
                'regulator': ComponentType.REGULATOR,
                'connector': ComponentType.CONNECTOR,
                'switch': ComponentType.SWITCH,
                'crystal': ComponentType.CRYSTAL,
                'oscillator': ComponentType.CRYSTAL,
                'fuse': ComponentType.FUSE,
                'relay': ComponentType.RELAY,
                'transformer': ComponentType.TRANSFORMER,
                'battery': ComponentType.BATTERY,
            }.items():
                if keyword in desc_lower:
                    return comp_type
        
        # Try footprint-based detection
        if footprint:
            fp_lower = footprint.lower()
            if 'resistor' in fp_lower or 'r_' in fp_lower:
                return ComponentType.RESISTOR
            elif 'capacitor' in fp_lower or 'c_' in fp_lower:
                return ComponentType.CAPACITOR
            elif 'inductor' in fp_lower or 'l_' in fp_lower:
                return ComponentType.INDUCTOR
            elif 'led' in fp_lower:
                return ComponentType.LED
            elif 'diode' in fp_lower or 'd_' in fp_lower:
                return ComponentType.DIODE
            elif 'sot' in fp_lower or 'transistor' in fp_lower:
                return ComponentType.TRANSISTOR
            elif 'qfp' in fp_lower or 'bga' in fp_lower or 'soic' in fp_lower:
                return ComponentType.IC
            elif 'switch' in fp_lower or 'button' in fp_lower:
                return ComponentType.SWITCH
            elif 'crystal' in fp_lower:
                return ComponentType.CRYSTAL
            elif 'connector' in fp_lower or 'header' in fp_lower:
                return ComponentType.CONNECTOR
        
        return ComponentType.UNKNOWN
    
    def _validate_component_type(self, detected_type: ComponentType, value: str, 
                                footprint: str, description: str) -> ComponentType:
        """Validate detected component type against other attributes"""
        # For now, return the detected type
        # In future, could add cross-validation logic
        return detected_type
    
    def get_component_mapping(self, component_type: ComponentType) -> ComponentMapping:
        """Get component mapping for a given type"""
        return self.component_mappings.get(component_type, 
                                         self.component_mappings[ComponentType.UNKNOWN])
    
    def get_kicad_symbol(self, reference: str, value: str = "", 
                        footprint: str = "", description: str = "") -> Tuple[str, str]:
        """
        Get KiCad library and symbol name for a component.
        
        Returns:
            Tuple of (library_name, symbol_name)
        """
        component_type = self.detect_component_type(reference, value, footprint, description)
        mapping = self.get_component_mapping(component_type)
        
        # Special handling for specific component values/types
        symbol_name = self._get_specific_symbol(component_type, value, description, mapping)
        
        return mapping.kicad_library, symbol_name
    
    def _get_specific_symbol(self, component_type: ComponentType, value: str, 
                           description: str, mapping: ComponentMapping) -> str:
        """Get specific symbol based on component details"""
        desc_lower = description.lower() if description else ""
        value_lower = value.lower() if value else ""
        
        # Specific symbol selection based on component details
        if component_type == ComponentType.CAPACITOR:
            if 'tantalum' in desc_lower or 'electrolytic' in desc_lower or 'polar' in desc_lower:
                return "C_Polarized"
            elif 'variable' in desc_lower or 'trimmer' in desc_lower:
                return "C_Variable"
            return mapping.kicad_symbol
        
        elif component_type == ComponentType.RESISTOR:
            if 'variable' in desc_lower or 'potentiometer' in desc_lower or 'pot' in desc_lower:
                return "R_Potentiometer"
            elif 'thermistor' in desc_lower or 'ntc' in desc_lower:
                return "Thermistor"
            elif 'photo' in desc_lower or 'ldr' in desc_lower:
                return "R_Photo"
            return mapping.kicad_symbol
        
        elif component_type == ComponentType.DIODE:
            if 'zener' in desc_lower:
                return "D_Zener"
            elif 'schottky' in desc_lower:
                return "D_Schottky"
            return mapping.kicad_symbol
        
        elif component_type == ComponentType.LED:
            if 'rgb' in desc_lower:
                return "LED_RGB"
            elif 'dual' in desc_lower:
                return "LED_Dual"
            return mapping.kicad_symbol
        
        elif component_type == ComponentType.TRANSISTOR:
            if 'pnp' in desc_lower:
                return "Q_PNP_BCE"
            elif 'nmos' in desc_lower or 'n-channel' in desc_lower:
                return "Q_NMOS_GSD"
            elif 'pmos' in desc_lower or 'p-channel' in desc_lower:
                return "Q_PMOS_GSD"
            return mapping.kicad_symbol
        
        elif component_type == ComponentType.CONNECTOR:
            if 'usb' in desc_lower:
                if 'usb-c' in desc_lower or 'type-c' in desc_lower:
                    return "USB_C_Receptacle_USB2.0"
                else:
                    return "USB_A"
            # Count pins from description or reference
            pin_match = re.search(r'(\d+)[-_\s]*pin', desc_lower)
            if pin_match:
                pin_count = int(pin_match.group(1))
                if pin_count <= 4:
                    return f"Conn_01x{pin_count:02d}_Pin"
                elif pin_count <= 20:
                    if pin_count % 2 == 0:
                        return f"Conn_02x{pin_count//2:02d}_Odd_Even"
                    else:
                        return f"Conn_01x{pin_count:02d}_Pin"
            return mapping.kicad_symbol
        
        elif component_type == ComponentType.CRYSTAL:
            if 'resonator' in desc_lower:
                return "Resonator_3Pin"
            elif '4pin' in desc_lower or '4-pin' in desc_lower:
                return "Crystal_GND24"
            return mapping.kicad_symbol
        
        return mapping.kicad_symbol
    
    def get_default_footprint(self, component_type: ComponentType, value: str = "") -> str:
        """Get default footprint for component type"""
        mapping = self.get_component_mapping(component_type)
        
        # Package size detection from value for SMD components
        if component_type in [ComponentType.RESISTOR, ComponentType.CAPACITOR]:
            if '0603' in value:
                if component_type == ComponentType.RESISTOR:
                    return "Resistor_SMD:R_0603_1608Metric"
                else:
                    return "Capacitor_SMD:C_0603_1608Metric"
            elif '1206' in value:
                if component_type == ComponentType.RESISTOR:
                    return "Resistor_SMD:R_1206_3216Metric"
                else:
                    return "Capacitor_SMD:C_1206_3216Metric"
        
        return mapping.default_footprint
    
    def get_pin_count(self, component_type: ComponentType) -> int:
        """Get default pin count for component type"""
        mapping = self.get_component_mapping(component_type)
        return mapping.pin_count
    
    def analyze_bom_components(self, components: List[Dict]) -> Dict:
        """Analyze a list of BOM components and return type statistics"""
        type_counts = {}
        unmapped_components = []
        
        for comp in components:
            ref = comp.get('reference', '')
            value = comp.get('value', '')
            footprint = comp.get('footprint', '')
            description = comp.get('description', '')
            
            comp_type = self.detect_component_type(ref, value, footprint, description)
            
            if comp_type == ComponentType.UNKNOWN:
                unmapped_components.append({
                    'reference': ref,
                    'value': value,
                    'footprint': footprint,
                    'description': description
                })
            
            type_name = comp_type.value
            type_counts[type_name] = type_counts.get(type_name, 0) + 1
        
        return {
            'type_counts': type_counts,
            'total_components': len(components),
            'unmapped_components': unmapped_components,
            'mapping_success_rate': (len(components) - len(unmapped_components)) / len(components) * 100 if components else 0
        }


# Utility functions
def detect_component_type(reference: str, value: str = "", footprint: str = "", description: str = "") -> ComponentType:
    """Convenience function to detect component type"""
    mapper = ComponentMapper()
    return mapper.detect_component_type(reference, value, footprint, description)


def get_kicad_symbol(reference: str, value: str = "", footprint: str = "", description: str = "") -> Tuple[str, str]:
    """Convenience function to get KiCad symbol"""
    mapper = ComponentMapper()
    return mapper.get_kicad_symbol(reference, value, footprint, description)


# Example usage and testing
if __name__ == "__main__":
    mapper = ComponentMapper()
    
    # Test component detection
    test_components = [
        ("R1", "10k", "Resistor_SMD:R_0805_2012Metric", "10k ohm resistor"),
        ("C1", "100nF", "Capacitor_SMD:C_0805_2012Metric", "Ceramic capacitor"),
        ("U1", "STM32F103C8T6", "Package_QFP:LQFP-48_7x7mm_P0.5mm", "ARM Cortex-M3 MCU"),
        ("LED1", "Red", "LED_SMD:LED_0805_2012Metric", "Red LED"),
        ("SW1", "RESET", "Button_Switch_SMD:SW_SPST_SKQG_WithStem", "Reset switch"),
        ("Y1", "8MHz", "Crystal:Crystal_SMD_HC49-SD", "8MHz crystal"),
        ("J1", "USB-C", "Connector_USB:USB_C_Receptacle_GCT_USB4085", "USB-C connector"),
    ]
    
    print("Component Type Detection Test:")
    print("=" * 60)
    
    for ref, value, footprint, desc in test_components:
        comp_type = mapper.detect_component_type(ref, value, footprint, desc)
        lib, symbol = mapper.get_kicad_symbol(ref, value, footprint, desc)
        
        print(f"{ref:6} | {comp_type.value:15} | {lib}:{symbol}")
    
    print(f"\nTotal component types supported: {len(mapper.component_mappings)}")
    print(f"Reference patterns: {len(mapper.reference_patterns)}")
    print(f"Value patterns: {len(mapper.value_patterns)}")