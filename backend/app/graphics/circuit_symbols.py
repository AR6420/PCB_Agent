"""
Complete Circuit Symbol Graphics Library for KiCad S-Expression Generation.

This module provides precise circuit symbol graphics with exact coordinates and stroke definitions
that display correctly in KiCad. Each symbol is designed according to IEEE/IEC standards.
"""

from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import math

@dataclass
class Point:
    """2D point with x, y coordinates."""
    x: float
    y: float
    
    def __str__(self) -> str:
        return f"(xy {self.x} {self.y})"

@dataclass
class Stroke:
    """Stroke definition for graphics elements."""
    width: float = 0.254
    stroke_type: str = "default"
    
    def __str__(self) -> str:
        return f"(stroke (width {self.width}) (type {self.stroke_type}))"

@dataclass
class Fill:
    """Fill definition for graphics elements."""
    fill_type: str = "none"
    
    def __str__(self) -> str:
        return f"(fill (type {self.fill_type}))"

class CircuitSymbolGraphics:
    """
    Complete library of circuit symbol graphics for KiCad S-expression generation.
    All coordinates are in mm and designed for proper display in KiCad.
    """
    
    def __init__(self):
        self.standard_stroke = Stroke(0.254, "default")
        self.thick_stroke = Stroke(0.508, "default")
        self.thin_stroke = Stroke(0.127, "default")
        self.no_fill = Fill("none")
        self.outline_fill = Fill("outline")
        self.background_fill = Fill("background")
    
    def resistor_zigzag(self) -> str:
        """
        IEEE standard resistor symbol with zigzag pattern.
        Total length: 5.08mm, height: ±1.016mm
        """
        points = [
            Point(-2.54, 0),      # Left terminal
            Point(-2.032, 0),     # Start of zigzag
            Point(-1.651, 1.016), # Peak 1
            Point(-1.27, -1.016), # Valley 1
            Point(-0.889, 1.016), # Peak 2
            Point(-0.508, -1.016), # Valley 2
            Point(-0.127, 1.016), # Peak 3
            Point(0.254, -1.016), # Valley 3
            Point(0.635, 1.016),  # Peak 4
            Point(1.016, -1.016), # Valley 4
            Point(1.397, 1.016),  # Peak 5
            Point(1.778, -1.016), # Valley 5
            Point(2.159, 1.016),  # Peak 6
            Point(2.54, 0)        # Right terminal
        ]
        
        point_str = " ".join(str(p) for p in points)
        
        return f"""        (polyline
          (pts
            {point_str}
          )
          {self.standard_stroke}
          {self.no_fill}
        )"""
    
    def capacitor_parallel_plates(self, polarized: bool = False) -> str:
        """
        IEEE standard capacitor symbol with parallel plates.
        Plate separation: 1.27mm, height: ±2.54mm
        """
        if polarized:
            # Polarized capacitor with curved negative plate
            return f"""        (polyline
          (pts
            (xy -2.54 0)
            (xy -0.635 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.635 0)
            (xy 2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -0.635 -2.54)
            (xy -0.635 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (arc (start 0.635 -2.54) (mid 1.27 0) (end 0.635 2.54)
          {self.standard_stroke}
          {self.no_fill}
        )
        (text "+" (at -1.905 2.54 0) (effects (font (size 1.27 1.27))))"""
        else:
            # Standard capacitor with straight plates
            return f"""        (polyline
          (pts
            (xy -2.54 0)
            (xy -0.635 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.635 0)
            (xy 2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -0.635 -2.54)
            (xy -0.635 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.635 -2.54)
            (xy 0.635 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )"""
    
    def diode_triangle_bar(self, diode_type: str = "standard") -> str:
        """
        IEEE standard diode symbol with triangle and bar.
        Triangle base: 2.54mm, height: 2.54mm
        """
        base_symbol = f"""        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.27 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 0)
            (xy 2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
            (xy 1.27 0)
            (xy -1.27 -1.27)
          )
          {self.standard_stroke}
          {self.outline_fill}
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
          )
          {self.standard_stroke}
          {self.no_fill}
        )"""
        
        if diode_type == "zener":
            # Add Zener diode zigzag on cathode
            return base_symbol + f"""
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 0.889 -1.27)
            (xy 0.889 -0.889)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 1.27)
            (xy 1.651 1.27)
            (xy 1.651 0.889)
          )
          {self.standard_stroke}
          {self.no_fill}
        )"""
        elif diode_type == "schottky":
            # Add Schottky diode S-shape on cathode
            return base_symbol + f"""
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 0.889 -1.27)
            (xy 0.889 -0.635)
            (xy 1.651 -0.635)
            (xy 1.651 0)
            (xy 0.889 0)
            (xy 0.889 0.635)
            (xy 1.651 0.635)
            (xy 1.651 1.27)
            (xy 1.27 1.27)
          )
          {self.thin_stroke}
          {self.no_fill}
        )"""
        else:
            return base_symbol
    
    def led_with_arrows(self) -> str:
        """
        LED symbol with triangle, bar, and light emission arrows.
        """
        base_diode = self.diode_triangle_bar("standard")
        
        # Add light emission arrows
        arrows = f"""
        (polyline
          (pts
            (xy -0.635 1.905)
            (xy 0.635 3.175)
          )
          {self.thin_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.635 3.175)
            (xy 0.127 2.921)
          )
          {self.thin_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.635 3.175)
            (xy 0.381 2.667)
          )
          {self.thin_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.254 1.651)
            (xy 1.524 2.921)
          )
          {self.thin_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.524 2.921)
            (xy 1.016 2.667)
          )
          {self.thin_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.524 2.921)
            (xy 1.27 2.413)
          )
          {self.thin_stroke}
          {self.no_fill}
        )"""
        
        return base_diode + arrows
    
    def inductor_coils(self) -> str:
        """
        IEEE standard inductor symbol with coil arcs.
        Total length: 5.08mm, arc radius: 0.635mm
        """
        return f"""        (arc (start -2.54 0) (mid -1.905 0.635) (end -1.27 0)
          {self.standard_stroke}
          {self.no_fill}
        )
        (arc (start -1.27 0) (mid -0.635 0.635) (end 0 0)
          {self.standard_stroke}
          {self.no_fill}
        )
        (arc (start 0 0) (mid 0.635 0.635) (end 1.27 0)
          {self.standard_stroke}
          {self.no_fill}
        )
        (arc (start 1.27 0) (mid 1.905 0.635) (end 2.54 0)
          {self.standard_stroke}
          {self.no_fill}
        )"""
    
    def transistor_npn(self) -> str:
        """
        NPN transistor symbol with base, collector, emitter.
        Circle diameter: 5.588mm
        """
        return f"""        (circle (center 0 0) (radius 2.794)
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 -1.905)
            (xy -1.905 1.905)
          )
          {self.thick_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 0.635)
            (xy 1.27 1.905)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 -0.635)
            (xy 1.27 -1.905)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 1.905)
            (xy 1.27 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 -1.905)
            (xy 1.27 -2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.635 -1.27)
            (xy 1.27 -1.905)
            (xy 0.635 -1.905)
            (xy 0.635 -1.27)
          )
          {self.standard_stroke}
          {self.outline_fill}
        )"""
    
    def transistor_pnp(self) -> str:
        """
        PNP transistor symbol (arrow on emitter pointing inward).
        """
        return f"""        (circle (center 0 0) (radius 2.794)
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 -1.905)
            (xy -1.905 1.905)
          )
          {self.thick_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 0.635)
            (xy 1.27 1.905)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 -0.635)
            (xy 1.27 -1.905)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 1.905)
            (xy 1.27 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 -1.905)
            (xy 1.27 -2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.635 1.27)
            (xy 1.27 1.905)
            (xy 0.635 1.905)
            (xy 0.635 1.27)
          )
          {self.standard_stroke}
          {self.outline_fill}
        )"""
    
    def mosfet_n_channel(self) -> str:
        """
        N-Channel MOSFET symbol with gate, drain, source.
        """
        return f"""        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 -1.905)
            (xy -1.905 1.905)
          )
          {self.thin_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 -0.762)
          )
          {self.thick_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.27 -0.254)
            (xy -1.27 0.254)
          )
          {self.thick_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.27 0.762)
            (xy -1.27 1.27)
          )
          {self.thick_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.27 1.27)
            (xy 1.27 1.27)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy 1.27 -1.27)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 1.27)
            (xy 1.27 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 -2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0 0)
            (xy 1.27 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.27 0)
            (xy 2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 0.508 0.508)
            (xy 0 0)
            (xy 0.508 -0.508)
            (xy 0.508 0.508)
          )
          {self.standard_stroke}
          {self.outline_fill}
        )"""
    
    def ic_rectangle_with_notch(self, pin_count: int = 8) -> str:
        """
        IC symbol with rectangular outline and pin 1 notch.
        Standard DIP package representation.
        """
        width = 5.08
        height = max(3.81, pin_count * 0.635)
        
        return f"""        (rectangle (start -{width/2} {height/2}) (end {width/2} -{height/2})
          {self.standard_stroke}
          {self.background_fill}
        )
        (polyline
          (pts
            (xy -{width/2} {height/2 - 0.635})
            (xy -{width/2 - 0.635} {height/2})
            (xy -{width/2} {height/2})
          )
          {self.standard_stroke}
          {self.background_fill}
        )
        (text "U" (at 0 0 0) (effects (font (size 1.27 1.27))))"""
    
    def opamp_triangle(self) -> str:
        """
        Operational amplifier triangle symbol.
        Standard IEEE symbol with + and - inputs.
        """
        return f"""        (polyline
          (pts
            (xy -5.08 5.08)
            (xy 5.08 0)
            (xy -5.08 -5.08)
            (xy -5.08 5.08)
          )
          {self.standard_stroke}
          {self.background_fill}
        )
        (text "+" (at -3.81 3.175 0) (effects (font (size 1.27 1.27))))
        (text "-" (at -3.81 -3.175 0) (effects (font (size 1.27 1.27))))"""
    
    def switch_spst(self) -> str:
        """
        Single Pole Single Throw switch symbol.
        """
        return f"""        (circle (center -2.032 0) (radius 0.508)
          {self.standard_stroke}
          {self.no_fill}
        )
        (circle (center 2.032 0) (radius 0.508)
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 2.54 0)
            (xy 2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.524 0.254)
            (xy 1.524 1.524)
          )
          {self.standard_stroke}
          {self.no_fill}
        )"""
    
    def connector_pins(self, pin_count: int = 2) -> str:
        """
        Connector symbol with pin representation.
        """
        height = max(2.54, pin_count * 1.27)
        
        base = f"""        (rectangle (start -2.54 {height/2}) (end 2.54 -{height/2})
          {self.standard_stroke}
          {self.background_fill}
        )"""
        
        # Add pin indicators
        pins = ""
        for i in range(pin_count):
            y_pos = (height/2) - (i * 1.27) - 0.635
            pins += f"""
        (polyline
          (pts
            (xy -1.27 {y_pos})
            (xy -1.27 {y_pos})
          )
          {self.standard_stroke}
          {self.no_fill}
        )"""
        
        return base + pins
    
    def crystal_oscillator(self) -> str:
        """
        Crystal oscillator symbol with plates and terminals.
        """
        return f"""        (rectangle (start -1.27 1.905) (end 1.27 -1.905)
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.905 0)
            (xy 2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 -2.54)
            (xy -1.905 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.905 -2.54)
            (xy 1.905 2.54)
          )
          {self.standard_stroke}
          {self.no_fill}
        )"""
    
    def fuse_rectangle(self) -> str:
        """
        Fuse symbol with rectangular outline and internal element.
        """
        return f"""        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy 1.905 0)
            (xy 2.54 0)
          )
          {self.standard_stroke}
          {self.no_fill}
        )
        (polyline
          (pts
            (xy -1.905 0)
            (xy 1.905 0)
          )
          {self.thin_stroke}
          {self.no_fill}
        )
        (text "F" (at 0 0 0) (effects (font (size 1.27 1.27))))"""

