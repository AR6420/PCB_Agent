"""
KiCad schematic parser for LangChain integration.

Provides parsing and analysis capabilities for KiCad S-expression
schematic files to support AI-assisted modifications.
"""

import re
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class SExpNode:
    """S-expression node representation."""
    name: str
    value: Optional[str] = None
    children: List['SExpNode'] = None
    attributes: Dict[str, str] = None
    
    def __post_init__(self):
        if self.children is None:
            self.children = []
        if self.attributes is None:
            self.attributes = {}

class KiCadSchematicParser:
    """
    Advanced KiCad schematic parser for LangChain integration.
    
    Provides comprehensive parsing of KiCad S-expression schematic files
    with support for:
    - Component extraction and analysis
    - Net identification and mapping
    - Connection analysis
    - Symbol and footprint information
    - Position and orientation data
    """
    
    def __init__(self):
        self.component_patterns = {
            'symbol': r'\(symbol\s+"([^"]+)"\s+\(([^)]+)\)',
            'lib_id': r'\(lib_id\s+"([^"]+)"\)',
            'at': r'\(at\s+([\d.-]+)\s+([\d.-]+)(?:\s+([\d.-]+))?\)',
            'property': r'\(property\s+"([^"]+)"\s+"([^"]*)"\s+\([^)]+\)\)',
            'pin': r'\(pin\s+"([^"]+)"\s+\(uuid\s+([^)]+)\)\)',
            'net': r'\(net\s+(\d+)\s+"([^"]*)"\)',
            'label': r'\(label\s+"([^"]+)"\s+\(at\s+([\d.-]+)\s+([\d.-]+)\s+([\d.-]+)\)\)'
        }
        
    def parse_schematic(self, schematic_content: str) -> Dict[str, Any]:
        """
        Parse KiCad schematic content into structured data.
        
        Args:
            schematic_content: Raw KiCad S-expression content
            
        Returns:
            Structured schematic data
        """
        try:
            logger.info("Starting KiCad schematic parsing")
            
            # Parse S-expression structure
            root_node = self._parse_sexp(schematic_content)
            
            # Extract components
            components = self._extract_components(root_node, schematic_content)
            
            # Extract nets
            nets = self._extract_nets(schematic_content)
            
            # Extract labels
            labels = self._extract_labels(schematic_content)
            
            # Extract connections
            connections = self._extract_connections(schematic_content)
            
            # Analyze circuit patterns
            patterns = self._analyze_circuit_patterns(components, nets, connections)
            
            result = {
                "components": components,
                "nets": nets,
                "labels": labels,
                "connections": connections,
                "patterns": patterns,
                "metadata": {
                    "total_components": len(components),
                    "total_nets": len(nets),
                    "total_labels": len(labels),
                    "parsing_version": "1.0.0"
                }
            }
            
            logger.info(f"Parsed schematic: {len(components)} components, {len(nets)} nets")
            return result
            
        except Exception as e:
            logger.error(f"Error parsing schematic: {e}")
            return {
                "components": [],
                "nets": [],
                "labels": [],
                "connections": [],
                "patterns": [],
                "error": str(e)
            }
    
    def _parse_sexp(self, content: str) -> SExpNode:
        """Parse S-expression into node tree."""
        content = content.strip()
        if not content.startswith('('):
            return SExpNode("value", content)
        
        # Remove outer parentheses
        content = content[1:-1]
        
        # Find the first token (node name)
        tokens = []
        current_token = ""
        paren_depth = 0
        in_string = False
        
        for char in content:
            if char == '"' and not in_string:
                in_string = True
                current_token += char
            elif char == '"' and in_string:
                in_string = False
                current_token += char
            elif char == '(' and not in_string:
                if current_token.strip():
                    tokens.append(current_token.strip())
                    current_token = ""
                paren_depth += 1
                current_token += char
            elif char == ')' and not in_string:
                paren_depth -= 1
                current_token += char
                if paren_depth == 0:
                    tokens.append(current_token.strip())
                    current_token = ""
            elif char.isspace() and not in_string and paren_depth == 0:
                if current_token.strip():
                    tokens.append(current_token.strip())
                    current_token = ""
            else:
                current_token += char
        
        if current_token.strip():
            tokens.append(current_token.strip())
        
        if not tokens:
            return SExpNode("empty")
        
        node_name = tokens[0]
        node = SExpNode(node_name)
        
        # Process remaining tokens as children
        for token in tokens[1:]:
            if token.startswith('('):
                child = self._parse_sexp(token)
                node.children.append(child)
            else:
                # Simple value
                if token.startswith('"') and token.endswith('"'):
                    token = token[1:-1]
                node.children.append(SExpNode("value", token))
        
        return node
    
    def _extract_components(self, root_node: SExpNode, content: str) -> List[Dict[str, Any]]:
        """Extract component information from schematic."""
        components = []
        
        # Find all symbol instances
        symbol_matches = re.finditer(r'\(symbol\s+\(lib_id\s+"([^"]+)"\)\s+\(at\s+([\d.-]+)\s+([\d.-]+)(?:\s+([\d.-]+))?\)(?:[^()]*(?:\([^()]*\))*)*\s*\(property\s+"Reference"\s+"([^"]+)"', content, re.MULTILINE | re.DOTALL)
        
        for match in symbol_matches:
            lib_id = match.group(1)
            x_pos = float(match.group(2))
            y_pos = float(match.group(3))
            rotation = float(match.group(4)) if match.group(4) else 0.0
            reference = match.group(5)
            
            # Extract additional properties
            properties = self._extract_component_properties(content, reference)
            
            component = {
                "reference": reference,
                "lib_id": lib_id,
                "position": {"x": x_pos, "y": y_pos, "rotation": rotation},
                "properties": properties,
                "type": self._determine_component_type(reference, lib_id, properties)
            }
            components.append(component)
        
        return components
    
    def _extract_component_properties(self, content: str, reference: str) -> Dict[str, str]:
        """Extract properties for a specific component."""
        properties = {}
        
        # Find component block
        component_pattern = rf'\(symbol.*?property\s+"Reference"\s+"{re.escape(reference)}".*?\)\s*\)'
        component_match = re.search(component_pattern, content, re.MULTILINE | re.DOTALL)
        
        if component_match:
            component_block = component_match.group(0)
            
            # Extract all properties
            prop_matches = re.finditer(r'\(property\s+"([^"]+)"\s+"([^"]*)"\s+\([^)]+\)\)', component_block)
            for prop_match in prop_matches:
                prop_name = prop_match.group(1)
                prop_value = prop_match.group(2)
                properties[prop_name] = prop_value
        
        return properties
    
    def _determine_component_type(self, reference: str, lib_id: str, properties: Dict[str, str]) -> str:
        """Determine component type from reference and properties."""
        ref_prefix = re.match(r'^([A-Z]+)', reference)
        if ref_prefix:
            prefix = ref_prefix.group(1)
            type_mapping = {
                'R': 'resistor',
                'C': 'capacitor',
                'L': 'inductor',
                'D': 'diode',
                'U': 'integrated_circuit',
                'IC': 'integrated_circuit',
                'Q': 'transistor',
                'J': 'connector',
                'SW': 'switch',
                'LED': 'led',
                'X': 'crystal'
            }
            return type_mapping.get(prefix, 'unknown')
        
        return 'unknown'
    
    def _extract_nets(self, content: str) -> List[Dict[str, Any]]:
        """Extract net information from schematic."""
        nets = []
        
        net_matches = re.finditer(self.component_patterns['net'], content)
        for match in net_matches:
            net_number = int(match.group(1))
            net_name = match.group(2)
            
            net = {
                "number": net_number,
                "name": net_name,
                "connections": [],
                "is_power": self._is_power_net(net_name),
                "is_ground": self._is_ground_net(net_name)
            }
            nets.append(net)
        
        return nets
    
    def _extract_labels(self, content: str) -> List[Dict[str, Any]]:
        """Extract label information from schematic."""
        labels = []
        
        label_matches = re.finditer(self.component_patterns['label'], content)
        for match in label_matches:
            label_text = match.group(1)
            x_pos = float(match.group(2))
            y_pos = float(match.group(3))
            rotation = float(match.group(4))
            
            label = {
                "text": label_text,
                "position": {"x": x_pos, "y": y_pos, "rotation": rotation},
                "type": self._classify_label_type(label_text)
            }
            labels.append(label)
        
        return labels
    
    def _extract_connections(self, content: str) -> List[Dict[str, Any]]:
        """Extract connection information between components."""
        connections = []
        
        # This is a simplified connection extraction
        # In practice, you'd need to parse the wire and junction elements
        wire_pattern = r'\(wire\s+\(pts\s+\(xy\s+([\d.-]+)\s+([\d.-]+)\)\s+\(xy\s+([\d.-]+)\s+([\d.-]+)\)\)'
        wire_matches = re.finditer(wire_pattern, content)
        
        for match in wire_matches:
            x1, y1, x2, y2 = map(float, match.groups())
            connection = {
                "type": "wire",
                "start": {"x": x1, "y": y1},
                "end": {"x": x2, "y": y2}
            }
            connections.append(connection)
        
        return connections
    
    def _analyze_circuit_patterns(self, components: List[Dict], nets: List[Dict], connections: List[Dict]) -> List[Dict[str, Any]]:
        """Analyze and identify common circuit patterns."""
        patterns = []
        
        # LED + Resistor pattern
        led_resistor_patterns = self._find_led_resistor_patterns(components)
        patterns.extend(led_resistor_patterns)
        
        # RC Filter patterns
        rc_filter_patterns = self._find_rc_filter_patterns(components)
        patterns.extend(rc_filter_patterns)
        
        # Power rail patterns
        power_patterns = self._find_power_rail_patterns(nets)
        patterns.extend(power_patterns)
        
        return patterns
    
    def _find_led_resistor_patterns(self, components: List[Dict]) -> List[Dict]:
        """Find LED + current limiting resistor patterns."""
        patterns = []
        
        leds = [c for c in components if c['type'] == 'led' or c['reference'].startswith('D')]
        resistors = [c for c in components if c['type'] == 'resistor' or c['reference'].startswith('R')]
        
        for led in leds:
            for resistor in resistors:
                # Simplified proximity check
                led_pos = led['position']
                res_pos = resistor['position']
                distance = ((led_pos['x'] - res_pos['x'])**2 + (led_pos['y'] - res_pos['y'])**2)**0.5
                
                if distance < 20.0:  # Arbitrary proximity threshold
                    pattern = {
                        "type": "led_driver",
                        "components": [led['reference'], resistor['reference']],
                        "description": f"LED {led['reference']} with current limiting resistor {resistor['reference']}",
                        "confidence": 0.8
                    }
                    patterns.append(pattern)
        
        return patterns
    
    def _find_rc_filter_patterns(self, components: List[Dict]) -> List[Dict]:
        """Find RC filter patterns."""
        patterns = []
        
        resistors = [c for c in components if c['type'] == 'resistor']
        capacitors = [c for c in components if c['type'] == 'capacitor']
        
        for resistor in resistors:
            for capacitor in capacitors:
                # Simplified proximity and connection check
                r_pos = resistor['position']
                c_pos = capacitor['position']
                distance = ((r_pos['x'] - c_pos['x'])**2 + (r_pos['y'] - c_pos['y'])**2)**0.5
                
                if distance < 15.0:
                    pattern = {
                        "type": "rc_filter",
                        "components": [resistor['reference'], capacitor['reference']],
                        "description": f"RC filter with {resistor['reference']} and {capacitor['reference']}",
                        "confidence": 0.7
                    }
                    patterns.append(pattern)
        
        return patterns
    
    def _find_power_rail_patterns(self, nets: List[Dict]) -> List[Dict]:
        """Find power distribution patterns."""
        patterns = []
        
        power_nets = [n for n in nets if n['is_power'] or n['is_ground']]
        
        for net in power_nets:
            if len(net.get('connections', [])) > 3:  # Multiple connections
                pattern = {
                    "type": "power_distribution",
                    "components": [],
                    "nets": [net['name']],
                    "description": f"Power distribution net: {net['name']}",
                    "confidence": 0.9
                }
                patterns.append(pattern)
        
        return patterns
    
    def _is_power_net(self, net_name: str) -> bool:
        """Check if net is a power net."""
        power_patterns = ['VCC', 'VDD', '+5V', '+3V3', '+12V', 'VBAT', 'PWR']
        return any(pattern in net_name.upper() for pattern in power_patterns)
    
    def _is_ground_net(self, net_name: str) -> bool:
        """Check if net is a ground net."""
        ground_patterns = ['GND', 'VSS', 'AGND', 'DGND', 'PGND']
        return any(pattern in net_name.upper() for pattern in ground_patterns)
    
    def _classify_label_type(self, label_text: str) -> str:
        """Classify the type of label."""
        if self._is_power_net(label_text):
            return "power"
        elif self._is_ground_net(label_text):
            return "ground"
        elif any(sig in label_text.upper() for sig in ['SCL', 'SDA', 'RX', 'TX', 'CLK']):
            return "signal"
        else:
            return "general"
    
    def validate_sexp_syntax(self, content: str) -> Dict[str, Any]:
        """Validate S-expression syntax."""
        try:
            # Check balanced parentheses
            paren_count = 0
            in_string = False
            
            for char in content:
                if char == '"':
                    in_string = not in_string
                elif not in_string:
                    if char == '(':
                        paren_count += 1
                    elif char == ')':
                        paren_count -= 1
                        if paren_count < 0:
                            return {
                                "valid": False,
                                "error": "Unmatched closing parenthesis",
                                "position": content.find(char)
                            }
            
            if paren_count != 0:
                return {
                    "valid": False,
                    "error": f"Unbalanced parentheses: {paren_count} unclosed",
                    "position": -1
                }
            
            # Check for required KiCad structure
            if not content.strip().startswith('(kicad_sch'):
                return {
                    "valid": False,
                    "error": "Invalid KiCad schematic format",
                    "position": 0
                }
            
            return {
                "valid": True,
                "error": None,
                "position": -1
            }
            
        except Exception as e:
            return {
                "valid": False,
                "error": f"Validation error: {str(e)}",
                "position": -1
            }