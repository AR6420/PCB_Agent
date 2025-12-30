"""
KiCad S-expression Generator with Library Integration

This service generates valid KiCad .kicad_sch files from BOM data using official KiCad libraries.
Features: Official symbol definitions, complete graphics, proper footprint references, 
integrated library symbols with actual KiCad data.
"""

import logging
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import re
import sys
from pathlib import Path

# Add the backend directory to Python path for imports
backend_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_dir))

try:
    from app.utils.component_mapper import ComponentMapper, ComponentType
except ImportError:
    # Fallback for when running standalone
    ComponentMapper = None
    ComponentType = None

try:
    from app.services.kicad_library_manager import KiCadLibraryManager
    from app.services.component_matcher import ComponentMatcher
    from app.services.library_search import LibrarySearchEngine
    from app.models.kicad_library import Symbol, Footprint, ComponentCategory
except ImportError:
    # Fallback for when library integration is not available
    KiCadLibraryManager = None
    ComponentMatcher = None
    LibrarySearchEngine = None
    Symbol = None
    Footprint = None
    ComponentCategory = None

logger = logging.getLogger(__name__)


@dataclass
class ComponentData:
    """Essential component data for S-expression generation"""
    reference: str
    value: str
    footprint: str
    description: str = ""
    datasheet: str = ""
    manufacturer: str = ""
    part_number: str = ""


@dataclass
class SchematicSettings:
    """Configuration for schematic generation"""
    title: str = "Generated Schematic"
    company: str = ""
    revision: str = "1"
    date: str = ""
    paper_size: str = "A4"
    grid_spacing: float = 2.54  # mm (will be converted to 0.1mm units)
    component_spacing: float = 12.7  # mm (will be converted to 0.1mm units)
    start_x: float = 25.4  # mm (will be converted to 0.1mm units)
    start_y: float = 25.4  # mm (will be converted to 0.1mm units)
    components_per_row: int = 8


