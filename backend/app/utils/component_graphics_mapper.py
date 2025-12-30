"""
Component graphics mapper for KiCad S-expression generation.
Maps component types to appropriate professional circuit symbol graphics.
"""

from typing import Dict, Tuple, Optional
import logging

try:
    from app.graphics.resistor_zigzag import get_resistor_zigzag_graphics, get_resistor_pin_definitions
    from app.graphics.diode_triangle import get_diode_triangle_graphics, get_led_triangle_graphics, get_diode_pin_definitions
    GRAPHICS_MODULES_AVAILABLE = True
except ImportError:
    GRAPHICS_MODULES_AVAILABLE = False

logger = logging.getLogger(__name__)

class ComponentGraphicsMapper:
    """
    Maps component types to appropriate graphics functions and pin definitions.
    Replaces generic rectangle graphics with proper IEEE/IEC standard circuit symbols.
    """
    
    def __init__(self):
        self.component_graphics_map = self._build_graphics_map()
        self.component_pin_map = self._build_pin_map()
    
    def _build_graphics_map(self) -> Dict[str, str]:
        """Build mapping of component types to graphics functions."""
        if not GRAPHICS_MODULES_AVAILABLE:
            logger.warning("Graphics modules not available, using fallback graphics")
            return self._get_fallback_graphics_map()
        
        return {
            'resistor': self._get_resistor_graphics(),
            'potentiometer': self._get_resistor_graphics(),
            'thermistor': self._get_resistor_graphics(),
            'capacitor': self._get_capacitor_graphics(),
            'capacitor_polarized': self._get_capacitor_polarized_graphics(),
            'inductor': self._get_inductor_graphics(),
            'diode': self._get_diode_graphics(),
            'zener': self._get_zener_graphics(),
            'schottky': self._get_schottky_graphics(),
            'led': self._get_led_graphics(),
            'transistor_npn': self._get_transistor_npn_graphics(),
            'transistor_pnp': self._get_transistor_pnp_graphics(),
            'mosfet_n': self._get_mosfet_n_graphics(),
            'mosfet_p': self._get_mosfet_p_graphics(),
            'ic': self._get_ic_graphics(),
            'microcontroller': self._get_microcontroller_graphics(),
            'opamp': self._get_opamp_graphics(),
            'regulator': self._get_regulator_graphics(),
            'switch': self._get_switch_graphics(),
            'connector': self._get_connector_graphics(),
            'crystal': self._get_crystal_graphics(),
            'fuse': self._get_fuse_graphics(),
            'transformer': self._get_transformer_graphics(),
            'relay': self._get_relay_graphics(),
            'generic': self._get_generic_graphics()
        }
    
    def _build_pin_map(self) -> Dict[str, str]:
        """Build mapping of component types to pin definitions."""
        return {
            'resistor': self._get_resistor_pins(),
            'potentiometer': self._get_potentiometer_pins(),
            'thermistor': self._get_resistor_pins(),
            'capacitor': self._get_capacitor_pins(),
            'capacitor_polarized': self._get_capacitor_pins(),
            'inductor': self._get_inductor_pins(),
            'diode': self._get_diode_pins(),
            'zener': self._get_diode_pins(),
            'schottky': self._get_diode_pins(),
            'led': self._get_diode_pins(),
            'transistor_npn': self._get_transistor_pins(),
            'transistor_pnp': self._get_transistor_pins(),
            'mosfet_n': self._get_mosfet_pins(),
            'mosfet_p': self._get_mosfet_pins(),
            'ic': self._get_ic_pins(),
            'microcontroller': self._get_microcontroller_pins(),
            'opamp': self._get_opamp_pins(),
            'regulator': self._get_regulator_pins(),
            'switch': self._get_switch_pins(),
            'connector': self._get_connector_pins(),
            'crystal': self._get_crystal_pins(),
            'fuse': self._get_fuse_pins(),
            'transformer': self._get_transformer_pins(),
            'relay': self._get_relay_pins(),
            'generic': self._get_generic_pins()
        }
    
    def get_component_graphics(self, component_type: str) -> str:
        """
        Get graphics for component type.
        
        Args:
            component_type: Component type string
            
        Returns:
            Graphics S-expression string
        """
        return self.component_graphics_map.get(component_type, self.component_graphics_map['generic'])
    
    def get_component_pins(self, component_type: str) -> str:
        """
        Get pin definitions for component type.
        
        Args:
            component_type: Component type string
            
        Returns:
            Pin definitions S-expression string
        """
        return self.component_pin_map.get(component_type, self.component_pin_map['generic'])
    
    def map_component_graphics(self, component_type: str) -> Tuple[str, str]:
        """
        Map component type to graphics and pin definitions.
        
        Args:
            component_type: Component type string
            
        Returns:
            Tuple of (graphics, pins)
        """
        return (
            self.get_component_graphics(component_type),
            self.get_component_pins(component_type)
        )
    
    # Graphics generation methods
    def _get_resistor_graphics(self) -> str:
        """Get resistor zigzag graphics."""
        if GRAPHICS_MODULES_AVAILABLE:
            return get_resistor_zigzag_graphics()
        return self._fallback_resistor_graphics()
    
    def _get_diode_graphics(self) -> str:
        """Get diode triangle + bar graphics."""
        if GRAPHICS_MODULES_AVAILABLE:
            return get_diode_triangle_graphics()
        return self._fallback_diode_graphics()
    
    def _get_led_graphics(self) -> str:
        """Get LED triangle + bar + arrows graphics."""
        if GRAPHICS_MODULES_AVAILABLE:
            return get_led_triangle_graphics()
        return self._fallback_led_graphics()
    
    def _get_capacitor_graphics(self) -> str:
        """Get capacitor parallel plates graphics."""
        return '''        (polyline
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
        )'''
    
    def _get_capacitor_polarized_graphics(self) -> str:
        """Get polarized capacitor graphics with + symbol."""
        return '''        (polyline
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
        (arc (start 0.635 -2.54) (mid 1.27 -1.905) (end 0.635 2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.905 1.27)
            (xy -1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.587 0.952)
            (xy -1.587 1.588)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
    
    def _get_inductor_graphics(self) -> str:
        """Get inductor coil graphics."""
        return '''        (arc (start -2.54 0) (mid -1.905 0.635) (end -1.27 0)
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
        )'''
    
    def _get_transistor_npn_graphics(self) -> str:
        """Get NPN transistor graphics."""
        return '''        (circle (center 0 0) (radius 2.794)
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
            (xy 1.27 -1.27)
            (xy 0.635 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )'''
    
    def _get_transistor_pnp_graphics(self) -> str:
        """Get PNP transistor graphics."""
        return '''        (circle (center 0 0) (radius 2.794)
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
            (xy -0.635 1.27)
            (xy -1.27 0.635)
            (xy -1.27 1.27)
            (xy -0.635 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )'''
    
    def _get_ic_graphics(self) -> str:
        """Get IC rectangle graphics with notch."""
        return '''        (rectangle (start -5.08 5.08) (end 5.08 -5.08)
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
        )'''
    
    def _get_opamp_graphics(self) -> str:
        """Get op-amp triangle graphics."""
        return '''        (polyline
          (pts
            (xy -5.08 5.08)
            (xy 5.08 0)
            (xy -5.08 -5.08)
            (xy -5.08 5.08)
          )
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
        (polyline
          (pts
            (xy -3.81 3.175)
            (xy -3.175 3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -3.81 -3.175)
            (xy -3.175 -3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -3.505 -2.54)
            (xy -3.505 -3.81)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
    
    # Pin definition methods
    def _get_resistor_pins(self) -> str:
        """Get resistor pin definitions."""
        if GRAPHICS_MODULES_AVAILABLE:
            return get_resistor_pin_definitions()
        return self._fallback_resistor_pins()
    
    def _get_diode_pins(self) -> str:
        """Get diode pin definitions."""
        if GRAPHICS_MODULES_AVAILABLE:
            return get_diode_pin_definitions()
        return self._fallback_diode_pins()
    
    def _get_capacitor_pins(self) -> str:
        """Get capacitor pin definitions."""
        return '''        (pin passive line (at -2.54 0 0) (length 0)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 0 180) (length 0)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
    
    def _get_transistor_pins(self) -> str:
        """Get transistor pin definitions (B, C, E)."""
        return '''        (pin input line (at -2.54 0 0) (length 0)
          (name "B" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 1.27 2.54 270) (length 0)
          (name "C" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 1.27 -2.54 90) (length 0)
          (name "E" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )'''
    
    # Fallback graphics for missing modules
    def _get_fallback_graphics_map(self) -> Dict[str, str]:
        """Get fallback graphics when modules are unavailable."""
        return {
            'resistor': self._fallback_resistor_graphics(),
            'diode': self._fallback_diode_graphics(),
            'led': self._fallback_led_graphics(),
            'capacitor': self._get_capacitor_graphics(),
            'generic': self._get_generic_graphics()
        }
    
    def _fallback_resistor_graphics(self) -> str:
        """Fallback resistor graphics."""
        return '''        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
    
    def _fallback_diode_graphics(self) -> str:
        """Fallback diode graphics."""
        return '''        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
            (xy 1.27 0)
            (xy -1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )'''
    
    def _fallback_led_graphics(self) -> str:
        """Fallback LED graphics."""
        return self._fallback_diode_graphics()
    
    def _fallback_resistor_pins(self) -> str:
        """Fallback resistor pins."""
        return '''        (pin passive line (at -2.54 0 0) (length 0)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 0 180) (length 0)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
    
    def _fallback_diode_pins(self) -> str:
        """Fallback diode pins."""
        return '''        (pin passive line (at -2.54 0 0) (length 0)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 0 180) (length 0)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
    
    # Generic and other component graphics (abbreviated for space)
    def _get_generic_graphics(self) -> str:
        return '''        (rectangle (start -2.54 2.54) (end 2.54 -2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
    
    def _get_generic_pins(self) -> str:
        return '''        (pin passive line (at -2.54 0 0) (length 0)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 2.54 0 180) (length 0)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
    
    # Additional component graphics methods (simplified)
    def _get_potentiometer_pins(self) -> str:
        return self._get_resistor_pins()
    
    def _get_inductor_pins(self) -> str:
        return self._get_capacitor_pins()
    
    def _get_zener_graphics(self) -> str:
        return self._get_diode_graphics()
    
    def _get_schottky_graphics(self) -> str:
        return self._get_diode_graphics()
    
    def _get_mosfet_n_graphics(self) -> str:
        return self._get_transistor_npn_graphics()
    
    def _get_mosfet_p_graphics(self) -> str:
        return self._get_transistor_pnp_graphics()
    
    def _get_mosfet_pins(self) -> str:
        return self._get_transistor_pins()
    
    def _get_microcontroller_graphics(self) -> str:
        return self._get_ic_graphics()
    
    def _get_microcontroller_pins(self) -> str:
        return self._get_ic_pins()
    
    def _get_regulator_graphics(self) -> str:
        return self._get_ic_graphics()
    
    def _get_regulator_pins(self) -> str:
        return self._get_ic_pins()
    
    def _get_ic_pins(self) -> str:
        return '''        (pin input line (at -5.08 2.54 0) (length 0)
          (name "IN" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 -5.08 90) (length 0)
          (name "GND" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 5.08 270) (length 0)
          (name "VCC" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )
        (pin output line (at 5.08 2.54 180) (length 0)
          (name "OUT" (effects (font (size 1.27 1.27))))
          (number "4" (effects (font (size 1.27 1.27))))
        )'''
    
    def _get_opamp_pins(self) -> str:
        return '''        (pin input line (at -5.08 2.54 0) (length 0)
          (name "+" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin input line (at -5.08 -2.54 0) (length 0)
          (name "-" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 5.08 270) (length 0)
          (name "V+" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 -5.08 90) (length 0)
          (name "V-" (effects (font (size 1.27 1.27))))
          (number "4" (effects (font (size 1.27 1.27))))
        )
        (pin output line (at 5.08 0 180) (length 0)
          (name "OUT" (effects (font (size 1.27 1.27))))
          (number "5" (effects (font (size 1.27 1.27))))
        )'''
    
    def _get_switch_graphics(self) -> str:
        return '''        (circle (center -2.032 0) (radius 0.508)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center 2.032 0) (radius 0.508)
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
        )'''
    
    def _get_switch_pins(self) -> str:
        return self._get_capacitor_pins()
    
    def _get_connector_graphics(self) -> str:
        return '''        (rectangle (start -2.54 2.54) (end 2.54 -2.54)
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
        )'''
    
    def _get_connector_pins(self) -> str:
        return self._get_capacitor_pins()
    
    def _get_crystal_graphics(self) -> str:
        return '''        (rectangle (start -1.27 1.905) (end 1.27 -1.905)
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
        )'''
    
    def _get_crystal_pins(self) -> str:
        return self._get_capacitor_pins()
    
    def _get_fuse_graphics(self) -> str:
        return '''        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 1.27)
            (xy 1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
    
    def _get_fuse_pins(self) -> str:
        return self._get_capacitor_pins()
    
    def _get_transformer_graphics(self) -> str:
        return self._get_inductor_graphics()
    
    def _get_transformer_pins(self) -> str:
        return self._get_ic_pins()
    
    def _get_relay_graphics(self) -> str:
        return self._get_switch_graphics()
    
    def _get_relay_pins(self) -> str:
        return self._get_ic_pins()


# Convenience function for direct use
def get_component_graphics_and_pins(component_type: str) -> Tuple[str, str]:
    """
    Get graphics and pin definitions for component type.
    
    Args:
        component_type: Component type string
        
    Returns:
        Tuple of (graphics, pins)
    """
    mapper = ComponentGraphicsMapper()
    return mapper.map_component_graphics(component_type)