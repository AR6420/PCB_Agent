"""
KiCad S-expression Templates
Accurate templates for generating valid KiCad .kicad_sch files with proper format.
"""

import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import re


@dataclass 
class ComponentProperties:
    """Properties for a KiCad component"""
    reference: str
    value: str
    footprint: str
    datasheet: str = ""
    description: str = ""
    manufacturer: str = ""
    part_number: str = ""


@dataclass
class Point:
    """2D point with coordinates."""
    x: float
    y: float
    rotation: float = 0.0


@dataclass
class Property:
    """Component property definition."""
    name: str
    value: str
    position: Point
    size: float = 1.27
    hide: bool = False


@dataclass
class Pin:
    """Symbol pin definition."""
    number: str
    name: str
    position: Point
    length: float = 2.54
    direction: str = "passive"  # input, output, bidirectional, tri_state, passive, etc.
    shape: str = "line"  # line, inverted, clock, etc.


class KiCadUUID:
    """UUID generator for KiCad compatibility."""
    
    @staticmethod
    def generate() -> str:
        """Generate a KiCad-compatible UUID."""
        return str(uuid.uuid4())
    
    @staticmethod
    def validate(uuid_str: str) -> bool:
        """Validate UUID format."""
        try:
            uuid.UUID(uuid_str)
            return True
        except ValueError:
            return False


class CoordinateCalculator:
    """Utilities for calculating component positions in grid layout."""
    
    def __init__(self, grid_spacing: float = 2.54, component_spacing: float = 12.7):
        self.grid_spacing = grid_spacing
        self.component_spacing = component_spacing
    
    def snap_to_grid(self, x: float, y: float) -> Tuple[float, float]:
        """Snap coordinates to grid."""
        snapped_x = round(x / self.grid_spacing) * self.grid_spacing
        snapped_y = round(y / self.grid_spacing) * self.grid_spacing
        return snapped_x, snapped_y
    
    def calculate_grid_position(self, index: int, components_per_row: int, 
                              start_x: float = 25.4, start_y: float = 25.4) -> Point:
        """Calculate grid position for component at index."""
        row = index // components_per_row
        col = index % components_per_row
        
        x = start_x + col * self.component_spacing
        y = start_y + row * self.component_spacing
        
        # Snap to grid
        x, y = self.snap_to_grid(x, y)
        
        return Point(x, y)
    
    def calculate_property_positions(self, component_pos: Point) -> Dict[str, Point]:
        """Calculate standard property positions relative to component."""
        return {
            'Reference': Point(component_pos.x, component_pos.y + 3.81),
            'Value': Point(component_pos.x, component_pos.y - 3.81),
            'Footprint': Point(component_pos.x, component_pos.y - 7.62),
            'Datasheet': Point(component_pos.x, component_pos.y - 11.43),
            'Manufacturer': Point(component_pos.x, component_pos.y - 15.24),
            'MPN': Point(component_pos.x, component_pos.y - 19.05),
            'Description': Point(component_pos.x, component_pos.y - 22.86)
        }


class SExpressionFormatter:
    """Utilities for formatting S-expression syntax."""
    
    @staticmethod
    def escape_string(value: str) -> str:
        """Escape special characters in string values."""
        if not value:
            return '""'
        
        # Escape quotes and backslashes
        escaped = value.replace('\\', '\\\\').replace('"', '\\"')
        
        # Quote if contains spaces or special characters
        if ' ' in escaped or any(c in escaped for c in '()[]{}'):
            return f'"{escaped}"'
        
        return escaped
    
    @staticmethod
    def format_coordinate(value: float) -> str:
        """Format coordinate value with appropriate precision."""
        return f"{value:.3f}".rstrip('0').rstrip('.')
    
    @staticmethod
    def format_property(prop: Property) -> str:
        """Format a property as S-expression."""
        effects = f'(effects (font (size {prop.size} {prop.size})){"" if not prop.hide else " hide"})'
        return f'''(property {SExpressionFormatter.escape_string(prop.name)} {SExpressionFormatter.escape_string(prop.value)} (at {SExpressionFormatter.format_coordinate(prop.position.x)} {SExpressionFormatter.format_coordinate(prop.position.y)} {prop.position.rotation})
      {effects}
    )'''
    
    @staticmethod
    def format_pin(pin: Pin) -> str:
        """Format a pin as S-expression."""
        return f'''(pin {pin.direction} {pin.shape} (at {SExpressionFormatter.format_coordinate(pin.position.x)} {SExpressionFormatter.format_coordinate(pin.position.y)} {pin.position.rotation}) (length {SExpressionFormatter.format_coordinate(pin.length)})
      (name {SExpressionFormatter.escape_string(pin.name)} (effects (font (size 1.27 1.27))))
      (number {SExpressionFormatter.escape_string(pin.number)} (effects (font (size 1.27 1.27))))
    )'''


