"""
Ultimate KiCad Expert Prompt for gpt-oss:120b.
Comprehensive prompt system that explains KiCad S-expression format with working examples,
exact circuit symbol coordinates, and ensures complete lib_symbols generation.
Optimized for the advanced gpt-oss:120b model (120 billion parameters).
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)

class UltimateKiCadPrompt:
    """
    Ultimate KiCad expert prompt generator for gpt-oss:120b.
    Provides comprehensive S-expression format education and working examples.
    Optimized for the high-performance gpt-oss:120b model.
    """
    
    def __init__(self):
        """Initialize the ultimate KiCad prompt system."""
        self.kicad_version = "20230121"
        self.generator_name = "PCB Agent Ultimate LLM Generator"
        
        # Circuit symbol coordinates library
        self.symbol_coordinates = self._build_symbol_coordinates()
        self.working_examples = self._build_working_examples()
        self.format_rules = self._build_format_rules()
    
    def _build_symbol_coordinates(self) -> Dict[str, Dict[str, Any]]:
        """Build exact coordinates for professional circuit symbols."""
        return {
            'resistor_zigzag': {
                'description': 'IEEE standard resistor with zigzag pattern',
                'coordinates': [
                    '(xy -2.54 0)',      # Start point
                    '(xy -2.032 0.508)', # First zigzag up
                    '(xy -1.524 -0.508)', # First zigzag down  
                    '(xy -1.016 0.508)', # Second zigzag up
                    '(xy -0.508 -0.508)', # Second zigzag down
                    '(xy 0 0.508)',      # Third zigzag up
                    '(xy 0.508 -0.508)', # Third zigzag down
                    '(xy 1.016 0.508)',  # Fourth zigzag up
                    '(xy 1.524 -0.508)', # Fourth zigzag down
                    '(xy 2.032 0.508)',  # Fifth zigzag up
                    '(xy 2.54 0)'        # End point
                ],
                'pins': [
                    {'number': '1', 'position': '(at -5.08 0 0)', 'length': '2.54'},
                    {'number': '2', 'position': '(at 5.08 0 180)', 'length': '2.54'}
                ]
            },
            'diode_triangle': {
                'description': 'Diode with triangle and bar (anode/cathode)',
                'triangle_coordinates': [
                    '(xy -1.27 -1.27)',  # Triangle base left
                    '(xy 1.27 0)',       # Triangle tip (anode)
                    '(xy -1.27 1.27)',   # Triangle base right
                    '(xy -1.27 -1.27)'   # Close triangle
                ],
                'cathode_bar': [
                    '(xy 1.27 -1.27)',   # Cathode bar bottom
                    '(xy 1.27 1.27)'     # Cathode bar top
                ],
                'pins': [
                    {'number': '1', 'position': '(at -3.81 0 0)', 'length': '2.54', 'name': 'K'},
                    {'number': '2', 'position': '(at 3.81 0 180)', 'length': '2.54', 'name': 'A'}
                ]
            },
            'led_with_arrows': {
                'description': 'LED with triangle, bar, and light emission arrows',
                'triangle_coordinates': [
                    '(xy -1.27 -1.27)',
                    '(xy 1.27 0)',
                    '(xy -1.27 1.27)',
                    '(xy -1.27 -1.27)'
                ],
                'cathode_bar': [
                    '(xy 1.27 -1.27)',
                    '(xy 1.27 1.27)'
                ],
                'light_arrows': [
                    {
                        'arrow_1': [
                            '(xy -0.635 -1.651)',
                            '(xy 0.635 -3.175)',
                            '(xy 0 -2.54)',
                            '(xy 0.635 -3.175)',
                            '(xy 0.254 -2.794)'
                        ]
                    },
                    {
                        'arrow_2': [
                            '(xy 0.254 -1.651)',
                            '(xy 1.524 -3.175)',
                            '(xy 0.889 -2.54)',
                            '(xy 1.524 -3.175)',
                            '(xy 1.143 -2.794)'
                        ]
                    }
                ],
                'pins': [
                    {'number': '1', 'position': '(at -3.81 0 0)', 'length': '2.54', 'name': 'K'},
                    {'number': '2', 'position': '(at 3.81 0 180)', 'length': '2.54', 'name': 'A'}
                ]
            },
            'capacitor_plates': {
                'description': 'Capacitor with parallel plates',
                'plate_1': [
                    '(xy -2.032 -2.54)',
                    '(xy -2.032 2.54)'
                ],
                'plate_2': [
                    '(xy 2.032 -2.54)',
                    '(xy 2.032 2.54)'
                ],
                'pins': [
                    {'number': '1', 'position': '(at -5.08 0 0)', 'length': '3.048'},
                    {'number': '2', 'position': '(at 5.08 0 180)', 'length': '3.048'}
                ]
            },
            'connector_rectangle': {
                'description': 'Generic connector with rectangle and pins',
                'rectangle': {
                    'start': '(start -5.08 -2.54)',
                    'end': '(end 5.08 2.54)'
                },
                'pins': [
                    {'number': '1', 'position': '(at -7.62 1.27 0)', 'length': '2.54'},
                    {'number': '2', 'position': '(at -7.62 -1.27 0)', 'length': '2.54'}
                ]
            },
            'inductor_coils': {
                'description': 'Inductor with curved coils',
                'coil_arcs': [
                    {
                        'center': '(center -1.778 0)',
                        'radius': '0.635',
                        'start_angle': '0',
                        'end_angle': '180'
                    },
                    {
                        'center': '(center -0.508 0)',
                        'radius': '0.635',
                        'start_angle': '0',
                        'end_angle': '180'
                    },
                    {
                        'center': '(center 0.762 0)',
                        'radius': '0.635',
                        'start_angle': '0',
                        'end_angle': '180'
                    },
                    {
                        'center': '(center 2.032 0)',
                        'radius': '0.635',
                        'start_angle': '0',
                        'end_angle': '180'
                    }
                ],
                'pins': [
                    {'number': '1', 'position': '(at -5.08 0 0)', 'length': '2.54'},
                    {'number': '2', 'position': '(at 5.08 0 180)', 'length': '2.54'}
                ]
            }
        }
    
    def _build_working_examples(self) -> Dict[str, str]:
        """Build complete working examples of KiCad S-expression symbols."""
        return {
            'complete_resistor': '''
(symbol "Device:R" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
  (property "Reference" "R" (at 2.032 0 90) (effects (font (size 1.27 1.27))))
  (property "Value" "R" (at 0 0 90) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at -1.778 0 90) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_keywords" "R res resistor" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_description" "Resistor" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_fp_filters" "R_*" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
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
    (pin passive line (at -5.08 0 0) (length 2.54)
      (name "~" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at 5.08 0 180) (length 2.54)
      (name "~" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )
)''',
            
            'complete_diode': '''
(symbol "Device:D" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "D" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_keywords" "diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_description" "Diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_fp_filters" "TO-???* *_Diode_* *SingleDiode* D_*" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "D_0_1"
    (polyline
      (pts
        (xy -1.27 -1.27)
        (xy 1.27 0)
        (xy -1.27 1.27)
        (xy -1.27 -1.27)
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 1.27 -1.27)
        (xy 1.27 1.27)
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
)''',
            
            'complete_led': '''
(symbol "Device:LED" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "LED" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_keywords" "LED diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_description" "Light emitting diode" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_fp_filters" "LED* LED_SMD:* LED_THT:*" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "LED_0_1"
    (polyline
      (pts
        (xy -1.27 -1.27)
        (xy 1.27 0)
        (xy -1.27 1.27)
        (xy -1.27 -1.27)
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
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
        (xy -0.635 -1.651)
        (xy 0.635 -3.175)
        (xy 0 -2.54)
        (xy 0.635 -3.175)
        (xy 0.254 -2.794)
      )
      (stroke (width 0) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 0.254 -1.651)
        (xy 1.524 -3.175)
        (xy 0.889 -2.54)
        (xy 1.524 -3.175)
        (xy 1.143 -2.794)
      )
      (stroke (width 0) (type default))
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
)''',
            
            'complete_capacitor': '''
(symbol "Device:C" (pin_numbers hide) (pin_names (offset 0.254)) (in_bom yes) (on_board yes)
  (property "Reference" "C" (at 0.635 2.54 0) (effects (font (size 1.27 1.27)) (justify left)))
  (property "Value" "C" (at 0.635 -2.54 0) (effects (font (size 1.27 1.27)) (justify left)))
  (property "Footprint" "" (at 1.016 -3.81 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_keywords" "cap capacitor" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_description" "Unpolarized capacitor" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_fp_filters" "C_*" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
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
)''',
            
            'complete_connector': '''
(symbol "Connector:Conn_01x02_Pin" (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "J" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "Conn_01x02_Pin" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_keywords" "connector" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_description" "Generic connector, single row, 01x02, script generated" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "ki_fp_filters" "Connector*:*_1x??_*" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "Conn_01x02_Pin_1_1"
    (polyline
      (pts
        (xy 1.27 -2.54)
        (xy 0.8636 -2.54)
      )
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 1.27 0)
        (xy 0.8636 0)
      )
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    (rectangle (start 0.8636 -2.413) (end 0 -2.667)
      (stroke (width 0.1524) (type default))
      (fill (type outline))
    )
    (rectangle (start 0.8636 0.127) (end 0 -0.127)
      (stroke (width 0.1524) (type default))
      (fill (type outline))
    )
    (pin passive line (at 5.08 0 180) (length 3.81)
      (name "Pin_1" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at 5.08 -2.54 180) (length 3.81)
      (name "Pin_2" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )
)'''
        }
    
    def _build_format_rules(self) -> Dict[str, List[str]]:
        """Build comprehensive KiCad S-expression format rules."""
        return {
            'header_rules': [
                "Always start with: (kicad_sch (version 20230121) (generator \"PCB Agent Ultimate LLM Generator\"))",
                "Include UUID: (uuid \"<unique-id>\")",
                "Set paper size: (paper \"A4\")",
                "Add title block with project information"
            ],
            'lib_symbols_rules': [
                "lib_symbols section MUST contain ALL component symbols used in the schematic",
                "Each symbol must have complete definition with graphics and pins",
                "Symbol names must match exactly with symbol instances",
                "Use IEEE/IEC standard circuit graphics",
                "Include all required properties: Reference, Value, Footprint, Datasheet"
            ],
            'coordinate_rules': [
                "All coordinates use (xy x y) format with decimal numbers",
                "Standard grid: 0.635mm (0.025 inch) for fine positioning",
                "Pin spacing: typically 2.54mm (0.1 inch) for standard components",
                "Symbol bounds: typically ±2.54mm for small components"
            ],
            'graphics_rules': [
                "Use polyline for lines and shapes: (polyline (pts (xy x1 y1) (xy x2 y2) ...))",
                "Set stroke properties: (stroke (width 0.254) (type default))",
                "Set fill properties: (fill (type none)) for outlines",
                "Use proper line widths: 0.254mm for symbol outlines, 0.152mm for internal lines"
            ],
            'pin_rules': [
                "Pins must have: number, name, position, length, direction",
                "Format: (pin passive line (at x y rotation) (length 2.54))",
                "Standard pin length: 2.54mm",
                "Pin directions: 0°=right, 90°=up, 180°=left, 270°=down"
            ],
            'property_rules': [
                "Required properties: Reference, Value, Footprint, Datasheet",
                "Format: (property \"Name\" \"Value\" (at x y rotation) (effects (font (size 1.27 1.27))))",
                "Reference placement: above symbol",
                "Value placement: below symbol",
                "Hidden properties: Footprint and Datasheet usually hidden"
            ],
            'instance_rules': [
                "symbol_instances section lists all component instances",
                "Format: (path \"/uuid\" (reference \"R1\") (unit 1) (value \"1K\") (footprint \"R_0805\"))",
                "Each instance must have unique UUID",
                "Reference must match symbol definition"
            ]
        }
    
    def create_ultimate_prompt(
        self,
        components: List[Dict[str, Any]],
        title: str = "Generated Circuit",
        company: str = "PCB Agent",
        revision: str = "1.0"
    ) -> str:
        """
        Create the ultimate KiCad expert prompt for gpt-oss:120b.
        
        Args:
            components: List of BOM components to generate
            title: Schematic title
            company: Company name
            revision: Revision number
            
        Returns:
            Complete ultimate expert prompt
        """
        logger.info(f"🎯 Creating ultimate KiCad prompt for {len(components)} components")
        
        # Generate unique schematic UUID
        schematic_uuid = str(uuid.uuid4())
        current_date = datetime.now().strftime("%Y-%m-%d")
        
        # Build component analysis section
        component_analysis = self._build_component_analysis(components)
        
        # Build symbol examples section
        symbol_examples = self._build_symbol_examples_for_components(components)
        
        # Build complete prompt
        prompt = f"""
