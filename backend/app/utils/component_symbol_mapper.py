"""
Component Symbol Mapper - Intelligent mapping from BOM components to proper KiCad symbols.
Ensures resistors get zigzag graphics, diodes get triangle graphics, capacitors get parallel plate graphics.
"""

import re
import logging
from typing import Dict, Any, Tuple, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class SymbolMapping:
    """Symbol mapping information."""
    lib_name: str
    symbol_name: str
    graphics_type: str
    pin_count: int
    suggested_footprint: str

class ComponentSymbolMapper:
    """
    Intelligent component-to-symbol mapper that ensures proper circuit symbols
    are used for different component types.
    """
    
    def __init__(self):
        self.symbol_mappings = self._initialize_symbol_mappings()
        self.value_patterns = self._initialize_value_patterns()
    
    def _initialize_symbol_mappings(self) -> Dict[str, SymbolMapping]:
        """Initialize symbol mappings for different component types."""
        return {
            'resistor': SymbolMapping(
                lib_name='Device',
                symbol_name='R',
                graphics_type='zigzag',
                pin_count=2,
                suggested_footprint='Resistor_SMD:R_0805_2012Metric'
            ),
            'capacitor': SymbolMapping(
                lib_name='Device',
                symbol_name='C',
                graphics_type='parallel_plates',
                pin_count=2,
                suggested_footprint='Capacitor_SMD:C_0805_2012Metric'
            ),
            'capacitor_polarized': SymbolMapping(
                lib_name='Device',
                symbol_name='CP',
                graphics_type='parallel_plates_polarized',
                pin_count=2,
                suggested_footprint='Capacitor_SMD:CP_Elec_5x5.3'
            ),
            'inductor': SymbolMapping(
                lib_name='Device',
                symbol_name='L',
                graphics_type='coil',
                pin_count=2,
                suggested_footprint='Inductor_SMD:L_0805_2012Metric'
            ),
            'diode': SymbolMapping(
                lib_name='Device',
                symbol_name='D',
                graphics_type='triangle_bar',
                pin_count=2,
                suggested_footprint='Diode_SMD:D_SOD-123'
            ),
            'led': SymbolMapping(
                lib_name='Device',
                symbol_name='LED',
                graphics_type='triangle_bar_arrows',
                pin_count=2,
                suggested_footprint='LED_SMD:LED_0805_2012Metric'
            ),
            'zener_diode': SymbolMapping(
                lib_name='Device',
                symbol_name='D_Zener',
                graphics_type='triangle_zigzag_bar',
                pin_count=2,
                suggested_footprint='Diode_SMD:D_SOD-123'
            ),
            'schottky_diode': SymbolMapping(
                lib_name='Device',
                symbol_name='D_Schottky',
                graphics_type='triangle_s_bar',
                pin_count=2,
                suggested_footprint='Diode_SMD:D_SOD-123'
            ),
            'transistor_npn': SymbolMapping(
                lib_name='Device',
                symbol_name='Q_NPN_BCE',
                graphics_type='transistor_npn',
                pin_count=3,
                suggested_footprint='Package_TO_SOT_SMD:SOT-23'
            ),
            'transistor_pnp': SymbolMapping(
                lib_name='Device',
                symbol_name='Q_PNP_BCE',
                graphics_type='transistor_pnp',
                pin_count=3,
                suggested_footprint='Package_TO_SOT_SMD:SOT-23'
            ),
            'mosfet_n': SymbolMapping(
                lib_name='Device',
                symbol_name='Q_NMOS_GSD',
                graphics_type='mosfet_n',
                pin_count=3,
                suggested_footprint='Package_TO_SOT_SMD:SOT-23'
            ),
            'mosfet_p': SymbolMapping(
                lib_name='Device',
                symbol_name='Q_PMOS_GSD',
                graphics_type='mosfet_p',
                pin_count=3,
                suggested_footprint='Package_TO_SOT_SMD:SOT-23'
            ),
            'opamp': SymbolMapping(
                lib_name='Amplifier_Operational',
                symbol_name='LM358',
                graphics_type='triangle_opamp',
                pin_count=8,
                suggested_footprint='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm'
            ),
            'microcontroller': SymbolMapping(
                lib_name='MCU_Microchip_ATmega',
                symbol_name='ATmega328P-PU',
                graphics_type='rectangle_mcu',
                pin_count=28,
                suggested_footprint='Package_QFP:LQFP-32_7x7mm_P0.8mm'
            ),
            'regulator_linear': SymbolMapping(
                lib_name='Regulator_Linear',
                symbol_name='AMS1117-3.3',
                graphics_type='rectangle_regulator',
                pin_count=3,
                suggested_footprint='Package_TO_SOT_SMD:SOT-223-3_TabPin2'
            ),
            'switch': SymbolMapping(
                lib_name='Switch',
                symbol_name='SW_Push',
                graphics_type='switch_spst',
                pin_count=2,
                suggested_footprint='Button_Switch_SMD:SW_SPST_CK_RS282G05A3'
            ),
            'connector': SymbolMapping(
                lib_name='Connector',
                symbol_name='Conn_01x02_Pin',
                graphics_type='connector_pins',
                pin_count=2,
                suggested_footprint='Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical'
            ),
            'crystal': SymbolMapping(
                lib_name='Device',
                symbol_name='Crystal',
                graphics_type='crystal_rect',
                pin_count=2,
                suggested_footprint='Crystal:Crystal_SMD_HC49-SD'
            ),
            'fuse': SymbolMapping(
                lib_name='Device',
                symbol_name='Fuse',
                graphics_type='fuse_rect',
                pin_count=2,
                suggested_footprint='Fuse:Fuse_1206_3216Metric'
            ),
            'generic': SymbolMapping(
                lib_name='Device',
                symbol_name='U',
                graphics_type='rectangle_generic',
                pin_count=4,
                suggested_footprint='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm'
            )
        }
    
    def _initialize_value_patterns(self) -> Dict[str, list]:
        """Initialize value pattern recognition for component types."""
        return {
            'resistor': [
                r'\d+(\.\d+)?\s*[KMG]?[Ω\u03A9]',  # 10KΩ, 1.5MΩ
                r'\d+(\.\d+)?\s*[KMG]?[Rr]',       # 10KR, 1R5
                r'\d+[KMG]\d*',                     # 10K, 1K5, 2M2
                r'R\d+',                            # R10, R100
                r'\d+R\d*',                         # 10R, 1R5
                r'\d+(\.\d+)?\s*[KMG]?OHM',        # 10K OHM
            ],
            'capacitor': [
                r'\d+(\.\d+)?\s*[μµuUmMnNpP]?[Ff]', # 100nF, 10uF, 1.5pF
                r'\d+(\.\d+)?\s*[μµuUmMnNpP]?FARAD', # 100nFARAD
                r'\d+[NnUuPp]\d*',                   # 100N, 10U, 1P5
            ],
            'inductor': [
                r'\d+(\.\d+)?\s*[μµuUmMnNpP]?[Hh]', # 100nH, 10uH, 1.5mH
                r'\d+(\.\d+)?\s*[μµuUmMnNpP]?HENRY', # 100nHENRY
                r'\d+[NnUuMm][Hh]\d*',               # 100NH, 10UH
            ]
        }
    
    def map_component_to_symbol(self, component: Dict[str, Any]) -> Tuple[str, str, str]:
        """
        Map a component to appropriate KiCad symbol with proper graphics.
        
        Args:
            component: Component dictionary with reference, value, description, etc.
        
        Returns:
            Tuple of (lib_name, symbol_name, graphics_type)
        """
        try:
            # Extract component information
            reference = component.get('reference', '').upper()
            value = component.get('value', '').upper()
            description = component.get('description', '').upper()
            component_type = component.get('component_type', '')
            
            # Determine detailed component type
            detailed_type = self._determine_detailed_type(reference, value, description, component_type)
            
            # Get symbol mapping
            mapping = self.symbol_mappings.get(detailed_type, self.symbol_mappings['generic'])
            
            logger.info(f"Mapped {reference} ({component_type}) to {mapping.lib_name}:{mapping.symbol_name} with {mapping.graphics_type} graphics")
            
            return mapping.lib_name, mapping.symbol_name, mapping.graphics_type
            
        except Exception as e:
            logger.error(f"Error mapping component to symbol: {e}")
            mapping = self.symbol_mappings['generic']
            return mapping.lib_name, mapping.symbol_name, mapping.graphics_type
    
    def _determine_detailed_type(self, reference: str, value: str, description: str, base_type: str) -> str:
        """Determine detailed component type for proper symbol selection."""
        
        # Resistor variations
        if base_type == 'resistor' or reference.startswith('R'):
            return 'resistor'
        
        # Capacitor variations
        elif base_type == 'capacitor' or reference.startswith('C'):
            # Check for polarized capacitors
            if any(keyword in description for keyword in ['ELECTROLYTIC', 'TANTALUM', 'POLAR']):
                return 'capacitor_polarized'
            elif any(keyword in value for keyword in ['ELEC', 'TANT']):
                return 'capacitor_polarized'
            return 'capacitor'
        
        # Inductor variations
        elif base_type == 'inductor' or reference.startswith('L'):
            return 'inductor'
        
        # Diode variations
        elif base_type == 'diode' or reference.startswith('D'):
            if any(keyword in description for keyword in ['ZENER', 'VOLTAGE REGULATOR']):
                return 'zener_diode'
            elif any(keyword in description for keyword in ['SCHOTTKY', 'BARRIER']):
                return 'schottky_diode'
            elif any(keyword in value for keyword in ['ZENER', 'ZD']):
                return 'zener_diode'
            elif any(keyword in value for keyword in ['SCHOTTKY', 'SBD']):
                return 'schottky_diode'
            return 'diode'
        
        # LED variations
        elif base_type == 'led' or 'LED' in reference:
            return 'led'
        
        # Transistor variations
        elif base_type == 'transistor' or reference.startswith('Q'):
            if any(keyword in description for keyword in ['NPN', 'N-CHANNEL']):
                if 'MOSFET' in description or 'FET' in description:
                    return 'mosfet_n'
                return 'transistor_npn'
            elif any(keyword in description for keyword in ['PNP', 'P-CHANNEL']):
                if 'MOSFET' in description or 'FET' in description:
                    return 'mosfet_p'
                return 'transistor_pnp'
            elif 'MOSFET' in description or 'FET' in description:
                return 'mosfet_n'  # Default to N-channel
            return 'transistor_npn'  # Default to NPN
        
        # IC variations
        elif base_type in ['ic', 'microcontroller', 'opamp', 'regulator']:
            if base_type == 'microcontroller' or any(keyword in description for keyword in ['MCU', 'MICROCONTROLLER', 'PROCESSOR']):
                return 'microcontroller'
            elif base_type == 'opamp' or any(keyword in description for keyword in ['OPAMP', 'OP-AMP', 'AMPLIFIER']):
                return 'opamp'
            elif base_type == 'regulator' or any(keyword in description for keyword in ['REGULATOR', 'VOLTAGE REG', 'LDO']):
                return 'regulator_linear'
            return 'generic'
        
        # Switch variations
        elif base_type == 'switch' or reference.startswith('SW'):
            return 'switch'
        
        # Connector variations
        elif base_type == 'connector' or reference.startswith(('J', 'P', 'CON')):
            return 'connector'
        
        # Crystal variations
        elif base_type == 'crystal' or reference.startswith(('X', 'Y', 'OSC')):
            return 'crystal'
        
        # Fuse variations
        elif base_type == 'fuse' or reference.startswith('F'):
            return 'fuse'
        
        # Default to generic
        return 'generic'
    
    def get_component_pin_count(self, component: Dict[str, Any]) -> int:
        """Get appropriate pin count for component."""
        _, _, graphics_type = self.map_component_to_symbol(component)
        
        # Find matching symbol mapping
        for mapping in self.symbol_mappings.values():
            if mapping.graphics_type == graphics_type:
                return mapping.pin_count
        
        return 2  # Default to 2 pins
    
    def get_suggested_footprint(self, component: Dict[str, Any]) -> str:
        """Get suggested footprint for component."""
        reference = component.get('reference', '').upper()
        value = component.get('value', '').upper()
        description = component.get('description', '').upper()
        component_type = component.get('component_type', '')
        
        detailed_type = self._determine_detailed_type(reference, value, description, component_type)
        mapping = self.symbol_mappings.get(detailed_type, self.symbol_mappings['generic'])
        
        return mapping.suggested_footprint
    
    def validate_component_mapping(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and enhance component mapping."""
        try:
            lib_name, symbol_name, graphics_type = self.map_component_to_symbol(component)
            pin_count = self.get_component_pin_count(component)
            
            # Use existing footprint or suggest one
            footprint = component.get('footprint', '')
            if not footprint or footprint == 'nan' or not footprint.strip():
                footprint = self.get_suggested_footprint(component)
            
            return {
                'reference': component.get('reference', 'U1'),
                'value': component.get('value', 'UNKNOWN'),
                'footprint': footprint,
                'description': component.get('description', ''),
                'manufacturer': component.get('manufacturer', ''),
                'part_number': component.get('part_number', ''),
                'datasheet': component.get('datasheet', ''),
                'quantity': component.get('quantity', 1),
                'component_type': component.get('component_type', 'generic'),
                'lib_name': lib_name,
                'symbol_name': symbol_name,
                'graphics_type': graphics_type,
                'pin_count': pin_count,
                'mapping_confidence': self._calculate_mapping_confidence(component)
            }
            
        except Exception as e:
            logger.error(f"Error validating component mapping: {e}")
            return component

    def _calculate_mapping_confidence(self, component: Dict[str, Any]) -> float:
        """Calculate confidence score for component mapping (0.0 to 1.0)."""
        confidence = 0.0
        
        reference = component.get('reference', '').upper()
        value = component.get('value', '').upper()
        description = component.get('description', '').upper()
        
        # Reference designator match (40% weight)
        if reference and len(reference) > 1 and reference[0].isalpha():
            confidence += 0.4
        
        # Value pattern match (30% weight)
        if value:
            for component_type, patterns in self.value_patterns.items():
                for pattern in patterns:
                    if re.search(pattern, value, re.IGNORECASE):
                        confidence += 0.3
                        break
        
        # Description keywords match (30% weight)
        if description:
            component_keywords = {
                'resistor': ['RESISTOR', 'OHM', 'RESISTANCE'],
                'capacitor': ['CAPACITOR', 'CAP', 'FARAD'],
                'inductor': ['INDUCTOR', 'COIL', 'HENRY'],
                'diode': ['DIODE', 'RECTIFIER'],
                'led': ['LED', 'LIGHT EMITTING'],
                'transistor': ['TRANSISTOR', 'FET', 'MOSFET', 'BJT'],
                'switch': ['SWITCH', 'BUTTON'],
                'connector': ['CONNECTOR', 'HEADER', 'SOCKET'],
                'crystal': ['CRYSTAL', 'OSCILLATOR', 'XTAL']
            }
            
            for keywords in component_keywords.values():
                if any(keyword in description for keyword in keywords):
                    confidence += 0.3
                    break
        
        return min(confidence, 1.0)

# Convenience function for easy import
def map_component_to_symbol(component: Dict[str, Any]) -> Tuple[str, str, str]:
    """
    Convenience function to map component to symbol.
    
    Returns:
        Tuple of (lib_name, symbol_name, graphics_type)
    """
    mapper = ComponentSymbolMapper()
    return mapper.map_component_to_symbol(component)

def enhance_component_with_mapping(component: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convenience function to enhance component with symbol mapping.
    
    Returns:
        Enhanced component dictionary with mapping information
    """
    mapper = ComponentSymbolMapper()
    return mapper.validate_component_mapping(component)