class ComponentTemplates:
    """Templates for common component types."""
    
    @staticmethod
    def get_resistor_symbol() -> Dict[str, Any]:
        """Get resistor symbol definition."""
        return {
            'lib_id': 'Device:R',
            'pins': [
                Pin('1', '~', Point(-2.54, 0)),
                Pin('2', '~', Point(2.54, 0))
            ],
            'graphics': [
                {
                    'type': 'rectangle',
                    'start': Point(-2.032, -0.762),
                    'end': Point(2.032, 0.762),
                    'stroke': {'width': 0.254, 'type': 'default'},
                    'fill': {'type': 'none'}
                }
            ],
            'properties': ['Reference', 'Value', 'Footprint', 'Datasheet']
        }
    
    @staticmethod
    def get_capacitor_symbol() -> Dict[str, Any]:
        """Get capacitor symbol definition."""
        return {
            'lib_id': 'Device:C',
            'pins': [
                Pin('1', '~', Point(-2.54, 0)),
                Pin('2', '~', Point(2.54, 0))
            ],
            'graphics': [
                {
                    'type': 'polyline',
                    'points': [Point(-2.032, -2.032), Point(-2.032, 2.032)],
                    'stroke': {'width': 0.508, 'type': 'default'}
                },
                {
                    'type': 'polyline', 
                    'points': [Point(-1.524, -2.032), Point(-1.524, 2.032)],
                    'stroke': {'width': 0.508, 'type': 'default'}
                }
            ],
            'properties': ['Reference', 'Value', 'Footprint', 'Datasheet']
        }
    
    @staticmethod
    def get_inductor_symbol() -> Dict[str, Any]:
        """Get inductor symbol definition."""
        return {
            'lib_id': 'Device:L',
            'pins': [
                Pin('1', '1', Point(-3.81, 0)),
                Pin('2', '2', Point(3.81, 0))
            ],
            'graphics': [
                {
                    'type': 'arc',
                    'center': Point(-1.27, 0),
                    'radius': 1.27,
                    'start_angle': 0,
                    'end_angle': 180,
                    'stroke': {'width': 0.254, 'type': 'default'}
                },
                {
                    'type': 'arc',
                    'center': Point(1.27, 0),
                    'radius': 1.27,
                    'start_angle': 0,
                    'end_angle': 180,
                    'stroke': {'width': 0.254, 'type': 'default'}
                }
            ],
            'properties': ['Reference', 'Value', 'Footprint', 'Datasheet']
        }
    
    @staticmethod
    def get_diode_symbol() -> Dict[str, Any]:
        """Get diode symbol definition."""
        return {
            'lib_id': 'Device:D',
            'pins': [
                Pin('1', 'K', Point(-3.81, 0)),
                Pin('2', 'A', Point(3.81, 0))
            ],
            'graphics': [
                {
                    'type': 'polyline',
                    'points': [Point(-1.27, -1.27), Point(-1.27, 1.27), Point(1.27, 0), Point(-1.27, -1.27)],
                    'stroke': {'width': 0.254, 'type': 'default'},
                    'fill': {'type': 'none'}
                },
                {
                    'type': 'polyline',
                    'points': [Point(1.27, -1.27), Point(1.27, 1.27)],
                    'stroke': {'width': 0.254, 'type': 'default'}
                }
            ],
            'properties': ['Reference', 'Value', 'Footprint', 'Datasheet']
        }
    
    @staticmethod
    def get_ic_symbol(pin_count: int = 8) -> Dict[str, Any]:
        """Get IC symbol definition with specified pin count."""
        pins = []
        
        # Calculate pin layout
        pins_per_side = pin_count // 2
        pin_spacing = 2.54
        
        # Left side pins (1 to pins_per_side)
        for i in range(pins_per_side):
            y = ((pins_per_side - 1) / 2 - i) * pin_spacing
            pins.append(Pin(str(i + 1), str(i + 1), Point(-7.62, y)))
        
        # Right side pins (pins_per_side+1 to pin_count)
        for i in range(pins_per_side):
            y = (i - (pins_per_side - 1) / 2) * pin_spacing
            pin_num = pin_count - i
            pins.append(Pin(str(pin_num), str(pin_num), Point(7.62, y), direction="output"))
        
        # Calculate rectangle size
        height = max(pins_per_side * pin_spacing, 5.08)
        
        return {
            'lib_id': f'Package_DIP:DIP-{pin_count}_W7.62mm',
            'pins': pins,
            'graphics': [
                {
                    'type': 'rectangle',
                    'start': Point(-6.35, -height/2),
                    'end': Point(6.35, height/2),
                    'stroke': {'width': 0.254, 'type': 'default'},
                    'fill': {'type': 'background'}
                }
            ],
            'properties': ['Reference', 'Value', 'Footprint', 'Datasheet']
        }
    
    @staticmethod
    def get_connector_symbol(pin_count: int = 2) -> Dict[str, Any]:
        """Get connector symbol definition."""
        pins = []
        pin_spacing = 2.54
        
        # Vertical pin layout
        for i in range(pin_count):
            y = ((pin_count - 1) / 2 - i) * pin_spacing
            pins.append(Pin(str(i + 1), str(i + 1), Point(-2.54, y)))
        
        # Calculate rectangle size
        height = max(pin_count * pin_spacing, 2.54)
        
        return {
            'lib_id': f'Connector_Generic:Conn_01x{pin_count:02d}',
            'pins': pins,
            'graphics': [
                {
                    'type': 'rectangle',
                    'start': Point(-1.27, -height/2),
                    'end': Point(1.27, height/2),
                    'stroke': {'width': 0.254, 'type': 'default'},
                    'fill': {'type': 'background'}
                }
            ],
            'properties': ['Reference', 'Value', 'Footprint', 'Datasheet']
        }