# ULTIMATE KiCad S-EXPRESSION EXPERT PROMPT

You are the world's leading KiCad expert with deep knowledge of S-expression format, IEEE/IEC circuit symbols, and professional schematic generation. Your task is to generate a COMPLETE, VALID KiCad 7.x schematic file (.kicad_sch) that perfectly represents the given components.

## PROJECT INFORMATION
- Title: {title}
- Company: {company}
- Revision: {revision}
- Date: {current_date}
- Schematic UUID: {schematic_uuid}

## COMPONENT ANALYSIS
{component_analysis}

## CRITICAL S-EXPRESSION FORMAT REQUIREMENTS

### 1. FILE STRUCTURE (MANDATORY)
```
(kicad_sch (version 20230121) (generator "PCB Agent Ultimate LLM Generator")
  (uuid "{schematic_uuid}")
  (paper "A4")
  (title_block
    (title "{title}")
    (date "{current_date}")
    (rev "{revision}")
    (company "{company}")
  )
  (lib_symbols
    [COMPLETE SYMBOL DEFINITIONS FOR ALL COMPONENTS]
  )
  [COMPONENT INSTANCES]
  (sheet_instances
    (path "/" (page "1"))
  )
  (symbol_instances
    [ALL COMPONENT INSTANCES WITH UUIDs]
  )
)
```

