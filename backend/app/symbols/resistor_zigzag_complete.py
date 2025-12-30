"""
Complete working resistor symbol with zigzag pattern for KiCad S-expression generation.
Generates Device:Resistor symbol that displays as proper zigzag pattern in KiCad.
"""

import uuid
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def get_complete_resistor_symbol() -> str:
    """
    Generate complete Device:Resistor symbol with zigzag graphics.
    
    Returns:
        Complete symbol definition string for KiCad S-expression
    """
    return '''    (symbol "Device:Resistor" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "Resistor" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "R res resistor" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Resistor" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Resistor_0_1"
        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.032 1.016)
            (xy -1.524 -1.016)
            (xy -1.016 1.016)
            (xy -0.508 -1.016)
            (xy 0 1.016)
            (xy 0.508 -1.016)
            (xy 1.016 1.016)
            (xy 1.524 -1.016)
            (xy 2.032 1.016)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "Resistor_1_1"
        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

def get_resistor_zigzag_graphics() -> str:
    """
    Get just the zigzag graphics part for resistor symbol.
    
    Returns:
        Zigzag polyline graphics string
    """
    return '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.032 1.016)
            (xy -1.524 -1.016)
            (xy -1.016 1.016)
            (xy -0.508 -1.016)
            (xy 0 1.016)
            (xy 0.508 -1.016)
            (xy 1.016 1.016)
            (xy 1.524 -1.016)
            (xy 2.032 1.016)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''

def get_resistor_pin_definitions() -> str:
    """
    Get pin definitions for resistor symbol.
    
    Returns:
        Pin definitions string
    """
    return '''        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''

def generate_resistor_symbol_with_uuid() -> Dict[str, Any]:
    """
    Generate resistor symbol with unique UUIDs for schematic placement.
    
    Returns:
        Dictionary with symbol definition and metadata
    """
    symbol_uuid = str(uuid.uuid4())
    pin1_uuid = str(uuid.uuid4())
    pin2_uuid = str(uuid.uuid4())
    
    return {
        'lib_id': 'Device:Resistor',
        'symbol_name': 'Resistor',
        'lib_name': 'Device',
        'graphics_type': 'resistor',
        'symbol_uuid': symbol_uuid,
        'pin_uuids': [pin1_uuid, pin2_uuid],
        'symbol_definition': get_complete_resistor_symbol(),
        'graphics': get_resistor_zigzag_graphics(),
        'pins': get_resistor_pin_definitions(),
        'reference_prefix': 'R',
        'description': 'Resistor with IEEE zigzag pattern'
    }

# Test function to verify symbol generation
def test_resistor_symbol():
    """Test resistor symbol generation."""
    try:
        symbol = get_complete_resistor_symbol()
        
        # Verify key components
        assert 'Device:Resistor' in symbol
        assert 'zigzag' in symbol.lower() or 'polyline' in symbol
        assert 'xy -2.54 0' in symbol  # Start point
        assert 'xy 2.54 0' in symbol   # End point
        assert 'pin passive line' in symbol
        assert 'number "1"' in symbol
        assert 'number "2"' in symbol
        
        logger.info("✅ Resistor symbol test passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Resistor symbol test failed: {e}")
        return False

if __name__ == "__main__":
    # Test the symbol when run directly
    test_result = test_resistor_symbol()
    if test_result:
        print("Resistor symbol generation test: PASSED")
        print("\nSample symbol definition:")
        print(get_complete_resistor_symbol()[:200] + "...")
    else:
        print("Resistor symbol generation test: FAILED")