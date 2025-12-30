"""
Few-shot examples for gpt-oss:120b KiCad S-expression generation.
Provides working examples to improve LLM generation quality through example-based learning.
Optimized for the advanced gpt-oss:120b model (120 billion parameters).
"""

import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

class KiCadExamples:
    """
    Few-shot example provider for KiCad S-expression generation.
    Contains complete, working examples that demonstrate proper format and graphics.
    """
    
    def __init__(self):
        """Initialize the examples system."""
        self.examples = self._build_examples_library()
    
    def _build_examples_library(self) -> Dict[str, Any]:
        """Build comprehensive library of working examples."""
        return {
            'complete_schematic': self._get_complete_schematic_example(),
            'lib_symbols_section': self._get_lib_symbols_example(),
            'resistor_symbol': self._get_resistor_symbol_example(),
            'diode_symbol': self._get_diode_symbol_example(),
            'capacitor_symbol': self._get_capacitor_symbol_example(),
            'connector_symbol': self._get_connector_symbol_example(),
            'component_placement': self._get_component_placement_example(),
            'symbol_instances': self._get_symbol_instances_example()
        }
    
    def _get_complete_schematic_example(self) -> str:
        """Get complete working schematic example."""
        return '''(kicad_sch (version 20230121) (generator "PCB Agent Expert Generator")

  (uuid "af313b5f-d2bf-48ee-84cf-ea53fa1073e5")

  (paper "A4")

  (title_block
    (title "Example Circuit")
    (date "2025-01-24")
    (rev "1.0")
    (company "PCB Agent")
    (comment 1 "Few-shot example schematic")
    (comment 2 "Demonstrates proper KiCad format")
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
    (symbol "Device:D" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "D" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "D_0_1"
        (polyline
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
      )
      (symbol "D_1_1"
        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
  )

  (symbol (lib_id "Device:R") (at 70 65 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "80572c02-6024-4425-82e2-148c6740e119")
    (property "Reference" "R1" (at 72.54 64.365 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "10K" (at 72.54 66.905 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "Resistor_SMD:R_0805_2012Metric" (at 70 65 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at 70 65 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "01afacea-c8e2-44e3-a5c6-ba2ddb9ace30"))
    (pin "2" (uuid "0e85fb6f-226f-47e5-a85a-133d26379937"))
  )

  (symbol (lib_id "Device:D") (at 110 95 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "ba70ff72-c890-46cb-be0e-9803cf01ff22")
    (property "Reference" "D1" (at 112.54 94.365 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "1N4148" (at 112.54 96.905 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "Diode_SMD:D_SOD-123" (at 110 95 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at 110 95 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "dc654003-6405-4351-b559-0f0057c958ae"))
    (pin "2" (uuid "53023faa-eeac-4ccf-a2b7-77eee3d96516"))
  )

  (sheet_instances
    (path "/" (page "1"))
  )

  (symbol_instances
    (path "/80572c02-6024-4425-82e2-148c6740e119" (reference "R1") (unit 1))
    (path "/ba70ff72-c890-46cb-be0e-9803cf01ff22" (reference "D1") (unit 1))
  )
)'''
    
    def _get_lib_symbols_example(self) -> str:
        """Get lib_symbols section example."""
        return '''  (lib_symbols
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
    (symbol "Device:D" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "D" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "D_0_1"
        (polyline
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
      )
      (symbol "D_1_1"
        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
  )'''
    
    def _get_resistor_symbol_example(self) -> str:
        """Get complete resistor symbol example."""
        return '''(symbol "Device:R" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
  (property "Reference" "R" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
  (property "Value" "R" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "R_0_1"
    (polyline
      (pts
        (xy -2.54 0)      # Left terminal
        (xy -2.032 0.508) # Zigzag peak 1 UP
        (xy -1.524 -0.508)# Zigzag valley 1 DOWN
        (xy -1.016 0.508) # Zigzag peak 2 UP
        (xy -0.508 -0.508)# Zigzag valley 2 DOWN
        (xy 0 0.508)      # Center peak UP
        (xy 0.508 -0.508) # Zigzag valley 3 DOWN
        (xy 1.016 0.508)  # Zigzag peak 3 UP
        (xy 1.524 -0.508) # Zigzag valley 4 DOWN
        (xy 2.032 0.508)  # Zigzag peak 4 UP
        (xy 2.54 0)       # Right terminal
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
)'''
    
    def _get_diode_symbol_example(self) -> str:
        """Get complete diode symbol example."""
        return '''(symbol "Device:D" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "D" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "D_0_1"
    (polyline
      (pts
        (xy -2.54 0)    # Anode lead
        (xy -1.27 0)    # Connection to triangle
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 1.27 0)     # Connection from cathode
        (xy 2.54 0)     # Cathode lead
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy -1.27 -1.27) # Triangle bottom
        (xy -1.27 1.27)  # Triangle top
        (xy 1.27 0)      # Triangle apex
        (xy -1.27 -1.27) # Close triangle
      )
      (stroke (width 0.254) (type default))
      (fill (type outline))
    )
    (polyline
      (pts
        (xy 1.27 -1.27)  # Cathode bar bottom
        (xy 1.27 1.27)   # Cathode bar top
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
  )
  (symbol "D_1_1"
    (pin passive line (at -3.81 0 0) (length 1.27)
      (name "K" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at 3.81 0 180) (length 1.27)
      (name "A" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )
)'''
    
    def _get_capacitor_symbol_example(self) -> str:
        """Get complete capacitor symbol example."""
        return '''(symbol "Device:C" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
  (property "Reference" "C" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
  (property "Value" "C" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "C_0_1"
    (polyline
      (pts
        (xy -2.54 0)     # Left terminal
        (xy -0.635 0)    # Left plate connection
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 0.635 0)     # Right plate connection
        (xy 2.54 0)      # Right terminal
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy -0.635 -2.54) # Left plate bottom
        (xy -0.635 2.54)  # Left plate top
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 0.635 -2.54)  # Right plate bottom
        (xy 0.635 2.54)   # Right plate top
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
  )
  (symbol "C_1_1"
    (pin passive line (at 0 3.81 270) (length 1.27)
      (name "~" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at 0 -3.81 90) (length 1.27)
      (name "~" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )
)'''
    
    def _get_connector_symbol_example(self) -> str:
        """Get complete connector symbol example."""
        return '''(symbol "Connector:Conn_01x02_Pin" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "J" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "Conn_01x02_Pin" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "Conn_01x02_Pin_0_1"
    (rectangle (start -1.27 0.127) (end 0 -0.127)
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    (rectangle (start -1.27 -2.413) (end 0 -2.667)
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    (rectangle (start -1.27 1.27) (end 1.27 -3.81)
      (stroke (width 0.254) (type default))
      (fill (type background))
    )
  )
  (symbol "Conn_01x02_Pin_1_1"
    (pin passive line (at -5.08 0 0) (length 3.81)
      (name "Pin_1" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at -5.08 -2.54 0) (length 3.81)
      (name "Pin_2" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )
)'''
    
    def _get_component_placement_example(self) -> str:
        """Get component placement example."""
        return '''  (symbol (lib_id "Device:R") (at 70 65 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "80572c02-6024-4425-82e2-148c6740e119")
    (property "Reference" "R1" (at 72.54 64.365 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "10K" (at 72.54 66.905 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "Resistor_SMD:R_0805_2012Metric" (at 70 65 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at 70 65 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "01afacea-c8e2-44e3-a5c6-ba2ddb9ace30"))
    (pin "2" (uuid "0e85fb6f-226f-47e5-a85a-133d26379937"))
  )

  (symbol (lib_id "Device:D") (at 110 95 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "ba70ff72-c890-46cb-be0e-9803cf01ff22")
    (property "Reference" "D1" (at 112.54 94.365 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "1N4148" (at 112.54 96.905 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "Diode_SMD:D_SOD-123" (at 110 95 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at 110 95 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "dc654003-6405-4351-b559-0f0057c958ae"))
    (pin "2" (uuid "53023faa-eeac-4ccf-a2b7-77eee3d96516"))
  )'''
    
    def _get_symbol_instances_example(self) -> str:
        """Get symbol instances section example."""
        return '''  (symbol_instances
    (path "/80572c02-6024-4425-82e2-148c6740e119" (reference "R1") (unit 1))
    (path "/ba70ff72-c890-46cb-be0e-9803cf01ff22" (reference "D1") (unit 1))
    (path "/fd639d62-2c36-47dd-9228-7022af04d850" (reference "C1") (unit 1))
    (path "/e435f7cc-1325-4865-aae3-d60d9d84978f" (reference "J1") (unit 1))
  )'''
    
    def get_few_shot_prompt(self, task_type: str, components: List[Dict[str, Any]] = None) -> str:
        """
        Create few-shot prompt with examples for better LLM generation.
        
        Args:
            task_type: Type of generation task (complete, lib_symbols, component, etc.)
            components: Components to include in generation (optional)
            
        Returns:
            Few-shot prompt with relevant examples
        """
        
        if task_type == "complete_schematic":
            return self._create_complete_schematic_few_shot(components)
        elif task_type == "lib_symbols":
            return self._create_lib_symbols_few_shot(components)
        elif task_type == "component_placement":
            return self._create_placement_few_shot(components)
        else:
            return self._create_general_few_shot()
    
    def _create_complete_schematic_few_shot(self, components: List[Dict[str, Any]] = None) -> str:
        """Create few-shot prompt for complete schematic generation."""
        
        components_info = ""
        if components:
            components_info = "\n**Your Components:**\n"
            for comp in components:
                components_info += f"- {comp['reference']}: {comp.get('value', 'N/A')} ({comp.get('description', 'N/A')})\n"
        
        prompt = f"""
# Few-Shot KiCad Schematic Generation

Learn from this COMPLETE, WORKING example of a proper KiCad .kicad_sch file:

## EXAMPLE INPUT:
Components:
- R1: 10K (Resistor 10K ohm)
- D1: 1N4148 (Diode switching)

## EXAMPLE OUTPUT:
```
{self.examples['complete_schematic']}
```

## KEY PATTERNS TO FOLLOW:

1. **File Structure:**
   - Header with version 20230121
   - Unique UUID for schematic
   - Paper and title_block
   - Complete lib_symbols section
   - Component placements with coordinates
   - Sheet and symbol instances

2. **Symbol Graphics:**
   - Resistor: EXACT zigzag pattern with coordinates
   - Diode: Triangle + cathode bar with proper fill
   - All graphics use stroke width 0.254

3. **Component Placement:**
   - Grid-aligned coordinates (70, 65), (110, 95)
   - Proper spacing between components
   - UUID for each component instance

4. **Critical Requirements:**
   - Every lib_id MUST have corresponding lib_symbols definition
   - Proper S-expression syntax with balanced parentheses
   - Professional coordinate system usage

{components_info}

Now generate a COMPLETE .kicad_sch file following the EXACT same pattern and structure as the example above. Use the same format, coordinate system, and graphics patterns.
"""
        
        return prompt
    
    def _create_lib_symbols_few_shot(self, components: List[Dict[str, Any]] = None) -> str:
        """Create few-shot prompt for lib_symbols generation."""
        
        prompt = f"""
# Few-Shot lib_symbols Generation

Learn from these WORKING symbol definitions:

## EXAMPLE: Resistor Symbol
```
{self.examples['resistor_symbol']}
```

## EXAMPLE: Diode Symbol
```
{self.examples['diode_symbol']}
```

## EXAMPLE: Capacitor Symbol
```
{self.examples['capacitor_symbol']}
```

## KEY PATTERNS:

1. **Symbol Structure:**
   - Properties: Reference, Value, Footprint, Datasheet
   - Graphics section: _0_1 with polylines
   - Pins section: _1_1 with pin definitions

2. **Graphics Coordinates:**
   - Resistor: Zigzag with ±0.508 amplitude
   - Diode: Triangle (-1.27,-1.27) to (1.27,0) + cathode bar
   - Capacitor: Parallel plates at ±0.635

3. **Critical Details:**
   - Stroke width 0.254 for main graphics
   - Proper fill types (none, outline, background)
   - Pin naming and numbering

Generate lib_symbols following these EXACT patterns and coordinate systems.
"""
        
        return prompt
    
    def _create_placement_few_shot(self, components: List[Dict[str, Any]] = None) -> str:
        """Create few-shot prompt for component placement."""
        
        prompt = f"""
# Few-Shot Component Placement

Learn from this WORKING placement example:

## EXAMPLE:
```
{self.examples['component_placement']}
```

## KEY PATTERNS:

1. **Placement Coordinates:**
   - R1 at (70, 65) - Standard starting position
   - D1 at (110, 95) - 40 units right, 30 units down
   - Grid-aligned to 2.54 units

2. **Component Structure:**
   - lib_id references exact symbol in lib_symbols
   - Unique UUID for each component
   - Properties: Reference, Value, Footprint, Datasheet
   - Pin UUIDs for connectivity

3. **Professional Layout:**
   - Logical component grouping
   - Adequate spacing for readability
   - Consistent coordinate system

Generate component placements following this exact pattern and spacing system.
"""
        
        return prompt
    
    def _create_general_few_shot(self) -> str:
        """Create general few-shot prompt with key examples."""
        
        prompt = f"""
# Few-Shot KiCad Examples

## Working lib_symbols Section:
```
{self.examples['lib_symbols_section']}
```

## Working Component Placement:
```
{self.examples['component_placement']}
```

## Working Symbol Instances:
```
{self.examples['symbol_instances']}
```

Follow these exact patterns for professional KiCad generation.
"""
        
        return prompt
    
    def get_validation_examples(self) -> Dict[str, str]:
        """Get examples for validation and quality checking."""
        
        return {
            'correct_resistor': 'xy -2.032 0.508',  # Zigzag pattern
            'correct_diode': 'xy -1.27 -1.27',     # Triangle start
            'correct_stroke': '(stroke (width 0.254)',  # Proper stroke
            'correct_pin': '(pin passive line',     # Pin definition
            'correct_property': 'property "Reference"', # Property format
            'correct_uuid': 'uuid "',               # UUID format
            'balanced_parens': '(symbol',           # Opening parenthesis
        }
    
    def create_improved_prompt_with_examples(
        self, 
        base_prompt: str, 
        task_type: str, 
        components: List[Dict[str, Any]] = None
    ) -> str:
        """
        Enhance any prompt with relevant few-shot examples.
        
        Args:
            base_prompt: Original prompt to enhance
            task_type: Type of task for relevant examples
            components: Components for context
            
        Returns:
            Enhanced prompt with examples
        """
        
        few_shot_section = self.get_few_shot_prompt(task_type, components)
        
        enhanced_prompt = f"""
{few_shot_section}

---

{base_prompt}

---

REMEMBER: Follow the EXACT patterns shown in the examples above. Use the same coordinate systems, graphics patterns, and file structure for professional results.
"""
        
        return enhanced_prompt
    
    def get_example_by_type(self, example_type: str) -> str:
        """Get specific example by type."""
        return self.examples.get(example_type, "")
    
    def get_all_examples(self) -> Dict[str, str]:
        """Get all available examples."""
        return self.examples.copy()