class SymbolLibrary:
    """
    Complete symbol library with all circuit symbol graphics.
    Provides easy access to symbol graphics by component type.
    """
    
    def __init__(self):
        self.graphics = CircuitSymbolGraphics()
        self._symbol_map = self._build_symbol_map()
    
    def _build_symbol_map(self) -> Dict[str, callable]:
        """Build mapping of component types to their symbol generators."""
        return {
            'resistor': self.graphics.resistor_zigzag,
            'capacitor': lambda: self.graphics.capacitor_parallel_plates(False),
            'capacitor_polarized': lambda: self.graphics.capacitor_parallel_plates(True),
            'inductor': self.graphics.inductor_coils,
            'diode': lambda: self.graphics.diode_triangle_bar("standard"),
            'zener_diode': lambda: self.graphics.diode_triangle_bar("zener"),
            'schottky_diode': lambda: self.graphics.diode_triangle_bar("schottky"),
            'led': self.graphics.led_with_arrows,
            'transistor_npn': self.graphics.transistor_npn,
            'transistor_pnp': self.graphics.transistor_pnp,
            'mosfet_n': self.graphics.mosfet_n_channel,
            'ic': lambda: self.graphics.ic_rectangle_with_notch(8),
            'microcontroller': lambda: self.graphics.ic_rectangle_with_notch(32),
            'opamp': self.graphics.opamp_triangle,
            'switch': self.graphics.switch_spst,
            'connector': lambda: self.graphics.connector_pins(2),
            'crystal': self.graphics.crystal_oscillator,
            'fuse': self.graphics.fuse_rectangle,
            'generic': lambda: self.graphics.ic_rectangle_with_notch(4)
        }
    
    def get_symbol_graphics(self, component_type: str) -> str:
        """
        Get symbol graphics for a specific component type.
        
        Args:
            component_type: Type of component (e.g., 'resistor', 'capacitor')
        
        Returns:
            KiCad S-expression graphics string
        """
        if component_type in self._symbol_map:
            return self._symbol_map[component_type]()
        else:
            # Default to generic IC symbol
            return self._symbol_map['generic']()
    
    def get_available_symbols(self) -> List[str]:
        """Get list of available symbol types."""
        return list(self._symbol_map.keys())
    
    def get_pin_layout(self, component_type: str, pin_count: int = 2) -> List[Dict[str, any]]:
        """
        Get pin layout information for a component type.
        
        Returns:
            List of pin definitions with position and properties
        """
        pin_layouts = {
            'resistor': [
                {'number': '1', 'name': '~', 'type': 'passive', 'position': (0, 3.81, 270)},
                {'number': '2', 'name': '~', 'type': 'passive', 'position': (0, -3.81, 90)}
            ],
            'capacitor': [
                {'number': '1', 'name': '~', 'type': 'passive', 'position': (0, 3.81, 270)},
                {'number': '2', 'name': '~', 'type': 'passive', 'position': (0, -3.81, 90)}
            ],
            'capacitor_polarized': [
                {'number': '1', 'name': '+', 'type': 'passive', 'position': (0, 3.81, 270)},
                {'number': '2', 'name': '-', 'type': 'passive', 'position': (0, -3.81, 90)}
            ],
            'diode': [
                {'number': '1', 'name': 'A', 'type': 'passive', 'position': (-3.81, 0, 0)},
                {'number': '2', 'name': 'K', 'type': 'passive', 'position': (3.81, 0, 180)}
            ],
            'led': [
                {'number': '1', 'name': 'A', 'type': 'passive', 'position': (-3.81, 0, 0)},
                {'number': '2', 'name': 'K', 'type': 'passive', 'position': (3.81, 0, 180)}
            ],
            'transistor_npn': [
                {'number': '1', 'name': 'B', 'type': 'input', 'position': (-5.08, 0, 0)},
                {'number': '2', 'name': 'E', 'type': 'passive', 'position': (1.27, -5.08, 90)},
                {'number': '3', 'name': 'C', 'type': 'passive', 'position': (1.27, 5.08, 270)}
            ],
            'opamp': [
                {'number': '1', 'name': '-', 'type': 'input', 'position': (-7.62, -2.54, 0)},
                {'number': '2', 'name': '+', 'type': 'input', 'position': (-7.62, 2.54, 0)},
                {'number': '3', 'name': 'OUT', 'type': 'output', 'position': (7.62, 0, 180)},
                {'number': '4', 'name': 'V-', 'type': 'power_in', 'position': (0, -5.08, 90)},
                {'number': '8', 'name': 'V+', 'type': 'power_in', 'position': (0, 5.08, 270)}
            ]
        }
        
        # Default to simple 2-pin layout
        default_layout = [
            {'number': '1', 'name': '1', 'type': 'passive', 'position': (-5.08, 0, 0)},
            {'number': '2', 'name': '2', 'type': 'passive', 'position': (5.08, 0, 180)}
        ]
        
        return pin_layouts.get(component_type, default_layout)

# Global symbol library instance
symbol_library = SymbolLibrary()

def get_circuit_symbol_graphics(component_type: str) -> str:
    """
    Convenience function to get circuit symbol graphics.
    
    Args:
        component_type: Type of component
    
    Returns:
        KiCad S-expression graphics string
    """
    return symbol_library.get_symbol_graphics(component_type)

def get_component_pin_layout(component_type: str, pin_count: int = 2) -> List[Dict[str, any]]:
    """
    Convenience function to get component pin layout.
    
    Args:
        component_type: Type of component
        pin_count: Number of pins (if applicable)
    
    Returns:
        List of pin definitions
    """
    return symbol_library.get_pin_layout(component_type, pin_count)