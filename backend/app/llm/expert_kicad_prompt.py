"""
Advanced KiCad expert prompt optimized for gpt-oss:120b model.
Provides comprehensive instructions and examples for generating complete, valid .kicad_sch files.
Takes advantage of the 120B parameter model's enhanced reasoning capabilities.
"""

import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class ExpertKiCadPrompt:
    """
    Advanced KiCad prompt generator with comprehensive examples and specifications.
    Optimized for gpt-oss:120b to generate professional KiCad schematics with enhanced reasoning.
    """
    
    def __init__(self):
        """Initialize the expert prompt system."""
        self.base_context = self._build_expert_context()
    
    def _build_expert_context(self) -> str:
        """Build comprehensive KiCad expert context for the LLM."""
        return """
# KiCad S-Expression Master Engineer (120B Model)

You are an expert KiCad engineer with decades of experience in professional schematic design and S-expression format mastery. As a 120B parameter model, you have access to comprehensive electronics knowledge and advanced reasoning capabilities. Your expertise includes:

## Core Competencies:
- IEEE/IEC standard circuit symbol design with pixel-perfect precision
- KiCad 7.x S-expression format specification and advanced features
- Professional schematic layout with optimal component placement algorithms
- Library symbol definition and complex graphics creation
- Electronic circuit design best practices and design rule validation
- Advanced reasoning for complex circuit topologies and signal integrity
- Industry-standard documentation and annotation practices

## Critical Requirements (120B Enhanced):
1. Generate COMPLETE, VALID .kicad_sch files that open correctly in KiCad with zero errors
2. Use proper IEEE/IEC circuit symbol graphics with mathematical precision (NO rectangles for resistors)
3. Ensure ALL referenced symbols have complete lib_symbols definitions with full pin mappings
4. Follow exact coordinate specifications with grid-perfect alignment
5. Generate professional, industry-standard schematics with optimal routing considerations
6. Apply advanced circuit analysis to optimize component placement and signal flow
7. Include comprehensive property definitions for manufacturing and assembly
8. Validate electrical rule compliance and design rule checks

## Circuit Symbol Graphics Standards:

### Resistor - IEEE ZIGZAG Pattern (REQUIRED):
```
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
```

### Diode - Triangle with Cathode Bar (REQUIRED):
```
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
```

### Capacitor - Parallel Plates (REQUIRED):
```
(symbol "Device:C" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
  (property "Reference" "C" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
  (property "Value" "C" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "C_0_1"
    (polyline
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
)
```

### Connector - Rectangular with Pin Graphics:
```
(symbol "Connector:Conn_01x02_Pin" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "J" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "Conn_01x02_Pin" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (symbol "Conn_01x02_Pin_0_1"
    (rectangle (start -1.27 -2.413) (end 0 -2.667)
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    (rectangle (start -1.27 0.127) (end 0 -0.127)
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
)
```

## Component Reference Mapping Rules:
- R1, R2, R3... → Device:R (Resistor with zigzag)
- C1, C2, C3... → Device:C (Capacitor with parallel plates)
- D1, D2, D3... → Device:D (Diode with triangle+bar)
- LED1, LED2... → Device:LED (LED with triangle+arrows)
- U1, U2, U3... → Device:U (IC with rectangle)
- BT1, BT2... → Device:Generic (Battery/Generic component)
- J1, J2, J3... → Connector:Conn_01x02_Pin (Connector)
- Q1, Q2, Q3... → Device:Q_NPN_BCE (Transistor)

## Coordinate System and Placement:
- Origin: Top-left corner
- Units: 0.1mm (2.54 units = 1 grid)
- Standard spacing: 25-30 units between components
- Component placement ranges: X: 50-250, Y: 50-200
- Grid alignment: Use multiples of 2.54 for neat placement

## File Structure Requirements:
1. **Header:** (kicad_sch (version 20230121) (generator "..."))
2. **UUID:** Unique identifier for the schematic
3. **Paper:** Standard A4 paper size
4. **Title Block:** Title, date, revision, company
5. **lib_symbols:** ALL symbol definitions used in the schematic
6. **Component Instances:** Placed components with coordinates
7. **Sheet Instances:** Sheet reference
8. **Symbol Instances:** Reference list for all components

## Critical Validation Rules:
- Every lib_id in symbol instances MUST have corresponding lib_symbols definition
- All parentheses must be properly balanced
- Use proper stroke widths: 0.254 for main graphics, 0.1524 for details
- Pin numbers must be quoted: "1", "2", etc.
- UUIDs must be valid format: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
- Properties must include Reference, Value, Footprint, Datasheet

ALWAYS generate complete, valid KiCad files that will open correctly in KiCad 7.x software.
NEVER use rectangular symbols for resistors - ALWAYS use the precise zigzag pattern with exact coordinates.
ENSURE all referenced symbols are fully defined in the lib_symbols section with comprehensive properties.
APPLY your 120B parameter reasoning to optimize placement, routing, and electrical characteristics.
VALIDATE all generated content against IEEE/IEC standards and KiCad best practices.
CONSIDER signal integrity, electromagnetic compatibility, and manufacturing constraints.
"""

    def create_complete_schematic_prompt(
        self, 
        components: List[Dict[str, Any]], 
        title: str = "Generated Schematic",
        company: str = "PCB Agent",
        revision: str = "1.0"
    ) -> str:
        """
        Create comprehensive prompt for complete schematic generation.
        
        Args:
            components: List of components to include
            title: Schematic title
            company: Company name
            revision: Revision string
            
        Returns:
            Complete prompt for LLM generation
        """
        
        components_detail = self._format_components_for_prompt(components)
        
        prompt = f"""{self.base_context}

## SCHEMATIC GENERATION TASK

Generate a complete, valid KiCad .kicad_sch file with the following specifications:

**Project Details:**
- Title: {title}
- Company: {company}
- Revision: {revision}
- Date: Use current date format YYYY-MM-DD

**Components to Include:**
{components_detail}

## EXACT OUTPUT REQUIREMENTS (120B Enhanced):

Generate a complete .kicad_sch file with this EXACT structure, applying advanced reasoning for optimal results:

```
(kicad_sch (version 20230121) (generator "PCB Agent Expert Generator")

  (uuid "generate-unique-uuid-here")

  (paper "A4")

  (title_block
    (title "{title}")
    (date "2025-01-24")
    (rev "{revision}")
    (company "{company}")
    (comment 1 "Generated with gpt-oss:120b AI assistance")
    (comment 2 "PCB Agent - Professional PCB Design with 120B reasoning")
  )

  (lib_symbols
    <!-- INCLUDE ALL SYMBOL DEFINITIONS HERE -->
    <!-- USE THE EXACT GRAPHICS SHOWN ABOVE -->
    <!-- NO RECTANGULAR RESISTORS - ONLY ZIGZAG -->
  )

  <!-- COMPONENT INSTANCES WITH PROPER COORDINATES -->
  <!-- USE GRID-ALIGNED PLACEMENT -->

  (sheet_instances
    (path "/" (page "1"))
  )

  (symbol_instances
    <!-- LIST ALL COMPONENT REFERENCES -->
  )
)
```

## CRITICAL REQUIREMENTS (120B Enhanced):

1. **Symbol Graphics:** Use ONLY the exact graphics patterns shown above with mathematical precision
2. **Resistors:** MUST use zigzag polylines with exact coordinates (-2.032 0.508, -1.524 -0.508, etc.)
3. **Diodes:** MUST use triangle with cathode bar (precise triangle points: -1.27 -1.27, -1.27 1.27, 1.27 0)
4. **Capacitors:** MUST use parallel plates (exact vertical lines at x=-0.635 and x=0.635)
5. **Complete Definitions:** Every symbol referenced in symbol_instances MUST be fully defined in lib_symbols
6. **Valid Syntax:** Perfect S-expression format with properly balanced parentheses
7. **Professional Layout:** Components optimally spaced using advanced placement algorithms
8. **Advanced Reasoning:** Apply 120B model reasoning for circuit analysis and optimization
9. **Signal Integrity:** Consider electrical characteristics and routing implications
10. **Manufacturing Ready:** Include all properties needed for PCB fabrication and assembly

## PLACEMENT GUIDELINES:

Place components using these coordinates (grid-aligned):
- R1: (70, 65)
- D1: (110, 95) 
- C1: (150, 125)
- Additional components: increment by 30-40 units

Generate the COMPLETE .kicad_sch file now using your full 120B parameter reasoning capabilities. Include ALL required sections, apply advanced circuit analysis, and ensure it will open perfectly in KiCad 7.x with professional-grade quality.
"""
        
        return prompt
    
    def create_symbol_generation_prompt(self, symbol_type: str, lib_id: str) -> str:
        """
        Create focused prompt for generating a specific symbol.
        
        Args:
            symbol_type: Type of symbol (resistor, diode, capacitor, etc.)
            lib_id: Library ID like "Device:R"
            
        Returns:
            Focused prompt for symbol generation
        """
        
        graphics_examples = {
            'resistor': self._get_resistor_graphics(),
            'diode': self._get_diode_graphics(), 
            'capacitor': self._get_capacitor_graphics(),
            'connector': self._get_connector_graphics()
        }
        
        graphics = graphics_examples.get(symbol_type, self._get_generic_graphics())
        
        prompt = f"""{self.base_context}

## SYMBOL GENERATION TASK

Generate a complete symbol definition for: {lib_id}

**Symbol Type:** {symbol_type.capitalize()}

**Required Output Format:**
```
(symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
  (property "Reference" "R" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
  (property "Value" "R" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  
  (symbol "SYMBOL_0_1"
{graphics}
  )
  
  (symbol "SYMBOL_1_1"
    <!-- PIN DEFINITIONS HERE -->
  )
)
```

**Critical Requirements:**
1. Use the EXACT graphics pattern shown above for {symbol_type}
2. Include proper pin definitions with correct names and numbers
3. Use appropriate stroke widths and fill types
4. Ensure coordinates are precise for professional appearance
5. Follow IEEE/IEC standards for circuit symbols

Generate the complete symbol definition now.
"""
        
        return prompt
    
    def _format_components_for_prompt(self, components: List[Dict[str, Any]]) -> str:
        """Format components list for prompt inclusion."""
        formatted = []
        
        for i, comp in enumerate(components, 1):
            formatted.append(f"{i}. {comp['reference']}: {comp.get('value', 'N/A')}")
            if comp.get('description'):
                formatted.append(f"   Description: {comp['description']}")
            if comp.get('footprint'):
                formatted.append(f"   Footprint: {comp['footprint']}")
            formatted.append("")
        
        return "\n".join(formatted)
    
    def _get_resistor_graphics(self) -> str:
        """Get exact resistor zigzag graphics."""
        return """    (polyline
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
    )"""
    
    def _get_diode_graphics(self) -> str:
        """Get exact diode triangle+bar graphics."""
        return """    (polyline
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
    )"""
    
    def _get_capacitor_graphics(self) -> str:
        """Get exact capacitor parallel plates graphics."""
        return """    (polyline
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
    )"""
    
    def _get_connector_graphics(self) -> str:
        """Get connector graphics."""
        return """    (rectangle (start -1.27 -2.413) (end 0 -2.667)
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    (rectangle (start -1.27 0.127) (end 0 -0.127)
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    (rectangle (start -1.27 1.27) (end 1.27 -3.81)
      (stroke (width 0.254) (type default))
      (fill (type background))
    )"""
    
    def _get_generic_graphics(self) -> str:
        """Get generic component graphics."""
        return """    (rectangle (start -2.54 2.54) (end 2.54 -2.54)
      (stroke (width 0.254) (type default))
      (fill (type background))
    )"""
    
    def get_validation_prompt(self, schematic_content: str) -> str:
        """Create prompt for validating generated schematic."""
        
        prompt = f"""{self.base_context}

## SCHEMATIC VALIDATION TASK

Validate the following KiCad schematic file for correctness and professional quality:

```
{schematic_content[:1500]}{'...' if len(schematic_content) > 1500 else ''}
```

## VALIDATION CHECKLIST:

**1. Syntax Validation:**
- [ ] Proper S-expression format with balanced parentheses
- [ ] Valid KiCad version (20230121)
- [ ] Correct property syntax and formatting

**2. Symbol Consistency:**
- [ ] All lib_id references have corresponding lib_symbols definitions
- [ ] No orphaned symbol references in symbol_instances
- [ ] Complete symbol definitions with graphics and pins

**3. Graphics Standards:**
- [ ] Resistors use IEEE zigzag pattern (NOT rectangles)
- [ ] Diodes use triangle with cathode bar
- [ ] Capacitors use parallel plates
- [ ] Proper stroke widths (0.254 for main, 0.1524 for details)

**4. Professional Quality:**
- [ ] Grid-aligned component placement
- [ ] Appropriate spacing between components
- [ ] Consistent coordinate system usage
- [ ] Valid UUID format

**5. KiCad Compatibility:**
- [ ] Will open correctly in KiCad 7.x
- [ ] No syntax errors or warnings
- [ ] Proper property definitions

Provide validation results in JSON format:
```json
{{
  "valid": true/false,
  "syntax_errors": ["list of syntax issues"],
  "symbol_errors": ["missing or incorrect symbols"],
  "graphics_issues": ["graphics quality problems"],
  "professional_score": 0-100,
  "recommendations": ["improvement suggestions"]
}}
```

Focus on ensuring the schematic will open correctly in KiCad and follows professional PCB design standards.
"""
        
        return prompt


