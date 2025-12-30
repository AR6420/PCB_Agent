"""
Schematic Enhancement Prompts for AI-Powered PCB Modification

Specialized prompts for enhancing KiCad schematics based on natural language instructions.
Optimized for gpt-oss:120b model with comprehensive KiCad S-expression knowledge.
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class SchematicEnhancementPrompts:
    """
    Prompt templates for AI-powered schematic enhancement.
    
    Provides specialized prompts for different types of schematic modifications
    based on user natural language instructions.
    """
    
    def __init__(self):
        """Initialize enhancement prompt templates."""
        self.base_instructions = self._get_base_instructions()
        self.connection_patterns = self._get_connection_patterns()
        self.component_patterns = self._get_component_patterns()
    
    def create_enhancement_prompt(
        self,
        user_instruction: str,
        base_schematic: str,
        components: List[Dict[str, Any]],
        instruction_type: str = "auto"
    ) -> str:
        """
        Create comprehensive enhancement prompt based on instruction type.
        
        Args:
            user_instruction: Natural language instruction from user
            base_schematic: Current S-expression schematic content
            components: Available components from BOM
            instruction_type: Type of instruction (connection, placement, auto)
            
        Returns:
            Complete prompt for LLM processing
        """
        
        # Auto-detect instruction type if not specified
        if instruction_type == "auto":
            instruction_type = self._detect_instruction_type(user_instruction)
        
        logger.info(f"🎯 Creating {instruction_type} enhancement prompt")
        
        # Build component context
        component_context = self._build_component_context(components)
        
        # Select appropriate prompt template
        if instruction_type == "connection":
            template = self._get_connection_template()
        elif instruction_type == "placement":
            template = self._get_placement_template()
        elif instruction_type == "modification":
            template = self._get_modification_template()
        else:
            template = self._get_general_template()
        
        # Format complete prompt
        prompt = template.format(
            user_instruction=user_instruction,
            base_schematic=base_schematic[:8000] + ("..." if len(base_schematic) > 8000 else ""),
            component_context=component_context,
            base_instructions=self.base_instructions,
            connection_patterns=self.connection_patterns.get(instruction_type, ""),
            datetime=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        return prompt
    
    def _detect_instruction_type(self, instruction: str) -> str:
        """Auto-detect the type of instruction based on keywords."""
        
        instruction_lower = instruction.lower()
        
        # Connection keywords
        connection_keywords = [
            "connect", "wire", "link", "attach", "join", "bridge",
            "connect to", "wire to", "link to", "attach to"
        ]
        
        # Placement keywords  
        placement_keywords = [
            "move", "place", "position", "relocate", "arrange",
            "put", "set", "adjust position", "reposition"
        ]
        
        # Modification keywords
        modification_keywords = [
            "add", "remove", "delete", "modify", "change", "update",
            "replace", "swap", "insert", "create"
        ]
        
        if any(keyword in instruction_lower for keyword in connection_keywords):
            return "connection"
        elif any(keyword in instruction_lower for keyword in placement_keywords):
            return "placement"
        elif any(keyword in instruction_lower for keyword in modification_keywords):
            return "modification"
        else:
            return "general"
    
    def _build_component_context(self, components: List[Dict[str, Any]]) -> str:
        """Build component context for prompt."""
        
        if not components:
            return "No components available"
        
        context_lines = ["AVAILABLE COMPONENTS:"]
        
        # Group components by type for better organization
        component_groups = {}
        for comp in components:
            comp_type = comp.get('detected_type', comp.get('type', 'unknown'))
            if comp_type not in component_groups:
                component_groups[comp_type] = []
            component_groups[comp_type].append(comp)
        
        # Format by groups
        for comp_type, comps in component_groups.items():
            context_lines.append(f"\n{comp_type.upper()}:")
            for comp in comps[:5]:  # Limit to first 5 per type
                ref = comp.get('reference', 'Unknown')
                value = comp.get('value', '')
                desc = comp.get('description', '')
                context_lines.append(f"  - {ref}: {value} ({desc[:50]})")
            
            if len(comps) > 5:
                context_lines.append(f"  ... and {len(comps) - 5} more {comp_type} components")
        
        if len(components) > 20:
            context_lines.append(f"\nTotal: {len(components)} components available")
        
        return "\n".join(context_lines)
    
    def _get_base_instructions(self) -> str:
        """Get base instructions for all prompts."""
        
        return """CORE REQUIREMENTS:
1. You are a KiCad schematic expert with deep S-expression format knowledge
2. Maintain exact KiCad S-expression syntax and structure
3. Preserve all existing components unless explicitly instructed to remove them
4. Use professional electrical engineering practices
5. Implement connections using net labels (not physical wires)
6. Ensure proper component pin numbering and naming
7. Maintain readable schematic layout with appropriate spacing
8. Follow IEEE/IEC symbol standards

OUTPUT FORMAT:
- Return the complete modified S-expression schematic
- Follow with a brief explanation of changes made
- Ensure all parentheses are properly balanced
- Include all required sections: version, generator, lib_symbols, symbol_instances"""
    
    def _get_connection_patterns(self) -> Dict[str, str]:
        """Get connection-specific patterns and examples."""
        
        return {
            "connection": """CONNECTION GUIDELINES:
- Use meaningful net names: VCC, GND, LED_DRIVE_1, I2C_SDA, etc.
- Create net labels at component pins to establish connections
- For power connections: Use VCC_3V3, VCC_5V, GND consistently
- For signals: Use descriptive names like LED_CTRL, BUTTON_INPUT
- For buses: Use indexed names like DATA_0, DATA_1, etc.

