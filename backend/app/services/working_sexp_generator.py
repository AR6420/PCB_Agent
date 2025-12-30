"""
Working S-expression generator for KiCad schematic files.
Generates valid KiCad format with proper error handling and component support.
"""

import uuid
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import re

logger = logging.getLogger(__name__)

try:
    from app.utils.component_symbol_mapper import ComponentSymbolMapper
    SYMBOL_MAPPER_AVAILABLE = True
except ImportError:
    SYMBOL_MAPPER_AVAILABLE = False
    logger.warning("Component symbol mapper not available")

try:
    from app.utils.complete_symbol_library import CompleteSymbolLibraryGenerator
    COMPLETE_LIBRARY_AVAILABLE = True
except ImportError:
    COMPLETE_LIBRARY_AVAILABLE = False
    logger.warning("Complete symbol library generator not available")

try:
    from app.graphics.circuit_symbols import get_circuit_symbol_graphics, get_component_pin_layout
    CIRCUIT_GRAPHICS_AVAILABLE = True
except ImportError:
    CIRCUIT_GRAPHICS_AVAILABLE = False
    logger.warning("Circuit symbol graphics not available")

try:
    from app.graphics.resistor_zigzag import get_resistor_zigzag_graphics
    from app.graphics.diode_triangle import get_diode_triangle_graphics, get_led_triangle_graphics
    from app.utils.component_graphics_mapper import ComponentGraphicsMapper
    NEW_GRAPHICS_AVAILABLE = True
except ImportError:
    NEW_GRAPHICS_AVAILABLE = False
    logger.warning("New component graphics modules not available")