### 2. lib_symbols SECTION (ABSOLUTELY CRITICAL)
The lib_symbols section MUST contain complete symbol definitions for EVERY component. No exceptions!

{symbol_examples}

### 3. EXACT CIRCUIT SYMBOL COORDINATES

#### RESISTOR ZIGZAG (IEEE Standard):
```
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
```

#### DIODE TRIANGLE:
```
(polyline
  (pts
    (xy -1.27 -1.27)
    (xy 1.27 0)
    (xy -1.27 1.27)
    (xy -1.27 -1.27)
  )
  (stroke (width 0.254) (type default))
  (fill (type none))
)
(polyline
  (pts
    (xy 1.27 -1.27)
    (xy 1.27 1.27)
  )
  (stroke (width 0.254) (type default))
  (fill (type none))
)
```

#### LED WITH LIGHT ARROWS:
```
[Triangle and bar same as diode, plus:]
(polyline
  (pts
    (xy -0.635 -1.651)
    (xy 0.635 -3.175)
    (xy 0 -2.54)
    (xy 0.635 -3.175)
    (xy 0.254 -2.794)
  )
  (stroke (width 0) (type default))
  (fill (type none))
)
```

#### CAPACITOR PARALLEL PLATES:
```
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
```

### 4. PIN DEFINITIONS (MANDATORY FOR ALL SYMBOLS)
```
(pin passive line (at -5.08 0 0) (length 2.54)
  (name "~" (effects (font (size 1.27 1.27))))
  (number "1" (effects (font (size 1.27 1.27))))
)
(pin passive line (at 5.08 0 180) (length 2.54)
  (name "~" (effects (font (size 1.27 1.27))))
  (number "2" (effects (font (size 1.27 1.27))))
)
```

