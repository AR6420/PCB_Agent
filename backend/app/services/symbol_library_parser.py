import re
import os
from typing import List, Dict, Optional, Tuple, Any
from pathlib import Path
import logging
from dataclasses import dataclass

from app.models.kicad_library import (
    Symbol, Pin, Property, GraphicsElement, Point, 
    PinType, PinShape, ComponentCategory
)

logger = logging.getLogger(__name__)


@dataclass
class ParserContext:
    """Context for parsing KiCad symbol files"""
    file_path: str
    library_name: str
    current_line: int = 0
    lines: List[str] = None
    symbols: List[Symbol] = None


class SymbolLibraryParser:
    """Parser for KiCad symbol library files (.kicad_sym)"""
    
    def __init__(self):
        self.pin_type_map = {
            'input': PinType.INPUT,
            'output': PinType.OUTPUT,
            'bidirectional': PinType.BIDIRECTIONAL,
            'tri_state': PinType.TRISTATE,
            'passive': PinType.PASSIVE,
            'unspecified': PinType.UNSPECIFIED,
            'power_in': PinType.POWER_IN,
            'power_out': PinType.POWER_OUT,
            'open_collector': PinType.OPEN_COLLECTOR,
            'open_emitter': PinType.OPEN_EMITTER,
            'not_connected': PinType.NOT_CONNECTED,
        }
        
        self.pin_shape_map = {
            'line': PinShape.LINE,
            'inverted': PinShape.INVERTED,
            'clock': PinShape.CLOCK,
            'inverted_clock': PinShape.INVERTED_CLOCK,
            'input_low': PinShape.INPUT_LOW,
            'clock_low': PinShape.CLOCK_LOW,
            'output_low': PinShape.OUTPUT_LOW,
            'edge_clock_high': PinShape.EDGE_CLOCK_HIGH,
            'non_logic': PinShape.NON_LOGIC,
        }
        
        self.category_keywords = {
            ComponentCategory.RESISTOR: ['resistor', 'res', 'r_'],
            ComponentCategory.CAPACITOR: ['capacitor', 'cap', 'c_'],
            ComponentCategory.INDUCTOR: ['inductor', 'ind', 'l_'],
            ComponentCategory.DIODE: ['diode', 'led', 'd_'],
            ComponentCategory.TRANSISTOR: ['transistor', 'mosfet', 'bjt', 'q_'],
            ComponentCategory.IC: ['ic', 'mcu', 'cpu', 'amp', 'u_'],
            ComponentCategory.CONNECTOR: ['connector', 'conn', 'j_'],
            ComponentCategory.SWITCH: ['switch', 'button', 'sw_'],
            ComponentCategory.RELAY: ['relay', 'k_'],
            ComponentCategory.TRANSFORMER: ['transformer', 't_'],
            ComponentCategory.CRYSTAL: ['crystal', 'oscillator', 'y_'],
            ComponentCategory.FUSE: ['fuse', 'f_'],
            ComponentCategory.SENSOR: ['sensor', 'temp', 'pressure'],
            ComponentCategory.POWER: ['power', 'regulator', 'psu'],
        }
    
    def parse_library_file(self, file_path: str) -> List[Symbol]:
        """Parse a KiCad symbol library file and return list of symbols"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            library_name = Path(file_path).stem
            context = ParserContext(
                file_path=file_path,
                library_name=library_name,
                lines=content.splitlines(),
                symbols=[]
            )
            
            return self._parse_symbols(context)
            
        except Exception as e:
            logger.error(f"Error parsing symbol library {file_path}: {e}")
            return []
    
    def _parse_symbols(self, context: ParserContext) -> List[Symbol]:
        """Parse all symbols from the library file"""
        symbols = []
        i = 0
        
        while i < len(context.lines):
            line = context.lines[i].strip()
            
            if line.startswith('(symbol'):
                symbol, next_i = self._parse_symbol(context, i)
                if symbol:
                    symbols.append(symbol)
                i = next_i
            else:
                i += 1
        
        return symbols
    
    def _parse_symbol(self, context: ParserContext, start_index: int) -> Tuple[Optional[Symbol], int]:
        """Parse a single symbol definition"""
        try:
            lines = context.lines
            i = start_index
            
            # Extract symbol name from first line
            symbol_line = lines[i].strip()
            symbol_name = self._extract_symbol_name(symbol_line)
            
            symbol = Symbol(
                name=symbol_name,
                reference="",
                value="",
                library_name=context.library_name,
                pins=[],
                properties=[],
                graphics=[]
            )
            
            i += 1
            bracket_count = 1
            
            while i < len(lines) and bracket_count > 0:
                line = lines[i].strip()
                
                if '(' in line:
                    bracket_count += line.count('(')
                if ')' in line:
                    bracket_count -= line.count(')')
                
                if line.startswith('(pin'):
                    pin, next_i = self._parse_pin(context, i)
                    if pin:
                        symbol.pins.append(pin)
                    i = next_i
                elif line.startswith('(property'):
                    prop, next_i = self._parse_property(context, i)
                    if prop:
                        symbol.properties.append(prop)
                        # Set symbol reference and value from properties
                        if prop.name == "Reference":
                            symbol.reference = prop.value
                        elif prop.name == "Value":
                            symbol.value = prop.value
                        elif prop.name == "Footprint":
                            symbol.footprint = prop.value
                        elif prop.name == "Datasheet":
                            symbol.datasheet = prop.value
                    i = next_i
                elif line.startswith('(rectangle') or line.startswith('(polyline') or line.startswith('(circle') or line.startswith('(arc'):
                    graphic, next_i = self._parse_graphics(context, i)
                    if graphic:
                        symbol.graphics.append(graphic)
                    i = next_i
                else:
                    i += 1
            
            # Determine category based on symbol name and properties
            symbol.category = self._determine_category(symbol)
            
            return symbol, i
            
        except Exception as e:
            logger.error(f"Error parsing symbol at line {start_index}: {e}")
            return None, start_index + 1
    
    def _parse_pin(self, context: ParserContext, start_index: int) -> Tuple[Optional[Pin], int]:
        """Parse a pin definition"""
        try:
            lines = context.lines
            i = start_index
            
            # Parse pin line: (pin input line (at x y angle) (length len) (name "name") (number "num"))
            pin_line = lines[i].strip()
            
            # Extract pin type and shape
            parts = pin_line.split()
            if len(parts) < 3:
                return None, i + 1
            
            pin_type_str = parts[1]
            pin_shape_str = parts[2]
            
            pin_type = self.pin_type_map.get(pin_type_str, PinType.UNSPECIFIED)
            pin_shape = self.pin_shape_map.get(pin_shape_str, PinShape.LINE)
            
            pin = Pin(
                number="",
                name="",
                type=pin_type,
                shape=pin_shape,
                position=Point(x=0, y=0),
                length=0.0,
                angle=0.0
            )
            
            # Parse position and other attributes
            i += 1
            bracket_count = 1
            
            while i < len(lines) and bracket_count > 0:
                line = lines[i].strip()
                
                if '(' in line:
                    bracket_count += line.count('(')
                if ')' in line:
                    bracket_count -= line.count(')')
                
                if line.startswith('(at'):
                    coords = self._extract_coordinates(line)
                    if coords:
                        pin.position = Point(x=coords[0], y=coords[1])
                        if len(coords) > 2:
                            pin.angle = coords[2]
                
                elif line.startswith('(length'):
                    length_match = re.search(r'length\s+([\d.-]+)', line)
                    if length_match:
                        pin.length = float(length_match.group(1))
                
                elif line.startswith('(name'):
                    name_match = re.search(r'name\s+"([^"]*)"', line)
                    if name_match:
                        pin.name = name_match.group(1)
                
                elif line.startswith('(number'):
                    number_match = re.search(r'number\s+"([^"]*)"', line)
                    if number_match:
                        pin.number = number_match.group(1)
                
                elif line.startswith('(hide'):
                    pin.hide = True
                
                i += 1
            
            return pin, i
            
        except Exception as e:
            logger.error(f"Error parsing pin at line {start_index}: {e}")
            return None, start_index + 1
    
    def _parse_property(self, context: ParserContext, start_index: int) -> Tuple[Optional[Property], int]:
        """Parse a property definition"""
        try:
            lines = context.lines
            i = start_index
            
            # Parse property line: (property "name" "value" (id 0) (at x y angle) (effects ...))
            prop_line = lines[i].strip()
            
            # Extract property name and value
            prop_match = re.search(r'property\s+"([^"]*)"\s+"([^"]*)"', prop_line)
            if not prop_match:
                return None, i + 1
            
            prop_name = prop_match.group(1)
            prop_value = prop_match.group(2)
            
            prop = Property(
                name=prop_name,
                value=prop_value,
                position=Point(x=0, y=0),
                angle=0.0,
                size=1.27
            )
            
            i += 1
            bracket_count = 1
            
            while i < len(lines) and bracket_count > 0:
                line = lines[i].strip()
                
                if '(' in line:
                    bracket_count += line.count('(')
                if ')' in line:
                    bracket_count -= line.count(')')
                
                if line.startswith('(at'):
                    coords = self._extract_coordinates(line)
                    if coords:
                        prop.position = Point(x=coords[0], y=coords[1])
                        if len(coords) > 2:
                            prop.angle = coords[2]
                
                elif line.startswith('(effects'):
                    # Parse text effects
                    effects_match = re.search(r'font\s+\(size\s+([\d.]+)', line)
                    if effects_match:
                        prop.size = float(effects_match.group(1))
                    
                    if 'hide' in line:
                        prop.hide = True
                
                i += 1
            
            return prop, i
            
        except Exception as e:
            logger.error(f"Error parsing property at line {start_index}: {e}")
            return None, start_index + 1
    
    def _parse_graphics(self, context: ParserContext, start_index: int) -> Tuple[Optional[GraphicsElement], int]:
        """Parse a graphics element (rectangle, polyline, circle, arc)"""
        try:
            lines = context.lines
            i = start_index
            
            line = lines[i].strip()
            
            # Determine graphics type
            if line.startswith('(rectangle'):
                gfx_type = 'rectangle'
            elif line.startswith('(polyline'):
                gfx_type = 'polyline'
            elif line.startswith('(circle'):
                gfx_type = 'circle'
            elif line.startswith('(arc'):
                gfx_type = 'arc'
            else:
                return None, i + 1
            
            graphic = GraphicsElement(
                type=gfx_type,
                points=[],
                width=0.0
            )
            
            i += 1
            bracket_count = 1
            
            while i < len(lines) and bracket_count > 0:
                line = lines[i].strip()
                
                if '(' in line:
                    bracket_count += line.count('(')
                if ')' in line:
                    bracket_count -= line.count(')')
                
                if line.startswith('(start') or line.startswith('(end') or line.startswith('(center'):
                    coords = self._extract_coordinates(line)
                    if coords:
                        graphic.points.append(Point(x=coords[0], y=coords[1]))
                
                elif line.startswith('(pts'):
                    # Parse polyline points
                    pts_i = i + 1
                    while pts_i < len(lines):
                        pts_line = lines[pts_i].strip()
                        if pts_line.startswith('(xy'):
                            coords = self._extract_coordinates(pts_line)
                            if coords:
                                graphic.points.append(Point(x=coords[0], y=coords[1]))
                        elif ')' in pts_line:
                            break
                        pts_i += 1
                
                elif line.startswith('(stroke'):
                    width_match = re.search(r'width\s+([\d.]+)', line)
                    if width_match:
                        graphic.width = float(width_match.group(1))
                
                elif line.startswith('(fill'):
                    if 'type solid' in line:
                        graphic.fill = 'solid'
                    elif 'type none' in line:
                        graphic.fill = 'none'
                
                i += 1
            
            return graphic, i
            
        except Exception as e:
            logger.error(f"Error parsing graphics at line {start_index}: {e}")
            return None, start_index + 1
    
    def _extract_symbol_name(self, symbol_line: str) -> str:
        """Extract symbol name from symbol definition line"""
        # Match: (symbol "name" or (symbol "name:unit"
        match = re.search(r'symbol\s+"([^"]+)"', symbol_line)
        if match:
            name = match.group(1)
            # Remove unit suffix if present
            if ':' in name:
                name = name.split(':')[0]
            return name
        return "Unknown"
    
    def _extract_coordinates(self, line: str) -> Optional[List[float]]:
        """Extract coordinates from a line like (at x y angle) or (xy x y)"""
        # Match floating point numbers
        numbers = re.findall(r'([-+]?(?:\d+\.?\d*|\.\d+))', line)
        if numbers:
            return [float(n) for n in numbers]
        return None
    
    def _determine_category(self, symbol: Symbol) -> ComponentCategory:
        """Determine component category based on symbol name and properties"""
        name_lower = symbol.name.lower()
        value_lower = symbol.value.lower() if symbol.value else ""
        
        # Check against category keywords
        for category, keywords in self.category_keywords.items():
            for keyword in keywords:
                if keyword in name_lower or keyword in value_lower:
                    return category
        
        # Check reference prefix
        if symbol.reference:
            ref_lower = symbol.reference.lower()
            if ref_lower.startswith('r'):
                return ComponentCategory.RESISTOR
            elif ref_lower.startswith('c'):
                return ComponentCategory.CAPACITOR
            elif ref_lower.startswith('l'):
                return ComponentCategory.INDUCTOR
            elif ref_lower.startswith('d'):
                return ComponentCategory.DIODE
            elif ref_lower.startswith('q'):
                return ComponentCategory.TRANSISTOR
            elif ref_lower.startswith('u'):
                return ComponentCategory.IC
            elif ref_lower.startswith('j'):
                return ComponentCategory.CONNECTOR
            elif ref_lower.startswith('sw'):
                return ComponentCategory.SWITCH
            elif ref_lower.startswith('k'):
                return ComponentCategory.RELAY
            elif ref_lower.startswith('t'):
                return ComponentCategory.TRANSFORMER
            elif ref_lower.startswith('y'):
                return ComponentCategory.CRYSTAL
            elif ref_lower.startswith('f'):
                return ComponentCategory.FUSE
        
        return ComponentCategory.OTHER
    
    def get_library_info(self, file_path: str) -> Dict[str, Any]:
        """Get basic information about a symbol library file"""
        try:
            symbols = self.parse_library_file(file_path)
            
            categories = {}
            for symbol in symbols:
                if symbol.category not in categories:
                    categories[symbol.category] = 0
                categories[symbol.category] += 1
            
            return {
                'file_path': file_path,
                'library_name': Path(file_path).stem,
                'symbol_count': len(symbols),
                'categories': categories,
                'symbols': [s.name for s in symbols[:10]]  # First 10 symbols
            }
            
        except Exception as e:
            logger.error(f"Error getting library info for {file_path}: {e}")
            return {
                'file_path': file_path,
                'library_name': Path(file_path).stem,
                'symbol_count': 0,
                'categories': {},
                'symbols': [],
                'error': str(e)
            }
    
    def search_symbols(self, symbols: List[Symbol], query: str, 
                      category: Optional[ComponentCategory] = None,
                      max_results: int = 50) -> List[Symbol]:
        """Search symbols by name, value, or description"""
        query_lower = query.lower()
        results = []
        
        for symbol in symbols:
            if category and symbol.category != category:
                continue
            
            # Search in name, value, description, and keywords
            if (query_lower in symbol.name.lower() or
                query_lower in symbol.value.lower() or
                (symbol.description and query_lower in symbol.description.lower()) or
                any(query_lower in keyword.lower() for keyword in symbol.keywords)):
                results.append(symbol)
            
            if len(results) >= max_results:
                break
        
        return results