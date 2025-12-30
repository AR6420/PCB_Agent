"""
Complete working connector/battery symbol for KiCad S-expression generation.
Generates Device:Generic and connector symbols that display properly in KiCad.
"""

import uuid
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def get_complete_generic_symbol() -> str:
    """
    Generate complete Device:Generic symbol with connector-style graphics.
    
    Returns:
        Complete symbol definition string for KiCad S-expression
    """
    return '''    (symbol "Device:Generic" (pin_numbers hide) (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 0 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "Generic" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "generic connector terminal" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Generic component symbol" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Generic_0_1"
        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center -1.27 0) (radius 0.254)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center 1.27 0) (radius 0.254)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (text "GEN" (at 0 0 0)
          (effects (font (size 0.635 0.635)))
        )
      )
      (symbol "Generic_1_1"
        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

def get_complete_connector_symbol() -> str:
    """
    Generate complete Connector:Conn_01x02_Pin symbol.
    
    Returns:
        Complete connector symbol definition string for KiCad S-expression
    """
    return '''    (symbol "Connector:Conn_01x02_Pin" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
      (property "Reference" "J" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "Conn_01x02_Pin" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "connector" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Generic connector, single row, 01x02, script generated (kicad-library-utils/schlib/autogen/connector/)" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Conn_01x02_Pin_0_1"
        (rectangle (start -1.27 -2.413) (end 0 -2.667)
          (stroke (width 0.1524) (type default))
          (fill (type none))
        )
        (rectangle (start -1.27 0.127) (end 0 -0.127)
          (stroke (width 0.1524) (type default))
          (fill (type none))
        )
        (rectangle (start -1.27 1.27) (end 1.27 -3.81)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
      )
      (symbol "Conn_01x02_Pin_1_1"
        (pin passive line (at -5.08 0 0) (length 3.81)
          (name "Pin_1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at -5.08 -2.54 0) (length 3.81)
          (name "Pin_2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

def get_battery_symbol() -> str:
    """
    Generate complete Device:Battery symbol for battery components.
    
    Returns:
        Complete battery symbol definition string for KiCad S-expression
    """
    return '''    (symbol "Device:Battery" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
      (property "Reference" "BT" (at 2.54 2.54 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "Battery" (at 2.54 0 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "" (at 0 1.524 90) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 1.524 90) (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "battery cell" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Multiple-cell battery" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Battery_0_1"
        (rectangle (start -2.032 -1.397) (end 2.032 -1.651)
          (stroke (width 0) (type default))
          (fill (type outline))
        )
        (rectangle (start -2.032 1.651) (end 2.032 1.397)
          (stroke (width 0) (type default))
          (fill (type outline))
        )
        (rectangle (start -1.3208 -1.397) (end 1.3208 -0.6858)
          (stroke (width 0) (type default))
          (fill (type outline))
        )
        (rectangle (start -1.3208 0.6858) (end 1.3208 1.397)
          (stroke (width 0) (type default))
          (fill (type outline))
        )
        (polyline
          (pts
            (xy 0 -1.524)
            (xy 0 -1.27)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 -1.016)
            (xy 0 -0.762)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 -0.508)
            (xy 0 -0.254)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 0)
            (xy 0 0.254)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 0.508)
            (xy 0 0.762)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 1.016)
            (xy 0 1.27)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 1.524)
            (xy 0 1.778)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.762 3.048)
            (xy 1.778 3.048)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 3.556)
            (xy 1.27 2.54)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "Battery_1_1"
        (pin passive line (at 0 5.08 270) (length 2.54)
          (name "+" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 2.54)
          (name "-" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

def get_generic_graphics() -> str:
    """
    Get just the graphics part for generic symbol.
    
    Returns:
        Generic component graphics string
    """
    return '''        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center -1.27 0) (radius 0.254)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center 1.27 0) (radius 0.254)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (text "GEN" (at 0 0 0)
          (effects (font (size 0.635 0.635)))
        )'''

def get_connector_graphics() -> str:
    """
    Get just the graphics part for connector symbol.
    
    Returns:
        Connector graphics string
    """
    return '''        (rectangle (start -1.27 -2.413) (end 0 -2.667)
          (stroke (width 0.1524) (type default))
          (fill (type none))
        )
        (rectangle (start -1.27 0.127) (end 0 -0.127)
          (stroke (width 0.1524) (type default))
          (fill (type none))
        )
        (rectangle (start -1.27 1.27) (end 1.27 -3.81)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )'''

def get_generic_pin_definitions() -> str:
    """
    Get pin definitions for generic symbol.
    
    Returns:
        Pin definitions string
    """
    return '''        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''

def get_connector_pin_definitions() -> str:
    """
    Get pin definitions for connector symbol.
    
    Returns:
        Pin definitions string
    """
    return '''        (pin passive line (at -5.08 0 0) (length 3.81)
          (name "Pin_1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at -5.08 -2.54 0) (length 3.81)
          (name "Pin_2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''

def generate_generic_symbol_with_uuid() -> Dict[str, Any]:
    """
    Generate generic symbol with unique UUIDs for schematic placement.
    
    Returns:
        Dictionary with symbol definition and metadata
    """
    symbol_uuid = str(uuid.uuid4())
    pin1_uuid = str(uuid.uuid4())
    pin2_uuid = str(uuid.uuid4())
    
    return {
        'lib_id': 'Device:Generic',
        'symbol_name': 'Generic',
        'lib_name': 'Device',
        'graphics_type': 'generic',
        'symbol_uuid': symbol_uuid,
        'pin_uuids': [pin1_uuid, pin2_uuid],
        'symbol_definition': get_complete_generic_symbol(),
        'graphics': get_generic_graphics(),
        'pins': get_generic_pin_definitions(),
        'reference_prefix': 'U',
        'description': 'Generic component with connector-style graphics'
    }

def generate_connector_symbol_with_uuid() -> Dict[str, Any]:
    """
    Generate connector symbol with unique UUIDs for schematic placement.
    
    Returns:
        Dictionary with symbol definition and metadata
    """
    symbol_uuid = str(uuid.uuid4())
    pin1_uuid = str(uuid.uuid4())
    pin2_uuid = str(uuid.uuid4())
    
    return {
        'lib_id': 'Connector:Conn_01x02_Pin',
        'symbol_name': 'Conn_01x02_Pin',
        'lib_name': 'Connector',
        'graphics_type': 'connector',
        'symbol_uuid': symbol_uuid,
        'pin_uuids': [pin1_uuid, pin2_uuid],
        'symbol_definition': get_complete_connector_symbol(),
        'graphics': get_connector_graphics(),
        'pins': get_connector_pin_definitions(),
        'reference_prefix': 'J',
        'description': '2-pin connector with proper terminal graphics'
    }

def generate_battery_symbol_with_uuid() -> Dict[str, Any]:
    """
    Generate battery symbol with unique UUIDs for schematic placement.
    
    Returns:
        Dictionary with symbol definition and metadata
    """
    symbol_uuid = str(uuid.uuid4())
    pin1_uuid = str(uuid.uuid4())
    pin2_uuid = str(uuid.uuid4())
    
    return {
        'lib_id': 'Device:Battery',
        'symbol_name': 'Battery',
        'lib_name': 'Device',
        'graphics_type': 'battery',
        'symbol_uuid': symbol_uuid,
        'pin_uuids': [pin1_uuid, pin2_uuid],
        'symbol_definition': get_battery_symbol(),
        'graphics': get_generic_graphics(),  # Fallback to generic graphics
        'pins': get_generic_pin_definitions(),
        'reference_prefix': 'BT',
        'description': 'Battery with proper cell graphics'
    }

# Test function to verify symbol generation
def test_connector_symbols():
    """Test connector symbol generation."""
    try:
        # Test generic symbol
        generic = get_complete_generic_symbol()
        assert 'Device:Generic' in generic
        assert 'rectangle' in generic
        assert 'circle' in generic
        assert 'name "1"' in generic
        assert 'name "2"' in generic
        
        # Test connector symbol
        connector = get_complete_connector_symbol()
        assert 'Connector:Conn_01x02_Pin' in connector
        assert 'rectangle' in connector
        assert 'Pin_1' in connector
        assert 'Pin_2' in connector
        
        # Test battery symbol
        battery = get_battery_symbol()
        assert 'Device:Battery' in battery
        assert 'name "+"' in battery
        assert 'name "-"' in battery
        
        logger.info("✅ Connector symbols test passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Connector symbols test failed: {e}")
        return False

if __name__ == "__main__":
    # Test the symbols when run directly
    test_result = test_connector_symbols()
    if test_result:
        print("Connector symbols generation test: PASSED")
        print("\nSample generic symbol definition:")
        print(get_complete_generic_symbol()[:200] + "...")
    else:
        print("Connector symbols generation test: FAILED")