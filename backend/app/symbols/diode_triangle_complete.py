"""
Complete working diode symbol with triangle and cathode bar for KiCad S-expression generation.
Generates Device:Diode symbol that displays as proper triangle+bar pattern in KiCad.
"""

import uuid
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def get_complete_diode_symbol() -> str:
    """
    Generate complete Device:Diode symbol with triangle and cathode bar graphics.
    
    Returns:
        Complete symbol definition string for KiCad S-expression
    """
    return '''    (symbol "Device:Diode" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "Diode" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Diode_0_1"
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
      )
      (symbol "Diode_1_1"
        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

def get_diode_triangle_graphics() -> str:
    """
    Get just the triangle and cathode bar graphics part for diode symbol.
    
    Returns:
        Triangle and bar polyline graphics string
    """
    return '''        (polyline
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
        )'''

def get_diode_pin_definitions() -> str:
    """
    Get pin definitions for diode symbol with proper A/K naming.
    
    Returns:
        Pin definitions string
    """
    return '''        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''

def get_led_symbol() -> str:
    """
    Generate complete Device:LED symbol with triangle, bar, and light arrows.
    
    Returns:
        Complete LED symbol definition string
    """
    return '''    (symbol "Device:LED" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "LED" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "LED diode light-emitting-diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Light emitting diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "LED_0_1"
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
        )
        (polyline
          (pts
            (xy 0.508 1.905)
            (xy 1.778 3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.778 3.175)
            (xy 1.27 2.667)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.778 3.175)
            (xy 1.27 3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "LED_1_1"
        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

def generate_diode_symbol_with_uuid() -> Dict[str, Any]:
    """
    Generate diode symbol with unique UUIDs for schematic placement.
    
    Returns:
        Dictionary with symbol definition and metadata
    """
    symbol_uuid = str(uuid.uuid4())
    pin1_uuid = str(uuid.uuid4())
    pin2_uuid = str(uuid.uuid4())
    
    return {
        'lib_id': 'Device:Diode',
        'symbol_name': 'Diode',
        'lib_name': 'Device',
        'graphics_type': 'diode',
        'symbol_uuid': symbol_uuid,
        'pin_uuids': [pin1_uuid, pin2_uuid],
        'symbol_definition': get_complete_diode_symbol(),
        'graphics': get_diode_triangle_graphics(),
        'pins': get_diode_pin_definitions(),
        'reference_prefix': 'D',
        'description': 'Diode with IEEE triangle and cathode bar'
    }

def generate_led_symbol_with_uuid() -> Dict[str, Any]:
    """
    Generate LED symbol with unique UUIDs for schematic placement.
    
    Returns:
        Dictionary with symbol definition and metadata
    """
    symbol_uuid = str(uuid.uuid4())
    pin1_uuid = str(uuid.uuid4())
    pin2_uuid = str(uuid.uuid4())
    
    return {
        'lib_id': 'Device:LED',
        'symbol_name': 'LED',
        'lib_name': 'Device',
        'graphics_type': 'led',
        'symbol_uuid': symbol_uuid,
        'pin_uuids': [pin1_uuid, pin2_uuid],
        'symbol_definition': get_led_symbol(),
        'graphics': get_diode_triangle_graphics(),  # LED uses same triangle base
        'pins': get_diode_pin_definitions(),
        'reference_prefix': 'D',
        'description': 'LED with IEEE triangle, cathode bar, and light arrows'
    }

# Test function to verify symbol generation
def test_diode_symbol():
    """Test diode symbol generation."""
    try:
        symbol = get_complete_diode_symbol()
        
        # Verify key components
        assert 'Device:Diode' in symbol
        assert 'triangle' in symbol.lower() or 'xy -1.27 -1.27' in symbol  # Triangle start
        assert 'xy 1.27 0' in symbol      # Triangle apex
        assert 'xy -1.27 1.27' in symbol  # Triangle end
        assert 'xy 1.27 -1.27' in symbol  # Cathode bar start
        assert 'xy 1.27 1.27' in symbol   # Cathode bar end
        assert 'name "K"' in symbol       # Cathode pin
        assert 'name "A"' in symbol       # Anode pin
        assert 'number "1"' in symbol
        assert 'number "2"' in symbol
        
        logger.info("✅ Diode symbol test passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Diode symbol test failed: {e}")
        return False

if __name__ == "__main__":
    # Test the symbol when run directly
    test_result = test_diode_symbol()
    if test_result:
        print("Diode symbol generation test: PASSED")
        print("\nSample symbol definition:")
        print(get_complete_diode_symbol()[:200] + "...")
    else:
        print("Diode symbol generation test: FAILED")