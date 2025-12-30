"""
Component-specific symbol prompts for gpt-oss:120b.
Provides detailed prompts with exact coordinates and specifications for each component type.
Optimized for the high-performance gpt-oss:120b model (120 billion parameters).
"""

import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

class ComponentSymbolPrompts:
    """
    Component-specific prompt generator for high-quality KiCad symbol generation.
    Each component type has optimized prompts with exact coordinate specifications.
    """
    
    def __init__(self):
        """Initialize component symbol prompt system."""
        self.base_instructions = self._build_base_instructions()
    
    def _build_base_instructions(self) -> str:
        """Build base instructions for all component symbols."""
        return """
# Component Symbol Generation Expert

You are a KiCad symbol design specialist. Generate IEEE/IEC standard circuit symbols with:
- Exact coordinate specifications
- Proper stroke widths and fill types
- Professional pin naming and numbering
- Valid S-expression syntax
- KiCad 7.x compatibility

## Standard Specifications:
- Main graphics stroke width: 0.254
- Detail graphics stroke width: 0.1524
- Grid alignment: 2.54 units (0.1 inch)
- Pin length: 2.54 units minimum
- Symbol size: Typically ±2.54 units from center

## Property Format:
All symbols must include these properties:
- Reference: Component designator (R, D, C, etc.)
- Value: Component value field
- Footprint: PCB footprint reference (hidden)
- Datasheet: Documentation link (hidden)
"""

    def get_resistor_prompt(self, lib_id: str = "Device:R", reference: str = "R") -> str:
        """
        Generate detailed prompt for IEEE zigzag resistor symbol.
        
        Args:
            lib_id: Library identifier (e.g., "Device:R")
            reference: Reference designator (e.g., "R")
            
        Returns:
            Complete prompt for resistor symbol generation
        """
        
        prompt = f"""{self.base_instructions}

## RESISTOR SYMBOL GENERATION

Create a complete IEEE standard resistor symbol with zigzag pattern.

**Symbol ID:** {lib_id}
**Reference:** {reference}

**EXACT COORDINATES REQUIRED:**

Generate this EXACT symbol definition:

```
(symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
  (property "Reference" "{reference}" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
  (property "Value" "{reference}" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  
  (symbol "{reference}_0_1"
    (polyline
      (pts
        (xy -2.54 0)      # Start point (left terminal)
        (xy -2.032 0.508) # First zigzag peak UP
        (xy -1.524 -0.508)# First zigzag valley DOWN
        (xy -1.016 0.508) # Second zigzag peak UP
        (xy -0.508 -0.508)# Second zigzag valley DOWN
        (xy 0 0.508)      # Center peak UP
        (xy 0.508 -0.508) # Third zigzag valley DOWN
        (xy 1.016 0.508)  # Third zigzag peak UP
        (xy 1.524 -0.508) # Fourth zigzag valley DOWN
        (xy 2.032 0.508)  # Fourth zigzag peak UP
        (xy 2.54 0)       # End point (right terminal)
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
  )
  
  (symbol "{reference}_1_1"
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

**Critical Requirements:**
1. EXACT zigzag coordinates as specified above
2. 8 peaks/valleys for professional appearance
3. ±0.508 units amplitude for proper visibility
4. Stroke width 0.254 for main graphics
5. Vertical pin orientation (pins at top/bottom)
6. Grid-aligned coordinates (multiples of 0.508)

Generate the complete resistor symbol with these exact specifications.
"""
        
        return prompt
    
    def get_diode_prompt(self, lib_id: str = "Device:D", reference: str = "D") -> str:
        """
        Generate detailed prompt for IEEE triangle diode symbol.
        
        Args:
            lib_id: Library identifier (e.g., "Device:D")
            reference: Reference designator (e.g., "D")
            
        Returns:
            Complete prompt for diode symbol generation
        """
        
        prompt = f"""{self.base_instructions}

## DIODE SYMBOL GENERATION

Create a complete IEEE standard diode symbol with triangle and cathode bar.

**Symbol ID:** {lib_id}
**Reference:** {reference}

**EXACT COORDINATES REQUIRED:**

Generate this EXACT symbol definition:

```
(symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "{reference}" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "{reference}" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  
  (symbol "{reference}_0_1"
    # Anode lead (left side)
    (polyline
      (pts
        (xy -2.54 0)    # Anode terminal
        (xy -1.27 0)    # Connection to triangle
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    
    # Cathode lead (right side)
    (polyline
      (pts
        (xy 1.27 0)     # Connection from cathode bar
        (xy 2.54 0)     # Cathode terminal
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    
    # Triangle (anode side) - FILLED
    (polyline
      (pts
        (xy -1.27 -1.27) # Triangle bottom left
        (xy -1.27 1.27)  # Triangle top left
        (xy 1.27 0)      # Triangle apex (cathode side)
        (xy -1.27 -1.27) # Close triangle
      )
      (stroke (width 0.254) (type default))
      (fill (type outline))
    )
    
    # Cathode bar (vertical line)
    (polyline
      (pts
        (xy 1.27 -1.27)  # Cathode bar bottom
        (xy 1.27 1.27)   # Cathode bar top
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
  )
  
  (symbol "{reference}_1_1"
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

**Critical Requirements:**
1. Triangle points EXACTLY at specified coordinates
2. Triangle MUST be filled (type outline)
3. Cathode bar is vertical line at x=1.27
4. Proper pin naming: K=Kathode(1), A=Anode(2)
5. Horizontal pin orientation
6. Triangle apex points toward cathode (right)
7. All coordinates grid-aligned to 1.27 units

Generate the complete diode symbol with these exact specifications.
"""
        
        return prompt
    
    def get_capacitor_prompt(self, lib_id: str = "Device:C", reference: str = "C") -> str:
        """
        Generate detailed prompt for parallel plate capacitor symbol.
        
        Args:
            lib_id: Library identifier (e.g., "Device:C")
            reference: Reference designator (e.g., "C")
            
        Returns:
            Complete prompt for capacitor symbol generation
        """
        
        prompt = f"""{self.base_instructions}

## CAPACITOR SYMBOL GENERATION

Create a complete IEEE standard capacitor symbol with parallel plates.

**Symbol ID:** {lib_id}
**Reference:** {reference}

**EXACT COORDINATES REQUIRED:**

Generate this EXACT symbol definition:

```
(symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
  (property "Reference" "{reference}" (at 2.54 3.81 0) (effects (font (size 1.27 1.27))))
  (property "Value" "{reference}" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  
  (symbol "{reference}_0_1"
    # Left lead to first plate
    (polyline
      (pts
        (xy -2.54 0)     # Left terminal
        (xy -0.635 0)    # Connection to left plate
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    
    # Right lead from second plate
    (polyline
      (pts
        (xy 0.635 0)     # Connection from right plate
        (xy 2.54 0)      # Right terminal
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    
    # Left plate (vertical line)
    (polyline
      (pts
        (xy -0.635 -2.54) # Left plate bottom
        (xy -0.635 2.54)  # Left plate top
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    
    # Right plate (vertical line)
    (polyline
      (pts
        (xy 0.635 -2.54)  # Right plate bottom
        (xy 0.635 2.54)   # Right plate top
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
  )
  
  (symbol "{reference}_1_1"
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

**Critical Requirements:**
1. Two vertical parallel plates at x=-0.635 and x=0.635
2. Plate separation: 1.27 units (standard grid)
3. Plate height: 5.08 units (±2.54 from center)
4. Horizontal leads to terminals at ±2.54
5. Vertical pin orientation (pins at top/bottom)
6. Symmetric design around origin
7. All coordinates grid-aligned

Generate the complete capacitor symbol with these exact specifications.
"""
        
        return prompt
    
    def get_connector_prompt(self, lib_id: str = "Connector:Conn_01x02_Pin", reference: str = "J") -> str:
        """
        Generate detailed prompt for 2-pin connector symbol.
        
        Args:
            lib_id: Library identifier
            reference: Reference designator (e.g., "J")
            
        Returns:
            Complete prompt for connector symbol generation
        """
        
        prompt = f"""{self.base_instructions}

## CONNECTOR SYMBOL GENERATION

Create a complete 2-pin connector symbol with rectangular housing and pin graphics.

**Symbol ID:** {lib_id}
**Reference:** {reference}

**EXACT COORDINATES REQUIRED:**

Generate this EXACT symbol definition:

```
(symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "{reference}" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "Conn_01x02_Pin" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  
  (symbol "Conn_01x02_Pin_0_1"
    # Pin 1 socket (top pin)
    (rectangle (start -1.27 0.127) (end 0 -0.127)
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    
    # Pin 2 socket (bottom pin)
    (rectangle (start -1.27 -2.413) (end 0 -2.667)
      (stroke (width 0.1524) (type default))
      (fill (type none))
    )
    
    # Main connector housing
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

**Critical Requirements:**
1. Main housing: rectangle from (-1.27, 1.27) to (1.27, -3.81)
2. Pin sockets: small rectangles showing pin locations
3. Pin 1 at y=0, Pin 2 at y=-2.54 (standard 2.54 spacing)
4. Background fill for housing visibility
5. Detailed pin graphics with 0.1524 stroke width
6. Horizontal pin orientation with proper length (3.81)
7. Clear pin naming: Pin_1, Pin_2

Generate the complete connector symbol with these exact specifications.
"""
        
        return prompt
    
    def get_led_prompt(self, lib_id: str = "Device:LED", reference: str = "D") -> str:
        """
        Generate detailed prompt for LED symbol with light arrows.
        
        Args:
            lib_id: Library identifier
            reference: Reference designator
            
        Returns:
            Complete prompt for LED symbol generation
        """
        
        prompt = f"""{self.base_instructions}

## LED SYMBOL GENERATION

Create a complete LED symbol with triangle, cathode bar, and light arrows.

**Symbol ID:** {lib_id}
**Reference:** {reference}

**EXACT COORDINATES REQUIRED:**

Generate this EXACT symbol definition:

```
(symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 1.016) hide) (in_bom yes) (on_board yes)
  (property "Reference" "{reference}" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
  (property "Value" "LED" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
  
  (symbol "LED_0_1"
    # Base diode structure (same as regular diode)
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
    
    # Light arrow 1 (upper)
    (polyline
      (pts
        (xy -0.635 1.905)    # Arrow start
        (xy 0.635 3.175)     # Arrow end
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 0.635 3.175)     # Arrow tip
        (xy 0.127 2.667)     # Arrow head left
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 0.635 3.175)     # Arrow tip
        (xy 0.127 3.175)     # Arrow head right
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    
    # Light arrow 2 (lower)
    (polyline
      (pts
        (xy 0.508 1.905)     # Arrow start
        (xy 1.778 3.175)     # Arrow end
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 1.778 3.175)     # Arrow tip
        (xy 1.27 2.667)      # Arrow head left
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
    (polyline
      (pts
        (xy 1.778 3.175)     # Arrow tip
        (xy 1.27 3.175)      # Arrow head right
      )
      (stroke (width 0.254) (type default))
      (fill (type none))
    )
  )
  
  (symbol "LED_1_1"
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

**Critical Requirements:**
1. Base diode triangle and cathode bar (same as regular diode)
2. Two light arrows pointing outward (showing light emission)
3. Arrow heads with proper angle and size
4. Arrows positioned above the diode symbol
5. Standard diode pin naming: K(1), A(2)
6. All graphics use 0.254 stroke width
7. Professional appearance with clear light indication

Generate the complete LED symbol with these exact specifications.
"""
        
        return prompt
    
    def get_generic_prompt(self, lib_id: str = "Device:Generic", reference: str = "U") -> str:
        """
        Generate prompt for generic component symbol.
        
        Args:
            lib_id: Library identifier
            reference: Reference designator
            
        Returns:
            Complete prompt for generic symbol generation
        """
        
        prompt = f"""{self.base_instructions}

## GENERIC COMPONENT SYMBOL GENERATION

Create a generic component symbol with rectangular housing and connection points.

**Symbol ID:** {lib_id}
**Reference:** {reference}

Generate a simple rectangular symbol suitable for batteries, ICs, or unknown components.
Include proper connection points and clear labeling area.

**Requirements:**
1. Rectangular main body (±2.54 units from center)
2. Connection circles or terminals
3. Text area for component labeling
4. Standard 2-pin configuration
5. Professional appearance

Generate the complete generic symbol definition.
"""
        
        return prompt
    
    def get_symbol_prompt_by_type(self, component_type: str, lib_id: str, reference: str) -> str:
        """
        Get appropriate prompt based on component type.
        
        Args:
            component_type: Type of component (resistor, diode, etc.)
            lib_id: Library identifier
            reference: Reference designator
            
        Returns:
            Appropriate prompt for the component type
        """
        
        prompt_map = {
            'resistor': self.get_resistor_prompt,
            'diode': self.get_diode_prompt,
            'capacitor': self.get_capacitor_prompt,
            'connector': self.get_connector_prompt,
            'led': self.get_led_prompt,
            'generic': self.get_generic_prompt
        }
        
        prompt_func = prompt_map.get(component_type.lower(), self.get_generic_prompt)
        return prompt_func(lib_id, reference)
    
    def get_component_mapping_guidelines(self) -> str:
        """Get component reference to symbol type mapping guidelines."""
        
        return """
# Component Reference to Symbol Type Mapping

Use these guidelines to determine the appropriate symbol type:

## Reference Pattern Mapping:
- R1, R2, R3... → resistor (Device:R with zigzag)
- C1, C2, C3... → capacitor (Device:C with parallel plates)
- D1, D2, D3... → diode (Device:D with triangle+bar)
- LED1, LED2... → led (Device:LED with triangle+arrows)
- U1, U2, U3... → generic (Device:U with rectangle)
- BT1, BT2... → generic (Device:Generic for batteries)
- J1, J2, J3... → connector (Connector:Conn_01x02_Pin)
- Q1, Q2, Q3... → generic (Device:Q_NPN_BCE for transistors)

## Value Pattern Analysis:
- "10K", "4.7K", "100R" → resistor
- "100nF", "10uF", "1000pF" → capacitor
- "1N4148", "1N4007" → diode
- "Red LED", "Green LED" → led
- "3.7V", "Battery" → generic (battery)
- "CONN", "Header", "Pin" → connector

## Description Keywords:
- "resistor", "ohm", "resistance" → resistor
- "capacitor", "cap", "farad" → capacitor
- "diode", "rectifier" → diode
- "LED", "light", "emitting" → led
- "battery", "cell", "power" → generic
- "connector", "header", "pin" → connector
- "transistor", "NPN", "PNP" → generic

Use this mapping to ensure consistent and accurate symbol selection.
"""


