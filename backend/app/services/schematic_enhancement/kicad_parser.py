"""
KiCad S-Expression Parser and Modifier

Parses and modifies KiCad schematic files safely while preserving formatting,
metadata, and existing component positioning.
"""

import re
import logging
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)

class SchematicSection(Enum):
    """KiCad schematic sections"""
    HEADER = "header"
    LIB_SYMBOLS = "lib_symbols"
    SHEET_INSTANCES = "sheet_instances"
    SYMBOLS = "symbols"
    LABELS = "labels"
    WIRES = "wires"
    JUNCTIONS = "junctions"
    GRAPHICS = "graphics"

@dataclass
class Position:
    """2D position with rotation"""
    x: float
    y: float
    rotation: float = 0.0

@dataclass
class Component:
    """Parsed component from schematic"""
    reference: str
    lib_id: str
    position: Position
    properties: Dict[str, str] = field(default_factory=dict)
    pins: Dict[str, Position] = field(default_factory=dict)
    uuid: str = ""

@dataclass
class NetLabel:
    """Net label in schematic"""
    name: str
    position: Position
    uuid: str = ""

@dataclass
class Wire:
    """Wire connection between points"""
    start: Position
    end: Position
    uuid: str = ""

@dataclass
class ParsedSchematic:
    """Parsed KiCad schematic representation"""
    # Raw S-expression content sections
    raw_sections: Dict[str, str] = field(default_factory=dict)
    
    # Parsed components and connectivity
    components: Dict[str, Component] = field(default_factory=dict)
    net_labels: Dict[str, List[NetLabel]] = field(default_factory=dict)
    wires: List[Wire] = field(default_factory=list)
    
    # Metadata
    title: str = ""
    revision: str = "1.0"
    company: str = ""
    date: str = ""
    
    # Layout bounds for wire routing
    bounds: Dict[str, float] = field(default_factory=dict)

