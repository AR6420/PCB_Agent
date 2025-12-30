from typing import Dict, Tuple, List, Optional
import re
import math
import warnings

class PinPositionExtractor:
    """Extract pin positions from KiCad symbol definitions."""
    
    def __init__(self):
        # Pattern to match pin definitions in KiCad S-expressions
        # Example: (pin passive line (at 0 3.81 270) (length 1.27)
        self.pin_pattern = re.compile(
            r'\(pin\s+(\w+)\s+(\w+)\s+\(at\s+([-\d.]+)\s+([-\d.]+)\s+(\d+)\)\s+\(length\s+([-\d.]+)\)'
        )
        
        # Pattern to extract pin numbers from pin definitions
        # Example: (number "1" (effects (font (size 1.27 1.27))))
        self.pin_number_pattern = re.compile(
            r'\(number\s+"([^"]+)"\s+\(effects'
        )
        
        # Pattern to extract pin names
        # Example: (name "VCC" (effects (font (size 1.27 1.27))))
        self.pin_name_pattern = re.compile(
            r'\(name\s+"([^"]+)"\s+\(effects'
        )
    
    def extract_pin_positions(self, symbol_definition: str) -> Dict[str, Dict]:
        """
        Extract pin positions from a KiCad symbol definition.
        
        Args:
            symbol_definition: S-expression string of symbol
            
        Returns:
            Dictionary mapping pin numbers to position data:
            {
                "1": {"offset": (x, y), "angle": 0, "name": "VCC", "type": "power_in"},
                "2": {"offset": (x, y), "angle": 180, "name": "GND", "type": "power_in"},
                ...
            }
        """
        pins = {}
        
        # Split symbol definition into lines for easier parsing
        lines = symbol_definition.split('\n')
        
        # Find pin definitions
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            # Look for pin definition start
            if line.startswith('(pin '):
                pin_block = self._extract_pin_block(lines, i)
                pin_data = self._parse_pin_block(pin_block)
                
                if pin_data and 'number' in pin_data:
                    pins[pin_data['number']] = {
                        'offset': pin_data['offset'],
                        'angle': pin_data['angle'],
                        'name': pin_data.get('name', ''),
                        'type': pin_data.get('type', 'passive'),
                        'length': pin_data.get('length', 2.54)
                    }
                
                # Skip to end of pin block
                i = self._find_matching_paren(lines, i)
            i += 1
        
        return pins
    
    def _extract_pin_block(self, lines: List[str], start_index: int) -> str:
        """Extract complete pin block from lines starting at start_index."""
        pin_block = []
        paren_count = 0
        
        for i in range(start_index, len(lines)):
            line = lines[i]
            pin_block.append(line)
            
            # Count parentheses to find block end
            paren_count += line.count('(') - line.count(')')
            
            if paren_count == 0:
                break
        
        return '\n'.join(pin_block)
    
    def _find_matching_paren(self, lines: List[str], start_index: int) -> int:
        """Find the line index where the parentheses balance."""
        paren_count = 0
        
        for i in range(start_index, len(lines)):
            line = lines[i]
            paren_count += line.count('(') - line.count(')')
            
            if paren_count == 0:
                return i + 1
        
        return len(lines)
    
    def _parse_pin_block(self, pin_block: str) -> Optional[Dict]:
        """Parse a single pin block to extract position and metadata."""
        # Extract pin position using regex
        position_match = self.pin_pattern.search(pin_block)
        if not position_match:
            return None
        
        pin_type, shape, x, y, angle, length = position_match.groups()
        
        # Extract pin number
        number_match = self.pin_number_pattern.search(pin_block)
        if not number_match:
            return None
        
        pin_number = number_match.group(1)
        
        # Extract pin name
        name_match = self.pin_name_pattern.search(pin_block)
        pin_name = name_match.group(1) if name_match else ""
        
        return {
            'number': pin_number,
            'name': pin_name,
            'type': pin_type,
            'shape': shape,
            'offset': (float(x), float(y)),
            'angle': int(angle),
            'length': float(length)
        }
    
    def get_pin_world_position(self,
                               component_pos: Tuple[float, float],
                               component_angle: float,
                               pin_offset: Tuple[float, float]) -> Tuple[float, float]:
        """
        Calculate world position of a pin given component position and rotation.

        **DEPRECATED**: This method is deprecated and will be removed in a future version.
        Use `app.utils.component_metadata.ComponentMetadata.get_pin_position()` instead,
        which uses ground-truth pin positions extracted from actual KiCad symbol definitions.

        Migration Example:
            OLD:
                pin_pos = extractor.get_pin_world_position(
                    component_pos=(100, 100),
                    component_angle=0,
                    pin_offset=(10, 0)
                )

            NEW:
                from app.utils.component_metadata import ComponentMetadata
                pin_pos = ComponentMetadata.get_pin_position(
                    component_ref="R1",
                    component_type="resistor",
                    pin_number="1",
                    base_position=(100, 100),
                    rotation=0
                )

        Args:
            component_pos: (x, y) position of component center
            component_angle: Rotation angle of component (0, 90, 180, 270)
            pin_offset: (x, y) offset of pin from component center

        Returns:
            (x, y) world position of the pin
        """
        warnings.warn(
            "PinPositionExtractor.get_pin_world_position() is deprecated. "
            "Use app.utils.component_metadata.ComponentMetadata.get_pin_position() instead, "
            "which provides accurate pin positions based on actual KiCad symbol definitions.",
            DeprecationWarning,
            stacklevel=2
        )
        cx, cy = component_pos
        px, py = pin_offset
        
        # Convert angle to radians
        angle_rad = math.radians(component_angle)
        
        # Apply rotation transformation
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)
        
        # Rotate pin offset relative to component
        rotated_x = px * cos_a - py * sin_a
        rotated_y = px * sin_a + py * cos_a
        
        # Add to component position
        world_x = cx + rotated_x
        world_y = cy + rotated_y
        
        return (world_x, world_y)
    
    def get_label_position_for_pin(self,
                                   pin_world_pos: Tuple[float, float],
                                   pin_angle: int,
                                   offset_distance: float = 5.0) -> Tuple[float, float]:
        """
        Calculate optimal label position for a pin.
        
        Args:
            pin_world_pos: (x, y) world position of pin
            pin_angle: Pin orientation angle (0, 90, 180, 270)
            offset_distance: Distance to offset label from pin (mm)
            
        Returns:
            (x, y) position for label placement
        """
        px, py = pin_world_pos
        
        # Calculate label offset based on pin orientation
        # Pin angles: 0=right, 90=up, 180=left, 270=down
        if pin_angle == 0:  # Pin points right, label goes left
            label_x = px - offset_distance
            label_y = py
        elif pin_angle == 90:  # Pin points up, label goes down
            label_x = px
            label_y = py - offset_distance
        elif pin_angle == 180:  # Pin points left, label goes right
            label_x = px + offset_distance
            label_y = py
        elif pin_angle == 270:  # Pin points down, label goes up
            label_x = px
            label_y = py + offset_distance
        else:
            # Default fallback for non-standard angles
            label_x = px + offset_distance
            label_y = py
        
        # Snap to KiCad grid (2.54mm increments)
        grid_size = 2.54
        label_x = round(label_x / grid_size) * grid_size
        label_y = round(label_y / grid_size) * grid_size
        
        return (label_x, label_y)
    
    def extract_pins_from_symbol_library(self, symbol_lib_id: str) -> Dict[str, Dict]:
        """
        Extract pin positions from a symbol library reference.
        
        Args:
            symbol_lib_id: KiCad symbol library ID (e.g., "Device:R", "MCU_Microchip_ATtiny:ATtiny85-20PU")
            
        Returns:
            Dictionary of pin positions for the symbol
        """
        # This would typically load from actual KiCad symbol libraries
        # For now, return predefined pin positions for common components
        
        symbol_pin_data = {
            "Device:R": {
                "1": {"offset": (0, 3.81), "angle": 270, "name": "~", "type": "passive"},
                "2": {"offset": (0, -3.81), "angle": 90, "name": "~", "type": "passive"}
            },
            "Device:LED": {
                "1": {"offset": (-3.81, 0), "angle": 0, "name": "K", "type": "passive"},
                "2": {"offset": (3.81, 0), "angle": 180, "name": "A", "type": "passive"}
            },
            "Device:C": {
                "1": {"offset": (0, 2.54), "angle": 270, "name": "~", "type": "passive"},
                "2": {"offset": (0, -2.54), "angle": 90, "name": "~", "type": "passive"}
            },
            "MCU_Microchip_ATtiny:ATtiny85-20PU": {
                "1": {"offset": (15.24, -5.08), "angle": 180, "name": "~{RESET}/PB5", "type": "bidirectional"},
                "2": {"offset": (15.24, -2.54), "angle": 180, "name": "XTAL1/PB3", "type": "bidirectional"},
                "3": {"offset": (15.24, 0), "angle": 180, "name": "XTAL2/PB4", "type": "bidirectional"},
                "4": {"offset": (0, -15.24), "angle": 90, "name": "GND", "type": "power_in"},
                "5": {"offset": (15.24, 5.08), "angle": 180, "name": "AREF/PB0", "type": "bidirectional"},
                "6": {"offset": (15.24, 2.54), "angle": 180, "name": "PB1", "type": "bidirectional"},
                "7": {"offset": (15.24, 7.62), "angle": 180, "name": "PB2", "type": "bidirectional"},
                "8": {"offset": (0, 15.24), "angle": 270, "name": "VCC", "type": "power_in"}
            }
        }
        
        return symbol_pin_data.get(symbol_lib_id, {})
    
    def get_accurate_label_positions(self, 
                                     component_pos: Tuple[float, float],
                                     component_angle: float,
                                     symbol_lib_id: str) -> Dict[str, Tuple[float, float]]:
        """
        Get accurate label positions for all pins of a component.
        
        Args:
            component_pos: (x, y) position of component center
            component_angle: Rotation angle of component
            symbol_lib_id: KiCad symbol library ID
            
        Returns:
            Dictionary mapping pin numbers to label positions
        """
        pin_positions = {}
        pins = self.extract_pins_from_symbol_library(symbol_lib_id)
        
        for pin_num, pin_data in pins.items():
            # Get pin world position
            pin_world_pos = self.get_pin_world_position(
                component_pos, 
                component_angle, 
                pin_data['offset']
            )
            
            # Get optimal label position for this pin
            label_pos = self.get_label_position_for_pin(
                pin_world_pos,
                pin_data['angle'],
                offset_distance=5.0
            )
            
            pin_positions[pin_num] = label_pos
        
        return pin_positions