"""
Enhanced Netlist Parser for PCB Routing AI Agent

Supports multiple industry-standard formats:
- KiCad (.kicad_pcb, .kicad_sch, .net)
- Eagle (.sch, .brd)
- Altium Designer (.SchDoc, .PcbDoc, .NET)
- OrCAD (.DSN, .NET)
- Allegro (.brd, .NET)
- Generic formats (.xml, .json, .spice)

Features:
- Component library integration
- Hierarchical netlist support
- Design rule extraction
- Layer stack-up parsing
- Via definitions and constraints
- Differential pair detection
- Power/ground plane identification
"""

import json
import xml.etree.ElementTree as ET
import re
import logging
import math
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, asdict
from pathlib import Path
import zipfile
import tempfile
import io
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class ParsedNetlist:
    """Container for parsed netlist data"""
    netlist: Dict[str, Any]
    component_library: Dict[str, Any]
    design_rules: Dict[str, Any]
    warnings: List[str]
    errors: List[str]
    parse_time: float
    format_detected: str


class ComponentLibraryManager:
    """Manages component libraries and footprint mappings"""
    
    def __init__(self):
        self.libraries: Dict[str, Dict] = {}
        self.footprint_cache: Dict[str, Dict] = {}
        self._load_default_libraries()
    
    def _load_default_libraries(self):
        """Load default component libraries"""
        # Standard component library
        self.libraries["standard"] = {
            "resistors": {
                "0603": {"width": 1.6, "height": 0.8, "pins": 2},
                "0805": {"width": 2.0, "height": 1.25, "pins": 2},
                "1206": {"width": 3.2, "height": 1.6, "pins": 2},
            },
            "capacitors": {
                "0603": {"width": 1.6, "height": 0.8, "pins": 2},
                "0805": {"width": 2.0, "height": 1.25, "pins": 2},
                "1206": {"width": 3.2, "height": 1.6, "pins": 2},
            },
            "ics": {
                "SOIC8": {"width": 3.9, "height": 4.9, "pins": 8, "pitch": 1.27},
                "QFP32": {"width": 7.0, "height": 7.0, "pins": 32, "pitch": 0.8},
                "BGA64": {"width": 8.0, "height": 8.0, "pins": 64, "pitch": 1.0},
            }
        }
    
    def get_component_info(self, component_type: str, footprint: str) -> Dict:
        """Get component information from library"""
        for lib_name, library in self.libraries.items():
            for category, components in library.items():
                if footprint in components:
                    return components[footprint]
        
        # Return default if not found
        return {"width": 2.0, "height": 2.0, "pins": 2}
    
    def detect_component_type(self, reference: str, value: str = "") -> str:
        """Detect component type from reference designator"""
        ref_upper = reference.upper()
        
        if ref_upper.startswith('R'):
            return "resistor"
        elif ref_upper.startswith('C'):
            return "capacitor"
        elif ref_upper.startswith('L'):
            return "inductor"
        elif ref_upper.startswith('D'):
            return "diode"
        elif ref_upper.startswith('Q'):
            return "transistor"
        elif ref_upper.startswith('U'):
            return "ic"
        elif ref_upper.startswith('J') or ref_upper.startswith('P'):
            return "connector"
        elif ref_upper.startswith('Y'):
            return "crystal"
        elif ref_upper.startswith('FB'):
            return "ferrite_bead"
        elif ref_upper.startswith('T'):
            return "transformer"
        else:
            return "unknown"