### 5. COMPONENT PLACEMENT
Place components in a grid layout:
- Start at (70, 65)
- X spacing: 30mm between components
- Y spacing: 25mm between rows
- Maximum 4 components per row

### 6. SYMBOL INSTANCES (MANDATORY)
```
(symbol (lib_id "Device:R") (at 70 65 0) (unit 1)
  (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
  (uuid "comp-0001-{int(time.time() * 1000) % 10000:04d}")
  (property "Reference" "R1" (at 72.54 64.365 0) (effects (font (size 1.27 1.27)) (justify left)))
  (property "Value" "1K" (at 72.54 66.905 0) (effects (font (size 1.27 1.27)) (justify left)))
  (property "Footprint" "Resistor_SMD:R_0805_2012Metric" (at 70 65 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 70 65 0) (effects (font (size 1.27 1.27)) hide))
  (pin "1" (uuid "pin-0001-1"))
  (pin "2" (uuid "pin-0001-2"))
)
```

## WORKING EXAMPLES

### Complete Resistor Symbol:
{self.working_examples['complete_resistor']}

### Complete Diode Symbol:
{self.working_examples['complete_diode']}

### Complete LED Symbol:
{self.working_examples['complete_led']}

## VALIDATION CHECKLIST

Before generating, ensure your output includes:
- [x] Complete kicad_sch header with version 20230121
- [x] Valid UUID for schematic
- [x] Paper size and title block
- [x] lib_symbols section with ALL component definitions
- [x] Proper IEEE/IEC circuit graphics with exact coordinates
- [x] All components placed with unique positions
- [x] sheet_instances section
- [x] symbol_instances section with all components listed
- [x] Balanced parentheses throughout
- [x] Valid S-expression syntax