if __name__ == "__main__":
    # Test the component symbol prompts
    prompts = ComponentSymbolPrompts()
    
    print("Component Symbol Prompts Test")
    print("=" * 50)
    
    # Test each component type
    test_components = [
        ('resistor', 'Device:R', 'R'),
        ('diode', 'Device:D', 'D'),
        ('capacitor', 'Device:C', 'C'),
        ('connector', 'Connector:Conn_01x02_Pin', 'J'),
        ('led', 'Device:LED', 'D')
    ]
    
    for comp_type, lib_id, ref in test_components:
        prompt = prompts.get_symbol_prompt_by_type(comp_type, lib_id, ref)
        
        # Check for key requirements
        has_coordinates = 'xy -' in prompt or 'xy ' in prompt
        has_stroke_width = '0.254' in prompt
        has_exact_text = 'EXACT' in prompt
        
        print(f"{comp_type.capitalize()} prompt:")
        print(f"  Length: {len(prompt):,} characters")
        print(f"  Has coordinates: {'✅' if has_coordinates else '❌'}")
        print(f"  Has stroke specs: {'✅' if has_stroke_width else '❌'}")
        print(f"  Has exact requirements: {'✅' if has_exact_text else '❌'}")
        print()
    
    # Test mapping guidelines
    guidelines = prompts.get_component_mapping_guidelines()
    print(f"Mapping guidelines: {len(guidelines):,} characters")
    
    print("✅ Component symbol prompts ready for precision generation")