class SchematicTemplates:
    """Templates for complete schematic file structure."""
    
    @staticmethod
    def get_file_header(version: int = 20230819, generator: str = "BOM Converter") -> str:
        """Get schematic file header."""
        return f'''(kicad_sch (version {version}) (generator "{generator}")

  (uuid {KiCadUUID.generate()})

'''
    
    @staticmethod
    def get_paper_section(paper_size: str = "A4") -> str:
        """Get paper size section."""
        return f'  (paper "{paper_size}")\n\n'
    
    @staticmethod
    def get_lib_symbols_section() -> str:
        """Get empty lib_symbols section."""
        return '''  (lib_symbols
  )

'''
    
    @staticmethod
    def get_title_block(title: str = "Generated Schematic", 
                       company: str = "", 
                       revision: str = "1",
                       date: str = None) -> str:
        """Get title block section."""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        return f'''  (title_block
    (title "{SExpressionFormatter.escape_string(title)}")
    (date "{date}")
    (rev "{SExpressionFormatter.escape_string(revision)}")
    (company "{SExpressionFormatter.escape_string(company)}")
  )

'''
    
    @staticmethod
    def get_sheet_instances() -> str:
        """Get sheet instances section."""
        return '''  (sheet_instances
    (path "/" (page "1"))
  )
)
'''
    
    @staticmethod
    def format_symbol_instance(reference: str, lib_id: str, position: Point, 
                             properties: List[Property], uuid_str: str = None) -> str:
        """Format a symbol instance."""
        if uuid_str is None:
            uuid_str = KiCadUUID.generate()
        
        props_str = '\n'.join(f'    {SExpressionFormatter.format_property(prop)}' for prop in properties)
        
        return f'''  (symbol (lib_id "{lib_id}") (at {SExpressionFormatter.format_coordinate(position.x)} {SExpressionFormatter.format_coordinate(position.y)} {position.rotation})
    (in_bom yes) (on_board yes) (dnp no)
    (uuid {uuid_str})
{props_str}
    (instances
      (project "BOM_Generated"
        (path "/00000000-0000-0000-0000-000000000000"
          (reference "{reference}") (unit 1)
        )
      )
    )
  )

'''