class SExpressionGenerator:
    """KiCad S-expression generator with library integration"""
    
    def __init__(self, settings: Optional[SchematicSettings] = None, 
                 library_manager: Optional[KiCadLibraryManager] = None):
        self.uuid_counter = 0
        self.settings = settings or SchematicSettings()
        self.component_mapper = ComponentMapper() if ComponentMapper else None
        self.main_uuid = str(uuid.uuid4())  # Main schematic UUID
        
        # Library integration
        self.library_manager = library_manager
        self.component_matcher = ComponentMatcher(library_manager) if library_manager else None
        self.search_engine = LibrarySearchEngine(library_manager) if library_manager else None
        
        # Cache for library symbols to avoid duplicates
        self.used_symbols = {}
        self.symbol_definitions = {}
        self.footprint_mappings = {}
        
    def mm_to_kicad_units(self, mm_value: float) -> float:
        """Convert millimeters to KiCad internal units (0.1mm grid)"""
        # KiCad uses 0.1mm as its base unit internally
        # Round to nearest 0.1mm to ensure grid alignment
        return round(mm_value * 10) / 10
    
    def format_coordinate(self, coord: float) -> str:
        """Format coordinate for KiCad S-expression (no decimal places for grid-aligned values)"""
        kicad_coord = self.mm_to_kicad_units(coord)
        if kicad_coord == int(kicad_coord):
            return str(int(kicad_coord))
        else:
            return f"{kicad_coord:.1f}"
    
    def generate_property_sexp(self, prop_name: str, prop_value: str, x: float, y: float, 
                              rotation: int = 0, visible: bool = True, justify: str = "left") -> str:
        """Generate a properly formatted property S-expression"""
        x_str = self.format_coordinate(x)
        y_str = self.format_coordinate(y)
        
        # Determine visibility and justification
        hide_text = "" if visible else " hide"
        justify_text = f" (justify {justify})" if justify != "left" else ""
        
        return f'''    (property "{prop_name}" "{prop_value}"
      (at {x_str} {y_str} {rotation})
      (effects (font (size 1.27 1.27)){justify_text}{hide_text})
    )'''
        
    def generate_uuid(self) -> str:
        """Generate a properly formatted UUID for KiCad objects"""
        self.uuid_counter += 1
        return str(uuid.uuid4())
    
    def sanitize_reference(self, ref: str) -> str:
        """Sanitize reference designator for KiCad compatibility"""
        if not ref:
            return "U1"
        
        # Remove invalid characters and ensure proper format
        ref = re.sub(r'[^A-Za-z0-9_]', '', ref.strip().upper())
        
        # Ensure it starts with letters and ends with numbers
        if not re.match(r'^[A-Z]+\d+$', ref):
            # Try to extract letters and numbers
            letters = re.findall(r'^[A-Z]+', ref)  # Must start with letters
            numbers = re.findall(r'\d+', ref)
            
            if letters and numbers:
                ref = letters[0] + numbers[0]
            else:
                ref = "U1"  # Fallback
        
        return ref
    
    def sanitize_value(self, value: str) -> str:
        """Sanitize component value for KiCad compatibility"""
        if not value:
            return "Unknown"
        
        # Remove problematic characters but keep common component notation
        value = re.sub(r'["\\\n\r\t]', '', value.strip())
        
        # Replace common Unicode characters with ASCII equivalents
        replacements = {
            'Ω': 'ohm', 'μ': 'u', 'µ': 'u', '°': 'deg', 
            '±': '+/-', '®': '(R)', '™': '(TM)', '©': '(C)'
        }
        for unicode_char, ascii_replacement in replacements.items():
            value = value.replace(unicode_char, ascii_replacement)
        
        return value or "Unknown"
    
    def sanitize_text_field(self, text: str) -> str:
        """Sanitize text fields (description, manufacturer, etc.) for KiCad compatibility"""
        if not text:
            return ""
        
        # Remove problematic characters
        text = re.sub(r'["\\\n\r\t]', ' ', text.strip())
        
        # Replace common Unicode characters with ASCII equivalents
        replacements = {
            'Ω': 'ohm', 'μ': 'u', 'µ': 'u', '°': 'deg', 
            '±': '+/-', '®': '(R)', '™': '(TM)', '©': '(C)'
        }
        for unicode_char, ascii_replacement in replacements.items():
            text = text.replace(unicode_char, ascii_replacement)
        
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def sanitize_footprint(self, footprint: str) -> str:
        """Sanitize footprint name for KiCad compatibility"""
        if not footprint:
            return "Package_TO_SOT_THT:TO-92_Inline"
        
        # Basic sanitization - remove quotes and newlines
        footprint = re.sub(r'["\\\n\r\t]', '', footprint.strip())
        
        # If it doesn't look like a valid KiCad footprint, provide a default
        if ':' not in footprint:
            # Map common package types to KiCad footprints
            footprint_lower = footprint.lower()
            if 'sot' in footprint_lower:
                return "Package_TO_SOT_SMD:SOT-23"
            elif 'qfn' in footprint_lower:
                return "Package_DFN_QFN:QFN-16-1EP_3x3mm_P0.5mm_EP1.75x1.75mm"
            elif 'dip' in footprint_lower or 'pdip' in footprint_lower:
                return "Package_DIP:DIP-8_W7.62mm"
            elif '0805' in footprint_lower:
                return "Resistor_SMD:R_0805_2012Metric"
            elif '0603' in footprint_lower:
                return "Resistor_SMD:R_0603_1608Metric"
            elif '1206' in footprint_lower:
                return "Resistor_SMD:R_1206_3216Metric"
            else:
                return "Package_TO_SOT_THT:TO-92_Inline"
        
        return footprint
    
    def get_symbol_library(self, reference: str, value: str = "", footprint: str = "", description: str = "") -> Tuple[str, str, Optional[Symbol]]:
        """Get appropriate symbol library and symbol name for component using library integration"""
        
        # Try library integration first
        if self.component_matcher:
            match = self.component_matcher.match_component(
                component_name=value or reference,
                reference=reference,
                value=value,
                description=description,
                package=footprint
            )
            
            if match.symbol and match.confidence > 0.3:
                # Use matched symbol from library
                symbol = match.symbol
                lib_name = symbol.library_name
                symbol_name = symbol.name
                
                # Cache the symbol for later use
                symbol_id = f"{lib_name}:{symbol_name}"
                self.used_symbols[symbol_id] = symbol
                
                return lib_name, symbol_name, symbol
        
        # Fallback to component mapper
        if self.component_mapper:
            lib_name, symbol_name = self.component_mapper.get_kicad_symbol(reference, value, footprint, description)
            # Ensure valid library names
            if lib_name not in ['Device', 'Connector', 'Switch', 'Relay', 'MCU_Module', 'Regulator_Linear', 'Mechanical']:
                lib_name = 'Device'
            return lib_name, symbol_name, None
        else:
            # Fallback to simple mapping if component mapper is not available
            lib_name, symbol_name = self._get_simple_symbol_mapping(reference)
            return lib_name, symbol_name, None
    
    def _get_simple_symbol_mapping(self, reference: str) -> Tuple[str, str]:
        """Simple fallback symbol mapping"""
        ref_upper = reference.upper()
        
        simple_map = {
            'R': ('Device', 'R'),
            'C': ('Device', 'C'),
            'L': ('Device', 'L'),
            'D': ('Device', 'D'),
            'LED': ('Device', 'LED'),
            'Q': ('Device', 'Q_NPN_BCE'),
            'U': ('Device', 'U'),
            'IC': ('Device', 'U'),
            'J': ('Connector', 'Conn_01x02_Pin'),
            'SW': ('Switch', 'SW_Push'),
            'K': ('Relay', 'Relay_SPDT'),
            'T': ('Device', 'Transformer_1P_1S'),
            'F': ('Device', 'Fuse'),
            'Y': ('Device', 'Crystal'),
            'X': ('Device', 'Crystal'),
            'TP': ('Connector', 'TestPoint'),
            'JP': ('Connector', 'Jumper_2_Open'),
            'BT': ('Device', 'Battery_Cell'),
            'FB': ('Device', 'Ferrite_Bead'),
        }
        
        # Extract component type from reference
        match = re.match(r'^([A-Z]+)', ref_upper)
        if match:
            prefix = match.group(1)
            return simple_map.get(prefix, ('Device', 'R'))
        
        return ('Device', 'R')
    
    def generate_component_sexp(self, component: ComponentData, position: Tuple[float, float]) -> str:
        """Generate S-expression for a single component with library integration"""
        x, y = position
        ref = self.sanitize_reference(component.reference)
        value = self.sanitize_value(component.value)
        footprint = self.sanitize_footprint(component.footprint)
        
        # Get symbol library and name using enhanced component detection
        lib_name, symbol_name, symbol = self.get_symbol_library(
            reference=component.reference,
            value=component.value,
            footprint=component.footprint,
            description=component.description
        )
        
        # If we have a matched symbol, use its footprint reference if available
        if symbol and symbol.footprint:
            footprint = symbol.footprint
        
        # Generate UUIDs
        symbol_uuid = self.generate_uuid()
        
        # Format coordinates properly
        x_str = self.format_coordinate(x)
        y_str = self.format_coordinate(y)
        
        sexp = f'''  (symbol (lib_id "{lib_name}:{symbol_name}") (at {x_str} {y_str} 0) (unit 1)
    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "{symbol_uuid}")'''
        
        # Add core properties with proper formatting
        sexp += '\n' + self.generate_property_sexp("Reference", ref, x, y - 2.54, visible=True)
        sexp += '\n' + self.generate_property_sexp("Value", value, x, y + 2.54, visible=True)
        sexp += '\n' + self.generate_property_sexp("Footprint", footprint, x, y, visible=False)
        
        # Use symbol's datasheet if available
        datasheet = component.datasheet
        if symbol and symbol.datasheet:
            datasheet = symbol.datasheet
        sexp += '\n' + self.generate_property_sexp("Datasheet", self.sanitize_text_field(datasheet), x, y, visible=False)
        
        # Add manufacturer and part number if available
        if component.manufacturer:
            sanitized_mfg = self.sanitize_text_field(component.manufacturer)
            sexp += '\n' + self.generate_property_sexp("Manufacturer", sanitized_mfg, x, y, visible=False)
        
        if component.part_number:
            sanitized_pn = self.sanitize_text_field(component.part_number)
            sexp += '\n' + self.generate_property_sexp("PartNumber", sanitized_pn, x, y, visible=False)
        
        # Use symbol's description if available
        description = component.description
        if symbol and symbol.description:
            description = symbol.description
        if description:
            sanitized_desc = self.sanitize_text_field(description)
            sexp += '\n' + self.generate_property_sexp("Description", sanitized_desc, x, y, visible=False)
        
        # Generate pins based on component type and actual symbol
        pin_section = self._generate_component_pins(component, lib_name, symbol_name, ref, symbol)
        sexp += pin_section
        
        sexp += f'''
    (instances
      (project "generated_schematic"
        (path "/{self.main_uuid}"
          (reference "{ref}") (unit 1)
        )
      )
    )
  )'''
        
        return sexp
    
    def _generate_component_pins(self, component: ComponentData, lib_name: str, symbol_name: str, ref: str, symbol: Optional[Symbol] = None) -> str:
        """Generate pin section based on component type and actual symbol"""
        pin_section = "\n"
        
        # Use actual symbol pins if available
        if symbol and symbol.pins:
            for pin in symbol.pins:
                pin_uuid = self.generate_uuid()
                pin_section += f'    (pin "{pin.number}" (uuid "{pin_uuid}"))\n'
        else:
            # Fallback to calculated pin count
            pin_count = self._get_component_pin_count(component, lib_name, symbol_name)
            for pin_num in range(1, pin_count + 1):
                pin_uuid = self.generate_uuid()
                pin_section += f'    (pin "{pin_num}" (uuid "{pin_uuid}"))\n'
        
        return pin_section
    
    def _get_component_pin_count(self, component: ComponentData, lib_name: str, symbol_name: str) -> int:
        """Determine pin count for component"""
        ref_upper = component.reference.upper()
        
        # Use component mapper if available
        if self.component_mapper:
            comp_type = self.component_mapper.detect_component_type(
                component.reference, component.value, component.footprint, component.description
            )
            mapping = self.component_mapper.get_component_mapping(comp_type)
            pin_count = mapping.pin_count
            
            # Override for specific symbols that we know the pin count
            if symbol_name in ['STM32F103C8Tx', 'STM32F103C8T6']:
                return 48
            elif symbol_name in ['ATmega328P-AU', 'ATmega328P']:
                return 32
            elif symbol_name in ['ESP32-WROOM-32']:
                return 39
            elif symbol_name.startswith('Conn_01x'):
                # Extract pin count from connector symbol name
                match = re.search(r'Conn_01x(\d+)', symbol_name)
                if match:
                    return int(match.group(1))
            elif symbol_name.startswith('Conn_02x'):
                # Extract pin count from dual-row connector
                match = re.search(r'Conn_02x(\d+)', symbol_name)
                if match:
                    return int(match.group(1)) * 2
            
            return pin_count
        
        # Fallback simple pin counting
        if ref_upper.startswith(('R', 'C', 'L', 'D', 'LED', 'Y', 'X', 'F', 'BT')):
            return 2  # Two-terminal components
        elif ref_upper.startswith(('Q', 'REG')):
            return 3  # Three-terminal components
        elif ref_upper.startswith('U'):
            # Try to guess from footprint
            if 'LQFP-48' in component.footprint:
                return 48
            elif 'LQFP-32' in component.footprint or 'TQFP-32' in component.footprint:
                return 32
            elif 'SOIC-8' in component.footprint or 'DIP-8' in component.footprint:
                return 8
            elif 'SOT-223' in component.footprint:
                return 3
            else:
                return 8  # Default for ICs
        elif ref_upper.startswith(('J', 'P', 'CON')):
            # Try to extract from description or footprint
            desc_match = re.search(r'(\d+)[-_\s]*pin', component.description.lower())
            if desc_match:
                return int(desc_match.group(1))
            fp_match = re.search(r'(\d+)x(\d+)', component.footprint)
            if fp_match:
                return int(fp_match.group(1)) * int(fp_match.group(2))
            return 2  # Default connector
        elif ref_upper.startswith(('SW', 'S')):
            return 2  # Simple switch
        elif ref_upper.startswith('K'):
            return 5  # Relay
        else:
            return 2  # Default
    
    def calculate_component_positions(self, components: List[ComponentData], config: SchematicSettings) -> List[Tuple[float, float]]:
        """Calculate grid positions for components with dynamic grid sizing"""
        positions = []
        
        # Dynamically adjust grid based on component count
        component_count = len(components)
        
        # For small counts, use original spacing
        if component_count <= 20:
            components_per_row = config.components_per_row
            spacing = config.component_spacing
        elif component_count <= 50:
            # Medium density
            components_per_row = 10
            spacing = config.component_spacing * 0.8
        else:
            # High density for large BOMs
            components_per_row = 12
            spacing = config.component_spacing * 0.7
        
        # Convert to KiCad units and ensure grid alignment
        start_x = self.mm_to_kicad_units(config.start_x)
        start_y = self.mm_to_kicad_units(config.start_y)
        spacing = self.mm_to_kicad_units(spacing)
        
        for i, component in enumerate(components):
            row = i // components_per_row
            col = i % components_per_row
            
            x = start_x + (col * spacing)
            y = start_y + (row * spacing)
            
            positions.append((x, y))
        
        return positions
    
    def generate_paper_size_sexp(self, paper_size: str) -> str:
        """Generate paper size S-expression"""
        paper_sizes = {
            'A4': '(paper "A4")',
            'A3': '(paper "A3")',
            'A2': '(paper "A2")',
            'A1': '(paper "A1")',
            'A0': '(paper "A0")',
            'Letter': '(paper "USLetter")',
            'Legal': '(paper "USLegal")',
            'Tabloid': '(paper "A3")'  # Fallback
        }
        
        return paper_sizes.get(paper_size, '(paper "A4")')
    
    def generate_title_block_sexp(self, config: SchematicSettings) -> str:
        """Generate title block S-expression"""
        date = config.date or datetime.now().strftime("%Y-%m-%d")
        
        return f'''  (title_block
    (title "{config.title}")
    (date "{date}")
    (rev "{config.revision}")
    (company "{config.company}")
  )'''
    
    def generate_library_symbols_sexp(self, components: List[ComponentData]) -> str:
        """Generate library symbols section with actual KiCad symbol definitions"""
        used_symbols = set()
        for component in components:
            ref = self.sanitize_reference(component.reference)
            lib_name, symbol_name, symbol = self.get_symbol_library(ref, component.value, component.footprint, component.description)
            used_symbols.add((lib_name, symbol_name, symbol))
        
        lib_symbols = ""
        for lib_name, symbol_name, symbol in used_symbols:
            if symbol:
                # Use actual KiCad symbol definition
                lib_symbols += self._generate_kicad_symbol_definition(lib_name, symbol_name, symbol)
            else:
                # Fallback to basic symbol definition
                lib_symbols += self._generate_basic_symbol_definition(lib_name, symbol_name)
        
        return lib_symbols
    
    def _generate_basic_symbol_definition(self, lib_name: str, symbol_name: str) -> str:
        """Generate a basic symbol definition for the lib_symbols section"""
        symbol_id = f"{lib_name}:{symbol_name}"
        
        # Basic symbol definitions for common components
        if symbol_name == "R":
            return f'''    (symbol "{symbol_id}" (pin_numbers hide) (pin_names (offset 0))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 2.032 0 90)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "R" (at 0 0 90)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at -1.778 0 90)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "R res resistor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "Resistor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "R_0_1"
        (rectangle (start -1.016 -2.54) (end 1.016 2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "R_1_1"
        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
'''
        elif symbol_name == "C":
            return f'''    (symbol "{symbol_id}" (pin_numbers hide) (pin_names (offset 0.254))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "C" (at 0.635 2.54 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Value" "C" (at 0.635 -2.54 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Footprint" "" (at 0.9652 -3.81 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "cap capacitor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "Unpolarized capacitor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "C_0_1"
        (polyline
          (pts
            (xy -2.032 -0.762)
            (xy 2.032 -0.762)
          )
          (stroke (width 0.508) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.032 0.762)
            (xy 2.032 0.762)
          )
          (stroke (width 0.508) (type default))
          (fill (type none))
        )
      )
      (symbol "C_1_1"
        (pin passive line (at 0 3.81 270) (length 2.794)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 2.794)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
'''
        elif symbol_name == "LED":
            return f'''    (symbol "{symbol_id}" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "LED" (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "LED diode" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "Light emitting diode" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "LED_0_1"
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 0)
            (xy 1.27 0)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
            (xy -1.27 0)
            (xy 1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "LED_1_1"
        (pin passive line (at -3.81 0 0) (length 2.54)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 2.54)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
'''
        elif symbol_name == "D":
            return f'''    (symbol "{symbol_id}" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "D" (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "diode" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "Diode" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "D_0_1"
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 0)
            (xy 1.27 0)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
            (xy -1.27 0)
            (xy 1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "D_1_1"
        (pin passive line (at -3.81 0 0) (length 2.54)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 2.54)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
'''
        else:
            # Generic two-pin symbol for other components
            return f'''    (symbol "{symbol_id}" (pin_numbers hide) (pin_names (offset 0))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 0 2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "{symbol_name}" (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "{symbol_name}_0_1"
        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "{symbol_name}_1_1"
        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
'''
    
    def _generate_kicad_symbol_definition(self, lib_name: str, symbol_name: str, symbol: Symbol) -> str:
        """Generate a KiCad symbol definition using actual library data"""
        symbol_id = f"{lib_name}:{symbol_name}"
        
        # Start with basic symbol structure
        sexp = f'''    (symbol "{symbol_id}" (pin_numbers hide) (pin_names (offset 0))
      (exclude_from_sim no) (in_bom yes) (on_board yes)'''
        
        # Add symbol properties
        sexp += f'''
      (property "Reference" "{symbol.reference}" (at 0 2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "{symbol.value}" (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "{symbol.footprint or ''}" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "{symbol.datasheet or '~'}" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )'''
        
        # Add keywords and description
        if symbol.keywords:
            keywords = ' '.join(symbol.keywords[:5])  # Limit keywords
            sexp += f'''
      (property "ki_keywords" "{keywords}" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )'''
        
        if symbol.description:
            sexp += f'''
      (property "ki_description" "{symbol.description}" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )'''
        
        # Add graphics section
        sexp += f'''
      (symbol "{symbol_name}_0_1"'''
        
        # Add symbol graphics
        if symbol.graphics:
            for graphic in symbol.graphics:
                sexp += self._generate_symbol_graphic(graphic)
        else:
            # Default rectangle if no graphics
            sexp += '''
        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
        
        sexp += '''
      )'''
        
        # Add pins section
        sexp += f'''
      (symbol "{symbol_name}_1_1"'''
        
        if symbol.pins:
            for pin in symbol.pins:
                sexp += self._generate_symbol_pin(pin)
        else:
            # Default two pins
            sexp += '''
        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
        
        sexp += '''
      )
    )
'''
        
        return sexp
    
    def _generate_symbol_graphic(self, graphic) -> str:
        """Generate S-expression for symbol graphics"""
        if graphic.type == 'rectangle':
            if len(graphic.points) >= 2:
                start = graphic.points[0]
                end = graphic.points[1]
                return f'''
        (rectangle (start {start.x} {start.y}) (end {end.x} {end.y})
          (stroke (width {graphic.width}) (type default))
          (fill (type none))
        )'''
        elif graphic.type == 'polyline':
            if graphic.points:
                polyline = '''
        (polyline
          (pts'''
                for point in graphic.points:
                    polyline += f'''
            (xy {point.x} {point.y})'''
                polyline += f'''
          )
          (stroke (width {graphic.width}) (type default))
          (fill (type none))
        )'''
                return polyline
        elif graphic.type == 'circle':
            if len(graphic.points) >= 2:
                center = graphic.points[0]
                radius_point = graphic.points[1]
                radius = abs(radius_point.x - center.x)
                return f'''
        (circle (center {center.x} {center.y}) (radius {radius})
          (stroke (width {graphic.width}) (type default))
          (fill (type none))
        )'''
        
        # Default rectangle for unknown graphics
        return '''
        (rectangle (start -1.27 1.27) (end 1.27 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
    
    def _generate_symbol_pin(self, pin) -> str:
        """Generate S-expression for symbol pin"""
        # Convert pin type to KiCad format
        pin_type_map = {
            'input': 'input',
            'output': 'output',
            'bidirectional': 'bidirectional',
            'tri_state': 'tri_state',
            'passive': 'passive',
            'unspecified': 'unspecified',
            'power_in': 'power_in',
            'power_out': 'power_out',
            'open_collector': 'open_collector',
            'open_emitter': 'open_emitter',
            'not_connected': 'no_connect'
        }
        
        kicad_type = pin_type_map.get(pin.type.value, 'passive')
        
        return f'''
        (pin {kicad_type} line (at {pin.position.x} {pin.position.y} {pin.angle}) (length {pin.length})
          (name "{pin.name}" (effects (font (size 1.27 1.27))))
          (number "{pin.number}" (effects (font (size 1.27 1.27))))
        )'''
    
    def generate_schematic_sexp(self, components: List[ComponentData], config: SchematicSettings) -> str:
        """Generate complete KiCad schematic S-expression"""
        
        # Calculate component positions
        positions = self.calculate_component_positions(components, config)
        
        # Auto-select paper size based on component count if not specified
        if config.paper_size == "A4" and len(components) > 30:
            if len(components) > 80:
                paper_size = "A3"
            elif len(components) > 50:
                paper_size = "A3"
            else:
                paper_size = "A4"
        else:
            paper_size = config.paper_size
        
        # Generate main schematic header
        paper_sexp = self.generate_paper_size_sexp(paper_size)
        title_block_sexp = self.generate_title_block_sexp(config)
        lib_symbols_sexp = self.generate_library_symbols_sexp(components)
        
        sexp = f'''(kicad_sch (version 20230121) (generator "PCB Agent")

  (uuid "{self.main_uuid}")

  {paper_sexp}

  (lib_symbols
{lib_symbols_sexp}  )

{title_block_sexp}

  (sheet_instances
    (path "/" (page "1"))
  )

'''
        
        # Add components
        for component, position in zip(components, positions):
            component_sexp = self.generate_component_sexp(component, position)
            sexp += component_sexp + "\n\n"
        
        # Generate and add nets/wires
        try:
            from .net_generator import NetGenerator, ComponentPosition
            
            # Convert positions to ComponentPosition objects
            component_positions = []
            for component, position in zip(components, positions):
                comp_pos = ComponentPosition(
                    reference=component.reference,
                    x=position[0],  # positions are tuples (x, y)
                    y=position[1]
                )
                component_positions.append(comp_pos)
            
            # Convert ComponentData objects to Component objects for net generation
            from ..models.netlist import Component, ComponentType
            
            converted_components = []
            for comp in components:
                # Determine component type from reference
                if comp.reference.startswith('R'):
                    comp_type = ComponentType.RESISTOR
                elif comp.reference.startswith('C'):
                    comp_type = ComponentType.CAPACITOR
                elif comp.reference.startswith('L'):
                    comp_type = ComponentType.INDUCTOR
                elif comp.reference.startswith('D'):
                    comp_type = ComponentType.LED if 'led' in comp.value.lower() else ComponentType.DIODE
                elif comp.reference.startswith('U') or comp.reference.startswith('IC'):
                    comp_type = ComponentType.IC
                elif comp.reference.startswith('J'):
                    comp_type = ComponentType.CONNECTOR
                elif comp.reference.startswith('SW'):
                    comp_type = ComponentType.SWITCH
                else:
                    comp_type = ComponentType.IC  # Default
                
                converted_comp = Component(
                    name=comp.reference,
                    reference=comp.reference,
                    type=comp_type,
                    x=50.0,  # Will be overridden by positions
                    y=50.0,
                    pins=[],  # Will be generated by net_generator
                    footprint=comp.footprint,
                    value=comp.value
                )
                converted_components.append(converted_comp)
            
            # Generate nets and wires
            net_generator = NetGenerator()
            schematic_netlist = net_generator.generate_schematic_netlist(
                converted_components, component_positions
            )
            
            # Add wires to schematic
            wire_sexp = self.generate_wires_sexp(schematic_netlist.all_wires)
            if wire_sexp:
                sexp += wire_sexp + "\n"
            
            # Add junctions to schematic
            junction_sexp = self.generate_junctions_sexp(schematic_netlist.all_junctions)
            if junction_sexp:
                sexp += junction_sexp + "\n"
            
            # Add labels to schematic
            label_sexp = self.generate_labels_sexp(schematic_netlist.all_labels)
            if label_sexp:
                sexp += label_sexp + "\n"
                
        except Exception as e:
            # If net generation fails, continue without nets but log the error
            print(f"Warning: Net generation failed: {e}")
        
        # Close the schematic
        sexp += ")\n"
        
        return sexp
    
    def generate_wires_sexp(self, wires: List) -> str:
        """Generate S-expression for wires"""
        if not wires:
            return ""
        
        wire_sexp = ""
        for wire in wires:
            if len(wire.points) >= 2:
                # Generate wire with proper KiCad format
                wire_sexp += f'''  (wire
    (pts
'''
                # Add all points in the wire
                for point in wire.points:
                    wire_sexp += f'      (xy {point.x:.3f} {point.y:.3f})\n'
                
                wire_sexp += f'''    )
    (stroke
      (width {wire.width})
      (type {wire.stroke_type})
    )
    (uuid "{wire.uuid}")
  )
'''
        return wire_sexp
    
    def generate_junctions_sexp(self, junctions: List) -> str:
        """Generate S-expression for junctions"""
        if not junctions:
            return ""
        
        junction_sexp = ""
        for junction in junctions:
            junction_sexp += f'''  (junction
    (at {junction.position.x:.3f} {junction.position.y:.3f})
    (diameter {junction.diameter})
    (color {junction.color[0]} {junction.color[1]} {junction.color[2]} {junction.color[3]})
    (uuid "{junction.uuid}")
  )
'''
        return junction_sexp
    
    def generate_labels_sexp(self, labels: List) -> str:
        """Generate S-expression for net labels"""
        if not labels:
            return ""
        
        label_sexp = ""
        for label in labels:
            label_sexp += f'''  (label "{label.net_name}"
    (at {label.position.x:.3f} {label.position.y:.3f} 0)
    (effects
      (font
        (size {label.text_size} {label.text_size})
      )
      (justify {label.justify})
    )
    (uuid "{label.uuid}")
  )
'''
        return label_sexp
    
    def generate_lib_table(self, components: List[ComponentData]) -> str:
        """Generate symbol library table"""
        
        # Get unique libraries used
        used_libs = set()
        for component in components:
            lib_name, _, _ = self.get_symbol_library(
                reference=component.reference,
                value=component.value,
                footprint=component.footprint,
                description=component.description
            )
            used_libs.add(lib_name)
        
        lib_table = '''(sym_lib_table
'''
        
        for lib in sorted(used_libs):
            lib_table += f'  (lib (name "{lib}")(type "KiCad")(uri "${{KICAD7_SYMBOL_DIR}}/{lib}.kicad_sym")(options "")(descr ""))\n'
        
        lib_table += ')\n'
        
        return lib_table
    
    def generate_schematic(self, components: List[Any]) -> str:
        """Generate schematic S-expression from BOM components"""
        
        # Convert BOM components to ComponentData objects if needed
        if not components:
            return self.generate_empty_schematic()
        
        component_data = []
        for comp in components:
            if hasattr(comp, 'reference'):
                # It's already a component object
                component_data.append(ComponentData(
                    reference=comp.reference,
                    value=comp.value,
                    footprint=comp.footprint,
                    description=getattr(comp, 'description', ''),
                    datasheet=getattr(comp, 'datasheet', ''),
                    manufacturer=getattr(comp, 'manufacturer', ''),
                    part_number=getattr(comp, 'part_number', '')
                ))
            else:
                # It's a dictionary
                component_data.append(ComponentData(
                    reference=comp.get('reference', ''),
                    value=comp.get('value', ''),
                    footprint=comp.get('footprint', ''),
                    description=comp.get('description', ''),
                    datasheet=comp.get('datasheet', ''),
                    manufacturer=comp.get('manufacturer', ''),
                    part_number=comp.get('part_number', '')
                ))
        
        return self.generate_schematic_sexp(component_data, self.settings)
    
    def generate_empty_schematic(self) -> str:
        """Generate empty schematic with proper header"""
        paper_sexp = self.generate_paper_size_sexp(self.settings.paper_size)
        title_block_sexp = self.generate_title_block_sexp(self.settings)
        
        return f'''(kicad_sch (version 20230121) (generator "PCB Agent")

  (uuid "{self.main_uuid}")

  {paper_sexp}

  (lib_symbols
  )

{title_block_sexp}

  (sheet_instances
    (path "/" (page "1"))
  )

)
'''
    
    def generate_symbol_lib_table(self) -> str:
        """Generate comprehensive symbol library table"""
        return '''(sym_lib_table
  (lib (name "Device")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Device.kicad_sym")(options "")(descr "Device symbols"))
  (lib (name "MCU_Module")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/MCU_Module.kicad_sym")(options "")(descr "Microcontroller modules"))
  (lib (name "Connector")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Connector.kicad_sym")(options "")(descr "Connector symbols"))
  (lib (name "Switch")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Switch.kicad_sym")(options "")(descr "Switch symbols"))
  (lib (name "Relay")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Relay.kicad_sym")(options "")(descr "Relay symbols"))
  (lib (name "Mechanical")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Mechanical.kicad_sym")(options "")(descr "Mechanical symbols"))
  (lib (name "Motor")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Motor.kicad_sym")(options "")(descr "Motor symbols"))
  (lib (name "Regulator_Linear")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Regulator_Linear.kicad_sym")(options "")(descr "Linear regulator symbols"))
  (lib (name "Regulator_Switching")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Regulator_Switching.kicad_sym")(options "")(descr "Switching regulator symbols"))
  (lib (name "MCU_ST_STM32F1")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/MCU_ST_STM32F1.kicad_sym")(options "")(descr "STM32F1 microcontrollers"))
  (lib (name "MCU_Microchip_ATmega")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/MCU_Microchip_ATmega.kicad_sym")(options "")(descr "ATmega microcontrollers"))
  (lib (name "RF_Module")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/RF_Module.kicad_sym")(options "")(descr "RF modules"))
  (lib (name "Sensor")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Sensor.kicad_sym")(options "")(descr "Sensor symbols"))
  (lib (name "Amplifier_Operational")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Amplifier_Operational.kicad_sym")(options "")(descr "Operational amplifiers"))
)
'''
    
    def get_generation_summary(self, components: List[Any]) -> Dict[str, Any]:
        """Get generation summary for components"""
        return {
            'components_processed': len(components),
            'generator_version': '1.0',
            'timestamp': datetime.now().isoformat()
        }
    
    def validate_components(self, components: List[ComponentData]) -> List[str]:
        """Validate components and return list of warnings/errors"""
        warnings = []
        
        if not components:
            warnings.append("No components provided")
            return warnings
        
        references = set()
        for i, component in enumerate(components):
            # Check for duplicate references
            ref = self.sanitize_reference(component.reference)
            if ref in references:
                warnings.append(f"Duplicate reference: {ref}")
            else:
                references.add(ref)
            
            # Check for empty values
            if not component.value.strip():
                warnings.append(f"Component {ref} has empty value")
            
            # Check for empty footprint
            if not component.footprint.strip():
                warnings.append(f"Component {ref} has empty footprint")
        
        return warnings


# Utility functions
def create_component_from_dict(data: Dict[str, Any]) -> ComponentData:
    """Create ComponentData from dictionary"""
    return ComponentData(
        reference=str(data.get('reference', '')),
        value=str(data.get('value', '')),
        footprint=str(data.get('footprint', '')),
        description=str(data.get('description', '')),
        datasheet=str(data.get('datasheet', '')),
        manufacturer=str(data.get('manufacturer', '')),
        part_number=str(data.get('part_number', ''))
    )


def generate_kicad_schematic(components_data: List[Dict[str, Any]], 
                           config: Optional[SchematicSettings] = None) -> Tuple[str, str, List[str]]:
    """
    Generate KiCad schematic from component data
    
    Returns:
        Tuple of (schematic_content, lib_table_content, warnings)
    """
    if config is None:
        config = SchematicSettings()
    
    # Convert dictionaries to ComponentData objects
    components = [create_component_from_dict(data) for data in components_data]
    
    # Create generator instance
    generator = SExpressionGenerator()
    
    # Validate components
    warnings = generator.validate_components(components)
    
    # Generate schematic and library table
    schematic_content = generator.generate_schematic_sexp(components, config)
    lib_table_content = generator.generate_lib_table(components)
    
    return schematic_content, lib_table_content, warnings


# Example usage and testing
if __name__ == "__main__":
    # Test with sample components
    sample_components = [
        {
            'reference': 'R1',
            'value': '10K',
            'footprint': 'Resistor_SMD:R_0805_2012Metric',
            'description': '10k resistor',
            'manufacturer': 'Yageo',
            'part_number': 'RC0805FR-0710KL'
        },
        {
            'reference': 'C1',
            'value': '100nF',
            'footprint': 'Capacitor_SMD:C_0805_2012Metric',
            'description': '100nF ceramic capacitor'
        },
        {
            'reference': 'U1',
            'value': 'ATmega328P',
            'footprint': 'Package_DIP:DIP-28_W7.62mm',
            'description': '8-bit microcontroller'
        }
    ]
    
    config = SchematicSettings(
        title="Test Schematic",
        company="Test Company",
        revision="1.0"
    )
    
    try:
        schematic, lib_table, warnings = generate_kicad_schematic(sample_components, config)
        
        print("Generated Schematic:")
        print("=" * 50)
        print(schematic[:500] + "...")
        
        print("\nLibrary Table:")
        print("=" * 50)
        print(lib_table)
        
        if warnings:
            print("\nWarnings:")
            print("=" * 50)
            for warning in warnings:
                print(f"- {warning}")
        
        print("\nGeneration completed successfully!")
        
    except Exception as e:
        print(f"Error generating schematic: {e}")
        import traceback
        traceback.print_exc()