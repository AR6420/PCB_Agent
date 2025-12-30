"""
Connection Adder Service

Specialized service for adding electrical connections to existing KiCad schematics
while preserving component positioning and existing layout.
"""

import logging
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass

from .kicad_parser import ParsedSchematic, Position, NetLabel

logger = logging.getLogger(__name__)

@dataclass
class ConnectionRequest:
    """Request to add a connection between components"""
    from_component: str
    from_pin: str
    to_component: str  
    to_pin: str
    net_name: str
    label_style: str = "auto"  # auto, horizontal, vertical

class ConnectionAdder:
    """
    Service for adding connections to existing KiCad schematics using net labels
    """
    
    def __init__(self):
        # Label positioning strategies
        self.label_offset = 12.0  # Distance from component pin
        self.min_label_spacing = 15.0  # Minimum space between labels
        
    def add_connections_to_schematic(
        self,
        schematic: ParsedSchematic,
        connections: List[ConnectionRequest]
    ) -> List[str]:
        """
        Add multiple connections to schematic as net labels
        
        Returns:
            List of S-expression strings for new net labels
        """
        logger.info(f"Adding {len(connections)} connections to schematic")
        
        label_elements = []
        label_positions = []  # Track label positions to avoid overlaps
        
        for connection in connections:
            try:
                labels = self._add_single_connection(
                    schematic, 
                    connection,
                    label_positions
                )
                label_elements.extend(labels)
                
            except Exception as e:
                logger.warning(f"Failed to add connection {connection.net_name}: {e}")
                continue
        
        logger.info(f"Successfully added {len(label_elements)} net labels")
        return label_elements
    
    def _add_single_connection(
        self,
        schematic: ParsedSchematic,
        connection: ConnectionRequest,
        existing_positions: List[Position]
    ) -> List[str]:
        """
        Add a single connection as net labels at component pins
        
        Returns:
            List of S-expression strings for the connection's net labels
        """
        labels = []
        
        # Get component objects
        from_comp = schematic.components.get(connection.from_component)
        to_comp = schematic.components.get(connection.to_component)
        
        if not from_comp:
            raise ValueError(f"From component not found: {connection.from_component}")
        if not to_comp:
            raise ValueError(f"To component not found: {connection.to_component}")
        
        # Calculate pin positions
        from_pin_pos = self._get_pin_position(from_comp, connection.from_pin)
        to_pin_pos = self._get_pin_position(to_comp, connection.to_pin)
        
        # Add label at from component
        from_label_pos = self._calculate_label_position(
            from_pin_pos,
            from_comp.position,
            "from",
            existing_positions
        )
        
        from_label = self._create_net_label_sexp(
            connection.net_name,
            from_label_pos
        )
        labels.append(from_label)
        existing_positions.append(from_label_pos)
        
        # Add label at to component
        to_label_pos = self._calculate_label_position(
            to_pin_pos,
            to_comp.position,
            "to",
            existing_positions
        )
        
        to_label = self._create_net_label_sexp(
            connection.net_name,
            to_label_pos
        )
        labels.append(to_label)
        existing_positions.append(to_label_pos)
        
        logger.debug(f"Added connection labels for {connection.net_name}")
        return labels
    
    def _get_pin_position(self, component, pin_id: str) -> Position:
        """
        Calculate the position of a specific pin on a component
        
        This is a simplified implementation that estimates pin positions
        based on common component layouts.
        """
        base_pos = component.position
        
        # Pin position estimation based on pin ID and component type
        lib_id_lower = component.lib_id.lower()
        
        # LED pin positions
        if 'led' in lib_id_lower:
            if pin_id in ['anode', '1']:
                return Position(base_pos.x - 7.5, base_pos.y, 0)
            elif pin_id in ['cathode', '2']:
                return Position(base_pos.x + 7.5, base_pos.y, 0)
        
        # Resistor/Capacitor pin positions (horizontal orientation)
        elif any(comp_type in lib_id_lower for comp_type in ['resistor', 'capacitor', 'r_', 'c_']):
            if pin_id == '1':
                return Position(base_pos.x - 10, base_pos.y, 0)
            elif pin_id == '2':
                return Position(base_pos.x + 10, base_pos.y, 0)
        
        # Microcontroller pins (simplified DIP package layout)
        elif any(mcu in lib_id_lower for mcu in ['attiny', 'atmega', 'mcu']):
            pin_num = self._extract_pin_number(pin_id)
            if pin_num:
                # Assume 8-pin DIP layout for simplicity
                if pin_num <= 4:
                    # Left side pins (1-4)
                    y_offset = (pin_num - 2.5) * 5
                    return Position(base_pos.x - 15, base_pos.y + y_offset, 0)
                else:
                    # Right side pins (5-8)
                    y_offset = (7.5 - pin_num) * 5
                    return Position(base_pos.x + 15, base_pos.y + y_offset, 0)
            elif pin_id == 'VCC':
                return Position(base_pos.x + 15, base_pos.y - 15, 0)
            elif pin_id == 'GND':
                return Position(base_pos.x + 15, base_pos.y + 15, 0)
        
        # Default: return component center with small offset
        return Position(base_pos.x + 5, base_pos.y, 0)
    
    def _extract_pin_number(self, pin_id: str) -> Optional[int]:
        """Extract numeric pin number from pin ID"""
        try:
            return int(''.join(filter(str.isdigit, pin_id)))
        except ValueError:
            return None
    
    def _calculate_label_position(
        self,
        pin_position: Position,
        component_position: Position,
        label_type: str,  # "from" or "to"
        existing_positions: List[Position]
    ) -> Position:
        """
        Calculate optimal position for net label near component pin
        """
        # Base label position with offset from pin
        if label_type == "from":
            # Place label to the right of from pin
            label_pos = Position(
                pin_position.x + self.label_offset,
                pin_position.y,
                0
            )
        else:  # "to"
            # Place label to the left of to pin
            label_pos = Position(
                pin_position.x - self.label_offset,
                pin_position.y,
                0
            )
        
        # Avoid overlaps with existing labels
        label_pos = self._avoid_label_overlaps(label_pos, existing_positions)
        
        return label_pos
    
    def _avoid_label_overlaps(
        self, 
        proposed_position: Position,
        existing_positions: List[Position]
    ) -> Position:
        """
        Adjust label position to avoid overlaps with existing labels
        """
        for existing_pos in existing_positions:
            distance = ((proposed_position.x - existing_pos.x) ** 2 + 
                       (proposed_position.y - existing_pos.y) ** 2) ** 0.5
            
            if distance < self.min_label_spacing:
                # Move label to avoid overlap
                proposed_position.y += self.min_label_spacing
                # Recursively check for more overlaps
                return self._avoid_label_overlaps(proposed_position, existing_positions)
        
        return proposed_position
    
    def _create_net_label_sexp(self, net_name: str, position: Position) -> str:
        """
        Create S-expression string for a net label
        """
        import uuid
        label_uuid = str(uuid.uuid4())
        
        # Generate KiCad-compatible net label S-expression
        return f'''    (label "{net_name}" (at {position.x} {position.y} {position.rotation})
      (effects (font (size 1.27 1.27)) (justify left bottom))
      (uuid {label_uuid})
    )'''
    
    def validate_connection_request(
        self,
        schematic: ParsedSchematic,
        connection: ConnectionRequest
    ) -> Dict[str, Any]:
        """
        Validate that a connection request can be fulfilled
        
        Returns:
            Dictionary with validation results
        """
        issues = []
        
        # Check if components exist
        if connection.from_component not in schematic.components:
            issues.append(f"From component not found: {connection.from_component}")
        
        if connection.to_component not in schematic.components:
            issues.append(f"To component not found: {connection.to_component}")
        
        # Check if pins are valid (simplified check)
        if connection.from_component in schematic.components:
            from_comp = schematic.components[connection.from_component]
            valid_pins = self._get_component_valid_pins(from_comp)
            if valid_pins and connection.from_pin not in valid_pins:
                issues.append(f"Invalid from pin {connection.from_pin} for {connection.from_component}")
        
        if connection.to_component in schematic.components:
            to_comp = schematic.components[connection.to_component]
            valid_pins = self._get_component_valid_pins(to_comp)
            if valid_pins and connection.to_pin not in valid_pins:
                issues.append(f"Invalid to pin {connection.to_pin} for {connection.to_component}")
        
        # Check net name validity
        if not connection.net_name or not connection.net_name.strip():
            issues.append("Net name cannot be empty")
        
        return {
            'valid': len(issues) == 0,
            'issues': issues
        }
    
    def _get_component_valid_pins(self, component) -> List[str]:
        """Get list of valid pins for a component"""
        lib_id_lower = component.lib_id.lower()
        
        if 'led' in lib_id_lower:
            return ['anode', 'cathode', '1', '2']
        elif 'resistor' in lib_id_lower or 'capacitor' in lib_id_lower:
            return ['1', '2']
        elif any(mcu in lib_id_lower for mcu in ['attiny', 'atmega', 'mcu']):
            return [str(i) for i in range(1, 9)] + ['VCC', 'GND', 'RESET']
        else:
            return ['1', '2', 'VCC', 'GND']  # Default pins