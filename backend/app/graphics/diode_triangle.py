"""
Diode triangle graphics generator for KiCad S-expression format.
Generates professional IEEE standard diode symbol with triangle and bar.
"""

def get_diode_triangle_graphics() -> str:
    """
    Generate diode triangle and bar graphics for KiCad S-expression format.
    
    Returns:
        str: Complete diode symbol graphics with triangle anode and bar cathode
    """
    return '''        (polyline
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
        )'''

def get_led_triangle_graphics() -> str:
    """
    Generate LED triangle and bar graphics with light emission arrows.
    
    Returns:
        str: Complete LED symbol graphics with triangle, bar, and arrows
    """
    return '''        (polyline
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
        )'''

def get_diode_pin_definitions() -> str:
    """
    Generate pin definitions for diode symbol.
    
    Returns:
        str: Pin definitions for 2-terminal diode (anode and cathode)
    """
    return '''        (pin passive line (at -2.54 0 0) (length 0)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 0 180) (length 0)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''

def get_complete_diode_symbol(symbol_name: str = "D", is_led: bool = False) -> str:
    """
    Generate complete diode symbol definition for KiCad S-expression.
    
    Args:
        symbol_name: Symbol name (default: "D")
        is_led: If True, generates LED symbol with arrows
    
    Returns:
        str: Complete diode symbol with graphics and pins
    """
    graphics = get_led_triangle_graphics() if is_led else get_diode_triangle_graphics()
    
    return f'''    (symbol "Device:{symbol_name}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "{symbol_name[0]}" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "{symbol_name}" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "{symbol_name}_0_1"
{graphics}
      )
      (symbol "{symbol_name}_1_1"
{get_diode_pin_definitions()}
      )
    )'''