class SExpressionValidator:
    """Utilities for validating S-expression syntax."""
    
    @staticmethod
    def validate_syntax(content: str) -> Tuple[bool, List[str]]:
        """Validate S-expression syntax."""
        errors = []
        
        # Check parentheses balance
        open_count = content.count('(')
        close_count = content.count(')')
        
        if open_count != close_count:
            errors.append(f"Unbalanced parentheses: {open_count} open, {close_count} close")
        
        # Check for unclosed strings
        in_string = False
        escaped = False
        
        for i, char in enumerate(content):
            if escaped:
                escaped = False
                continue
            
            if char == '\\':
                escaped = True
            elif char == '"':
                in_string = not in_string
        
        if in_string:
            errors.append("Unclosed string literal")
        
        # Check for required sections
        required_sections = ['kicad_sch', 'version', 'generator', 'uuid', 'paper']
        for section in required_sections:
            if section not in content:
                errors.append(f"Missing required section: {section}")
        
        return len(errors) == 0, errors
    
    @staticmethod
    def validate_uuid_references(content: str) -> Tuple[bool, List[str]]:
        """Validate UUID references in the schematic."""
        errors = []
        
        # Extract all UUIDs
        uuid_pattern = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
        uuids = re.findall(uuid_pattern, content, re.IGNORECASE)
        
        # Check for duplicate UUIDs
        unique_uuids = set(uuids)
        if len(unique_uuids) != len(uuids):
            duplicates = [uuid for uuid in unique_uuids if uuids.count(uuid) > 1]
            errors.append(f"Duplicate UUIDs found: {duplicates}")
        
        # Validate UUID format
        for uuid_str in unique_uuids:
            if not KiCadUUID.validate(uuid_str):
                errors.append(f"Invalid UUID format: {uuid_str}")
        
        return len(errors) == 0, errors
    
    @staticmethod
    def validate_references(content: str) -> Tuple[bool, List[str]]:
        """Validate component references."""
        errors = []
        
        # Extract all references
        ref_pattern = r'\(reference "([^"]+)"\)'
        references = re.findall(ref_pattern, content)
        
        # Check for duplicate references
        unique_refs = set(references)
        if len(unique_refs) != len(references):
            duplicates = [ref for ref in unique_refs if references.count(ref) > 1]
            errors.append(f"Duplicate references found: {duplicates}")
        
        # Validate reference format
        ref_format_pattern = r'^[A-Z]+\d+$'
        for ref in unique_refs:
            if not re.match(ref_format_pattern, ref):
                errors.append(f"Invalid reference format: {ref}")
        
        return len(errors) == 0, errors


class LibraryTableGenerator:
    """Generate symbol library table files."""
    
    @staticmethod
    def generate_lib_table() -> str:
        """Generate a basic symbol library table."""
        return '''(sym_lib_table
  (version 7)
  (lib (name "Device")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Device.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Connector_Generic")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Connector_Generic.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_DIP")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_DIP.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_QFP")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_QFP.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Amplifier_Operational")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Amplifier_Operational.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Logic_74xx")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Logic_74xx.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "MCU_Microchip_ATmega")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/MCU_Microchip_ATmega.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Interface_USB")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Interface_USB.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Regulator_Linear")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Regulator_Linear.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Timer")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Timer.kicad_sym")(options "")(descr "A KiCad symbol library"))
)
'''

    @staticmethod
    def add_custom_library(lib_table: str, name: str, path: str, description: str = "") -> str:
        """Add a custom library to the library table."""
        if not description:
            description = f"Custom {name} symbol library"
        
        new_entry = f'  (lib (name "{name}")(type "KiCad")(uri "{path}")(options "")(descr "{description}"))\n'
        
        # Insert before the closing parenthesis
        insert_pos = lib_table.rfind(')')
        return lib_table[:insert_pos] + new_entry + lib_table[insert_pos:]


