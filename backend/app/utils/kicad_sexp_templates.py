"""
KiCad S-expression templates for generating valid .kicad_sch files.
Based on official KiCad S-expression specification for schematic files.
"""

import uuid
from typing import Dict, List, Optional, Any
from datetime import datetime
import re


class KiCadUUID:
    """Utility class for generating KiCad-compatible UUIDs."""
    
    @staticmethod
    def generate() -> str:
        """Generate a KiCad-compatible UUID string."""
        return str(uuid.uuid4())
    
    @staticmethod
    def is_valid(uuid_str: str) -> bool:
        """Validate UUID format."""
        try:
            uuid.UUID(uuid_str)
            return True
        except ValueError:
            return False


class KiCadStringUtils:
    """Utility class for proper string escaping and formatting."""
    
    @staticmethod
    def escape_string(text: str) -> str:
        """Escape special characters in strings for KiCad S-expressions."""
        if not text:
            return '""'
        
        # Replace special characters
        text = text.replace('\\', '\\\\')
        text = text.replace('"', '\\"')
        text = text.replace('\n', '\\n')
        text = text.replace('\r', '\\r')
        text = text.replace('\t', '\\t')
        
        # Wrap in quotes if contains spaces or special chars
        if ' ' in text or any(c in text for c in '()[]{}'):
            return f'"{text}"'
        
        return text
    
    @staticmethod
    def format_coordinate(value: float) -> str:
        """Format coordinate values for KiCad."""
        return f"{value:.4f}"


