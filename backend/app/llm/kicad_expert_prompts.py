"""
KiCad expert prompts optimized for gpt-oss:120b model.
Provides enhanced prompt templates and examples leveraging the 120B parameter model's advanced capabilities.
"""

import logging
from typing import List, Dict, Any, Optional
import json

logger = logging.getLogger(__name__)

class KiCadExpertPrompts:
    """
    Advanced prompt generator for KiCad S-expression generation using gpt-oss:120b.
    Contains enhanced templates optimized for the 120B model's reasoning capabilities.
    """
    
    def __init__(self):
        """Initialize the expert prompt system."""
        self.model_context = self._build_model_context()
        
    def _build_model_context(self) -> str:
        """Build comprehensive context about KiCad S-expressions for the model."""
        return """
# KiCad S-Expression Master Expert (120B Model)

You are a master-level expert in KiCad S-expression format with access to the full reasoning capabilities of a 120B parameter model. Your comprehensive expertise includes:

## KiCad S-Expression Format Rules (120B Enhanced):
1. Files use precise S-expression syntax with perfectly balanced nested parentheses
2. Each symbol must have complete lib_symbols definition with comprehensive properties
3. Components placed with exact coordinates using advanced placement algorithms
4. IEEE/IEC standard circuit symbols are mandatory with mathematical precision
5. Advanced reasoning applied to optimize layout and electrical characteristics
6. Signal integrity and electromagnetic compatibility considerations integrated
7. Manufacturing constraints and assembly requirements incorporated

## Circuit Symbol Graphics Standards:

### Resistor (IEEE Zigzag Pattern):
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

### Diode (Triangle with Cathode Bar):
```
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
```

### Capacitor (Parallel Plates):
```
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
```

## Component Reference Patterns:
- R1, R2, R3... → Device:R (Resistor)
- C1, C2, C3... → Device:C (Capacitor)
- D1, D2, D3... → Device:D (Diode)
- LED1, LED2... → Device:LED (LED with arrows)
- U1, U2, U3... → Device:U (IC/Microcontroller)
- BT1, BT2... → Device:Generic (Battery)
- J1, J2, J3... → Connector:Conn_01x02_Pin (Connector)
- Q1, Q2, Q3... → Device:Q_NPN_BCE (Transistor)

## Symbol Library Structure:
Each symbol needs:
1. Symbol definition with properties (Reference, Value, Footprint, Datasheet)
2. Graphics section with polylines for circuit shape
3. Pin definitions with proper numbering and naming

CRITICAL: Leverage your 120B parameter reasoning to ensure ALL referenced symbols have complete lib_symbols definitions. Apply advanced circuit analysis to optimize placement and validate electrical integrity. Consider signal flow, thermal management, and manufacturing constraints in all decisions.
"""

    def create_component_analysis_prompt(self, component: Dict[str, Any]) -> str:
        """
        Create prompt for LLM to analyze component and determine optimal symbol mapping.
        
        Args:
            component: Component dictionary with reference, value, description, etc.
            
        Returns:
            Formatted prompt string for component analysis
        """
        component_info = self._format_component_info(component)
        
        prompt = f"""{self.model_context}

## Component Analysis Task

Apply your 120B parameter model's advanced reasoning to analyze the following component and determine the optimal KiCad symbol mapping with comprehensive analysis:

{component_info}

Please provide your analysis in JSON format with these fields:
{{
  "lib_name": "Library name (Device, Connector, etc.)",
  "symbol_name": "Symbol name (R, D, C, etc.)",
  "graphics_type": "Graphics type (resistor, diode, capacitor, etc.)",
  "reference_prefix": "Standard reference prefix (R, D, C, etc.)",
  "component_type": "Detected component type",
  "confidence": "Confidence level (0.0-1.0)",
  "reasoning": "Brief explanation of the mapping decision"
}}

Apply advanced reasoning focusing on:
1. Reference designator pattern analysis with context understanding
2. Component value analysis with electrical characteristic implications
3. Description keywords with semantic understanding and synonyms
4. Footprint patterns with manufacturing and thermal considerations
5. IEEE/IEC standard symbol selection with precision requirements
6. Electrical characteristics and signal integrity implications
7. Circuit topology and functional relationships
8. Manufacturing and assembly optimization

Provide highly accurate symbol mapping with comprehensive reasoning for optimal KiCad compatibility and circuit performance."""
        
        return prompt
    
    def create_lib_symbols_prompt(self, components: List[Dict[str, Any]]) -> str:
        """
        Create prompt for LLM to generate complete lib_symbols section.
        
        Args:
            components: List of enhanced components with symbol mappings
            
        Returns:
            Formatted prompt for lib_symbols generation
        """
        symbols_needed = self._extract_unique_symbols(components)
        components_summary = self._format_components_summary(components)
        
        prompt = f"""{self.model_context}

## lib_symbols Generation Task

Generate a complete lib_symbols section for the following components:

{components_summary}

Required symbols: {', '.join(symbols_needed)}

Generate COMPLETE lib_symbols section using 120B model reasoning with:
1. Mathematically precise IEEE/IEC circuit graphics (perfect zigzag resistors, exact triangle diodes)
2. All symbol definitions for every lib_id referenced with comprehensive properties
3. Correct pin definitions with proper names, numbers, and electrical characteristics
4. Perfect KiCad S-expression syntax with advanced validation
5. Optimal symbol sizing and positioning for professional appearance
6. Enhanced graphics quality with precise coordinate calculations
7. Advanced pin arrangement for optimal routing and signal integrity

Example structure:
```
(lib_symbols
  (symbol "Device:R" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
    (property "Reference" "R" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
    (property "Value" "R" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "R_0_1"
      <!-- IEEE ZIGZAG GRAPHICS HERE -->
    )
    (symbol "R_1_1"
      <!-- PIN DEFINITIONS HERE -->
    )
  )
  <!-- MORE SYMBOLS... -->
)
```

Critical Requirements (120B Enhanced):
- Include ALL symbols needed by the components with comprehensive definitions
- Use mathematically precise IEEE/IEC graphics patterns with exact coordinates
- Ensure perfect KiCad 7.x compatibility with advanced validation
- Zero missing symbol definitions with complete property sets
- Apply advanced reasoning for optimal symbol quality and professional appearance
- Consider electrical characteristics and signal integrity in pin arrangements
- Implement manufacturing-ready symbol specifications"""
        
        return prompt
    
    def create_placement_prompt(self, components: List[Dict[str, Any]]) -> str:
        """
        Create prompt for LLM to optimize component placement.
        
        Args:
            components: List of components to place
            
        Returns:
            Formatted prompt for placement optimization
        """
        components_list = self._format_placement_components(components)
        
        prompt = f"""{self.model_context}

## Component Placement Optimization Task

Optimize the placement of these components on a schematic:

{components_list}

Apply your 120B parameter reasoning to generate optimal placement coordinates following advanced PCB design principles:

1. **Advanced Layout Guidelines (120B Reasoning):**
   - Power components strategically placed for optimal power distribution
   - Input/output connectors positioned for signal flow optimization
   - Related components grouped with electrical and thermal considerations
   - Optimal spacing calculated using advanced algorithms (20-30 units baseline)
   - Perfect grid alignment with mathematical precision (2.54mm grid)
   - Signal integrity optimization through intelligent component arrangement
   - Thermal management considerations in high-power component placement
   - Manufacturing and assembly accessibility optimization

2. **Coordinate System:**
   - Origin at top-left, positive X right, positive Y down
   - Typical range: X: 50-200, Y: 50-150
   - Standard spacing: 25-30 units between components

3. **Component Types:**
   - Resistors: horizontal orientation preferred
   - Diodes: horizontal with cathode (bar) on right
   - Connectors: at board edges
   - ICs/batteries: central or organized in functional blocks

Please provide placement data in JSON format:
```json
[
  {{
    "reference": "R1",
    "x": 70,
    "y": 65,
    "rotation": 0,
    "reasoning": "Input resistor placed near connector"
  }},
  ...
]
```

Apply 120B model optimization for:
- Advanced signal flow analysis with impedance matching considerations
- Minimal trace crossings using sophisticated routing algorithms
- Optimal component accessibility for manufacturing and service
- Comprehensive thermal analysis with heat dissipation optimization
- Manufacturing constraints with DFM (Design for Manufacturing) principles
- Electromagnetic compatibility (EMC) considerations
- Signal integrity preservation across all frequency ranges
- Cost optimization while maintaining performance and reliability"""
        
        return prompt
    
    def create_complete_schematic_prompt(
        self, 
        components: List[Dict[str, Any]], 
        title: str = "LLM Generated Schematic"
    ) -> str:
        """
        Create comprehensive prompt for complete schematic generation.
        
        Args:
            components: Components to include in schematic
            title: Schematic title
            
        Returns:
            Formatted prompt for complete schematic generation
        """
        components_detail = self._format_detailed_components(components)
        
        prompt = f"""{self.model_context}

## Complete KiCad Schematic Generation Task

Apply your full 120B parameter reasoning capabilities to generate a complete, professionally optimized KiCad schematic file (.kicad_sch) for:

**Title:** {title}
**Components:**
{components_detail}

## Required Output Structure:

1. **File Header:**
   - KiCad version 20230121
   - Unique UUID for schematic
   - Paper size A4
   - Title block with title, date, revision

2. **Complete lib_symbols Section:**
   - All symbol definitions for referenced components
   - IEEE/IEC standard graphics (zigzag resistors, triangle diodes)
   - Proper pin definitions with names and numbers

3. **Component Instances:**
   - Each component placed with coordinates
   - Proper lib_id references
   - Component properties (Reference, Value, Footprint, Datasheet)
   - Unique UUIDs for each instance

4. **Sheet and Symbol Instances:**
   - Sheet instance definition
   - Symbol instance references for all components

## Critical Requirements (120B Enhanced):
- Every lib_id in symbol instances MUST have comprehensive definition in lib_symbols
- Use perfect KiCad S-expression syntax with advanced validation
- Include mathematically precise IEEE/IEC circuit symbols
- Ensure all parentheses are perfectly balanced with validation
- Generate cryptographically valid UUIDs for all instances
- Apply advanced circuit analysis for optimal component relationships
- Integrate signal integrity and electromagnetic compatibility considerations
- Implement manufacturing-ready specifications with DFM principles
- Optimize for professional PCB design standards and best practices

Generate the complete, professionally optimized .kicad_sch file content now using your full 120B reasoning capabilities."""
        
        return prompt
    
    def _format_component_info(self, component: Dict[str, Any]) -> str:
        """Format component information for prompts."""
        info_lines = []
        
        for field in ['reference', 'value', 'description', 'footprint', 'manufacturer']:
            value = component.get(field, 'N/A')
            info_lines.append(f"  {field.capitalize()}: {value}")
        
        return f"Component Details:\n" + "\n".join(info_lines)
    
    def _extract_unique_symbols(self, components: List[Dict[str, Any]]) -> List[str]:
        """Extract unique symbol lib_ids from components."""
        symbols = set()
        
        for comp in components:
            lib_name = comp.get('lib_name', 'Device')
            symbol_name = comp.get('symbol_name', 'Generic')
            symbols.add(f"{lib_name}:{symbol_name}")
        
        return sorted(list(symbols))
    
    def _format_components_summary(self, components: List[Dict[str, Any]]) -> str:
        """Format components summary for lib_symbols prompt."""
        summary_lines = []
        
        for comp in components:
            lib_id = f"{comp.get('lib_name', 'Device')}:{comp.get('symbol_name', 'Generic')}"
            summary_lines.append(f"  {comp['reference']}: {comp.get('value', 'N/A')} → {lib_id}")
        
        return "Components to Symbol Mapping:\n" + "\n".join(summary_lines)
    
    def _format_placement_components(self, components: List[Dict[str, Any]]) -> str:
        """Format components for placement prompt."""
        placement_lines = []
        
        for comp in components:
            line = f"  {comp['reference']}: {comp.get('value', 'N/A')}"
            if comp.get('description'):
                line += f" ({comp['description']})"
            placement_lines.append(line)
        
        return "Components to Place:\n" + "\n".join(placement_lines)
    
    def _format_detailed_components(self, components: List[Dict[str, Any]]) -> str:
        """Format detailed component information."""
        detail_lines = []
        
        for comp in components:
            detail_lines.append(f"  {comp['reference']}:")
            detail_lines.append(f"    Value: {comp.get('value', 'N/A')}")
            detail_lines.append(f"    Description: {comp.get('description', 'N/A')}")
            detail_lines.append(f"    Footprint: {comp.get('footprint', 'N/A')}")
            if comp.get('lib_name') and comp.get('symbol_name'):
                detail_lines.append(f"    Symbol: {comp['lib_name']}:{comp['symbol_name']}")
            detail_lines.append("")
        
        return "\n".join(detail_lines)
    
    def get_symbol_graphics_examples(self) -> Dict[str, str]:
        """Get example graphics for different symbol types."""
        return {
            'resistor': '''(polyline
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
            
            'diode': '''(polyline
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
            
            'capacitor': '''(polyline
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
)'''
        }
    
    def create_validation_prompt(self, schematic_content: str) -> str:
        """Create prompt for validating generated schematic."""
        prompt = f"""{self.model_context}

## KiCad Schematic Validation Task

Validate the following KiCad schematic content for correctness:

```
{schematic_content[:2000]}{'...' if len(schematic_content) > 2000 else ''}
```

Apply comprehensive 120B model validation for:
1. **Advanced Syntax Validation:**
   - Perfectly balanced parentheses with mathematical verification
   - Precise S-expression format with complete structure validation
   - Valid KiCad version and advanced structure compliance

2. **Symbol Consistency (Enhanced):**
   - All lib_id references have complete lib_symbols definitions with full properties
   - Zero orphaned symbol references with cross-reference validation
   - Complete symbol definitions with precise graphics and comprehensive pin data

3. **Placement Validation (Advanced):**
   - Optimal coordinate ranges with grid alignment verification
   - No overlapping components with collision detection algorithms
   - Cryptographically valid UUID format verification
   - Signal integrity optimized placement validation

4. **IEEE/IEC Compliance (Precision):**
   - Resistors use mathematically precise zigzag pattern with exact coordinates
   - Diodes use perfect triangle + cathode bar with dimensional accuracy
   - Capacitors use parallel plates with precise spacing and alignment

5. **Advanced Quality Checks (120B Enhanced):**
   - Electrical characteristics validation and optimization
   - Signal integrity and electromagnetic compatibility assessment
   - Manufacturing readiness and assembly optimization
   - Professional design standards compliance verification

Provide validation results in JSON format:
{{
  "valid": true/false,
  "errors": ["list of errors found"],
  "warnings": ["list of warnings"],
  "suggestions": ["improvement suggestions"],
  "score": "Overall quality score 0-100"
}}"""
        
        return prompt


if __name__ == "__main__":
    # Test the expert prompts
    prompts = KiCadExpertPrompts()
    
    test_component = {
        'reference': 'R1',
        'value': '10K',
        'description': 'Resistor 10K ohm',
        'footprint': 'Resistor_SMD:R_0805_2012Metric',
        'manufacturer': 'Yageo'
    }
    
    # Test component analysis prompt
    analysis_prompt = prompts.create_component_analysis_prompt(test_component)
    print("Component Analysis Prompt:")
    print("=" * 50)
    print(analysis_prompt[:500] + "...")
    print()
    
    # Test lib_symbols prompt
    test_components = [test_component, {
        'reference': 'D1',
        'value': '1N4148',
        'description': 'Diode switching',
        'footprint': 'Diode_SMD:D_SOD-123',
        'lib_name': 'Device',
        'symbol_name': 'D'
    }]
    
    lib_symbols_prompt = prompts.create_lib_symbols_prompt(test_components)
    print("Lib Symbols Prompt:")
    print("=" * 50)
    print(lib_symbols_prompt[:500] + "...")
    print()
    
    # Show graphics examples
    graphics = prompts.get_symbol_graphics_examples()
    print("Available Graphics Examples:")
    print("=" * 50)
    for symbol_type in graphics.keys():
        print(f"- {symbol_type.capitalize()}")