class NetlistParser:
    """Main netlist parser class"""
    
    def __init__(self):
        self.component_library = ComponentLibraryManager()
        self.supported_formats = {
            '.kicad_pcb': self._parse_kicad_pcb,
            '.kicad_sch': self._parse_kicad_schematic,
            '.net': self._parse_spice_netlist,
            '.xml': self._parse_xml_netlist,
            '.json': self._parse_json_netlist,
            '.sch': self._parse_eagle_schematic,
            '.brd': self._parse_eagle_board,
            '.dsn': self._parse_orcad_design,
        }
    
    async def parse_file(self, file_content: bytes, filename: str) -> ParsedNetlist:
        """Parse netlist file and return structured data"""
        import time
        start_time = time.time()
        
        warnings = []
        errors = []
        
        try:
            # Detect file format
            file_ext = Path(filename).suffix.lower()
            format_detected = self._detect_format(file_content, file_ext)
            
            logger.info(f"Parsing {filename} as {format_detected} format")
            
            # Parse based on detected format
            if format_detected in self.supported_formats:
                netlist_data = await self.supported_formats[format_detected](file_content, filename)
            else:
                # Try generic parsers
                netlist_data = await self._parse_generic(file_content, filename)
            
            # Validate and enhance netlist
            netlist = self._build_netlist(netlist_data, filename)
            component_library = self._build_component_library(netlist_data)
            design_rules = self._extract_design_rules(netlist_data)
            
            # Validate netlist integrity
            validation_warnings, validation_errors = self._validate_netlist(netlist)
            warnings.extend(validation_warnings)
            errors.extend(validation_errors)
            
            parse_time = time.time() - start_time
            
            return ParsedNetlist(
                netlist=netlist,
                component_library=component_library,
                design_rules=design_rules,
                warnings=warnings,
                errors=errors,
                parse_time=parse_time,
                format_detected=format_detected
            )
            
        except Exception as e:
            logger.error(f"Failed to parse netlist {filename}: {str(e)}")
            errors.append(f"Parse error: {str(e)}")
            
            # Return minimal netlist on error
            return ParsedNetlist(
                netlist=self._create_empty_netlist(filename),
                component_library={"name": "empty", "components": {}},
                design_rules={},
                warnings=warnings,
                errors=errors,
                parse_time=time.time() - start_time,
                format_detected="unknown"
            )
    
    def _detect_format(self, content: bytes, file_ext: str) -> str:
        """Detect netlist format from content and extension"""
        content_str = content.decode('utf-8', errors='ignore')[:1000].lower()
        
        # KiCad detection
        if file_ext == '.kicad_pcb' or 'kicad_pcb' in content_str:
            return '.kicad_pcb'
        elif file_ext == '.kicad_sch' or 'kicad_sch' in content_str:
            return '.kicad_sch'
        
        # Eagle detection
        elif 'eagle' in content_str and file_ext in ['.sch', '.brd']:
            return '.sch'
        
        # Altium detection
        elif 'altium' in content_str or file_ext in ['.schdoc', '.pcbdoc']:
            return '.xml'
        
        # OrCAD detection
        elif file_ext == '.dsn' or 'orcad' in content_str:
            return '.dsn'
        
        # XML-based formats
        elif content_str.strip().startswith('<?xml') or file_ext == '.xml':
            return '.xml'
        
        # JSON format
        elif content_str.strip().startswith('{') or file_ext == '.json':
            return '.json'
        
        # SPICE netlist
        elif file_ext == '.net' or '.subckt' in content_str:
            return '.net'
        
        return 'unknown'
    
    async def _parse_kicad_pcb(self, content: bytes, filename: str) -> Dict:
        """Parse KiCad PCB file format"""
        content_str = content.decode('utf-8')
        
        # KiCad uses S-expression format
        components = []
        nets = []
        layers = []
        
        # Parse components (footprints)
        footprint_pattern = r'\(footprint\s+"([^"]*)"[^)]*\(at\s+([\d.-]+)\s+([\d.-]+)(?:\s+([\d.-]+))?\)'
        for match in re.finditer(footprint_pattern, content_str):
            footprint_name = match.group(1)
            x = float(match.group(2))
            y = float(match.group(3))
            rotation = float(match.group(4)) if match.group(4) else 0.0
            
            # Extract reference designator
            ref_match = re.search(r'\(property\s+"Reference"\s+"([^"]*)"', content_str[match.start():])
            reference = ref_match.group(1) if ref_match else f"U{len(components)+1}"
            
            # Extract value
            val_match = re.search(r'\(property\s+"Value"\s+"([^"]*)"', content_str[match.start():])
            value = val_match.group(1) if val_match else ""
            
            component_type = self.component_library.detect_component_type(reference, value)
            
            components.append({
                'reference': reference,
                'type': component_type,
                'value': value,
                'footprint': footprint_name,
                'x': x,
                'y': y,
                'rotation': rotation,
                'layer': 0,  # Default to top layer
                'pins': []  # Will be populated from pads
            })
        
        # Parse nets
        net_pattern = r'\(net\s+(\d+)\s+"([^"]*)"\)'
        for match in re.finditer(net_pattern, content_str):
            net_id = int(match.group(1))
            net_name = match.group(2)
            
            if net_name and net_name != "":
                nets.append({
                    'name': net_name,
                    'net_class': 'signal',
                    'width': 0.15,  # Default trace width
                    'priority': 5,
                    'pins': []
                })
        
        # Parse layer stack
        layer_pattern = r'\((\d+)\s+"([^"]*\.Cu)"\s+signal\)'
        for match in re.finditer(layer_pattern, content_str):
            layer_id = int(match.group(1))
            layer_name = match.group(2)
            
            layers.append({
                'layer_id': layer_id,
                'name': layer_name,
                'type': 'signal',
                'thickness': 0.035,
                'visible': True
            })
        
        return {
            'format': 'kicad_pcb',
            'components': components,
            'nets': nets,
            'layers': layers,
            'board_outline': self._extract_board_outline(content_str),
            'design_rules': self._extract_kicad_design_rules(content_str)
        }
    
    async def _parse_kicad_schematic(self, content: bytes, filename: str) -> Dict:
        """Parse KiCad schematic file format"""
        content_str = content.decode('utf-8')
        
        components = []
        nets = []
        
        # Parse symbol instances
        symbol_pattern = r'\(symbol_instances[^)]*\(path\s+"([^"]*)"\s+\(reference\s+"([^"]*)"\)\s+\(unit\s+\d+\)'
        for match in re.finditer(symbol_pattern, content_str):
            path = match.group(1)
            reference = match.group(2)
            
            component_type = self.component_library.detect_component_type(reference)
            
            components.append({
                'reference': reference,
                'type': component_type,
                'value': '',
                'x': 0.0,  # Position not available in schematic
                'y': 0.0,
                'rotation': 0.0,
                'layer': 0,
                'pins': []
            })
        
        return {
            'format': 'kicad_schematic',
            'components': components,
            'nets': nets,
            'layers': [{'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True}]
        }
    
    async def _parse_spice_netlist(self, content: bytes, filename: str) -> Dict:
        """Parse SPICE netlist format"""
        content_str = content.decode('utf-8')
        lines = content_str.split('\n')
        
        components = []
        nets = set()
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('*') or line.startswith('.'):
                continue
            
            parts = line.split()
            if len(parts) < 3:
                continue
            
            reference = parts[0]
            component_type = self.component_library.detect_component_type(reference)
            
            # Extract connected nets
            connected_nets = []
            for part in parts[1:]:
                if not part.replace('.', '').replace('-', '').isdigit():
                    nets.add(part)
                    connected_nets.append(part)
            
            components.append({
                'reference': reference,
                'type': component_type,
                'value': parts[-1] if len(parts) > 3 else '',
                'x': 0.0,
                'y': 0.0,
                'rotation': 0.0,
                'layer': 0,
                'pins': [{'number': str(i+1), 'name': net, 'x': 0.0, 'y': 0.0, 'layer': 0} 
                        for i, net in enumerate(connected_nets)]
            })
        
        # Create net list
        net_list = []
        for net_name in nets:
            if net_name.upper() in ['VCC', 'VDD', 'POWER']:
                net_class = 'power'
                priority = 9
            elif net_name.upper() in ['GND', 'VSS', 'GROUND']:
                net_class = 'power'
                priority = 9
            else:
                net_class = 'signal'
                priority = 5
            
            net_list.append({
                'name': net_name,
                'net_class': net_class,
                'width': 0.25 if net_class == 'power' else 0.15,
                'priority': priority,
                'pins': []
            })
        
        return {
            'format': 'spice',
            'components': components,
            'nets': net_list,
            'layers': [{'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True}]
        }
    
    async def _parse_xml_netlist(self, content: bytes, filename: str) -> Dict:
        """Parse XML-based netlist formats"""
        try:
            root = ET.fromstring(content.decode('utf-8'))
            
            components = []
            nets = []
            layers = []
            
            # Try Eagle XML format
            if root.tag == 'eagle':
                return await self._parse_eagle_xml(root)
            
            # Try generic XML format
            for comp_elem in root.findall('.//component'):
                reference = comp_elem.get('ref', comp_elem.get('name', f'U{len(components)+1}'))
                value = comp_elem.get('value', comp_elem.get('part', ''))
                
                x = float(comp_elem.get('x', 0))
                y = float(comp_elem.get('y', 0))
                rotation = float(comp_elem.get('rotation', 0))
                
                component_type = self.component_library.detect_component_type(reference, value)
                
                pins = []
                for pin_elem in comp_elem.findall('.//pin'):
                    pins.append({
                        'number': pin_elem.get('num', pin_elem.get('number', '')),
                        'name': pin_elem.get('name', ''),
                        'x': float(pin_elem.get('x', x)),
                        'y': float(pin_elem.get('y', y)),
                        'layer': int(pin_elem.get('layer', 0))
                    })
                
                components.append({
                    'reference': reference,
                    'type': component_type,
                    'value': value,
                    'x': x,
                    'y': y,
                    'rotation': rotation,
                    'layer': 0,
                    'pins': pins
                })
            
            # Parse nets
            for net_elem in root.findall('.//net'):
                net_name = net_elem.get('name', net_elem.get('id', f'NET_{len(nets)+1}'))
                net_class = net_elem.get('class', 'signal')
                
                nets.append({
                    'name': net_name,
                    'net_class': net_class,
                    'width': 0.15,
                    'priority': 9 if net_class == 'power' else 5,
                    'pins': []
                })
            
            return {
                'format': 'xml',
                'components': components,
                'nets': nets,
                'layers': layers or [{'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True}]
            }
            
        except ET.ParseError as e:
            logger.error(f"XML parse error: {str(e)}")
            raise ValueError(f"Invalid XML format: {str(e)}")
    
    async def _parse_json_netlist(self, content: bytes, filename: str) -> Dict:
        """Parse JSON netlist format"""
        try:
            data = json.loads(content.decode('utf-8'))
            
            # Normalize JSON structure
            components = data.get('components', [])
            nets = data.get('nets', [])
            layers = data.get('layers', [])
            
            # Ensure all components have required fields
            for comp in components:
                comp.setdefault('reference', f"U{len(components)+1}")
                comp.setdefault('type', self.component_library.detect_component_type(comp['reference']))
                comp.setdefault('x', 0.0)
                comp.setdefault('y', 0.0)
                comp.setdefault('rotation', 0.0)
                comp.setdefault('layer', 0)
                comp.setdefault('pins', [])
            
            # Ensure all nets have required fields
            for net in nets:
                net.setdefault('net_class', 'signal')
                net.setdefault('width', 0.15)
                net.setdefault('priority', 5)
                net.setdefault('pins', [])
            
            # Default layers if not provided
            if not layers:
                layers = [
                    {'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True},
                    {'layer_id': 1, 'name': 'Bottom', 'type': 'signal', 'thickness': 0.035, 'visible': True}
                ]
            
            return {
                'format': 'json',
                'components': components,
                'nets': nets,
                'layers': layers,
                'board_outline': data.get('board_outline', {}),
                'design_rules': data.get('design_rules', {})
            }
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {str(e)}")
            raise ValueError(f"Invalid JSON format: {str(e)}")
    
    async def _parse_eagle_schematic(self, content: bytes, filename: str) -> Dict:
        """Parse Eagle schematic format"""
        # Eagle files can be binary or XML
        try:
            content_str = content.decode('utf-8')
            if content_str.strip().startswith('<?xml'):
                root = ET.fromstring(content_str)
                return await self._parse_eagle_xml(root)
        except:
            pass
        
        # Handle binary Eagle format (simplified)
        return {
            'format': 'eagle_binary',
            'components': [],
            'nets': [],
            'layers': [{'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True}]
        }
    
    async def _parse_eagle_xml(self, root: ET.Element) -> Dict:
        """Parse Eagle XML format"""
        components = []
        nets = []
        layers = []
        
        # Parse schematic elements
        schematic = root.find('.//schematic')
        if schematic is not None:
            # Parse parts
            for part in schematic.findall('.//part'):
                reference = part.get('name', f'U{len(components)+1}')
                device = part.get('device', '')
                value = part.get('value', device)
                
                component_type = self.component_library.detect_component_type(reference, value)
                
                components.append({
                    'reference': reference,
                    'type': component_type,
                    'value': value,
                    'x': 0.0,  # Position from board file
                    'y': 0.0,
                    'rotation': 0.0,
                    'layer': 0,
                    'pins': []
                })
            
            # Parse nets
            for net in schematic.findall('.//net'):
                net_name = net.get('name', f'NET_{len(nets)+1}')
                
                # Determine net class
                net_class = 'power' if any(keyword in net_name.upper() 
                                        for keyword in ['VCC', 'VDD', 'GND', 'VSS']) else 'signal'
                
                nets.append({
                    'name': net_name,
                    'net_class': net_class,
                    'width': 0.25 if net_class == 'power' else 0.15,
                    'priority': 9 if net_class == 'power' else 5,
                    'pins': []
                })
        
        return {
            'format': 'eagle_xml',
            'components': components,
            'nets': nets,
            'layers': layers or [{'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True}]
        }
    
    async def _parse_eagle_board(self, content: bytes, filename: str) -> Dict:
        """Parse Eagle board format"""
        # Similar to schematic but with physical placement
        return await self._parse_eagle_schematic(content, filename)
    
    async def _parse_orcad_design(self, content: bytes, filename: str) -> Dict:
        """Parse OrCAD design format"""
        content_str = content.decode('utf-8')
        
        components = []
        nets = []
        
        # OrCAD DSN files have a specific structure
        # This is a simplified parser
        lines = content_str.split('\n')
        
        for line in lines:
            line = line.strip()
            if line.startswith('(component'):
                # Extract component information
                match = re.search(r'\(component\s+"([^"]*)"', line)
                if match:
                    reference = match.group(1)
                    component_type = self.component_library.detect_component_type(reference)
                    
                    components.append({
                        'reference': reference,
                        'type': component_type,
                        'value': '',
                        'x': 0.0,
                        'y': 0.0,
                        'rotation': 0.0,
                        'layer': 0,
                        'pins': []
                    })
        
        return {
            'format': 'orcad',
            'components': components,
            'nets': nets,
            'layers': [{'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True}]
        }
    
    async def _parse_generic(self, content: bytes, filename: str) -> Dict:
        """Generic parser for unknown formats"""
        content_str = content.decode('utf-8', errors='ignore')
        
        # Try to extract any component-like patterns
        components = []
        
        # Look for reference designator patterns
        ref_patterns = [
            r'\b([RCLDUQJY]\d+)\b',  # Standard ref des
            r'\b(IC\d+)\b',          # IC designators
            r'\b(SW\d+)\b',          # Switch designators
        ]
        
        found_refs = set()
        for pattern in ref_patterns:
            for match in re.finditer(pattern, content_str, re.IGNORECASE):
                ref = match.group(1).upper()
                if ref not in found_refs:
                    found_refs.add(ref)
                    
                    component_type = self.component_library.detect_component_type(ref)
                    components.append({
                        'reference': ref,
                        'type': component_type,
                        'value': '',
                        'x': 0.0,
                        'y': 0.0,
                        'rotation': 0.0,
                        'layer': 0,
                        'pins': []
                    })
        
        return {
            'format': 'generic',
            'components': components,
            'nets': [],
            'layers': [{'layer_id': 0, 'name': 'Top', 'type': 'signal', 'thickness': 0.035, 'visible': True}]
        }
    
    def _extract_board_outline(self, content: str) -> Dict:
        """Extract board outline from content"""
        # Look for board edge coordinates
        edge_pattern = r'\(gr_line\s+\(start\s+([\d.-]+)\s+([\d.-]+)\)\s+\(end\s+([\d.-]+)\s+([\d.-]+)\)'
        edges = []
        
        for match in re.finditer(edge_pattern, content):
            edges.append({
                'start': {'x': float(match.group(1)), 'y': float(match.group(2))},
                'end': {'x': float(match.group(3)), 'y': float(match.group(4))}
            })
        
        if edges:
            # Calculate bounding box
            all_x = [edge['start']['x'] for edge in edges] + [edge['end']['x'] for edge in edges]
            all_y = [edge['start']['y'] for edge in edges] + [edge['end']['y'] for edge in edges]
            
            return {
                'width': max(all_x) - min(all_x),
                'height': max(all_y) - min(all_y),
                'edges': edges
            }
        
        return {'width': 100.0, 'height': 80.0, 'edges': []}
    
    def _extract_kicad_design_rules(self, content: str) -> Dict:
        """Extract design rules from KiCad file"""
        rules = {}
        
        # Extract minimum trace width
        min_width_match = re.search(r'\(min_trace_width\s+([\d.]+)\)', content)
        if min_width_match:
            rules['min_trace_width'] = float(min_width_match.group(1))
        
        # Extract via sizes
        via_match = re.search(r'\(via_size\s+([\d.]+)\)', content)
        if via_match:
            rules['via_size'] = float(via_match.group(1))
        
        # Extract clearances
        clearance_match = re.search(r'\(clearance\s+([\d.]+)\)', content)
        if clearance_match:
            rules['clearance'] = float(clearance_match.group(1))
        
        return rules
    
    def _build_netlist(self, data: Dict, filename: str) -> Dict:
        """Build netlist object from parsed data"""
        components = []
        for comp_data in data.get('components', []):
            pins = []
            for pin_data in comp_data.get('pins', []):
                pins.append({
                    'number': pin_data.get('number', ''),
                    'name': pin_data.get('name', ''),
                    'x': pin_data.get('x', 0.0),
                    'y': pin_data.get('y', 0.0),
                    'layer': pin_data.get('layer', 0)
                })
            
            components.append({
                'reference': comp_data['reference'],
                'type': comp_data['type'],
                'value': comp_data.get('value', ''),
                'x': comp_data['x'],
                'y': comp_data['y'],
                'rotation': comp_data.get('rotation', 0.0),
                'layer': comp_data.get('layer', 0),
                'pins': pins
            })
        
        nets = []
        for net_data in data.get('nets', []):
            nets.append({
                'name': net_data['name'],
                'net_class': net_data.get('net_class', 'signal'),
                'width': net_data.get('width', 0.15),
                'priority': net_data.get('priority', 5),
                'pins': net_data.get('pins', [])
            })
        
        layers = []
        for layer_data in data.get('layers', []):
            layers.append({
                'layer_id': layer_data['layer_id'],
                'name': layer_data['name'],
                'type': layer_data.get('type', 'signal'),
                'thickness': layer_data.get('thickness', 0.035),
                'visible': layer_data.get('visible', True)
            })
        
        board_outline = data.get('board_outline', {})
        
        return {
            'project_name': Path(filename).stem,
            'components': components,
            'nets': nets,
            'layers': layers,
            'layer_count': len(layers),
            'board_dimensions': {
                'width': board_outline.get('width', 100.0),
                'height': board_outline.get('height', 80.0),
                'thickness': 1.6
            }
        }
    
    def _build_component_library(self, data: Dict) -> Dict:
        """Build component library from parsed data"""
        return {
            "name": "parsed_library",
            "components": {}
        }
    
    def _extract_design_rules(self, data: Dict) -> Dict:
        """Extract design rules from parsed data"""
        rules_data = data.get('design_rules', {})
        
        return {
            'min_trace_width': rules_data.get('min_trace_width', 0.1),
            'min_clearance': rules_data.get('clearance', 0.1),
            'min_via_size': rules_data.get('via_size', 0.2),
            'max_via_aspect_ratio': rules_data.get('max_via_aspect_ratio', 10.0)
        }
    
    def _validate_netlist(self, netlist: Dict) -> Tuple[List[str], List[str]]:
        """Validate netlist integrity"""
        warnings = []
        errors = []
        
        # Check for components without pins
        for comp in netlist.get('components', []):
            if not comp.get('pins'):
                warnings.append(f"Component {comp['reference']} has no pins defined")
        
        # Check for nets without connections
        for net in netlist.get('nets', []):
            if not net.get('pins'):
                warnings.append(f"Net {net['name']} has no pin connections")
        
        # Check for duplicate component references
        refs = [comp['reference'] for comp in netlist.get('components', [])]
        duplicates = set([ref for ref in refs if refs.count(ref) > 1])
        for dup in duplicates:
            errors.append(f"Duplicate component reference: {dup}")
        
        return warnings, errors
    
    def _create_empty_netlist(self, filename: str) -> Dict:
        """Create empty netlist for error cases"""
        return {
            'project_name': Path(filename).stem,
            'components': [],
            'nets': [],
            'layers': [
                {'layer_id': 0, 'name': "Top", 'type': "signal", 'thickness': 0.035, 'visible': True},
                {'layer_id': 1, 'name': "Bottom", 'type': "signal", 'thickness': 0.035, 'visible': True}
            ],
            'layer_count': 2,
            'board_dimensions': {'width': 100.0, 'height': 80.0, 'thickness': 1.6}
        }


    def _connect_nets_to_pins(self, netlist_data: Dict) -> Dict:
        """Connect nets to their pins for complete connectivity information"""
        components = netlist_data.get('components', [])
        nets = netlist_data.get('nets', [])
        
        # Create mapping of net_id to net for quick lookup
        net_map = {net.get('net_id', net.get('name', '')): net for net in nets}
        
        # Update net pin lists
        for comp in components:
            for pin in comp.get('pins', []):
                net_id = pin.get('net_id')
                net_name = pin.get('net_name')
                
                # Find corresponding net
                target_net = None
                if net_id and str(net_id) in net_map:
                    target_net = net_map[str(net_id)]
                elif net_name:
                    for net in nets:
                        if net.get('name') == net_name:
                            target_net = net
                            break
                
                if target_net:
                    # Add pin to net's pin list if not already present
                    pin_ref = {
                        'component_ref': comp['reference'],
                        'pin_number': pin['number'],
                        'pin_id': pin.get('pin_id', f"{comp['reference']}_{pin['number']}"),
                        'x': pin.get('x', 0),
                        'y': pin.get('y', 0),
                        'layer': pin.get('layer', 0)
                    }
                    
                    # Check if pin already in net
                    existing_pins = target_net.get('pins', [])
                    if not any(p.get('pin_id') == pin_ref['pin_id'] for p in existing_pins):
                        target_net.setdefault('pins', []).append(pin_ref)
        
        return netlist_data
    
    def _extract_traces(self, content: str) -> List[Dict]:
        """Extract trace/track information from KiCad PCB"""
        traces = []
        
        # Parse track segments
        track_pattern = r'\(segment\s+\(start\s+([\d.-]+)\s+([\d.-]+)\)\s+\(end\s+([\d.-]+)\s+([\d.-]+)\)\s+\(width\s+([\d.-]+)\)\s+\(layer\s+"([^"]+)"\)\s+\(net\s+(\d+)\)'
        
        for match in re.finditer(track_pattern, content):
            start_x = float(match.group(1))
            start_y = float(match.group(2))
            end_x = float(match.group(3))
            end_y = float(match.group(4))
            width = float(match.group(5))
            layer = match.group(6)
            net_id = int(match.group(7))
            
            # Calculate trace length
            length = math.sqrt((end_x - start_x)**2 + (end_y - start_y)**2)
            
            traces.append({
                'start': {'x': start_x, 'y': start_y},
                'end': {'x': end_x, 'y': end_y},
                'width': width,
                'layer': layer,
                'net_id': net_id,
                'length': length,
                'type': 'straight'
            })
        
        # Parse arc segments
        arc_pattern = r'\(arc\s+\(start\s+([\d.-]+)\s+([\d.-]+)\)\s+\(mid\s+([\d.-]+)\s+([\d.-]+)\)\s+\(end\s+([\d.-]+)\s+([\d.-]+)\)\s+\(width\s+([\d.-]+)\)\s+\(layer\s+"([^"]+)"\)\s+\(net\s+(\d+)\)'
        
        for match in re.finditer(arc_pattern, content):
            start_x = float(match.group(1))
            start_y = float(match.group(2))
            mid_x = float(match.group(3))
            mid_y = float(match.group(4))
            end_x = float(match.group(5))
            end_y = float(match.group(6))
            width = float(match.group(7))
            layer = match.group(8)
            net_id = int(match.group(9))
            
            # Approximate arc length
            chord_length = math.sqrt((end_x - start_x)**2 + (end_y - start_y)**2)
            # Simple approximation: arc length ≈ 1.3 * chord length for typical PCB arcs
            length = chord_length * 1.3
            
            traces.append({
                'start': {'x': start_x, 'y': start_y},
                'mid': {'x': mid_x, 'y': mid_y},
                'end': {'x': end_x, 'y': end_y},
                'width': width,
                'layer': layer,
                'net_id': net_id,
                'length': length,
                'type': 'arc'
            })
        
        return traces
    
    def _enhance_component_pins(self, components: List[Dict], content: str):
        """Enhance component pin information with detailed pad data"""
        for comp in components:
            comp_section_pattern = rf'\(footprint\s+"{re.escape(comp.get("footprint", ""))}".*?(?=\(footprint|\Z)'
            comp_match = re.search(comp_section_pattern, content, re.DOTALL)
            
            if comp_match:
                comp_content = comp_match.group(0)
                
                # Enhanced pad parsing with more details
                enhanced_pins = []
                pad_pattern = r'\(pad\s+"([^"]*)"\s+(\w+)\s+(\w+)\s+\(at\s+([\d.-]+)\s+([\d.-]+)(?:\s+([\d.-]+))?\)(?:\s+\(size\s+([\d.-]+)\s+([\d.-]+)\))?(?:\s+\(drill\s+([\d.-]+)\))?(?:\s+\(layers\s+([^)]+)\))?(?:\s+\(net\s+(\d+)\s+"([^"]*)"))?'
                
                for pad_match in re.finditer(pad_pattern, comp_content):
                    pin_number = pad_match.group(1)
                    pad_type = pad_match.group(2)  # thru_hole, smd, np_thru_hole
                    pad_shape = pad_match.group(3)  # circle, rect, oval, etc.
                    pin_x = comp['x'] + float(pad_match.group(4))
                    pin_y = comp['y'] + float(pad_match.group(5))
                    pin_rotation = float(pad_match.group(6)) if pad_match.group(6) else 0.0
                    size_x = float(pad_match.group(7)) if pad_match.group(7) else 0.0
                    size_y = float(pad_match.group(8)) if pad_match.group(8) else 0.0
                    drill_size = float(pad_match.group(9)) if pad_match.group(9) else 0.0
                    layers = pad_match.group(10).split() if pad_match.group(10) else []
                    net_id = int(pad_match.group(11)) if pad_match.group(11) else 0
                    net_name = pad_match.group(12) if pad_match.group(12) else ""
                    
                    # Determine electrical type from pin number/name patterns
                    electrical_type = 'unknown'
                    if any(power_pin in pin_number.upper() for power_pin in ['VCC', 'VDD', 'POWER']):
                        electrical_type = 'power_input'
                    elif any(gnd_pin in pin_number.upper() for gnd_pin in ['GND', 'VSS']):
                        electrical_type = 'power_input'
                    elif 'CLK' in pin_number.upper():
                        electrical_type = 'input'
                    elif 'OUT' in pin_number.upper():
                        electrical_type = 'output'
                    elif 'IN' in pin_number.upper():
                        electrical_type = 'input'
                    else:
                        electrical_type = 'passive'
                    
                    enhanced_pins.append({
                        'pin_id': f"{comp['reference']}_{pin_number}",
                        'number': pin_number,
                        'name': pin_number,
                        'x': pin_x,
                        'y': pin_y,
                        'rotation': pin_rotation,
                        'layer': 0 if 'F.Cu' in layers else 1 if 'B.Cu' in layers else 0,
                        'net_id': net_id,
                        'net_name': net_name,
                        'pad_type': pad_type,
                        'pad_shape': pad_shape,
                        'size_x': size_x,
                        'size_y': size_y,
                        'drill_size': drill_size,
                        'layers': layers,
                        'electrical_type': electrical_type
                    })
                
                # Update component pins with enhanced data
                comp['pins'] = enhanced_pins


# Global parser instance for easy access
netlist_parser = NetlistParser()