class KiCadSExpTemplates:
    """Templates for generating valid KiCad S-expression elements."""
    
    # Current KiCad version format
    KICAD_VERSION = "20230819"
    GENERATOR_NAME = "BOM to S-expression Converter"
    
    @staticmethod
    def file_header(generator_name: Optional[str] = None) -> str:
        """Generate file header with version and generator info."""
        gen_name = generator_name or KiCadSExpTemplates.GENERATOR_NAME
        file_uuid = KiCadUUID.generate()
        
        return f"""(kicad_sch (version {KiCadSExpTemplates.KICAD_VERSION}) (generator {KiCadStringUtils.escape_string(gen_name)})

  (uuid {file_uuid})"""
    
    @staticmethod
    def paper_settings(paper_size: str = "A4") -> str:
        """Generate paper size settings."""
        return f"""
  (paper "{paper_size}")"""
    
    @staticmethod
    def title_block(title: str = "", date: str = "", rev: str = "1", 
                   company: str = "", comment1: str = "", comment2: str = "", 
                   comment3: str = "", comment4: str = "") -> str:
        """Generate title block with proper formatting."""
        if not date:
            date = datetime.now().strftime("%Y-%m-%d")
        
        title_block = f"""
  (title_block"""
        
        if title:
            title_block += f"""
    (title {KiCadStringUtils.escape_string(title)})"""
        
        if date:
            title_block += f"""
    (date {KiCadStringUtils.escape_string(date)})"""
        
        if rev:
            title_block += f"""
    (rev {KiCadStringUtils.escape_string(rev)})"""
        
        if company:
            title_block += f"""
    (company {KiCadStringUtils.escape_string(company)})"""
        
        for i, comment in enumerate([comment1, comment2, comment3, comment4], 1):
            if comment:
                title_block += f"""
    (comment {i} {KiCadStringUtils.escape_string(comment)})"""
        
        title_block += """
  )"""
        
        return title_block
    
    @staticmethod
    def lib_symbols_header() -> str:
        """Generate lib_symbols section header."""
        return """
  (lib_symbols"""
    
    @staticmethod
    def lib_symbols_footer() -> str:
        """Generate lib_symbols section footer."""
        return """  )"""
    
    @staticmethod
    def symbol_definition(symbol_name: str, reference: str, value: str,
                         footprint: str = "", datasheet: str = "",
                         description: str = "", manufacturer: str = "",
                         part_number: str = "", pin_count: int = 2,
                         in_bom: bool = True, on_board: bool = True) -> str:
        """Generate symbol definition with proper KiCad format."""
        
        symbol_uuid = KiCadUUID.generate()
        
        # Generate symbol properties
        properties = []
        
        # Reference property (required)
        properties.append(f"""      (property "Reference" "{reference}" (at 0 0 0)
        (effects (font (size 1.27 1.27)))
      )""")
        
        # Value property (required)
        properties.append(f"""      (property "Value" {KiCadStringUtils.escape_string(value)} (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)))
      )""")
        
        # Footprint property
        if footprint:
            properties.append(f"""      (property "Footprint" {KiCadStringUtils.escape_string(footprint)} (at 0 -5.08 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Datasheet property
        if datasheet:
            properties.append(f"""      (property "Datasheet" {KiCadStringUtils.escape_string(datasheet)} (at 0 -7.62 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Description property
        if description:
            properties.append(f"""      (property "Description" {KiCadStringUtils.escape_string(description)} (at 0 -10.16 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Manufacturer property
        if manufacturer:
            properties.append(f"""      (property "Manufacturer" {KiCadStringUtils.escape_string(manufacturer)} (at 0 -12.7 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Part number property
        if part_number:
            properties.append(f"""      (property "MPN" {KiCadStringUtils.escape_string(part_number)} (at 0 -15.24 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Generate symbol graphics
        symbol_graphic = KiCadSExpTemplates._generate_symbol_graphic(symbol_name, pin_count)
        
        bom_status = "yes" if in_bom else "no"
        board_status = "yes" if on_board else "no"
        
        symbol_def = f"""    (symbol {KiCadStringUtils.escape_string(symbol_name)} (in_bom {bom_status}) (on_board {board_status})
{chr(10).join(properties)}
{symbol_graphic}
    )"""
        
        return symbol_def
    
    @staticmethod
    def _generate_symbol_graphic(symbol_name: str, pin_count: int) -> str:
        """Generate symbol graphics and pins."""
        # Generate symbol outline
        graphic_section = f"""      (symbol "{symbol_name}_0_1"
        (rectangle (start -5.08 5.08) (end 5.08 -5.08)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
      )"""
        
        # Generate pins section
        pins_section = f"""      (symbol "{symbol_name}_1_1"
{KiCadSExpTemplates._generate_pins(pin_count)}
      )"""
        
        return graphic_section + "\n" + pins_section
    
    @staticmethod
    def _generate_pins(pin_count: int) -> str:
        """Generate pin definitions for a symbol."""
        pins = []
        
        # Calculate pin positions
        left_pins = (pin_count + 1) // 2
        right_pins = pin_count - left_pins
        
        # Left side pins
        for i in range(left_pins):
            y_pos = 2.54 * (left_pins - 1) / 2 - i * 2.54
            pin_num = i + 1
            pins.append(f"""        (pin passive line (at -7.62 {KiCadStringUtils.format_coordinate(y_pos)} 0) (length 2.54)
          (name "{pin_num}" (effects (font (size 1.27 1.27))))
          (number "{pin_num}" (effects (font (size 1.27 1.27))))
        )""")
        
        # Right side pins
        for i in range(right_pins):
            y_pos = 2.54 * (right_pins - 1) / 2 - i * 2.54
            pin_num = left_pins + i + 1
            pins.append(f"""        (pin passive line (at 7.62 {KiCadStringUtils.format_coordinate(y_pos)} 180) (length 2.54)
          (name "{pin_num}" (effects (font (size 1.27 1.27))))
          (number "{pin_num}" (effects (font (size 1.27 1.27))))
        )""")
        
        return "\n".join(pins)
    
    @staticmethod
    def symbol_instance(lib_id: str, reference: str, value: str,
                       x: float, y: float, rotation: float = 0,
                       footprint: str = "", datasheet: str = "",
                       description: str = "", manufacturer: str = "",
                       part_number: str = "", mirror: bool = False,
                       dnp: bool = False, exclude_from_sim: bool = False,
                       in_bom: bool = True, on_board: bool = True) -> str:
        """Generate symbol instance with proper KiCad format."""
        
        instance_uuid = KiCadUUID.generate()
        
        # Format coordinates
        x_str = KiCadStringUtils.format_coordinate(x)
        y_str = KiCadStringUtils.format_coordinate(y)
        rot_str = KiCadStringUtils.format_coordinate(rotation)
        
        # Status flags
        bom_status = "yes" if in_bom else "no"
        board_status = "yes" if on_board else "no"
        dnp_status = "yes" if dnp else "no"
        sim_status = "yes" if exclude_from_sim else "no"
        
        # Mirror attribute
        mirror_attr = " (mirror x)" if mirror else ""
        
        # Generate properties
        properties = []
        
        # Reference property (required)
        ref_y = y + 3.81
        properties.append(f"""      (property "Reference" "{reference}" (at {x_str} {KiCadStringUtils.format_coordinate(ref_y)} 0)
        (effects (font (size 1.27 1.27)))
      )""")
        
        # Value property (required)
        val_y = y - 3.81
        properties.append(f"""      (property "Value" {KiCadStringUtils.escape_string(value)} (at {x_str} {KiCadStringUtils.format_coordinate(val_y)} 0)
        (effects (font (size 1.27 1.27)))
      )""")
        
        # Footprint property
        if footprint:
            foot_y = y - 7.62
            properties.append(f"""      (property "Footprint" {KiCadStringUtils.escape_string(footprint)} (at {x_str} {KiCadStringUtils.format_coordinate(foot_y)} 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Datasheet property
        if datasheet:
            sheet_y = y - 11.43
            properties.append(f"""      (property "Datasheet" {KiCadStringUtils.escape_string(datasheet)} (at {x_str} {KiCadStringUtils.format_coordinate(sheet_y)} 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Description property
        if description:
            desc_y = y - 15.24
            properties.append(f"""      (property "Description" {KiCadStringUtils.escape_string(description)} (at {x_str} {KiCadStringUtils.format_coordinate(desc_y)} 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Manufacturer property
        if manufacturer:
            mfg_y = y - 19.05
            properties.append(f"""      (property "Manufacturer" {KiCadStringUtils.escape_string(manufacturer)} (at {x_str} {KiCadStringUtils.format_coordinate(mfg_y)} 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Part number property
        if part_number:
            pn_y = y - 22.86
            properties.append(f"""      (property "MPN" {KiCadStringUtils.escape_string(part_number)} (at {x_str} {KiCadStringUtils.format_coordinate(pn_y)} 0)
        (effects (font (size 1.27 1.27)) hide)
      )""")
        
        # Generate instances section
        instances_section = f"""      (instances
        (project "BOM_Generated"
          (path "/00000000-0000-0000-0000-000000000000"
            (reference "{reference}") (unit 1)
          )
        )
      )"""
        
        instance = f"""  (symbol (lib_id {KiCadStringUtils.escape_string(lib_id)}) (at {x_str} {y_str} {rot_str}){mirror_attr}
    (in_bom {bom_status}) (on_board {board_status}) (dnp {dnp_status}) (exclude_from_sim {sim_status})
    (uuid {instance_uuid})
{chr(10).join(properties)}
{instances_section}
  )"""
        
        return instance
    
    @staticmethod
    def sheet_instances() -> str:
        """Generate sheet instances section."""
        return """
  (sheet_instances
    (path "/" (page "1"))
  )"""
    
    @staticmethod
    def file_footer() -> str:
        """Generate file footer."""
        return """
)"""
    
    @staticmethod
    def symbol_lib_table() -> str:
        """Generate symbol library table content."""
        return """(sym_lib_table
  (version 7)
  (lib (name "Device")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Device.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Connector_Generic")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Connector_Generic.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Switch")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Switch.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Relay")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Relay.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Transformer")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Transformer.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_DIP")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_DIP.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_SO")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_SO.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_QFP")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_QFP.kicad_sym")(options "")(descr "A KiCad symbol library"))
)"""


class KiCadSymbolMapper:
    """Maps component types to proper KiCad symbol library references."""
    
    # Standard KiCad symbol mappings
    SYMBOL_MAPPINGS = {
        # Basic passive components
        'R': 'Device:R',
        'C': 'Device:C',
        'L': 'Device:L',
        'D': 'Device:D',
        'LED': 'Device:LED',
        'F': 'Device:Fuse',
        'Y': 'Device:Crystal',
        'X': 'Device:Crystal',
        
        # Semiconductors
        'Q': 'Device:Q_NPN_BCE',
        'T': 'Device:Q_NPN_BCE',
        'M': 'Device:Q_NMOS_GSD',
        
        # Integrated circuits
        'U': 'Device:U',
        'IC': 'Device:U',
        
        # Connectors
        'J': 'Connector_Generic:Conn_01x02',
        'P': 'Connector_Generic:Conn_01x02',
        'CON': 'Connector_Generic:Conn_01x02',
        
        # Switches and relays
        'SW': 'Switch:SW_Push',
        'S': 'Switch:SW_Push',
        'K': 'Relay:Relay_SPDT',
        'RY': 'Relay:Relay_SPDT',
        
        # Transformers and inductors
        'T': 'Transformer:Transformer_1P_1S',
        'TR': 'Transformer:Transformer_1P_1S',
        
        # Test points and mechanical
        'TP': 'Connector:TestPoint',
        'H': 'Mechanical:MountingHole',
        'MH': 'Mechanical:MountingHole',
    }
    
    @staticmethod
    def get_symbol_lib_id(reference: str, footprint: str = "") -> str:
        """Get proper KiCad symbol library ID for a component."""
        ref_prefix = re.match(r'([A-Z]+)', reference.upper())
        if not ref_prefix:
            return 'Device:R'  # Default fallback
        
        prefix = ref_prefix.group(1)
        
        # Check for specific footprint-based mappings
        if footprint:
            footprint_lower = footprint.lower()
            
            # Package-specific mappings
            if 'dip' in footprint_lower:
                return 'Package_DIP:DIP-14_W7.62mm'
            elif 'soic' in footprint_lower or 'so' in footprint_lower:
                return 'Package_SO:SOIC-14_3.9x8.7mm_P1.27mm'
            elif 'qfp' in footprint_lower or 'lqfp' in footprint_lower:
                return 'Package_QFP:LQFP-64_10x10mm_P0.5mm'
            elif 'bga' in footprint_lower:
                return 'Package_BGA:BGA-256_17x17mm_P1.0mm'
        
        # Use standard prefix mapping
        return KiCadSymbolMapper.SYMBOL_MAPPINGS.get(prefix, 'Device:R')
    
    @staticmethod
    def estimate_pin_count(reference: str, footprint: str = "") -> int:
        """Estimate pin count from reference and footprint."""
        if footprint:
            footprint_lower = footprint.lower()
            
            # Extract numbers from footprint
            numbers = re.findall(r'\d+', footprint_lower)
            if numbers:
                # For DIP, SOIC, QFP packages, the first number is usually pin count
                if any(pkg in footprint_lower for pkg in ['dip', 'soic', 'qfp', 'lqfp']):
                    return int(numbers[0])
        
        # Default pin counts by component type
        ref_prefix = re.match(r'([A-Z]+)', reference.upper())
        if ref_prefix:
            prefix = ref_prefix.group(1)
            default_pins = {
                'R': 2, 'C': 2, 'L': 2, 'D': 2, 'LED': 2, 'F': 2, 'Y': 2, 'X': 2,
                'Q': 3, 'T': 3, 'M': 3,
                'U': 8, 'IC': 8,
                'J': 2, 'P': 2, 'CON': 2,
                'SW': 2, 'S': 2, 'K': 5, 'RY': 5,
                'TR': 4, 'TP': 1, 'H': 1, 'MH': 1
            }
            return default_pins.get(prefix, 2)
        
        return 2  # Default fallback