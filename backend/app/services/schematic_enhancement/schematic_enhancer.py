"""
Schematic Enhancement Engine

Main orchestrator for two-stage schematic generation that enhances base KiCad
schematics with Connection Wizard connections.
"""

import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

from .kicad_parser import KiCadParser, ParsedSchematic, Position, Component
from .connection_adder import ConnectionAdder
from .wire_router import WireRouter
from .enhancement_validator import EnhancementValidator

logger = logging.getLogger(__name__)

@dataclass
class Connection:
    """Connection specification for enhancement"""
    from_component: str
    from_pin: str
    to_component: str
    to_pin: str
    net_name: str
    connection_type: str = "direct"

@dataclass
class EnhancementConfig:
    """Configuration for schematic enhancement"""
    add_wires: bool = True
    optimize_routing: bool = True
    validate_connections: bool = True
    preserve_existing: bool = True
    wire_style: str = "orthogonal"  # orthogonal, direct, curved

@dataclass
class EnhancementResult:
    """Result of schematic enhancement"""
    success: bool
    enhanced_schematic: str
    connections_added: int
    labels_added: int
    wires_added: int
    validation_results: Dict[str, Any]
    error_message: Optional[str] = None
    performance_metrics: Dict[str, float] = None

class SchematicEnhancer:
    """
    Main engine for enhancing KiCad schematics with Connection Wizard connections
    
    Two-stage workflow:
    1. Parse existing base schematic (components only)
    2. Add wizard connections as net labels and wires
    """
    
    def __init__(self, config: Optional[EnhancementConfig] = None):
        self.config = config or EnhancementConfig()
        
        # Initialize sub-services
        self.parser = KiCadParser()
        self.connection_adder = ConnectionAdder()
        self.wire_router = WireRouter()
        self.validator = EnhancementValidator()
        
        logger.info("SchematicEnhancer initialized with two-stage workflow")
    
    def enhance_schematic(
        self, 
        base_schematic: str,
        connections: List[Connection],
        config: Optional[EnhancementConfig] = None
    ) -> EnhancementResult:
        """
        Enhance base schematic with Connection Wizard connections
        
        Args:
            base_schematic: KiCad S-expression content (components only)
            connections: List of connections from Connection Wizard
            config: Optional enhancement configuration
            
        Returns:
            EnhancementResult with enhanced schematic and metrics
        """
        logger.info(f"Starting schematic enhancement with {len(connections)} connections")
        start_time = datetime.now()
        
        enhancement_config = config or self.config
        
        try:
            # Stage 1: Parse base schematic
            logger.debug("Stage 1: Parsing base schematic")
            parsed_schematic = self.parser.parse(base_schematic)
            
            if not parsed_schematic.components:
                return EnhancementResult(
                    success=False,
                    enhanced_schematic=base_schematic,
                    connections_added=0,
                    labels_added=0,
                    wires_added=0,
                    validation_results={},
                    error_message="No components found in base schematic"
                )
            
            logger.info(f"Parsed base schematic with {len(parsed_schematic.components)} components")
            
            # Stage 2: Add connections as net labels
            logger.debug("Stage 2: Adding connection net labels")
            added_elements = []
            connections_added = 0
            labels_added = 0
            
            for connection in connections:
                try:
                    # Add net labels for connection
                    labels = self._add_connection_labels(parsed_schematic, connection)
                    added_elements.extend(labels)
                    labels_added += len(labels)
                    connections_added += 1
                    
                except Exception as e:
                    logger.warning(f"Failed to add connection {connection.from_component}->{connection.to_component}: {e}")
                    continue
            
            # Stage 3: Add wires if configured
            wires_added = 0
            if enhancement_config.add_wires:
                logger.debug("Stage 3: Adding connection wires")
                wires = self._add_connection_wires(parsed_schematic, connections)
                added_elements.extend(wires)
                wires_added = len(wires)
            
            # Stage 4: Generate enhanced schematic
            logger.debug("Stage 4: Generating enhanced schematic")
            enhanced_content = self.parser.to_kicad_format(
                parsed_schematic, 
                added_elements
            )
            
            # Stage 5: Validation
            validation_results = {}
            if enhancement_config.validate_connections:
                logger.debug("Stage 5: Validating enhanced schematic")
                validation_results = self.validator.validate_enhanced_schematic(
                    enhanced_content,
                    connections
                )
            
            # Calculate performance metrics
            end_time = datetime.now()
            performance_metrics = {
                'enhancement_time_ms': (end_time - start_time).total_seconds() * 1000,
                'connections_per_second': connections_added / max((end_time - start_time).total_seconds(), 0.001),
                'components_count': len(parsed_schematic.components),
                'labels_added': labels_added,
                'wires_added': wires_added
            }
            
            logger.info(f"Enhancement completed successfully in {performance_metrics['enhancement_time_ms']:.1f}ms")
            
            return EnhancementResult(
                success=True,
                enhanced_schematic=enhanced_content,
                connections_added=connections_added,
                labels_added=labels_added,
                wires_added=wires_added,
                validation_results=validation_results,
                performance_metrics=performance_metrics
            )
            
        except Exception as e:
            logger.error(f"Schematic enhancement failed: {e}")
            return EnhancementResult(
                success=False,
                enhanced_schematic=base_schematic,
                connections_added=0,
                labels_added=0,
                wires_added=0,
                validation_results={},
                error_message=str(e)
            )
    
    def _add_connection_labels(
        self, 
        schematic: ParsedSchematic, 
        connection: Connection
    ) -> List[str]:
        """
        Add net labels for a connection between two components
        
        Returns:
            List of S-expression strings for net labels
        """
        labels = []
        
        # Get component positions
        from_component = schematic.components.get(connection.from_component)
        to_component = schematic.components.get(connection.to_component)
        
        if not from_component or not to_component:
            logger.warning(f"Component not found: {connection.from_component} or {connection.to_component}")
            return labels
        
        # Calculate label positions near component pins
        from_pin_pos = self.parser.find_component_pin_position(from_component, connection.from_pin)
        to_pin_pos = self.parser.find_component_pin_position(to_component, connection.to_pin)
        
        if from_pin_pos and to_pin_pos:
            # Add label at from component
            from_label_pos = Position(
                from_pin_pos.x + 10,  # Offset label slightly from pin
                from_pin_pos.y,
                0
            )
            from_label = self.parser.add_net_label(schematic, connection.net_name, from_label_pos)
            labels.append(from_label)
            
            # Add label at to component
            to_label_pos = Position(
                to_pin_pos.x - 10,  # Offset label slightly from pin
                to_pin_pos.y,
                0
            )
            to_label = self.parser.add_net_label(schematic, connection.net_name, to_label_pos)
            labels.append(to_label)
            
            logger.debug(f"Added labels for connection {connection.net_name}")
        
        return labels
    
    def _add_connection_wires(
        self,
        schematic: ParsedSchematic,
        connections: List[Connection]
    ) -> List[str]:
        """
        Add wire connections between components with intelligent routing
        
        Returns:
            List of S-expression strings for wires
        """
        wires = []
        
        # Group connections by net name for optimization
        net_connections = {}
        for connection in connections:
            if connection.net_name not in net_connections:
                net_connections[connection.net_name] = []
            net_connections[connection.net_name].append(connection)
        
        # Route wires for each net
        for net_name, net_conns in net_connections.items():
            if len(net_conns) < 2:
                continue  # Need at least 2 points to create wires
                
            # Get all connection points for this net
            connection_points = []
            for conn in net_conns:
                from_comp = schematic.components.get(conn.from_component)
                to_comp = schematic.components.get(conn.to_component)
                
                if from_comp and to_comp:
                    from_pin_pos = self.parser.find_component_pin_position(from_comp, conn.from_pin)
                    to_pin_pos = self.parser.find_component_pin_position(to_comp, conn.to_pin)
                    
                    if from_pin_pos:
                        connection_points.append(from_pin_pos)
                    if to_pin_pos:
                        connection_points.append(to_pin_pos)
            
            # Route wires between connection points
            if len(connection_points) >= 2:
                routed_wires = self.wire_router.route_net_wires(
                    connection_points,
                    schematic.bounds,
                    self.config.wire_style
                )
                
                # Convert to S-expression format
                for start_pos, end_pos in routed_wires:
                    wire_sexp = self.parser.add_wire(schematic, start_pos, end_pos)
                    wires.append(wire_sexp)
        
        logger.debug(f"Added {len(wires)} connection wires")
        return wires
    
    def validate_base_schematic(self, base_schematic: str) -> Dict[str, Any]:
        """
        Validate that base schematic is suitable for enhancement
        
        Returns:
            Validation results dictionary
        """
        try:
            parsed = self.parser.parse(base_schematic)
            
            return {
                'valid': True,
                'component_count': len(parsed.components),
                'has_lib_symbols': SchematicSection.LIB_SYMBOLS.value in parsed.raw_sections,
                'bounds': parsed.bounds,
                'components': list(parsed.components.keys())
            }
            
        except Exception as e:
            return {
                'valid': False,
                'error': str(e)
            }
    
    def get_component_info(self, base_schematic: str) -> Dict[str, Dict[str, Any]]:
        """
        Extract component information from base schematic for wizard use
        
        Returns:
            Dictionary of component info keyed by reference
        """
        try:
            parsed = self.parser.parse(base_schematic)
            
            component_info = {}
            for ref, component in parsed.components.items():
                component_info[ref] = {
                    'reference': ref,
                    'lib_id': component.lib_id,
                    'position': {
                        'x': component.position.x,
                        'y': component.position.y,
                        'rotation': component.position.rotation
                    },
                    'properties': component.properties,
                    'available_pins': self._get_component_pins(component)
                }
            
            return component_info
            
        except Exception as e:
            logger.error(f"Failed to extract component info: {e}")
            return {}
    
    def _get_component_pins(self, component: Component) -> List[str]:
        """
        Get available pins for a component based on its type
        
        This is a simplified implementation. In a full system, this would
        parse the actual symbol definition from the library.
        """
        # Common pin configurations based on component type
        lib_id_lower = component.lib_id.lower()
        
        if 'led' in lib_id_lower:
            return ['anode', 'cathode', '1', '2']
        elif 'resistor' in lib_id_lower or 'capacitor' in lib_id_lower:
            return ['1', '2']
        elif 'attiny' in lib_id_lower or 'atmega' in lib_id_lower:
            # Simplified microcontroller pins
            return [str(i) for i in range(1, 9)] + ['VCC', 'GND', 'RESET']
        elif any(ic_type in lib_id_lower for ic_type in ['ic:', 'u:', 'opamp']):
            # Generic IC pins
            return [str(i) for i in range(1, 9)] + ['VCC', 'GND']
        else:
            # Default pins
            return ['1', '2', 'VCC', 'GND']