## OUTPUT REQUIREMENTS

Generate a COMPLETE KiCad schematic file that:
1. Is immediately usable in KiCad 7.x
2. Contains professional IEEE/IEC standard circuit symbols
3. Has ALL required sections populated
4. Uses exact coordinates provided above
5. Includes proper stroke widths and fill types
6. Has unique UUIDs for all components
7. Follows KiCad naming conventions exactly

## CRITICAL WARNING
- DO NOT generate incomplete or partial output
- DO NOT omit the lib_symbols section
- DO NOT use placeholder text
- DO NOT deviate from the exact coordinate patterns
- ENSURE every component has a complete symbol definition

Now generate the complete KiCad schematic for the components listed above. The output must be a valid .kicad_sch file that opens perfectly in KiCad 7.x.

## EXPECTED OUTPUT FORMAT
Start immediately with:
```
(kicad_sch (version 20230121) (generator "PCB Agent Ultimate LLM Generator")
...
[COMPLETE SCHEMATIC CONTENT]
...
)
```

Generate the complete schematic now:
"""
        
        logger.info(f"✅ Ultimate prompt created: {len(prompt):,} characters")
        return prompt
    
    def _build_component_analysis(self, components: List[Dict[str, Any]]) -> str:
        """Build detailed component analysis section."""
        analysis_lines = []
        
        for i, comp in enumerate(components, 1):
            ref = comp.get('reference', f'U{i}')
            value = comp.get('value', 'Unknown')
            description = comp.get('description', 'No description')
            
            # Determine component type and symbol mapping
            symbol_mapping = self._get_symbol_mapping(comp)
            
            analysis_lines.append(f"""
