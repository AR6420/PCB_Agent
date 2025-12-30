"""
Complete Component to Symbol Mapping for KiCad S-expression generation.
Maps component types and references to appropriate symbol definitions with graphics.
"""

import logging
import re
from typing import Dict, Tuple, Any, Optional

logger = logging.getLogger(__name__)

class ComponentToSymbolMapper:
    """
    Complete mapping system for converting BOM components to KiCad symbol definitions.
    Handles reference-based detection, value-based detection, and description analysis.
    """
    
    def __init__(self):
        self.reference_patterns = {}
        self.value_patterns = {}
        self.description_patterns = {}
        self.manufacturer_patterns = {}
        self._initialize_mappings()
    
    def _initialize_mappings(self):
        """Initialize all component mapping patterns."""
        self._setup_reference_patterns()
        self._setup_value_patterns()
        self._setup_description_patterns()
        self._setup_manufacturer_patterns()
    
    def _setup_reference_patterns(self):
        """Setup reference designator to symbol mappings."""
        self.reference_patterns = {
            # Resistors
            r'^R\d+': ('Device', 'R', 'resistor'),
            r'^RN\d+': ('Device', 'R_Network', 'resistor'),
            r'^RV\d+': ('Device', 'R_Variable', 'resistor'),
            r'^RT\d+': ('Device', 'Thermistor', 'resistor'),
            
            # Capacitors  
            r'^C\d+': ('Device', 'C', 'capacitor'),
            r'^CP\d+': ('Device', 'C_Polarized', 'capacitor'),
            r'^CE\d+': ('Device', 'C_Polarized', 'capacitor'),  # Electrolytic
            r'^CT\d+': ('Device', 'C_Trimmer', 'capacitor'),
            
            # Inductors
            r'^L\d+': ('Device', 'L', 'inductor'),
            r'^FB\d+': ('Device', 'Ferrite_Bead', 'inductor'),
            r'^T\d+': ('Device', 'Transformer', 'inductor'),
            
            # Diodes
            r'^D\d+': ('Device', 'D', 'diode'),
            r'^LED\d+': ('Device', 'LED', 'led'),
            r'^DZ\d+': ('Device', 'D_Zener', 'diode'),
            r'^DS\d+': ('Device', 'D_Schottky', 'diode'),
            
            # Transistors
            r'^Q\d+': ('Device', 'Q_NPN_BCE', 'transistor'),
            r'^QN\d+': ('Device', 'Q_NPN_BCE', 'transistor'),
            r'^QP\d+': ('Device', 'Q_PNP_BCE', 'transistor'),
            r'^M\d+': ('Device', 'Q_NMOS_GSD', 'transistor'),
            r'^MN\d+': ('Device', 'Q_NMOS_GSD', 'transistor'),
            r'^MP\d+': ('Device', 'Q_PMOS_GSD', 'transistor'),
            
            # Integrated Circuits
            r'^U\d+': ('Device', 'U', 'ic'),
            r'^IC\d+': ('Device', 'U', 'ic'),
            r'^MCU\d+': ('MCU', 'MCU_Generic', 'ic'),
            
            # Connectors
            r'^J\d+': ('Connector', 'Conn_01x02_Pin', 'connector'),
            r'^P\d+': ('Connector', 'Conn_01x02_Pin', 'connector'),
            r'^CN\d+': ('Connector', 'Conn_01x02_Pin', 'connector'),
            r'^CON\d+': ('Connector', 'Conn_01x02_Pin', 'connector'),
            
            # Batteries  
            r'^BT\d+': ('Device', 'Generic', 'connector'),  # Map battery to generic with connector graphics
            r'^BAT\d+': ('Device', 'Generic', 'connector'),
            r'^B\d+': ('Device', 'Generic', 'connector'),
            
            # Switches
            r'^SW\d+': ('Switch', 'SW_Push', 'switch'),
            r'^S\d+': ('Switch', 'SW_Push', 'switch'),
            
            # Crystals and Oscillators
            r'^Y\d+': ('Device', 'Crystal', 'crystal'),
            r'^X\d+': ('Device', 'Crystal', 'crystal'),
            r'^OSC\d+': ('Oscillator', 'Oscillator', 'crystal'),
            
            # Fuses
            r'^F\d+': ('Device', 'Fuse', 'generic'),
            r'^FUSE\d+': ('Device', 'Fuse', 'generic'),
            
            # Test Points
            r'^TP\d+': ('Connector', 'TestPoint', 'connector'),
            
            # Headers and Jumpers
            r'^JP\d+': ('Connector', 'Jumper', 'connector'),
            r'^H\d+': ('Connector', 'Conn_01x02_Pin', 'connector'),
            
            # Generic fallback
            r'.*': ('Device', 'Generic', 'generic')
        }
    
    def _setup_value_patterns(self):
        """Setup component value to symbol mappings."""
        self.value_patterns = {
            # Resistor values
            r'^\d+(\.\d+)?[kKmM]?[Ω\u03A9ohm]*$': ('Device', 'R', 'resistor'),
            r'^\d+(\.\d+)?[kKmM]?R$': ('Device', 'R', 'resistor'),
            
            # Capacitor values  
            r'^\d+(\.\d+)?[pnumkKmM]?[Ff]$': ('Device', 'C', 'capacitor'),
            r'^\d+(\.\d+)?[pnumkKmM]?[Ff]arad$': ('Device', 'C', 'capacitor'),
            
            # Inductor values
            r'^\d+(\.\d+)?[pnumkKmM]?[Hh]$': ('Device', 'L', 'inductor'),
            r'^\d+(\.\d+)?[pnumkKmM]?[Hh]enry$': ('Device', 'L', 'inductor'),
            
            # LED colors and types
            r'(?i)(red|green|blue|yellow|white|orange).*led': ('Device', 'LED', 'led'),
            r'(?i)led.*(red|green|blue|yellow|white|orange)': ('Device', 'LED', 'led'),
            
            # Crystal frequencies
            r'^\d+(\.\d+)?[kKmMgG]?[Hh]z$': ('Device', 'Crystal', 'crystal'),
            r'^\d+(\.\d+)?[kKmMgG]?[Hh]z.*crystal': ('Device', 'Crystal', 'crystal'),
            
            # Battery voltages
            r'^\d+(\.\d+)?[Vv].*battery': ('Device', 'Generic', 'connector'),
            r'(?i)battery.*\d+(\.\d+)?[Vv]': ('Device', 'Generic', 'connector'),
        }
    
    def _setup_description_patterns(self):
        """Setup description keyword to symbol mappings."""
        self.description_patterns = {
            # Basic passive components
            r'(?i)resistor': ('Device', 'R', 'resistor'),
            r'(?i)capacitor': ('Device', 'C', 'capacitor'),
            r'(?i)inductor': ('Device', 'L', 'inductor'),
            
            # Semiconductors
            r'(?i)diode': ('Device', 'D', 'diode'),
            r'(?i)led': ('Device', 'LED', 'led'),
            r'(?i)light.*emit': ('Device', 'LED', 'led'),
            r'(?i)zener': ('Device', 'D_Zener', 'diode'),
            r'(?i)schottky': ('Device', 'D_Schottky', 'diode'),
            
            # Transistors
            r'(?i)npn.*transistor': ('Device', 'Q_NPN_BCE', 'transistor'),
            r'(?i)pnp.*transistor': ('Device', 'Q_PNP_BCE', 'transistor'),
            r'(?i)mosfet': ('Device', 'Q_NMOS_GSD', 'transistor'),
            r'(?i)nmos': ('Device', 'Q_NMOS_GSD', 'transistor'),
            r'(?i)pmos': ('Device', 'Q_PMOS_GSD', 'transistor'),
            
            # ICs and processors
            r'(?i)microcontroller': ('MCU', 'MCU_Generic', 'ic'),
            r'(?i)processor': ('MCU', 'MCU_Generic', 'ic'),
            r'(?i)opamp': ('Amplifier_Operational', 'LM358', 'ic'),
            r'(?i)operational.*amplifier': ('Amplifier_Operational', 'LM358', 'ic'),
            r'(?i)regulator': ('Regulator_Linear', 'LM7805', 'ic'),
            r'(?i)ic|chip': ('Device', 'U', 'ic'),
            
            # Connectors and mechanical
            r'(?i)connector': ('Connector', 'Conn_01x02_Pin', 'connector'),
            r'(?i)socket': ('Connector', 'Conn_01x02_Pin', 'connector'),
            r'(?i)header': ('Connector', 'Conn_01x02_Pin', 'connector'),
            r'(?i)terminal': ('Connector', 'Conn_01x02_Pin', 'connector'),
            r'(?i)switch': ('Switch', 'SW_Push', 'switch'),
            r'(?i)button': ('Switch', 'SW_Push', 'switch'),
            
            # Power and batteries
            r'(?i)battery': ('Device', 'Generic', 'connector'),  # Map to generic with connector graphics
            r'(?i)power.*supply': ('Device', 'Generic', 'connector'),
            
            # Crystals and timing
            r'(?i)crystal': ('Device', 'Crystal', 'crystal'),
            r'(?i)oscillator': ('Oscillator', 'Oscillator', 'crystal'),
            r'(?i)resonator': ('Device', 'Resonator', 'crystal'),
            
            # Protection
            r'(?i)fuse': ('Device', 'Fuse', 'generic'),
            r'(?i)ferrite.*bead': ('Device', 'Ferrite_Bead', 'inductor'),
        }
    
    def _setup_manufacturer_patterns(self):
        """Setup manufacturer-specific component mappings."""
        self.manufacturer_patterns = {
            # Common resistor manufacturers
            r'(?i)yageo.*resistor': ('Device', 'R', 'resistor'),
            r'(?i)vishay.*resistor': ('Device', 'R', 'resistor'),
            
            # Common capacitor manufacturers  
            r'(?i)murata.*capacitor': ('Device', 'C', 'capacitor'),
            r'(?i)tdk.*capacitor': ('Device', 'C', 'capacitor'),
            r'(?i)samsung.*capacitor': ('Device', 'C', 'capacitor'),
            
            # Common IC manufacturers
            r'(?i)ti.*\b(lm|tl|opa)': ('Device', 'U', 'ic'),
            r'(?i)analog.*devices': ('Device', 'U', 'ic'),
            r'(?i)maxim.*integrated': ('Device', 'U', 'ic'),
            r'(?i)microchip.*pic': ('MCU', 'MCU_Generic', 'ic'),
            r'(?i)atmel.*atmega': ('MCU', 'MCU_Generic', 'ic'),
            r'(?i)stm.*stm32': ('MCU', 'MCU_Generic', 'ic'),
        }
    
    def map_component_to_symbol(self, component: Dict[str, Any]) -> Tuple[str, str, str]:
        """
        Map component to appropriate symbol based on reference, value, description, and manufacturer.
        
        Args:
            component: Component dictionary with reference, value, description, etc.
            
        Returns:
            Tuple of (lib_name, symbol_name, graphics_type)
        """
        reference = component.get('reference', '').strip()
        value = component.get('value', '').strip()
        description = component.get('description', '').strip()
        manufacturer = component.get('manufacturer', '').strip()
        
        logger.debug(f"Mapping component: ref={reference}, val={value}, desc={description}")
        
        # Try reference pattern matching first (most reliable)
        if reference:
            for pattern, (lib_name, symbol_name, graphics_type) in self.reference_patterns.items():
                if re.match(pattern, reference, re.IGNORECASE):
                    logger.debug(f"Matched reference pattern: {pattern} -> {lib_name}:{symbol_name}")
                    return lib_name, symbol_name, graphics_type
        
        # Try value pattern matching
        if value:
            for pattern, (lib_name, symbol_name, graphics_type) in self.value_patterns.items():
                if re.match(pattern, value, re.IGNORECASE):
                    logger.debug(f"Matched value pattern: {pattern} -> {lib_name}:{symbol_name}")
                    return lib_name, symbol_name, graphics_type
        
        # Try description pattern matching
        if description:
            for pattern, (lib_name, symbol_name, graphics_type) in self.description_patterns.items():
                if re.search(pattern, description, re.IGNORECASE):
                    logger.debug(f"Matched description pattern: {pattern} -> {lib_name}:{symbol_name}")
                    return lib_name, symbol_name, graphics_type
        
        # Try manufacturer pattern matching
        if manufacturer:
            combined_text = f"{manufacturer} {description} {value}".strip()
            for pattern, (lib_name, symbol_name, graphics_type) in self.manufacturer_patterns.items():
                if re.search(pattern, combined_text, re.IGNORECASE):
                    logger.debug(f"Matched manufacturer pattern: {pattern} -> {lib_name}:{symbol_name}")
                    return lib_name, symbol_name, graphics_type
        
        # Fallback mapping based on partial matches
        fallback_mapping = self._get_fallback_mapping(reference, value, description)
        logger.debug(f"Using fallback mapping: {fallback_mapping}")
        return fallback_mapping
    
    def _get_fallback_mapping(self, reference: str, value: str, description: str) -> Tuple[str, str, str]:
        """Generate fallback mapping when no patterns match."""
        # Combine all text for analysis
        combined_text = f"{reference} {value} {description}".lower()
        
        # Simple keyword-based fallback detection
        if any(keyword in combined_text for keyword in ['resistor', 'ohm', 'kohm', 'mohm']):
            return ('Device', 'R', 'resistor')
        elif any(keyword in combined_text for keyword in ['capacitor', 'cap', 'farad', 'uf', 'nf', 'pf']):
            return ('Device', 'C', 'capacitor')
        elif any(keyword in combined_text for keyword in ['inductor', 'choke', 'coil', 'henry', 'uh', 'mh']):
            return ('Device', 'L', 'inductor')
        elif any(keyword in combined_text for keyword in ['diode', 'led']):
            return ('Device', 'D', 'diode')
        elif any(keyword in combined_text for keyword in ['transistor', 'mosfet', 'npn', 'pnp']):
            return ('Device', 'Q_NPN_BCE', 'transistor')
        elif any(keyword in combined_text for keyword in ['connector', 'socket', 'header', 'terminal']):
            return ('Connector', 'Conn_01x02_Pin', 'connector')
        elif any(keyword in combined_text for keyword in ['battery', 'cell', 'power']):
            return ('Device', 'Generic', 'connector')  # Map batteries to generic with connector graphics
        elif any(keyword in combined_text for keyword in ['switch', 'button']):
            return ('Switch', 'SW_Push', 'switch')
        elif any(keyword in combined_text for keyword in ['crystal', 'oscillator', 'xtal']):
            return ('Device', 'Crystal', 'crystal')
        elif any(keyword in combined_text for keyword in ['ic', 'chip', 'controller', 'processor']):
            return ('Device', 'U', 'ic')
        else:
            # Ultimate fallback
            return ('Device', 'Generic', 'generic')
    
    def get_component_count_by_type(self, components: list) -> Dict[str, int]:
        """Get component count statistics by type."""
        type_counts = {}
        
        for comp in components:
            _, _, graphics_type = self.map_component_to_symbol(comp)
            type_counts[graphics_type] = type_counts.get(graphics_type, 0) + 1
        
        return type_counts