EXAMPLE NET LABEL FORMAT:
(net_label "VCC_3V3" (at 100 50 0)
  (effects (font (size 1.27 1.27)) (justify left bottom))
  (uuid "12345678-1234-1234-1234-123456789abc")
)""",
            
            "placement": """PLACEMENT GUIDELINES:
- Maintain minimum 10mm spacing between components
- Place related components near each other
- Keep power components at edges
- Use grid-aligned positioning (multiples of 2.54mm)
- Ensure labels don't overlap with components

COORDINATE SYSTEM:
- Origin (0,0) at top-left
- X increases rightward, Y increases downward
- Use millimeter units (multiply by 10 for internal units)""",
            
            "modification": """MODIFICATION GUIDELINES:
- When adding components: Use next available reference designator
- When removing: Clean up all associated nets and labels
- When changing values: Update both symbol and properties
- Maintain component library references
- Update symbol instances table"""
        }
    
    def _get_component_patterns(self) -> Dict[str, str]:
        """Get component-specific patterns and symbol definitions."""
        
        return {
            "resistor": 'Use lib symbol "Device:R" with zigzag IEEE pattern',
            "capacitor": 'Use lib symbol "Device:C" with parallel lines',
            "led": 'Use lib symbol "Device:LED" with triangle and arrows',
            "diode": 'Use lib symbol "Device:D" with triangle and bar',
            "microcontroller": 'Use appropriate MCU library symbol with proper pin mapping'
        }
    
    def _get_connection_template(self) -> str:
        """Get template for connection-type instructions."""
        
        return """You are a KiCad expert tasked with implementing electrical connections in a schematic.

TIMESTAMP: {datetime}

USER INSTRUCTION: "{user_instruction}"

{component_context}

CURRENT SCHEMATIC:
{base_schematic}

{base_instructions}

{connection_patterns}

TASK: Analyze the user instruction and implement the requested connections using net labels.

SPECIFIC STEPS:
1. Identify the components mentioned in the instruction
2. Determine which pins should be connected
3. Create appropriate net labels with meaningful names
4. Place net labels at the correct pin locations
5. Ensure electrical validity of the connections

RESPONSE: Return the complete modified schematic with implemented connections."""
    
    def _get_placement_template(self) -> str:
        """Get template for placement-type instructions."""
        
        return """You are a KiCad expert tasked with repositioning components in a schematic.

TIMESTAMP: {datetime}

USER INSTRUCTION: "{user_instruction}"

{component_context}

CURRENT SCHEMATIC:
{base_schematic}

{base_instructions}

{connection_patterns}

TASK: Analyze the user instruction and adjust component positions accordingly.

SPECIFIC STEPS:
1. Identify components to be moved or repositioned
2. Calculate new coordinates maintaining proper spacing
3. Update symbol instance positions
4. Adjust any associated net labels to maintain readability
5. Ensure no overlapping components or labels

RESPONSE: Return the complete modified schematic with updated positions."""
    
    def _get_modification_template(self) -> str:
        """Get template for modification-type instructions."""
        
        return """You are a KiCad expert tasked with modifying schematic components.

TIMESTAMP: {datetime}

USER INSTRUCTION: "{user_instruction}"

{component_context}

CURRENT SCHEMATIC:
{base_schematic}

{base_instructions}

{connection_patterns}

TASK: Analyze the user instruction and modify the schematic accordingly.

SPECIFIC STEPS:
1. Identify what needs to be added, removed, or changed
2. Update lib_symbols section if new component types are needed
3. Update symbol_instances section for component changes
4. Maintain proper reference designator sequence
5. Clean up orphaned nets and labels if components are removed

RESPONSE: Return the complete modified schematic with requested changes."""
    
    def _get_general_template(self) -> str:
        """Get general template for any type of instruction."""
        
        return """You are a KiCad expert tasked with enhancing a schematic based on user requirements.

TIMESTAMP: {datetime}

USER INSTRUCTION: "{user_instruction}"

{component_context}

CURRENT SCHEMATIC:
{base_schematic}

{base_instructions}

{connection_patterns}

TASK: Analyze the user instruction and apply appropriate modifications to implement the request.

APPROACH:
1. Understand what the user wants to achieve
2. Identify the best way to implement this in KiCad
3. Apply changes while maintaining schematic integrity
4. Ensure professional appearance and electrical validity
5. Use standard electrical engineering practices

RESPONSE: Return the complete modified schematic implementing the user's request."""
    
    def get_validation_prompt(self, schematic_content: str) -> str:
        """Get prompt for validating enhanced schematic."""
        
        return f"""You are a KiCad expert validator. Check this S-expression schematic for errors.

SCHEMATIC TO VALIDATE:
{schematic_content[:4000]}{"..." if len(schematic_content) > 4000 else ""}

CHECK FOR:
1. Proper S-expression syntax (balanced parentheses)
2. Required sections: version, generator, lib_symbols, symbol_instances
3. Valid UUID format and uniqueness
4. Proper coordinate values and units
5. Net label syntax and positioning
6. Component reference designator validity

RESPOND WITH:
- "VALID" if schematic passes all checks
- "INVALID: [specific issues]" if problems found

VALIDATION RESULT:"""
    
    def get_fallback_prompt(self, user_instruction: str, error_context: str) -> str:
        """Get simplified prompt for fallback when main enhancement fails."""
        
        return f"""Simple schematic modification request.

USER WANTS: "{user_instruction}"

PREVIOUS ERROR: {error_context}

Please provide a basic textual description of what changes should be made to implement this request, including:
1. Which components to connect
2. What net names to use  
3. Any positioning adjustments needed

Keep response under 200 words and focus on actionable steps."""