"""
Resistor zigzag graphics generator for KiCad S-expression format.
Generates professional IEEE standard resistor symbol with zigzag pattern.
"""

def get_resistor_zigzag_graphics() -> str:
    """
    Generate resistor zigzag polyline graphics for KiCad S-expression format.
    
    Returns:
        str: Complete resistor symbol graphics with proper zigzag pattern
    """
    return '''        (polyline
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
        )'''

def get_resistor_pin_definitions() -> str:
    """
    Generate pin definitions for resistor symbol.
    
    Returns:
        str: Pin definitions for 2-terminal resistor
    """
    return '''        (pin passive line (at -2.54 0 0) (length 0)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 0 180) (length 0)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''

def get_complete_resistor_symbol(symbol_name: str = "R") -> str:
    """
    Generate complete resistor symbol definition for KiCad S-expression.
    
    Args:
        symbol_name: Symbol name (default: "R")
    
    Returns:
        str: Complete resistor symbol with graphics and pins
    """
    return f'''    (symbol "Device:{symbol_name}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "{symbol_name[0]}" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "{symbol_name}" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "{symbol_name}_0_1"
{get_resistor_zigzag_graphics()}
      )
      (symbol "{symbol_name}_1_1"
{get_resistor_pin_definitions()}
      )
    )'''