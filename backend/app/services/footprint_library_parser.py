import re
import os
from typing import List, Dict, Optional, Tuple, Any
from pathlib import Path
import logging
from dataclasses import dataclass

from app.models.kicad_library import (
    Footprint, Pad, Property, FootprintGraphics, Model3D, Point,
    PadType, PadShape, ComponentCategory
)

logger = logging.getLogger(__name__)


@dataclass
class FootprintParserContext:
    """Context for parsing KiCad footprint files"""
    file_path: str
    library_name: str
    current_line: int = 0
    lines: List[str] = None


class FootprintLibraryParser:
    """Parser for KiCad footprint library files (.kicad_mod)"""
    
    def __init__(self):
        self.pad_type_map = {
            'thru_hole': PadType.THT,
            'smd': PadType.SMD,
            'connect': PadType.CONNECT,
            'np_thru_hole': PadType.NPTH,
        }
        
        self.pad_shape_map = {
            'circle': PadShape.CIRCLE,
            'rect': PadShape.RECT,
            'oval': PadShape.OVAL,
            'trapezoid': PadShape.TRAPEZOID,
            'roundrect': PadShape.ROUNDRECT,
            'custom': PadShape.CUSTOM,
        }
        
        self.category_keywords = {
            ComponentCategory.RESISTOR: ['resistor', 'res', 'r_', 'chip'],
            ComponentCategory.CAPACITOR: ['capacitor', 'cap', 'c_', 'chip'],
            ComponentCategory.INDUCTOR: ['inductor', 'ind', 'l_', 'chip'],
            ComponentCategory.DIODE: ['diode', 'led', 'd_', 'sod', 'sma', 'smb', 'smc'],
            ComponentCategory.TRANSISTOR: ['transistor', 'mosfet', 'bjt', 'sot', 'to-', 'dpak', 'soic'],
            ComponentCategory.IC: ['ic', 'mcu', 'cpu', 'bga', 'qfp', 'lga', 'soic', 'tssop', 'msop', 'dfn', 'qfn'],
            ComponentCategory.CONNECTOR: ['connector', 'conn', 'header', 'socket', 'pin', 'plug', 'jack'],
            ComponentCategory.SWITCH: ['switch', 'button', 'tactile', 'dip'],
            ComponentCategory.RELAY: ['relay'],
            ComponentCategory.TRANSFORMER: ['transformer'],
            ComponentCategory.CRYSTAL: ['crystal', 'oscillator', 'xtal'],
            ComponentCategory.FUSE: ['fuse'],
            ComponentCategory.SENSOR: ['sensor', 'temp', 'pressure'],
            ComponentCategory.POWER: ['power', 'regulator', 'psu'],
            ComponentCategory.MECHANICAL: ['mount', 'hole', 'standoff', 'bracket'],
        }
    
    def parse_footprint_file(self, file_path: str) -> Optional[Footprint]:
        """Parse a single KiCad footprint file and return the footprint"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            library_name = Path(file_path).parent.stem
            context = FootprintParserContext(
                file_path=file_path,
                library_name=library_name,
                lines=content.splitlines()
            )
            
            return self._parse_footprint(context)
            
        except Exception as e:
            logger.error(f"Error parsing footprint file {file_path}: {e}")
            return None
    
    def parse_footprint_library(self, library_path: str) -> List[Footprint]:
        """Parse all footprint files in a library directory"""
        footprints = []
        library_dir = Path(library_path)
        
        if not library_dir.exists():
            logger.error(f"Library directory does not exist: {library_path}")
            return footprints
        
        for footprint_file in library_dir.glob("*.kicad_mod"):
            footprint = self.parse_footprint_file(str(footprint_file))
            if footprint:
                footprints.append(footprint)
        
        logger.info(f"Parsed {len(footprints)} footprints from {library_path}")
        return footprints
    
    def _parse_footprint(self, context: FootprintParserContext) -> Optional[Footprint]:
        """Parse a single footprint definition"""
        try:
            lines = context.lines
            if not lines:
                return None
            
            # Extract footprint name from first line
            footprint_line = lines[0].strip()
            footprint_name = self._extract_footprint_name(footprint_line)
            
            footprint = Footprint(
                name=footprint_name,
                library_name=context.library_name,
                pads=[],
                graphics=[],
                models_3d=[],
                properties=[],
                attributes={}
            )
            
            i = 1
            while i < len(lines):
                line = lines[i].strip()
                
                if line.startswith('(pad'):
                    pad, next_i = self._parse_pad(context, i)
                    if pad:
                        footprint.pads.append(pad)
                    i = next_i
                elif line.startswith('(fp_text'):
                    prop, next_i = self._parse_fp_text(context, i)
                    if prop:
                        footprint.properties.append(prop)
                    i = next_i
                elif line.startswith('(fp_line') or line.startswith('(fp_rect') or line.startswith('(fp_circle') or line.startswith('(fp_arc') or line.startswith('(fp_poly'):
                    graphic, next_i = self._parse_fp_graphics(context, i)
                    if graphic:
                        footprint.graphics.append(graphic)
                    i = next_i
                elif line.startswith('(model'):
                    model, next_i = self._parse_3d_model(context, i)
                    if model:
                        footprint.models_3d.append(model)
                    i = next_i
                elif line.startswith('(descr'):
                    desc_match = re.search(r'descr\s+"([^"]*)"', line)
                    if desc_match:
                        footprint.description = desc_match.group(1)
                    i += 1
                elif line.startswith('(tags'):
                    tags_match = re.search(r'tags\s+"([^"]*)"', line)
                    if tags_match:
                        footprint.tags = tags_match.group(1).split()
                    i += 1
                elif line.startswith('(attr'):
                    attr_match = re.search(r'attr\s+(\w+)', line)
                    if attr_match:
                        footprint.attributes[attr_match.group(1)] = True
                    i += 1
                else:
                    i += 1
            
            # Set keywords from tags
            footprint.keywords = footprint.tags.copy()
            
            # Determine category
            footprint.category = self._determine_category(footprint)
            
            # Calculate bounding box
            footprint.bounding_box = self._calculate_bounding_box(footprint)
            
            return footprint
            
        except Exception as e:
            logger.error(f"Error parsing footprint: {e}")
            return None
    
    def _parse_pad(self, context: FootprintParserContext, start_index: int) -> Tuple[Optional[Pad], int]:
        """Parse a pad definition"""
        try:
            lines = context.lines
            i = start_index
            
            # Parse pad line: (pad "1" smd rect (at x y angle) (size x y) (layers F.Cu F.Mask F.Paste))
            pad_line = lines[i].strip()
            
            # Extract pad number, type, and shape
            pad_match = re.search(r'pad\s+"([^"]*)"\s+(\w+)\s+(\w+)', pad_line)
            if not pad_match:
                return None, i + 1
            
            pad_number = pad_match.group(1)
            pad_type_str = pad_match.group(2)
            pad_shape_str = pad_match.group(3)
            
            pad_type = self.pad_type_map.get(pad_type_str, PadType.THT)
            pad_shape = self.pad_shape_map.get(pad_shape_str, PadShape.RECT)
            
            pad = Pad(
                number=pad_number,
                type=pad_type,
                shape=pad_shape,
                position=Point(x=0, y=0),
                size=Point(x=0, y=0),
                layers=[]
            )
            
            # Parse additional pad attributes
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
                        pad.position = Point(x=coords[0], y=coords[1])
                        if len(coords) > 2:
                            pad.angle = coords[2]
                
                elif line.startswith('(size'):
                    size_coords = self._extract_coordinates(line)
                    if size_coords and len(size_coords) >= 2:
                        pad.size = Point(x=size_coords[0], y=size_coords[1])
                
                elif line.startswith('(drill'):
                    drill_match = re.search(r'drill\s+([\d.]+)', line)
                    if drill_match:
                        pad.drill = float(drill_match.group(1))
                
                elif line.startswith('(layers'):
                    layers_match = re.findall(r'([A-Z][^)]*)', line)
                    if layers_match:
                        pad.layers = layers_match
                
                elif line.startswith('(net'):
                    net_match = re.search(r'net\s+\d+\s+"([^"]*)"', line)
                    if net_match:
                        pad.net = net_match.group(1)
                
                elif line.startswith('(solder_mask_margin'):
                    margin_match = re.search(r'solder_mask_margin\s+([\d.-]+)', line)
                    if margin_match:
                        pad.solder_mask_margin = float(margin_match.group(1))
                
                elif line.startswith('(solder_paste_margin'):
                    margin_match = re.search(r'solder_paste_margin\s+([\d.-]+)', line)
                    if margin_match:
                        pad.solder_paste_margin = float(margin_match.group(1))
                
                elif line.startswith('(clearance'):
                    clearance_match = re.search(r'clearance\s+([\d.-]+)', line)
                    if clearance_match:
                        pad.clearance = float(clearance_match.group(1))
                
                elif line.startswith('(roundrect_rratio'):
                    rratio_match = re.search(r'roundrect_rratio\s+([\d.-]+)', line)
                    if rratio_match:
                        pad.roundrect_rratio = float(rratio_match.group(1))
                
                i += 1
            
            return pad, i
            
        except Exception as e:
            logger.error(f"Error parsing pad at line {start_index}: {e}")
            return None, start_index + 1
    
    def _parse_fp_text(self, context: FootprintParserContext, start_index: int) -> Tuple[Optional[Property], int]:
        """Parse footprint text (fp_text)"""
        try:
            lines = context.lines
            i = start_index
            
            # Parse text line: (fp_text reference REF** (at x y) (layer F.SilkS) (effects (font (size x y) (thickness t))))
            text_line = lines[i].strip()
            
            # Extract text type and value
            text_match = re.search(r'fp_text\s+(\w+)\s+"?([^"]*)"?', text_line)
            if not text_match:
                return None, i + 1
            
            text_type = text_match.group(1)
            text_value = text_match.group(2)
            
            prop = Property(
                name=text_type,
                value=text_value,
                position=Point(x=0, y=0),
                angle=0.0,
                size=1.0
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
                
                elif line.startswith('(layer'):
                    layer_match = re.search(r'layer\s+([A-Z][^)]*)', line)
                    if layer_match:
                        prop.justify = layer_match.group(1)  # Store layer in justify field
                
                elif 'font' in line and 'size' in line:
                    size_match = re.search(r'size\s+([\d.]+)', line)
                    if size_match:
                        prop.size = float(size_match.group(1))
                
                elif 'hide' in line:
                    prop.hide = True
                
                i += 1
            
            return prop, i
            
        except Exception as e:
            logger.error(f"Error parsing fp_text at line {start_index}: {e}")
            return None, start_index + 1
    
    def _parse_fp_graphics(self, context: FootprintParserContext, start_index: int) -> Tuple[Optional[FootprintGraphics], int]:
        """Parse footprint graphics elements"""
        try:
            lines = context.lines
            i = start_index
            
            line = lines[i].strip()
            
            # Determine graphics type
            if line.startswith('(fp_line'):
                gfx_type = 'line'
            elif line.startswith('(fp_rect'):
                gfx_type = 'rect'
            elif line.startswith('(fp_circle'):
                gfx_type = 'circle'
            elif line.startswith('(fp_arc'):
                gfx_type = 'arc'
            elif line.startswith('(fp_poly'):
                gfx_type = 'poly'
            else:
                return None, i + 1
            
            graphic = FootprintGraphics(
                type=gfx_type,
                layer="",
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
                    # Parse polygon points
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
                
                elif line.startswith('(layer'):
                    layer_match = re.search(r'layer\s+([A-Z][^)]*)', line)
                    if layer_match:
                        graphic.layer = layer_match.group(1)
                
                elif line.startswith('(width'):
                    width_match = re.search(r'width\s+([\d.]+)', line)
                    if width_match:
                        graphic.width = float(width_match.group(1))
                
                elif line.startswith('(angle'):
                    angle_match = re.search(r'angle\s+([\d.-]+)', line)
                    if angle_match:
                        graphic.angle = float(angle_match.group(1))
                
                i += 1
            
            return graphic, i
            
        except Exception as e:
            logger.error(f"Error parsing fp_graphics at line {start_index}: {e}")
            return None, start_index + 1
    
    def _parse_3d_model(self, context: FootprintParserContext, start_index: int) -> Tuple[Optional[Model3D], int]:
        """Parse 3D model definition"""
        try:
            lines = context.lines
            i = start_index
            
            # Parse model line: (model "path/to/model.wrl" ...)
            model_line = lines[i].strip()
            
            model_match = re.search(r'model\s+"([^"]*)"', model_line)
            if not model_match:
                return None, i + 1
            
            model_path = model_match.group(1)
            
            model = Model3D(
                path=model_path,
                offset=Point(x=0, y=0),
                scale=Point(x=1, y=1),
                rotate=Point(x=0, y=0)
            )
            
            i += 1
            bracket_count = 1
            
            while i < len(lines) and bracket_count > 0:
                line = lines[i].strip()
                
                if '(' in line:
                    bracket_count += line.count('(')
                if ')' in line:
                    bracket_count -= line.count(')')
                
                if line.startswith('(offset'):
                    coords = self._extract_coordinates(line)
                    if coords and len(coords) >= 2:
                        model.offset = Point(x=coords[0], y=coords[1])
                
                elif line.startswith('(scale'):
                    coords = self._extract_coordinates(line)
                    if coords and len(coords) >= 2:
                        model.scale = Point(x=coords[0], y=coords[1])
                
                elif line.startswith('(rotate'):
                    coords = self._extract_coordinates(line)
                    if coords and len(coords) >= 2:
                        model.rotate = Point(x=coords[0], y=coords[1])
                
                i += 1
            
            return model, i
            
        except Exception as e:
            logger.error(f"Error parsing 3D model at line {start_index}: {e}")
            return None, start_index + 1
    
    def _extract_footprint_name(self, footprint_line: str) -> str:
        """Extract footprint name from module definition line"""
        # Match: (module "name" or (footprint "name"
        match = re.search(r'(?:module|footprint)\s+"([^"]+)"', footprint_line)
        if match:
            return match.group(1)
        return "Unknown"
    
    def _extract_coordinates(self, line: str) -> Optional[List[float]]:
        """Extract coordinates from a line"""
        # Match floating point numbers
        numbers = re.findall(r'([-+]?(?:\d+\.?\d*|\.\d+))', line)
        if numbers:
            return [float(n) for n in numbers]
        return None
    
    def _determine_category(self, footprint: Footprint) -> ComponentCategory:
        """Determine component category based on footprint name and properties"""
        name_lower = footprint.name.lower()
        tags_lower = ' '.join(footprint.tags).lower() if footprint.tags else ""
        description_lower = footprint.description.lower() if footprint.description else ""
        
        search_text = f"{name_lower} {tags_lower} {description_lower}"
        
        # Check against category keywords
        for category, keywords in self.category_keywords.items():
            for keyword in keywords:
                if keyword in search_text:
                    return category
        
        return ComponentCategory.OTHER
    
    def _calculate_bounding_box(self, footprint: Footprint) -> Optional[Dict[str, Point]]:
        """Calculate bounding box of footprint"""
        try:
            all_points = []
            
            # Add pad positions
            for pad in footprint.pads:
                all_points.append(pad.position)
            
            # Add graphics points
            for graphic in footprint.graphics:
                all_points.extend(graphic.points)
            
            if not all_points:
                return None
            
            min_x = min(p.x for p in all_points)
            max_x = max(p.x for p in all_points)
            min_y = min(p.y for p in all_points)
            max_y = max(p.y for p in all_points)
            
            return {
                'min': Point(x=min_x, y=min_y),
                'max': Point(x=max_x, y=max_y)
            }
            
        except Exception as e:
            logger.error(f"Error calculating bounding box: {e}")
            return None
    
    def get_library_info(self, library_path: str) -> Dict[str, Any]:
        """Get basic information about a footprint library"""
        try:
            footprints = self.parse_footprint_library(library_path)
            
            categories = {}
            for footprint in footprints:
                if footprint.category not in categories:
                    categories[footprint.category] = 0
                categories[footprint.category] += 1
            
            return {
                'library_path': library_path,
                'library_name': Path(library_path).name,
                'footprint_count': len(footprints),
                'categories': categories,
                'footprints': [f.name for f in footprints[:10]]  # First 10 footprints
            }
            
        except Exception as e:
            logger.error(f"Error getting library info for {library_path}: {e}")
            return {
                'library_path': library_path,
                'library_name': Path(library_path).name,
                'footprint_count': 0,
                'categories': {},
                'footprints': [],
                'error': str(e)
            }
    
    def search_footprints(self, footprints: List[Footprint], query: str,
                         category: Optional[ComponentCategory] = None,
                         max_results: int = 50) -> List[Footprint]:
        """Search footprints by name, description, or tags"""
        query_lower = query.lower()
        results = []
        
        for footprint in footprints:
            if category and footprint.category != category:
                continue
            
            # Search in name, description, and tags
            if (query_lower in footprint.name.lower() or
                (footprint.description and query_lower in footprint.description.lower()) or
                any(query_lower in tag.lower() for tag in footprint.tags) or
                any(query_lower in keyword.lower() for keyword in footprint.keywords)):
                results.append(footprint)
            
            if len(results) >= max_results:
                break
        
        return results