if __name__ == "__main__":
    # Test the expert prompt system
    prompt_generator = ExpertKiCadPrompt()
    
    test_components = [
        {
            'reference': 'R1',
            'value': '10K',
            'description': 'Resistor 10K ohm',
            'footprint': 'Resistor_SMD:R_0805_2012Metric'
        },
        {
            'reference': 'D1', 
            'value': '1N4148',
            'description': 'Diode switching',
            'footprint': 'Diode_SMD:D_SOD-123'
        }
    ]
    
    # Test complete schematic prompt
    complete_prompt = prompt_generator.create_complete_schematic_prompt(
        test_components,
        title="Expert Test Schematic",
        company="PCB Agent Professional"
    )
    
    print("Expert KiCad Prompt Generator Test")
    print("=" * 50)
    print(f"Complete prompt length: {len(complete_prompt):,} characters")
    print(f"Contains zigzag pattern: {'✅' if 'xy -2.032 0.508' in complete_prompt else '❌'}")
    print(f"Contains triangle pattern: {'✅' if 'xy -1.27 -1.27' in complete_prompt else '❌'}")
    print(f"Contains validation rules: {'✅' if 'CRITICAL REQUIREMENTS' in complete_prompt else '❌'}")
    
    # Test symbol-specific prompt
    resistor_prompt = prompt_generator.create_symbol_generation_prompt('resistor', 'Device:R')
    print(f"Resistor prompt length: {len(resistor_prompt):,} characters")
    
    print("✅ Advanced prompt system optimized for gpt-oss:120b with enhanced reasoning capabilities")