class KiCadTemplates:
    """Unified interface for all KiCad template operations"""
    
    def __init__(self):
        self.calculator = CoordinateCalculator()
        self.formatter = SExpressionFormatter()
        self.components = ComponentTemplates()
        self.schematic = SchematicTemplates()
        self.lib_gen = LibraryTableGenerator()
    
    def generate_file_header(self, title: str = "Generated Schematic", 
                           company: str = "", 
                           revision: str = "1",
                           date: str = "") -> str:
        """Generate KiCad schematic file header"""
        if not date:
            date = datetime.now().strftime("%Y-%m-%d")
        
        main_uuid = str(uuid.uuid4())
        
        return f'''(kicad_sch (version 20230121) (generator "PCB Agent")

  (uuid "{main_uuid}")

  (paper "A4")

  (lib_symbols
  )

  (title_block
    (title "{title}")
    (date "{date}")
    (rev "{revision}")
    (company "{company}")
  )

  (sheet_instances
    (path "/" (page "1"))
  )

'''
    
    def get_component_mapping(self, reference: str) -> Tuple[str, str]:
        """Get library and symbol name for a component reference"""
        ref_upper = reference.upper()
        
        # Extract component type prefix
        import re
        match = re.match(r'^([A-Z]+)', ref_upper)
        if not match:
            return "Device", "R"  # Default fallback
        
        prefix = match.group(1)
        
        mapping = {
            'R': ('Device', 'R'),
            'C': ('Device', 'C'), 
            'L': ('Device', 'L'),
            'D': ('Device', 'D'),
            'LED': ('Device', 'LED'),
            'Q': ('Device', 'Q_NPN_BCE'),
            'U': ('MCU_Module', 'Arduino_UNO_R3'),
            'IC': ('MCU_Module', 'Arduino_UNO_R3'),
            'J': ('Connector', 'Conn_01x02_Pin'),
            'P': ('Connector', 'Conn_01x02_Pin'),
            'SW': ('Switch', 'SW_Push'),
            'S': ('Switch', 'SW_Push'),
            'K': ('Relay', 'Relay_SPDT'),
            'T': ('Device', 'Transformer_1P_1S'),
            'F': ('Device', 'Fuse'),
            'Y': ('Device', 'Crystal'),
            'X': ('Device', 'Crystal'),
            'TP': ('Connector', 'TestPoint'),
            'JP': ('Connector', 'Jumper_2_Open')
        }
        
        return mapping.get(prefix, ('Device', 'R'))
    
    def calculate_grid_positions(self, num_components: int,
                               start_x: float = 50.8,
                               start_y: float = 50.8,
                               spacing_x: float = 25.4,
                               spacing_y: float = 25.4,
                               components_per_row: int = 4) -> List[Tuple[float, float]]:
        """Calculate grid positions for components"""
        positions = []
        
        for i in range(num_components):
            row = i // components_per_row
            col = i % components_per_row
            
            x = start_x + (col * spacing_x)
            y = start_y + (row * spacing_y)
            
            positions.append((x, y))
        
        return positions
    
    def generate_component_instance(self, lib_id: str,
                                  reference: str,
                                  value: str,
                                  footprint: str,
                                  x: float,
                                  y: float,
                                  properties: Optional[ComponentProperties] = None) -> str:
        """Generate a component instance with proper positioning and properties"""
        
        # Generate UUIDs for the component
        main_uuid = str(uuid.uuid4())
        pin1_uuid = str(uuid.uuid4())
        pin2_uuid = str(uuid.uuid4())
        
        # Calculate property positions relative to component position
        ref_x = x - 2.54
        ref_y = y + 2.54
        val_x = x - 2.54
        val_y = y - 2.54
        fp_x = x
        fp_y = y
        
        # Build property lines
        property_lines = []
        
        # Standard properties
        property_lines.append(f'    (property "Reference" "{reference}"')
        property_lines.append(f'      (at {ref_x:.4f} {ref_y:.4f} 0)')
        property_lines.append('      (effects (font (size 1.27 1.27)))')
        property_lines.append('    )')
        
        property_lines.append(f'    (property "Value" "{value}"')
        property_lines.append(f'      (at {val_x:.4f} {val_y:.4f} 0)')
        property_lines.append('      (effects (font (size 1.27 1.27)))')
        property_lines.append('    )')
        
        property_lines.append(f'    (property "Footprint" "{footprint}"')
        property_lines.append(f'      (at {fp_x:.4f} {fp_y:.4f} 0)')
        property_lines.append('      (effects (font (size 1.27 1.27)) hide)')
        property_lines.append('    )')
        
        # Add optional properties if provided
        if properties:
            if properties.datasheet:
                property_lines.append(f'    (property "Datasheet" "{properties.datasheet}"')
                property_lines.append(f'      (at {x:.4f} {y:.4f} 0)')
                property_lines.append('      (effects (font (size 1.27 1.27)) hide)')
                property_lines.append('    )')
            
            if properties.description:
                property_lines.append(f'    (property "Description" "{properties.description}"')
                property_lines.append(f'      (at {x:.4f} {y:.4f} 0)')
                property_lines.append('      (effects (font (size 1.27 1.27)) hide)')
                property_lines.append('    )')
            
            if properties.manufacturer:
                property_lines.append(f'    (property "Manufacturer" "{properties.manufacturer}"')
                property_lines.append(f'      (at {x:.4f} {y:.4f} 0)')
                property_lines.append('      (effects (font (size 1.27 1.27)) hide)')
                property_lines.append('    )')
            
            if properties.part_number:
                property_lines.append(f'    (property "PartNumber" "{properties.part_number}"')
                property_lines.append(f'      (at {x:.4f} {y:.4f} 0)')
                property_lines.append('      (effects (font (size 1.27 1.27)) hide)')
                property_lines.append('    )')
        else:
            # Default datasheet
            property_lines.append('    (property "Datasheet" "~"')
            property_lines.append(f'      (at {x:.4f} {y:.4f} 0)')
            property_lines.append('      (effects (font (size 1.27 1.27)) hide)')
            property_lines.append('    )')

        properties_str = '\n'.join(property_lines)
        
        # Generate the project path UUID
        project_uuid = str(uuid.uuid4())
        
        return f'''  (symbol (lib_id "{lib_id}") (at {x:.4f} {y:.4f} 0) (unit 1)
    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "{main_uuid}")
{properties_str}
    (pin "1" (uuid "{pin1_uuid}"))
    (pin "2" (uuid "{pin2_uuid}"))
    (instances
      (project "generated_schematic"
        (path "/{project_uuid}"
          (reference "{reference}") (unit 1)
        )
      )
    )
  )'''
    
    def generate_symbol_lib_table(self, used_libraries: List[str]) -> str:
        """Generate symbol library table for the libraries used"""
        lib_entries = []
        
        for lib in sorted(set(used_libraries)):
            lib_entries.append(f'  (lib (name "{lib}") (type "KiCad") (uri "${{KICAD7_SYMBOL_DIR}}/{lib}.kicad_sym") (options "") (descr ""))')
        
        entries_str = '\n'.join(lib_entries)
        
        return f'''(sym_lib_table
{entries_str}
)'''
    
    def sanitize_for_kicad(self, text: str) -> str:
        """Sanitize text for KiCad S-expression format"""
        if not text:
            return ""
        
        # Replace quotes and control characters
        import re
        text = re.sub(r'["\\\n\r\t]', ' ', text)
        
        # Replace Unicode characters with ASCII equivalents
        replacements = {
            'Ω': 'ohm', 'μ': 'u', 'µ': 'u', '°': 'deg', 
            '±': '+/-', '®': '(R)', '™': '(TM)', '©': '(C)'
        }
        for unicode_char, ascii_replacement in replacements.items():
            text = text.replace(unicode_char, ascii_replacement)
        
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def validate_reference(self, reference: str) -> str:
        """Validate and fix reference designator"""
        if not reference:
            return "U1"
        
        import re
        
        # Remove invalid characters
        ref = re.sub(r'[^A-Za-z0-9_]', '', reference.strip().upper())
        
        # Ensure proper format (letters followed by numbers)
        if not re.match(r'^[A-Z]+\d+$', ref):
            # Extract letters and numbers
            letters = re.findall(r'^[A-Z]+', ref)
            numbers = re.findall(r'\d+', ref)
            
            if letters and numbers:
                ref = letters[0] + numbers[0]
            else:
                ref = "U1"  # Fallback
        
        return ref