class KiCadParser:
    """
    KiCad S-expression parser and modifier for schematic enhancement
    """
    
    def __init__(self):
        # Regex patterns for parsing
        self.component_pattern = re.compile(
            r'\(symbol \(lib_id "([^"]+)"\) \(at ([0-9.-]+) ([0-9.-]+) ([0-9.-]*)\)(.*?)\(property "Reference" "([^"]+)"\)',
            re.DOTALL
        )
        
        self.label_pattern = re.compile(
            r'\(label "([^"]+)" \(at ([0-9.-]+) ([0-9.-]+) ([0-9.-]*)\)',
            re.DOTALL
        )
        
        self.wire_pattern = re.compile(
            r'\(wire \(pts \(xy ([0-9.-]+) ([0-9.-]+)\) \(xy ([0-9.-]+) ([0-9.-]+)\)\)',
            re.DOTALL
        )
        
        # UUID pattern for preserving existing UUIDs
        self.uuid_pattern = re.compile(r'\(uuid ([a-f0-9-]+)\)')
        
    def parse(self, kicad_content: str) -> ParsedSchematic:
        """
        Parse KiCad schematic S-expression content
        
        Args:
            kicad_content: Raw KiCad .kicad_sch file content
            
        Returns:
            ParsedSchematic object with all elements parsed
        """
        logger.info("Parsing KiCad schematic content")
        
        schematic = ParsedSchematic()
        
        try:
            # Extract major sections
            self._extract_sections(kicad_content, schematic)
            
            # Parse components
            self._parse_components(kicad_content, schematic)
            
            # Parse existing net labels
            self._parse_net_labels(kicad_content, schematic)
            
            # Parse existing wires
            self._parse_wires(kicad_content, schematic)
            
            # Extract metadata
            self._parse_metadata(kicad_content, schematic)
            
            # Calculate layout bounds
            self._calculate_bounds(schematic)
            
            logger.info(f"Successfully parsed schematic with {len(schematic.components)} components")
            
        except Exception as e:
            logger.error(f"Error parsing KiCad schematic: {e}")
            raise
            
        return schematic
    
    def _extract_sections(self, content: str, schematic: ParsedSchematic):
        """Extract major S-expression sections"""
        # Extract lib_symbols section
        lib_symbols_match = re.search(r'(\(lib_symbols.*?\n\)\n)', content, re.DOTALL)
        if lib_symbols_match:
            schematic.raw_sections[SchematicSection.LIB_SYMBOLS.value] = lib_symbols_match.group(1)
            
        # Extract sheet_instances section
        sheet_match = re.search(r'(\(sheet_instances.*?\n\)\n)', content, re.DOTALL)
        if sheet_match:
            schematic.raw_sections[SchematicSection.SHEET_INSTANCES.value] = sheet_match.group(1)
    
    def _parse_components(self, content: str, schematic: ParsedSchematic):
        """Parse component symbols and their positions"""
        for match in self.component_pattern.finditer(content):
            lib_id = match.group(1)
            x = float(match.group(2))
            y = float(match.group(3))
            rotation = float(match.group(4)) if match.group(4) else 0.0
            reference = match.group(6)
            
            # Extract UUID if present
            uuid_match = self.uuid_pattern.search(match.group(0))
            uuid = uuid_match.group(1) if uuid_match else ""
            
            component = Component(
                reference=reference,
                lib_id=lib_id,
                position=Position(x, y, rotation),
                uuid=uuid
            )
            
            # Extract properties
            self._extract_component_properties(match.group(0), component)
            
            schematic.components[reference] = component
            
        logger.debug(f"Parsed {len(schematic.components)} components")
    
    def _parse_net_labels(self, content: str, schematic: ParsedSchematic):
        """Parse existing net labels"""
        for match in self.label_pattern.finditer(content):
            name = match.group(1)
            x = float(match.group(2))
            y = float(match.group(3))
            rotation = float(match.group(4)) if match.group(4) else 0.0
            
            # Extract UUID if present
            uuid_match = self.uuid_pattern.search(match.group(0))
            uuid = uuid_match.group(1) if uuid_match else ""
            
            label = NetLabel(
                name=name,
                position=Position(x, y, rotation),
                uuid=uuid
            )
            
            if name not in schematic.net_labels:
                schematic.net_labels[name] = []
            schematic.net_labels[name].append(label)
    
    def _parse_wires(self, content: str, schematic: ParsedSchematic):
        """Parse existing wire connections"""
        for match in self.wire_pattern.finditer(content):
            start_x = float(match.group(1))
            start_y = float(match.group(2))
            end_x = float(match.group(3))
            end_y = float(match.group(4))
            
            # Extract UUID if present
            uuid_match = self.uuid_pattern.search(match.group(0))
            uuid = uuid_match.group(1) if uuid_match else ""
            
            wire = Wire(
                start=Position(start_x, start_y),
                end=Position(end_x, end_y),
                uuid=uuid
            )
            
            schematic.wires.append(wire)
    
    def _extract_component_properties(self, component_text: str, component: Component):
        """Extract component properties like value, footprint, etc."""
        property_pattern = re.compile(r'\(property "([^"]+)" "([^"]+)"\)')
        
        for prop_match in property_pattern.finditer(component_text):
            prop_name = prop_match.group(1)
            prop_value = prop_match.group(2)
            component.properties[prop_name] = prop_value
    
    def _parse_metadata(self, content: str, schematic: ParsedSchematic):
        """Extract schematic metadata"""
        # Extract title sheet information
        title_match = re.search(r'\(title "([^"]+)"\)', content)
        if title_match:
            schematic.title = title_match.group(1)
            
        # Extract revision
        rev_match = re.search(r'\(rev "([^"]+)"\)', content)
        if rev_match:
            schematic.revision = rev_match.group(1)
            
        # Extract company
        company_match = re.search(r'\(company "([^"]+)"\)', content)
        if company_match:
            schematic.company = company_match.group(1)
            
        # Extract date
        date_match = re.search(r'\(date "([^"]+)"\)', content)
        if date_match:
            schematic.date = date_match.group(1)
    
    def _calculate_bounds(self, schematic: ParsedSchematic):
        """Calculate layout boundaries for intelligent wire routing"""
        if not schematic.components:
            return
            
        positions = [comp.position for comp in schematic.components.values()]
        
        x_coords = [pos.x for pos in positions]
        y_coords = [pos.y for pos in positions]
        
        schematic.bounds = {
            'min_x': min(x_coords) - 50,  # Add margin
            'max_x': max(x_coords) + 50,
            'min_y': min(y_coords) - 50,
            'max_y': max(y_coords) + 50,
            'width': max(x_coords) - min(x_coords) + 100,
            'height': max(y_coords) - min(y_coords) + 100
        }
    
    def add_net_label(self, schematic: ParsedSchematic, name: str, position: Position) -> str:
        """
        Add a new net label to the schematic
        
        Returns:
            S-expression string for the new net label
        """
        import uuid
        label_uuid = str(uuid.uuid4())
        
        # Create net label S-expression
        label_sexp = f'''    (label "{name}" (at {position.x} {position.y} {position.rotation}) 
      (effects (font (size 1.27 1.27)) (justify left bottom))
      (uuid {label_uuid})
    )'''
        
        # Add to schematic object
        label = NetLabel(name=name, position=position, uuid=label_uuid)
        if name not in schematic.net_labels:
            schematic.net_labels[name] = []
        schematic.net_labels[name].append(label)
        
        return label_sexp
    
    def add_wire(self, schematic: ParsedSchematic, start: Position, end: Position) -> str:
        """
        Add a wire connection between two points
        
        Returns:
            S-expression string for the new wire
        """
        import uuid
        wire_uuid = str(uuid.uuid4())
        
        # Create wire S-expression
        wire_sexp = f'''    (wire (pts (xy {start.x} {start.y}) (xy {end.x} {end.y}))
      (stroke (width 0) (type default))
      (uuid {wire_uuid})
    )'''
        
        # Add to schematic object
        wire = Wire(start=start, end=end, uuid=wire_uuid)
        schematic.wires.append(wire)
        
        return wire_sexp
    
    def to_kicad_format(self, schematic: ParsedSchematic, enhanced_elements: List[str] = None) -> str:
        """
        Convert parsed schematic back to KiCad S-expression format
        
        Args:
            schematic: ParsedSchematic object
            enhanced_elements: List of additional S-expression elements to insert
            
        Returns:
            Complete KiCad .kicad_sch file content
        """
        logger.info("Converting schematic to KiCad format")
        
        # Start with base schematic structure
        kicad_content = f'''(kicad_sch (version 20230121) (generator pcb_agent)

  (general
    (thickness 1.6)
  )

  (paper "A4")

  (title_block
    (title "{schematic.title}")
    (date "{schematic.date}")
    (rev "{schematic.revision}")
    (company "{schematic.company}")
  )

'''
        
        # Add lib_symbols if present
        if SchematicSection.LIB_SYMBOLS.value in schematic.raw_sections:
            kicad_content += schematic.raw_sections[SchematicSection.LIB_SYMBOLS.value] + "\n"
            
        # Add sheet_instances if present
        if SchematicSection.SHEET_INSTANCES.value in schematic.raw_sections:
            kicad_content += schematic.raw_sections[SchematicSection.SHEET_INSTANCES.value] + "\n"
        
        # Add enhanced elements (new net labels and wires)
        if enhanced_elements:
            for element in enhanced_elements:
                kicad_content += element + "\n"
        
        # Close the schematic
        kicad_content += ")\n"
        
        return kicad_content
    
    def find_component_pin_position(self, component: Component, pin_id: str) -> Optional[Position]:
        """
        Find the position of a specific pin on a component
        
        For now, returns component position with offset based on common pin layouts.
        In a full implementation, this would parse the component symbol definition.
        """
        # Simple pin position estimation based on component type
        base_pos = component.position
        
        # Common pin offsets for standard components
        pin_offsets = {
            '1': Position(0, -5),   # Pin 1 typically top or left
            '2': Position(0, 5),    # Pin 2 typically bottom or right
            'anode': Position(-5, 0),   # LED anode typically left
            'cathode': Position(5, 0),  # LED cathode typically right
            'VCC': Position(0, -10),    # Power pins typically top
            'GND': Position(0, 10),     # Ground pins typically bottom
        }
        
        offset = pin_offsets.get(pin_id, Position(0, 0))
        
        return Position(
            base_pos.x + offset.x,
            base_pos.y + offset.y,
            base_pos.rotation
        )