class WorkingSExpressionGenerator:
    """
    Robust S-expression generator that produces valid KiCad schematic files.
    Handles all component types without crashing and includes proper error handling.
    """
    
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.component_count = 0
        self.symbol_mapper = ComponentSymbolMapper() if SYMBOL_MAPPER_AVAILABLE else None
        self.graphics_mapper = ComponentGraphicsMapper() if NEW_GRAPHICS_AVAILABLE else None
        self.complete_library_generator = CompleteSymbolLibraryGenerator() if COMPLETE_LIBRARY_AVAILABLE else None
        
    def clear_state(self):
        """Clear generator state for new generation."""
        self.errors.clear()
        self.warnings.clear()
        self.component_count = 0
    
    def generate_schematic(
        self, 
        components: List[Dict[str, Any]], 
        title: str = "Generated Schematic",
        company: str = "PCB Agent",
        revision: str = "1.0"
    ) -> Tuple[str, str, List[str]]:
        """
        Generate complete KiCad schematic with library table.
        
        Returns:
            Tuple of (schematic_content, lib_table_content, warnings)
        """
        self.clear_state()
        
        try:
            logger.info(f"Generating S-expression for {len(components)} components")
            
            # Generate unique schematic UUID
            schematic_uuid = str(uuid.uuid4())
            
            # Clean and validate inputs
            title = self._clean_string(title)
            company = self._clean_string(company)
            revision = self._clean_string(revision)
            
            # Process components
            processed_components = []
            for i, comp in enumerate(components):
                try:
                    processed_comp = self._process_component(comp, i + 1)
                    processed_components.append(processed_comp)
                except Exception as e:
                    self.warnings.append(f"Skipped component {i+1}: {str(e)}")
                    logger.warning(f"Component processing error: {e}")
            
            if not processed_components:
                self.warnings.append("No valid components found, generating minimal schematic")
                processed_components = self._generate_minimal_components()
            
            # Generate schematic sections
            header = self._generate_header(schematic_uuid, title, company, revision)
            lib_symbols = self._generate_lib_symbols(processed_components)
            symbol_instances = self._generate_symbol_instances(processed_components)
            symbol_instance_refs = self._generate_symbol_instance_refs(processed_components)
            
            # Combine all sections
            schematic_content = f"""{header}

{lib_symbols}

{symbol_instances}

  (sheet_instances
    (path "/" (page "1"))
  )

{symbol_instance_refs}
)"""
            
            # Generate library table
            lib_table_content = self._generate_lib_table()
            
            logger.info(f"Successfully generated schematic with {len(processed_components)} components")
            
            return schematic_content, lib_table_content, self.warnings
            
        except Exception as e:
            logger.error(f"Critical S-expression generation error: {e}")
            self.errors.append(f"Generation error: {str(e)}")
            
            # Return minimal fallback schematic
            fallback_schematic, fallback_lib, _ = self._generate_fallback_schematic(title, company, revision)
            return fallback_schematic, fallback_lib, self.warnings + [f"Used fallback due to error: {str(e)}"]
    
    def _clean_string(self, value: str) -> str:
        """Clean string for safe use in S-expression."""
        if not value:
            return "Unknown"
        
        # Remove problematic characters and limit length
        cleaned = re.sub(r'[^\w\s\-\.]', '', str(value))
        cleaned = cleaned.strip()
        
        if not cleaned:
            return "Unknown"
        
        return cleaned[:50]  # Limit length
    
    def _process_component(self, comp: Dict[str, Any], index: int) -> Dict[str, Any]:
        """Process and validate component data."""
        try:
            # Extract and clean component data
            reference = self._clean_string(comp.get('reference', f'U{index}'))
            value = self._clean_string(comp.get('value', 'UNKNOWN'))
            footprint = comp.get('footprint', '')
            description = self._clean_string(comp.get('description', ''))
            
            # Ensure reference is valid
            if not reference or not re.match(r'^[A-Z]+\d+', reference.upper()):
                reference = f'U{index}'
                self.warnings.append(f"Invalid reference for component {index}, using {reference}")
            
            # Determine component type and library using enhanced mapper
            comp_type = self._detect_component_type(reference)
            if self.symbol_mapper:
                lib_name, symbol_name, graphics_type = self.symbol_mapper.map_component_to_symbol({
                    'reference': reference,
                    'value': value,
                    'description': description,
                    'component_type': comp_type
                })
            else:
                lib_name, symbol_name = self._get_symbol_info(comp_type, value)
                graphics_type = comp_type
            
            # Validate footprint
            if not footprint:
                footprint = self._suggest_footprint(comp_type)
                self.warnings.append(f"No footprint specified for {reference}, using {footprint}")
            
            # Generate component UUID
            comp_uuid = str(uuid.uuid4())
            
            return {
                'reference': reference,
                'value': value,
                'footprint': footprint,
                'description': description,
                'component_type': comp_type,
                'lib_name': lib_name,
                'symbol_name': symbol_name,
                'graphics_type': graphics_type if self.symbol_mapper else comp_type,
                'uuid': comp_uuid,
                'position_x': 50 + (index * 20),  # Simple spacing
                'position_y': 50 + ((index % 10) * 15)
            }
            
        except Exception as e:
            raise Exception(f"Component processing failed: {str(e)}")
    
    def _detect_component_type(self, reference: str) -> str:
        """Detect component type from reference designator."""
        ref_upper = reference.upper()
        
        if ref_upper.startswith('R'):
            return 'resistor'
        elif ref_upper.startswith('C'):
            return 'capacitor'
        elif ref_upper.startswith('L'):
            return 'inductor'
        elif ref_upper.startswith('D'):
            return 'diode'
        elif ref_upper.startswith('LED'):
            return 'led'
        elif ref_upper.startswith('U') or ref_upper.startswith('IC'):
            return 'ic'
        elif ref_upper.startswith('Q'):
            return 'transistor'
        elif ref_upper.startswith('SW'):
            return 'switch'
        elif ref_upper.startswith('J') or ref_upper.startswith('P'):
            return 'connector'
        elif ref_upper.startswith('X') or ref_upper.startswith('Y'):
            return 'crystal'
        else:
            return 'generic'
    
    def _get_symbol_info(self, comp_type: str, value: str) -> Tuple[str, str]:
        """Get library and symbol name for component type."""
        symbol_map = {
            'resistor': ('Device', 'R'),
            'capacitor': ('Device', 'C'),
            'inductor': ('Device', 'L'),
            'diode': ('Device', 'D'),
            'led': ('Device', 'LED'),
            'ic': ('Device', 'U'),
            'transistor': ('Device', 'Q_NPN_BCE'),
            'switch': ('Switch', 'SW_Push'),
            'connector': ('Connector', 'Conn_01x02_Pin'),
            'crystal': ('Device', 'Crystal'),
            'generic': ('Device', 'U')
        }
        
        return symbol_map.get(comp_type, ('Device', 'U'))
    
    def _suggest_footprint(self, comp_type: str) -> str:
        """Suggest appropriate footprint for component type."""
        footprint_map = {
            'resistor': 'Resistor_SMD:R_0805_2012Metric',
            'capacitor': 'Capacitor_SMD:C_0805_2012Metric',
            'inductor': 'Inductor_SMD:L_0805_2012Metric',
            'diode': 'Diode_SMD:D_SOD-123',
            'led': 'LED_SMD:LED_0805_2012Metric',
            'ic': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
            'transistor': 'Package_TO_SOT_SMD:SOT-23',
            'switch': 'Button_Switch_SMD:SW_SPST_CK_RS282G05A3',
            'connector': 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
            'crystal': 'Crystal:Crystal_SMD_HC49-SD',
            'generic': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm'
        }
        
        return footprint_map.get(comp_type, 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm')
    
    def _generate_header(self, schematic_uuid: str, title: str, company: str, revision: str) -> str:
        """Generate schematic header section."""
        current_date = datetime.now().strftime("%Y-%m-%d")
        
        return f'''(kicad_sch (version 20230121) (generator "PCB Agent S-Expression Generator")

  (uuid "{schematic_uuid}")

  (paper "A4")

  (title_block
    (title "{title}")
    (date "{current_date}")
    (rev "{revision}")
    (company "{company}")
    (comment 1 "Generated from BOM data")
    (comment 2 "PCB Agent - AI-powered PCB routing")
  )'''
    
    def _generate_lib_symbols(self, components: List[Dict[str, Any]]) -> str:
        """Generate library symbols section with complete symbol definitions for ALL referenced symbols."""
        # Use complete library generator if available
        if self.complete_library_generator:
            try:
                return self.complete_library_generator.generate_complete_lib_symbols(components)
            except Exception as e:
                logger.error(f"Complete library generator failed: {e}")
                self.warnings.append(f"Using fallback library generation due to error: {str(e)}")
        
        # Fallback to original method with enhancements
        # Get unique symbol types
        unique_symbols = {}
        for comp in components:
            key = (comp['lib_name'], comp['symbol_name'])
            if key not in unique_symbols:
                unique_symbols[key] = comp

        # Ensure we have all essential symbols defined, even if not used in current components
        essential_symbols = {
            ('Device', 'R'): {'component_type': 'resistor', 'graphics_type': 'resistor'},
            ('Device', 'C'): {'component_type': 'capacitor', 'graphics_type': 'capacitor'},
            ('Device', 'D'): {'component_type': 'diode', 'graphics_type': 'diode'},
            ('Device', 'U'): {'component_type': 'generic', 'graphics_type': 'generic'},
            ('Device', 'Generic'): {'component_type': 'generic', 'graphics_type': 'generic'},
            ('Device', 'LED'): {'component_type': 'led', 'graphics_type': 'led'},
            ('Device', 'L'): {'component_type': 'inductor', 'graphics_type': 'inductor'},
            ('Device', 'Q_NPN_BCE'): {'component_type': 'transistor', 'graphics_type': 'transistor'},
            ('Device', 'Crystal'): {'component_type': 'crystal', 'graphics_type': 'crystal'},
            ('Switch', 'SW_Push'): {'component_type': 'switch', 'graphics_type': 'switch'},
            ('Connector', 'Conn_01x02_Pin'): {'component_type': 'connector', 'graphics_type': 'connector'}
        }
        
        # Add essential symbols if they don't exist
        for key, default_comp in essential_symbols.items():
            if key not in unique_symbols:
                unique_symbols[key] = default_comp

        lib_symbols = ["  (lib_symbols"]
        
        for (lib_name, symbol_name), comp in unique_symbols.items():
            graphics_type = comp.get('graphics_type', comp.get('component_type', 'generic'))
            symbol_def = self._generate_symbol_definition(lib_name, symbol_name, graphics_type)
            lib_symbols.append(symbol_def)
        
        lib_symbols.append("  )")
        
        return '\n'.join(lib_symbols)
    
    def _generate_symbol_definition(self, lib_name: str, symbol_name: str, graphics_type: str) -> str:
        """Generate symbol definition for component type with proper circuit symbols."""
        pin_defs = self._get_pin_definitions(graphics_type)
        graphics = self._get_component_graphics(graphics_type)
        
        return f'''    (symbol "{lib_name}:{symbol_name}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "{symbol_name[0] if symbol_name else 'U'}" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "{symbol_name}" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "{symbol_name}_0_1"
{graphics}
      )
      (symbol "{symbol_name}_1_1"
{pin_defs}
      )
    )'''
    
    def _get_pin_definitions(self, graphics_type: str) -> str:
        """Get pin definitions for component type."""
        # Map specialized graphics types back to component types
        graphics_type_map = {
            'zigzag': 'resistor',
            'triangle_bar': 'diode', 
            'triangle': 'diode',
            'parallel_plates': 'capacitor',
            'parallel_plates_polarized': 'capacitor_polarized',
            'coil': 'inductor',
            'rectangle_mcu': 'ic',
            'transistor_npn': 'transistor_npn',
            'transistor_pnp': 'transistor_pnp',
            'switch_spst': 'switch'
        }
        
        # Use mapped type if available, otherwise use original
        mapped_type = graphics_type_map.get(graphics_type, graphics_type)
        
        # Try new graphics mapper first for component-specific pins
        if self.graphics_mapper:
            try:
                return self.graphics_mapper.get_component_pins(mapped_type)
            except Exception as e:
                logger.warning(f"Failed to get pins from mapper for {mapped_type}: {e}")
        
        # Fallback to built-in pin templates
        pin_templates = {
            'resistor': '''        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
            'capacitor': '''        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )''',
            'ic': '''        (pin input line (at -5.08 1.27 0) (length 2.54)
          (name "IN" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 -5.08 90) (length 2.54)
          (name "GND" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 5.08 270) (length 2.54)
          (name "VCC" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )
        (pin output line (at 5.08 1.27 180) (length 2.54)
          (name "OUT" (effects (font (size 1.27 1.27))))
          (number "4" (effects (font (size 1.27 1.27))))
        )''',
            'default': '''        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )'''
        }
        
        return pin_templates.get(graphics_type, pin_templates['default'])
    
    def _get_component_graphics(self, graphics_type: str) -> str:
        """Get proper circuit symbol graphics for component type."""
        # Map specialized graphics types back to component types
        graphics_type_map = {
            'zigzag': 'resistor',
            'triangle_bar': 'diode', 
            'triangle': 'diode',
            'parallel_plates': 'capacitor',
            'parallel_plates_polarized': 'capacitor_polarized',
            'coil': 'inductor',  # LED might be mapped to coil, but should be LED
            'rectangle_mcu': 'ic',
            'rectangle_generic': 'generic',
            'transistor_npn': 'transistor_npn',
            'transistor_pnp': 'transistor_pnp',
            'switch_spst': 'switch',
            'connector_pins': 'connector',
            'crystal_rect': 'crystal',
            'triangle_opamp': 'ic',
            # Add more specific mappings to avoid rectangle fallbacks
            'led': 'led',
            'battery': 'generic',
            'fuse': 'generic'
        }
        
        # Use mapped type if available, otherwise use original
        mapped_type = graphics_type_map.get(graphics_type, graphics_type)
        
        # Try new graphics mapper first for component-specific graphics
        if self.graphics_mapper:
            try:
                return self.graphics_mapper.get_component_graphics(mapped_type)
            except Exception as e:
                logger.warning(f"Failed to get graphics from mapper for {mapped_type}: {e}")
        
        # Try dedicated graphics functions for specific components
        if NEW_GRAPHICS_AVAILABLE:
            try:
                if mapped_type == 'resistor':
                    return get_resistor_zigzag_graphics()
                elif mapped_type == 'diode':
                    return get_diode_triangle_graphics()
                elif mapped_type == 'led':
                    return get_led_triangle_graphics()
            except Exception as e:
                logger.warning(f"Failed to get dedicated graphics for {mapped_type}: {e}")
        
        # Try professional circuit symbol graphics library
        if CIRCUIT_GRAPHICS_AVAILABLE:
            try:
                return get_circuit_symbol_graphics(mapped_type)
            except Exception as e:
                logger.warning(f"Failed to get circuit graphics for {mapped_type}: {e}")
        
        # Fallback to built-in graphics templates with component-specific logic
        # First, try to detect component type from graphics_type and provide appropriate graphics
        fallback_type = self._detect_fallback_component_type(graphics_type, mapped_type)
        
        graphics_templates = {
            'resistor': '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.032 0.508)
            (xy -1.524 -0.508)
            (xy -1.016 0.508)
            (xy -0.508 -0.508)
            (xy 0 0.508)
            (xy 0.508 -0.508)
            (xy 1.016 0.508)
            (xy 1.524 -0.508)
            (xy 2.032 0.508)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            'capacitor': '''        (polyline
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
        )''',
            'diode': '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.27 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 0)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
            (xy 1.27 0)
            (xy -1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            'led': '''        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.27 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 0)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
            (xy 1.27 0)
            (xy -1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type outline))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -0.635 1.905)
            (xy 0.635 3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.635 3.175)
            (xy 0.127 2.667)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0.635 3.175)
            (xy 0.127 3.175)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )''',
            'inductor': '''        (arc (start -2.54 0) (mid -1.905 0.635) (end -1.27 0)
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
        )''',
            'ic': '''        (rectangle (start -5.08 5.08) (end 5.08 -5.08)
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
        )''',
            'transistor': '''        (circle (center 0 0) (radius 2.794)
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
        )''',
            'switch': '''        (circle (center -2.032 0) (radius 0.508)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (circle (center 2.032 0) (radius 0.508)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.54 0)
          )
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
        )''',
            'connector': '''        (rectangle (start -2.54 2.54) (end 2.54 -2.54)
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
        )''',
            'crystal': '''        (rectangle (start -1.27 1.905) (end 1.27 -1.905)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.905 0)
            (xy 2.54 0)
          )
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
        )''',
            'generic': '''        (rectangle (start -2.54 2.54) (end 2.54 -2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )'''
        }
        
        # Return fallback graphics template using detected type
        return graphics_templates.get(fallback_type, graphics_templates.get(mapped_type, graphics_templates['generic']))
    
    def _detect_fallback_component_type(self, graphics_type: str, mapped_type: str) -> str:
        """Detect appropriate component type for fallback graphics generation."""
        # Check for component type indicators in the graphics_type string
        type_indicators = {
            'resistor': ['resistor', 'zigzag', 'ohm'],
            'diode': ['diode', 'triangle', 'led'],  
            'capacitor': ['capacitor', 'parallel', 'plates'],
            'inductor': ['inductor', 'coil', 'choke'],
            'transistor': ['transistor', 'npn', 'pnp', 'mosfet'],
            'ic': ['ic', 'mcu', 'microcontroller', 'processor', 'chip'],
            'switch': ['switch', 'button', 'spst', 'dpdt'],
            'connector': ['connector', 'plug', 'socket', 'terminal']
        }
        
        # Convert to lowercase for comparison
        graphics_lower = graphics_type.lower()
        mapped_lower = mapped_type.lower()
        
        # Check graphics_type first
        for comp_type, indicators in type_indicators.items():
            if any(indicator in graphics_lower for indicator in indicators):
                return comp_type
        
        # Check mapped_type next
        for comp_type, indicators in type_indicators.items():
            if any(indicator in mapped_lower for indicator in indicators):
                return comp_type
        
        # Return the mapped_type if it exists in templates, otherwise 'generic'
        return mapped_type if mapped_type else 'generic'
    
    def _generate_symbol_instances(self, components: List[Dict[str, Any]]) -> str:
        """Generate symbol instance placements."""
        instances = []
        
        for comp in components:
            pin_uuids = self._generate_pin_uuids(comp['component_type'])
            
            instance = f'''  (symbol (lib_id "{comp['lib_name']}:{comp['symbol_name']}") (at {comp['position_x']} {comp['position_y']} 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "{comp['uuid']}")
    (property "Reference" "{comp['reference']}" (at {comp['position_x'] + 2.54} {comp['position_y'] - 0.635} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "{comp['value']}" (at {comp['position_x'] + 2.54} {comp['position_y'] + 1.905} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "{comp['footprint']}" (at {comp['position_x']} {comp['position_y']} 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at {comp['position_x']} {comp['position_y']} 0) (effects (font (size 1.27 1.27)) hide))
{pin_uuids}
  )'''
            
            instances.append(instance)
        
        return '\n\n'.join(instances)
    
    def _generate_pin_uuids(self, comp_type: str) -> str:
        """Generate pin UUIDs for component."""
        pin_counts = {
            'resistor': 2,
            'capacitor': 2,
            'inductor': 2,
            'diode': 2,
            'led': 2,
            'ic': 4,
            'transistor': 3,
            'switch': 2,
            'connector': 2,
            'crystal': 2,
            'generic': 2
        }
        
        pin_count = pin_counts.get(comp_type, 2)
        pin_uuids = []
        
        for i in range(1, pin_count + 1):
            pin_uuid = str(uuid.uuid4())
            pin_uuids.append(f'    (pin "{i}" (uuid "{pin_uuid}"))')
        
        return '\n'.join(pin_uuids)
    
    def _generate_symbol_instance_refs(self, components: List[Dict[str, Any]]) -> str:
        """Generate symbol instance references."""
        refs = ["  (symbol_instances"]
        
        for comp in components:
            refs.append(f'    (path "/{comp["uuid"]}" (reference "{comp["reference"]}") (unit 1))')
        
        refs.append("  )")
        
        return '\n'.join(refs)
    
    def _generate_lib_table(self) -> str:
        """Generate symbol library table."""
        return '''(sym_lib_table
  (version 7)
  (lib (name "Device") (type "KiCad") (uri "${KICAD7_SYMBOL_DIR}/Device.kicad_sym") (options "") (descr "A KiCad symbol library"))
  (lib (name "Switch") (type "KiCad") (uri "${KICAD7_SYMBOL_DIR}/Switch.kicad_sym") (options "") (descr "Switches"))
  (lib (name "Connector") (type "KiCad") (uri "${KICAD7_SYMBOL_DIR}/Connector.kicad_sym") (options "") (descr "Connectors"))
)'''
    
    def _generate_minimal_components(self) -> List[Dict[str, Any]]:
        """Generate minimal component set when no valid components found."""
        return [
            {
                'reference': 'R1',
                'value': '10K',
                'footprint': 'Resistor_SMD:R_0805_2012Metric',
                'description': 'Minimal test resistor',
                'component_type': 'resistor',
                'lib_name': 'Device',
                'symbol_name': 'R',
                'uuid': str(uuid.uuid4()),
                'position_x': 50,
                'position_y': 50
            }
        ]
    
    def _generate_fallback_schematic(self, title: str, company: str, revision: str) -> Tuple[str, str, List[str]]:
        """Generate minimal fallback schematic."""
        schematic_uuid = str(uuid.uuid4())
        component_uuid = str(uuid.uuid4())
        pin1_uuid = str(uuid.uuid4())
        pin2_uuid = str(uuid.uuid4())
        
        fallback_schematic = f'''(kicad_sch (version 20230121) (generator "PCB Agent Fallback")

  (uuid "{schematic_uuid}")

  (paper "A4")

  (title_block
    (title "{title}")
    (date "{datetime.now().strftime('%Y-%m-%d')}")
    (rev "{revision}")
    (company "{company}")
    (comment 1 "Fallback schematic - minimal valid structure")
  )

  (lib_symbols
    (symbol "Device:R" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "R" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "R_0_1"
        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.032 0.508)
            (xy -1.524 -0.508)
            (xy -1.016 0.508)
            (xy -0.508 -0.508)
            (xy 0 0.508)
            (xy 0.508 -0.508)
            (xy 1.016 0.508)
            (xy 1.524 -0.508)
            (xy 2.032 0.508)
            (xy 2.54 0)
          )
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
  )

  (symbol (lib_id "Device:R") (at 50 50 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "{component_uuid}")
    (property "Reference" "R1" (at 52.54 49.365 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "FALLBACK" (at 52.54 51.905 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "Resistor_SMD:R_0805_2012Metric" (at 50 50 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at 50 50 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "{pin1_uuid}"))
    (pin "2" (uuid "{pin2_uuid}"))
  )

  (sheet_instances
    (path "/" (page "1"))
  )

  (symbol_instances
    (path "/{component_uuid}" (reference "R1") (unit 1))
  )
)'''
        
        fallback_lib = self._generate_lib_table()
        
        return fallback_schematic, fallback_lib, ["Generated fallback schematic due to errors"]

# Convenience function for easy import
def generate_schematic_robust(
    components: List[Dict[str, Any]], 
    title: str = "Generated Schematic",
    company: str = "PCB Agent",
    revision: str = "1.0"
) -> Dict[str, Any]:
    """
    Generate KiCad schematic with robust error handling.
    
    Returns:
        Dictionary with generated content and metadata
    """
    generator = WorkingSExpressionGenerator()
    schematic_content, lib_table_content, warnings = generator.generate_schematic(
        components, title, company, revision
    )
    
    return {
        'success': len(generator.errors) == 0,
        'schematic_content': schematic_content,
        'lib_table_content': lib_table_content,
        'warnings': warnings,
        'errors': generator.errors,
        'components_processed': len(components),
        'schematic_size': len(schematic_content),
        'lib_table_size': len(lib_table_content)
    }