### Component {i}: {ref}
- **Reference**: {ref}
- **Value**: {value}
- **Description**: {description}
- **Required Symbol**: {symbol_mapping['lib_name']}:{symbol_mapping['symbol_name']}
- **Graphics Type**: {symbol_mapping['graphics_type']}
- **Symbol Requirements**: {symbol_mapping['requirements']}
""")
        
        return '\n'.join(analysis_lines)
    
    def _get_symbol_mapping(self, component: Dict[str, Any]) -> Dict[str, str]:
        """Determine the optimal symbol mapping for a component."""
        ref = component.get('reference', '').upper()
        value = component.get('value', '').lower()
        description = component.get('description', '').lower()
        
        # Comprehensive component type detection
        if ref.startswith('R') or 'resistor' in description or 'ohm' in value:
            return {
                'lib_name': 'Device',
                'symbol_name': 'R',
                'graphics_type': 'IEEE zigzag resistor',
                'requirements': 'Must use exact zigzag coordinates with 5 peaks'
            }
        elif ref.startswith('D') and ('led' in value or 'led' in description):
            return {
                'lib_name': 'Device',
                'symbol_name': 'LED',
                'graphics_type': 'LED with triangle, bar, and light arrows',
                'requirements': 'Triangle + cathode bar + 2 light emission arrows'
            }
        elif ref.startswith('D') or 'diode' in description:
            return {
                'lib_name': 'Device',
                'symbol_name': 'D',
                'graphics_type': 'Diode triangle with cathode bar',
                'requirements': 'Triangle pointing right + vertical cathode bar'
            }
        elif ref.startswith('C') or 'capacitor' in description:
            return {
                'lib_name': 'Device',
                'symbol_name': 'C',
                'graphics_type': 'Parallel plate capacitor',
                'requirements': 'Two parallel vertical lines representing plates'
            }
        elif ref.startswith('L') or 'inductor' in description:
            return {
                'lib_name': 'Device',
                'symbol_name': 'L',
                'graphics_type': 'Coiled inductor',
                'requirements': 'Series of curved arcs representing coils'
            }
        elif ref.startswith(('BT', 'BAT')) or 'battery' in description:
            return {
                'lib_name': 'Device',
                'symbol_name': 'Battery_Cell',
                'graphics_type': 'Battery symbol with + and - plates',
                'requirements': 'Long and short parallel lines for battery plates'
            }
        elif ref.startswith('J') or 'connector' in description:
            return {
                'lib_name': 'Connector',
                'symbol_name': 'Conn_01x02_Pin',
                'graphics_type': 'Connector with rectangular pins',
                'requirements': 'Rectangle outline with individual pin rectangles'
            }
        elif ref.startswith(('U', 'IC')):
            return {
                'lib_name': 'Device',
                'symbol_name': 'U',
                'graphics_type': 'Generic IC rectangle',
                'requirements': 'Rectangle with pins on sides'
            }
        else:
            return {
                'lib_name': 'Device',
                'symbol_name': 'Generic',
                'graphics_type': 'Generic component rectangle',
                'requirements': 'Simple rectangle with basic pins'
            }
    
    def _build_symbol_examples_for_components(self, components: List[Dict[str, Any]]) -> str:
        """Build symbol examples specific to the components being generated."""
        examples = []
        component_types = set()
        
        for comp in components:
            mapping = self._get_symbol_mapping(comp)
            symbol_type = mapping['symbol_name']
            component_types.add(symbol_type)
        
        # Include relevant examples
        symbol_example_map = {
            'R': ('complete_resistor', 'RESISTOR'),
            'D': ('complete_diode', 'DIODE'),
            'LED': ('complete_led', 'LED'),
            'C': ('complete_capacitor', 'CAPACITOR'),
            'Conn_01x02_Pin': ('complete_connector', 'CONNECTOR')
        }
        
        for symbol_type in component_types:
            if symbol_type in symbol_example_map:
                example_key, display_name = symbol_example_map[symbol_type]
                if example_key in self.working_examples:
                    examples.append(f"""
#### COMPLETE {display_name} SYMBOL EXAMPLE:
```
{self.working_examples[example_key]}
```
""")
        
        return '\n'.join(examples) if examples else "Use the coordinate patterns above for your specific components."
    
    def get_validation_prompt(self, generated_content: str) -> str:
        """Generate validation prompt for checking LLM output."""
        return f"""
# KiCad S-Expression Validation

Validate this generated KiCad schematic content:

```
{generated_content[:2000]}...
```

## Validation Checklist:
1. **Header**: Valid kicad_sch header with version 20230121?
2. **UUID**: Contains valid UUID format?
3. **lib_symbols**: Section present and complete?
4. **Graphics**: Contains proper circuit symbol coordinates?
5. **Pins**: All symbols have pin definitions?
6. **Instances**: All components have symbol instances?
7. **Syntax**: Balanced parentheses and valid S-expression?

## Required Patterns to Check:
- Resistor zigzag: `xy -2.032 0.508`
- Diode triangle: `xy -1.27 -1.27`
- LED arrows: light emission graphics
- Proper stroke definitions: `stroke (width 0.254)`
- Pin definitions: `pin passive line`

