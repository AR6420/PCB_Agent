"""
Complete Symbol Library Generator for KiCad S-expression files.
Ensures ALL referenced symbols have corresponding definitions in lib_symbols section.
"""

import uuid
import logging
from typing import List, Dict, Any, Set, Tuple

logger = logging.getLogger(__name__)

class CompleteSymbolLibraryGenerator:
    """
    Generates complete symbol library definitions for all components referenced in a schematic.
    Ensures every lib_id used in symbol instances has a corresponding symbol definition.
    """
    
    def __init__(self):
        self.symbol_graphics = {}
        self.symbol_pins = {}
        self._initialize_symbol_definitions()
    
    def _initialize_symbol_definitions(self):
        """Initialize all symbol graphics and pin definitions."""
        self._setup_graphics_definitions()
        self._setup_pin_definitions()
    
    def _setup_graphics_definitions(self):
        """Setup component-specific graphics definitions with proper IEEE/IEC symbols."""
        self.symbol_graphics = {
            # Resistor - Zigzag pattern (IEEE standard)
            'Device:R': '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.032 0.508)
            (xy -1.524 -0.508)
            (xy -1.016 0.508)
            (xy -0.508 -0.508)
            (xy 0 0.508)
            (xy 0.508 -0.508)
            (xy 1.016 0.508)
            (xy 1.524 -0.508)
            (xy 2.032 0.508)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            
            # Capacitor - Parallel plates
            'Device:C': '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -0.635 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.635 0)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -0.635 -2.54)
            (xy -0.635 2.54)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.635 -2.54)
            (xy 0.635 2.54)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            
            # Diode - Triangle with bar
            'Device:D': '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.27 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 0)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
            (xy 1.27 0)
            (xy -1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            
            # LED - Triangle with bar and light arrows
            'Device:LED': '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.27 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 0)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
            (xy 1.27 0)
            (xy -1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -0.635 1.905)
            (xy 0.635 3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.635 3.175)
            (xy 0.127 2.667)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.635 3.175)
            (xy 0.127 3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            
            # Inductor - Coil pattern
            'Device:L': '''        (arc (start -2.54 0) (mid -1.905 0.635) (end -1.27 0)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (arc (start -1.27 0) (mid -0.635 0.635) (end 0 0)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (arc (start 0 0) (mid 0.635 0.635) (end 1.27 0)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (arc (start 1.27 0) (mid 1.905 0.635) (end 2.54 0)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            
            # Generic IC - Rectangle
            'Device:U': '''        (rectangle (start -5.08 5.08) (end 5.08 -5.08)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
        (polyline
          (pts
            (xy -3.81 3.81)
            (xy -3.175 3.81)
            (xy -3.175 -3.81)
            (xy -3.81 -3.81)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            
            # Generic component
            'Device:Generic': '''        (rectangle (start -2.54 2.54) (end 2.54 -2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (text "GENERIC" (at 0 0 0)
          (effects (font (size 0.635 0.635)))
        )''',
            
            # Transistor NPN
            'Device:Q_NPN_BCE': '''        (circle (center 0 0) (radius 2.794)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
          )
          (stroke (width 0.508) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 0)
            (xy -2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 0.635)
            (xy 1.27 1.905)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 -0.635)
            (xy 1.27 -1.905)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 1.905)
            (xy 1.27 2.54)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 -1.905)
            (xy 1.27 -2.54)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.635 -1.27)
            (xy 1.27 -1.905)
            (xy 0.635 -1.905)
            (xy 0.635 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )''',
            
            # Crystal
            'Device:Crystal': '''        (rectangle (start -1.27 1.905) (end 1.27 -1.905)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.905 0)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.905 -2.54)
            (xy -1.905 2.54)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.905 -2.54)
            (xy 1.905 2.54)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            
            # Switch
            'Switch:SW_Push': '''        (circle (center -2.032 0) (radius 0.508)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center 2.032 0) (radius 0.508)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.524 0.254)
            (xy 1.524 1.524)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 1.27)
            (xy 0 3.048)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (text "PUSH" (at 0 -1.905 0)
          (effects (font (size 0.635 0.635)))
        )''',
            
            # Connector
            'Connector:Conn_01x02_Pin': '''        (rectangle (start -2.54 2.54) (end 2.54 -2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center -1.27 0.635) (radius 0.254)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center -1.27 -0.635) (radius 0.254)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.54 0.635)
            (xy -1.524 0.635)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.54 -0.635)
            (xy -1.524 -0.635)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
        }
    
    def _setup_pin_definitions(self):
        """Setup pin definitions for each symbol type."""
        self.symbol_pins = {
            'Device:R': '''        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:C': '''        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:D': '''        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:LED': '''        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:L': '''        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:U': '''        (pin input line (at -7.62 1.27 0) (length 2.54)
          (name "IN" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 -7.62 90) (length 2.54)
          (name "GND" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 7.62 270) (length 2.54)
          (name "VCC" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )
        (pin output line (at 7.62 1.27 180) (length 2.54)
          (name "OUT" (effects (font (size 1.27 1.27))))
          (number "4" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:Generic': '''        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:Q_NPN_BCE': '''        (pin input line (at -5.08 0 0) (length 2.54)
          (name "B" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 5.08 270) (length 2.54)
          (name "C" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 -5.08 90) (length 2.54)
          (name "E" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )''',
        
            'Device:Crystal': '''        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Switch:SW_Push': '''        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
        
            'Connector:Conn_01x02_Pin': '''        (pin passive line (at -5.08 0.635 0) (length 2.54)
          (name "Pin_1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at -5.08 -0.635 0) (length 2.54)
          (name "Pin_2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
        }
    
    def extract_required_symbols(self, components: List[Dict[str, Any]]) -> Set[str]:
        """Extract all unique lib_id symbols required from components list."""
        required_symbols = set()
        
        for comp in components:
            lib_name = comp.get('lib_name', 'Device')
            symbol_name = comp.get('symbol_name', 'U')
            lib_id = f"{lib_name}:{symbol_name}"
            required_symbols.add(lib_id)
            
            logger.debug(f"Component {comp.get('reference', 'Unknown')} requires symbol: {lib_id}")
        
        return required_symbols
    
    def generate_symbol_definition(self, lib_id: str) -> str:
        """Generate complete symbol definition for given lib_id."""
        # Extract symbol name from lib_id (e.g., "Device:R" -> "R")
        if ':' in lib_id:
            lib_name, symbol_name = lib_id.split(':', 1)
        else:
            lib_name, symbol_name = 'Device', lib_id
        
        # Get graphics and pins for this symbol
        graphics = self.symbol_graphics.get(lib_id, self._get_fallback_graphics(symbol_name))
        pins = self.symbol_pins.get(lib_id, self._get_fallback_pins())
        
        # Generate complete symbol definition
        symbol_def = f'''    (symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "{self._get_reference_prefix(symbol_name)}" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "{symbol_name}" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "{symbol_name}_0_1"
{graphics}
      )
      (symbol "{symbol_name}_1_1"
{pins}
      )
    )'''
        
        return symbol_def
    
    def generate_complete_lib_symbols(self, components: List[Dict[str, Any]]) -> str:
        """Generate complete lib_symbols section with all required symbol definitions."""
        # Extract all required symbols
        required_symbols = self.extract_required_symbols(components)
        
        if not required_symbols:
            logger.warning("No symbols found in components, generating minimal set")
            required_symbols = {'Device:R', 'Device:C', 'Device:D', 'Device:U'}
        
        # Generate lib_symbols section
        lib_symbols = ["  (lib_symbols"]
        
        # Sort symbols for consistent output
        for lib_id in sorted(required_symbols):
            try:
                symbol_def = self.generate_symbol_definition(lib_id)
                lib_symbols.append(symbol_def)
                logger.debug(f"Generated symbol definition for: {lib_id}")
            except Exception as e:
                logger.error(f"Failed to generate symbol definition for {lib_id}: {e}")
                # Generate fallback definition
                fallback_def = self._generate_fallback_symbol(lib_id)
                lib_symbols.append(fallback_def)
        
        lib_symbols.append("  )")
        
        logger.info(f"Generated lib_symbols section with {len(required_symbols)} symbol definitions")
        return '\n'.join(lib_symbols)
    
    def _get_reference_prefix(self, symbol_name: str) -> str:
        """Get appropriate reference prefix for symbol."""
        prefix_map = {
            'R': 'R',
            'C': 'C', 
            'L': 'L',
            'D': 'D',
            'LED': 'LED',
            'U': 'U',
            'Generic': 'U',
            'Q_NPN_BCE': 'Q',
            'Crystal': 'Y',
            'SW_Push': 'SW',
            'Conn_01x02_Pin': 'J'
        }
        return prefix_map.get(symbol_name, 'U')
    
    def _get_fallback_graphics(self, symbol_name: str) -> str:
        """Generate fallback graphics for unknown symbols."""
        return '''        (rectangle (start -2.54 2.54) (end 2.54 -2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (text "{}" (at 0 0 0)
          (effects (font (size 0.635 0.635)))
        )'''.format(symbol_name)
    
    def _get_fallback_pins(self) -> str:
        """Generate fallback pin definitions for unknown symbols."""
        return '''        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
    
    def _generate_fallback_symbol(self, lib_id: str) -> str:
        """Generate complete fallback symbol definition."""
        if ':' in lib_id:
            lib_name, symbol_name = lib_id.split(':', 1)
        else:
            lib_name, symbol_name = 'Device', lib_id
        
        graphics = self._get_fallback_graphics(symbol_name)
        pins = self._get_fallback_pins()
        reference_prefix = self._get_reference_prefix(symbol_name)
        
        return f'''    (symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "{reference_prefix}" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "{symbol_name}" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "{symbol_name}_0_1"
{graphics}
      )
      (symbol "{symbol_name}_1_1"
{pins}
      )
    )'''

# Convenience function for easy import
def generate_complete_symbol_library(components: List[Dict[str, Any]]) -> str:
    """
    Generate complete symbol library for given components.
    
    Args:
        components: List of component dictionaries with lib_name and symbol_name
        
    Returns:
        Complete lib_symbols section as string
    """
    generator = CompleteSymbolLibraryGenerator()
    return generator.generate_complete_lib_symbols(components)