if __name__ == "__main__":
    # Test the examples system
    examples = KiCadExamples()
    
    print("KiCad Examples System Test")
    print("=" * 50)
    
    # Test each example type
    example_types = [
        'complete_schematic',
        'lib_symbols_section', 
        'resistor_symbol',
        'diode_symbol',
        'capacitor_symbol',
        'connector_symbol',
        'component_placement',
        'symbol_instances'
    ]
    
    for example_type in example_types:
        example = examples.get_example_by_type(example_type)
        has_coordinates = 'xy ' in example
        has_proper_format = '(symbol' in example
        
        print(f"{example_type}:")
        print(f"  Length: {len(example):,} characters")
        print(f"  Has coordinates: {'✅' if has_coordinates else '❌'}")
        print(f"  Proper format: {'✅' if has_proper_format else '❌'}")
    
    # Test few-shot prompt generation
    test_components = [
        {'reference': 'R1', 'value': '10K', 'description': 'Resistor'},
        {'reference': 'D1', 'value': '1N4148', 'description': 'Diode'}
    ]
    
    few_shot_prompt = examples.get_few_shot_prompt('complete_schematic', test_components)
    print(f"\nFew-shot prompt length: {len(few_shot_prompt):,} characters")
    print(f"Contains examples: {'✅' if 'EXAMPLE' in few_shot_prompt else '❌'}")
    print(f"Contains patterns: {'✅' if 'KEY PATTERNS' in few_shot_prompt else '❌'}")
    
    # Test validation examples
    validation_examples = examples.get_validation_examples()
    print(f"\nValidation examples: {len(validation_examples)} patterns")
    
    print("\n✅ KiCad examples system ready for few-shot learning")