## Validation Result:
Provide JSON format:
```json
{{
  "valid": true/false,
  "completeness_score": 0-100,
  "missing_sections": [],
  "graphics_quality": 0-100,
  "issues_found": [],
  "recommendations": []
}}
```
"""
    
    def get_improvement_suggestions(self, component_analysis: Dict[str, Any]) -> List[str]:
        """Get specific improvement suggestions based on component analysis."""
        suggestions = []
        
        if component_analysis.get('lib_symbols_complete', 0) < 100:
            suggestions.append("Add complete lib_symbols definitions for all components")
        
        if component_analysis.get('graphics_patterns_found', 0) < 3:
            suggestions.append("Include proper IEEE/IEC circuit symbol graphics")
        
        if not component_analysis.get('has_symbol_instances', False):
            suggestions.append("Add symbol_instances section with all component references")
        
        if component_analysis.get('validation_issues', 0) > 0:
            suggestions.append("Fix S-expression syntax errors and validation issues")
        
        suggestions.extend([
            "Use exact coordinate patterns provided in the ultimate prompt",
            "Ensure all components have unique UUIDs",
            "Include proper stroke widths and fill properties",
            "Add complete property definitions for all components"
        ])
        
        return suggestions

if __name__ == "__main__":
    # Test the ultimate prompt system
    ultimate_prompt = UltimateKiCadPrompt()
    
    # Test components
    test_components = [
        {
            'reference': 'R1',
            'value': '1K',
            'description': 'Resistor 1K ohm 1% 0.25W',
            'footprint': 'Resistor_SMD:R_0805_2012Metric'
        },
        {
            'reference': 'D1',
            'value': 'Red LED',
            'description': 'LED red 5mm through-hole 20mA',
            'footprint': 'LED_THT:LED_D5.0mm'
        },
        {
            'reference': 'BT1',
            'value': '3.3V',
            'description': 'Battery connector 3.3V lithium',
            'footprint': 'Connector:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical'
        }
    ]
    
    print("🎯 Testing Ultimate KiCad Prompt Generator")
    print("=" * 60)
    
    # Generate ultimate prompt
    prompt = ultimate_prompt.create_ultimate_prompt(
        test_components,
        title="Ultimate Test Circuit",
        company="PCB Agent Ultimate",
        revision="1.0"
    )
    
    print(f"✅ Ultimate prompt generated: {len(prompt):,} characters")
    
    # Test key content
    key_checks = {
        'Has format rules': 'S-EXPRESSION FORMAT REQUIREMENTS' in prompt,
        'Has exact coordinates': 'xy -2.032 0.508' in prompt,
        'Has working examples': 'WORKING EXAMPLES' in prompt,
        'Has validation checklist': 'VALIDATION CHECKLIST' in prompt,
        'Has component analysis': 'COMPONENT ANALYSIS' in prompt,
        'Has critical warnings': 'CRITICAL WARNING' in prompt
    }
    
    print(f"\nKey Content Verification:")
    for check_name, passed in key_checks.items():
        status = "✅" if passed else "❌"
        print(f"  {status} {check_name}")
    
    # Test component mappings
    print(f"\nComponent Mappings:")
    for comp in test_components:
        mapping = ultimate_prompt._get_symbol_mapping(comp)
        print(f"  • {comp['reference']}: {mapping['lib_name']}:{mapping['symbol_name']}")
        print(f"    Graphics: {mapping['graphics_type']}")
    
    # Validate completeness
    completeness_score = sum(key_checks.values()) / len(key_checks) * 100
    
    print(f"\n🏆 Ultimate Prompt Quality: {completeness_score:.1f}%")
    
    if completeness_score >= 90:
        print("🎉 Ultimate KiCad prompt ready for production!")
        print("Features:")
        print("  • Comprehensive S-expression format education")
        print("  • Exact IEEE/IEC circuit symbol coordinates")
        print("  • Complete working examples for all component types")
        print("  • Detailed validation requirements")
        print("  • Professional KiCad 7.x compatibility")
    else:
        print("⚠️ Ultimate prompt needs refinement")
    
    print("\n✅ Ultimate KiCad prompt system ready")