# Convenience functions for easy import
def map_component_to_symbol(component: Dict[str, Any]) -> Tuple[str, str, str]:
    """
    Map single component to symbol definition.
    
    Args:
        component: Component dictionary
        
    Returns:
        Tuple of (lib_name, symbol_name, graphics_type)
    """
    mapper = ComponentToSymbolMapper()
    return mapper.map_component_to_symbol(component)

def map_components_to_symbols(components: list) -> list:
    """
    Map list of components to symbol definitions.
    
    Args:
        components: List of component dictionaries
        
    Returns:
        List of components with lib_name, symbol_name, graphics_type added
    """
    mapper = ComponentToSymbolMapper()
    
    for comp in components:
        lib_name, symbol_name, graphics_type = mapper.map_component_to_symbol(comp)
        comp['lib_name'] = lib_name
        comp['symbol_name'] = symbol_name
        comp['graphics_type'] = graphics_type
    
    return components

def get_symbol_mapping_stats(components: list) -> Dict[str, Any]:
    """
    Get statistics about symbol mappings.
    
    Args:
        components: List of component dictionaries
        
    Returns:
        Dictionary with mapping statistics
    """
    mapper = ComponentToSymbolMapper()
    
    # Map all components
    mapped_components = map_components_to_symbols(components.copy())
    
    # Get type counts
    type_counts = mapper.get_component_count_by_type(components)
    
    # Get unique symbols
    unique_symbols = set()
    for comp in mapped_components:
        lib_id = f"{comp['lib_name']}:{comp['symbol_name']}"
        unique_symbols.add(lib_id)
    
    return {
        'total_components': len(components),
        'unique_symbols': len(unique_symbols),
        'type_distribution': type_counts,
        'symbol_list': sorted(list(unique_symbols))
    }