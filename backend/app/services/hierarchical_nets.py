"""
Hierarchical Net Management for Power Distribution Trees and Signal Fan-out

This module provides advanced hierarchical net routing for:
- Power distribution trees with voltage regulators
- Signal fan-out from single source to multiple destinations
- Multi-point networks with proper termination
- Load balancing and impedance matching
"""

from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
import math

try:
    from ..models.netlist import (
        SchematicNet, SchematicPin, Wire, WirePoint, Junction, NetLabel,
        NetType, RoutingConstraints, SignalIntegrity
    )
    from .net_generator import PinInfo
except ImportError:
    from app.models.netlist import (
        SchematicNet, SchematicPin, Wire, WirePoint, Junction, NetLabel,
        NetType, RoutingConstraints, SignalIntegrity
    )
    from app.services.net_generator import PinInfo

@dataclass
class HierarchicalNode:
    """Node in hierarchical net tree"""
    name: str
    pins: List[PinInfo]
    position: WirePoint
    parent: Optional['HierarchicalNode'] = None
    children: List['HierarchicalNode'] = None
    node_type: str = "signal"  # signal, power, ground, regulator
    voltage_level: Optional[float] = None
    current_capacity_ma: Optional[float] = None
    
    def __post_init__(self):
        if self.children is None:
            self.children = []

@dataclass
class PowerDistributionTree:
    """Power distribution tree structure"""
    name: str
    root_voltage: float
    root_node: HierarchicalNode
    voltage_levels: Dict[str, float]
    current_requirements: Dict[str, float]
    regulation_nodes: List[HierarchicalNode]

class HierarchicalNetManager:
    """Manager for hierarchical net routing and power distribution"""
    
    def __init__(self, grid_size: float = 2.54):
        self.grid_size = grid_size
        self.power_trace_widths = {
            5.0: 0.8,    # 5V rail - wide trace
            3.3: 0.5,    # 3.3V rail - medium trace
            1.8: 0.3,    # 1.8V rail - narrow trace
            1.2: 0.2,    # 1.2V rail - minimum trace
        }
        self.default_power_width = 0.4
        
    def detect_power_distribution_tree(self, pins: List[PinInfo]) -> List[PowerDistributionTree]:
        """Detect power distribution hierarchies in the circuit"""
        trees = []
        
        # Group pins by voltage levels
        voltage_groups = self._group_pins_by_voltage(pins)
        
        for voltage, voltage_pins in voltage_groups.items():
            if voltage > 0:  # Only positive voltages
                tree = self._build_power_tree(voltage, voltage_pins)
                if tree:
                    trees.append(tree)
        
        return trees
    
    def _group_pins_by_voltage(self, pins: List[PinInfo]) -> Dict[float, List[PinInfo]]:
        """Group pins by their voltage levels"""
        voltage_groups = {}
        
        for pin in pins:
            voltage = self._extract_voltage_from_pin(pin)
            if voltage not in voltage_groups:
                voltage_groups[voltage] = []
            voltage_groups[voltage].append(pin)
        
        return voltage_groups
    
    def _extract_voltage_from_pin(self, pin: PinInfo) -> float:
        """Extract voltage level from pin name or component"""
        pin_name = pin.pin_name.upper()
        
        # Common voltage patterns
        voltage_patterns = {
            'VCC': 5.0, 'VDD': 3.3, '5V': 5.0, '3V3': 3.3, '3.3V': 3.3,
            '1V8': 1.8, '1.8V': 1.8, '1V2': 1.2, '1.2V': 1.2,
            'VCORE': 1.2, 'VDDA': 3.3, 'AVDD': 3.3, 'DVDD': 1.8
        }
        
        for pattern, voltage in voltage_patterns.items():
            if pattern in pin_name:
                return voltage
        
        # Check component value for voltage regulators
        component_ref = pin.component_ref.upper()
        if component_ref.startswith('U') and 'REG' in component_ref:
            # Try to extract voltage from regulator name
            if '3.3' in component_ref or '33' in component_ref:
                return 3.3
            elif '5.0' in component_ref or '50' in component_ref:
                return 5.0
            elif '1.8' in component_ref or '18' in component_ref:
                return 1.8
        
        return 0.0  # Unknown voltage
    
    def _build_power_tree(self, root_voltage: float, pins: List[PinInfo]) -> Optional[PowerDistributionTree]:
        """Build power distribution tree from voltage pins"""
        if not pins:
            return None
        
        # Find power sources (regulators, connectors)
        source_pins = []
        load_pins = []
        
        for pin in pins:
            component_type = self._get_component_type_from_ref(pin.component_ref)
            if component_type in ['regulator', 'connector', 'battery']:
                source_pins.append(pin)
            else:
                load_pins.append(pin)
        
        if not source_pins:
            # No clear source, use first pin as source
            source_pins = [pins[0]]
            load_pins = pins[1:]
        
        # Create root node from primary source
        root_pin = source_pins[0]
        root_node = HierarchicalNode(
            name=f"PWR_{root_voltage}V_ROOT",
            pins=[root_pin],
            position=WirePoint(x=root_pin.absolute_x, y=root_pin.absolute_y),
            node_type="power",
            voltage_level=root_voltage,
            current_capacity_ma=1000.0  # Default capacity
        )
        
        # Create load nodes
        load_nodes = []
        for load_pin in load_pins:
            load_node = HierarchicalNode(
                name=f"PWR_{root_voltage}V_{load_pin.component_ref}",
                pins=[load_pin],
                position=WirePoint(x=load_pin.absolute_x, y=load_pin.absolute_y),
                parent=root_node,
                node_type="load",
                voltage_level=root_voltage,
                current_capacity_ma=100.0  # Estimated load
            )
            load_nodes.append(load_node)
            root_node.children.append(load_node)
        
        # Build voltage level mapping
        voltage_levels = {node.name: node.voltage_level for node in [root_node] + load_nodes}
        current_requirements = {node.name: node.current_capacity_ma for node in [root_node] + load_nodes}
        
        return PowerDistributionTree(
            name=f"PWR_TREE_{root_voltage}V",
            root_voltage=root_voltage,
            root_node=root_node,
            voltage_levels=voltage_levels,
            current_requirements=current_requirements,
            regulation_nodes=[root_node]
        )
    
    def _get_component_type_from_ref(self, reference: str) -> str:
        """Get component type from reference designator"""
        ref_upper = reference.upper()
        
        if ref_upper.startswith('U') and any(reg in ref_upper for reg in ['REG', 'LDO', 'BUCK', 'BOOST']):
            return 'regulator'
        elif ref_upper.startswith('J'):
            return 'connector'
        elif ref_upper.startswith('BT'):
            return 'battery'
        elif ref_upper.startswith('U'):
            return 'ic'
        else:
            return 'load'
    
    def create_hierarchical_power_nets(self, tree: PowerDistributionTree) -> List[SchematicNet]:
        """Create hierarchical power distribution nets"""
        nets = []
        
        # Create main power rail
        main_net = self._create_power_rail_net(tree.root_node, tree.voltage_levels)
        nets.append(main_net)
        
        # Create distribution branches
        branch_nets = self._create_power_branches(tree.root_node, tree.voltage_levels)
        nets.extend(branch_nets)
        
        return nets
    
    def _create_power_rail_net(self, root_node: HierarchicalNode, voltage_levels: Dict[str, float]) -> SchematicNet:
        """Create main power rail with proper width and routing"""
        all_pins = self._collect_all_pins_from_tree(root_node)
        
        # Calculate trace width based on voltage and current
        trace_width = self.power_trace_widths.get(root_node.voltage_level, self.default_power_width)
        
        # Create power rail routing
        wires, junctions = self._create_power_tree_routing(root_node, trace_width)
        
        # Create routing constraints for power rail
        constraints = RoutingConstraints(
            min_width_mm=trace_width,
            max_width_mm=trace_width * 2,
            min_clearance_mm=0.2,
            priority=10  # Highest priority for power
        )
        
        net = SchematicNet(
            name=root_node.name,
            wires=wires,
            junctions=junctions,
            pins=[f"{pin.component_ref}_{pin.pin_number}" for pin in all_pins],
            net_type=NetType.POWER,
            is_power_net=True,
            is_tree_root=True,
            routing_constraints=constraints
        )
        
        return net
    
    def _create_power_branches(self, root_node: HierarchicalNode, voltage_levels: Dict[str, float]) -> List[SchematicNet]:
        """Create power distribution branches"""
        nets = []
        
        # Create nets for each child branch
        for child in root_node.children:
            if child.children:  # Has its own children, create sub-tree
                branch_nets = self._create_power_branches(child, voltage_levels)
                nets.extend(branch_nets)
            else:
                # Leaf node, create connection to parent
                branch_net = self._create_branch_connection(child, root_node)
                if branch_net:
                    nets.append(branch_net)
        
        return nets
    
    def _create_branch_connection(self, child_node: HierarchicalNode, parent_node: HierarchicalNode) -> Optional[SchematicNet]:
        """Create connection from parent to child node"""
        if not child_node.pins or not parent_node.pins:
            return None
        
        # Calculate trace width for branch
        trace_width = self.power_trace_widths.get(child_node.voltage_level, 0.2)
        
        # Create routing from parent to child
        parent_pos = parent_node.position
        child_pos = child_node.position
        
        # Create Manhattan route
        route_points = self._calculate_power_branch_route(parent_pos, child_pos)
        
        wire = Wire(
            net_name=child_node.name,
            points=route_points,
            width=trace_width
        )
        
        constraints = RoutingConstraints(
            min_width_mm=trace_width,
            priority=9,
            min_clearance_mm=0.15
        )
        
        net = SchematicNet(
            name=child_node.name,
            wires=[wire],
            pins=[f"{pin.component_ref}_{pin.pin_number}" for pin in child_node.pins],
            net_type=NetType.POWER,
            is_power_net=True,
            parent_net=parent_node.name,
            routing_constraints=constraints
        )
        
        return net
    
    def _calculate_power_branch_route(self, start: WirePoint, end: WirePoint) -> List[WirePoint]:
        """Calculate optimal route for power branch"""
        # Use L-shaped routing for power branches
        intermediate = WirePoint(x=end.x, y=start.y)
        
        # Remove duplicate points
        route = [start]
        if abs(intermediate.x - start.x) > 0.1 and abs(intermediate.y - start.y) > 0.1:
            route.append(intermediate)
        if abs(end.x - route[-1].x) > 0.1 or abs(end.y - route[-1].y) > 0.1:
            route.append(end)
        
        return route
    
    def _create_power_tree_routing(self, root_node: HierarchicalNode, trace_width: float) -> Tuple[List[Wire], List[Junction]]:
        """Create tree-structured power routing"""
        wires = []
        junctions = []
        
        if not root_node.children:
            return wires, junctions
        
        # Calculate optimal routing tree
        root_pos = root_node.position
        child_positions = [child.position for child in root_node.children]
        
        if len(child_positions) == 1:
            # Direct connection
            route = self._calculate_power_branch_route(root_pos, child_positions[0])
            wire = Wire(
                net_name=root_node.name,
                points=route,
                width=trace_width
            )
            wires.append(wire)
        else:
            # Tree routing with junction points
            tree_routes = self._calculate_tree_routing(root_pos, child_positions)
            
            for route in tree_routes:
                wire = Wire(
                    net_name=root_node.name,
                    points=route,
                    width=trace_width
                )
                wires.append(wire)
            
            # Add junctions at branch points
            branch_points = self._find_branch_points(tree_routes)
            for point in branch_points:
                junction = Junction(
                    position=point,
                    diameter=0.508  # Larger junction for power
                )
                junctions.append(junction)
        
        return wires, junctions
    
    def _calculate_tree_routing(self, root: WirePoint, destinations: List[WirePoint]) -> List[List[WirePoint]]:
        """Calculate optimal tree routing to multiple destinations"""
        routes = []
        
        if len(destinations) <= 2:
            # Simple branching
            for dest in destinations:
                route = self._calculate_power_branch_route(root, dest)
                routes.append(route)
        else:
            # Calculate optimal branching point
            center_x = sum(d.x for d in destinations) / len(destinations)
            center_y = sum(d.y for d in destinations) / len(destinations)
            branch_point = WirePoint(x=center_x, y=root.y)
            
            # Route from root to branch point
            main_route = self._calculate_power_branch_route(root, branch_point)
            routes.append(main_route)
            
            # Route from branch point to each destination
            for dest in destinations:
                branch_route = self._calculate_power_branch_route(branch_point, dest)
                routes.append(branch_route)
        
        return routes
    
    def _find_branch_points(self, routes: List[List[WirePoint]]) -> List[WirePoint]:
        """Find junction points where routes branch"""
        branch_points = []
        
        # Find common points between routes
        for i, route1 in enumerate(routes):
            for j, route2 in enumerate(routes[i+1:], i+1):
                common_points = self._find_common_points(route1, route2)
                branch_points.extend(common_points)
        
        # Remove duplicates
        unique_points = []
        for point in branch_points:
            is_duplicate = False
            for existing in unique_points:
                if abs(point.x - existing.x) < 0.1 and abs(point.y - existing.y) < 0.1:
                    is_duplicate = True
                    break
            if not is_duplicate:
                unique_points.append(point)
        
        return unique_points
    
    def _find_common_points(self, route1: List[WirePoint], route2: List[WirePoint]) -> List[WirePoint]:
        """Find common points between two routes"""
        common = []
        
        for point1 in route1:
            for point2 in route2:
                if abs(point1.x - point2.x) < 0.1 and abs(point1.y - point2.y) < 0.1:
                    common.append(point1)
        
        return common
    
    def _collect_all_pins_from_tree(self, node: HierarchicalNode) -> List[PinInfo]:
        """Collect all pins from hierarchical tree"""
        all_pins = node.pins.copy()
        
        for child in node.children:
            all_pins.extend(self._collect_all_pins_from_tree(child))
        
        return all_pins
    
    def detect_signal_fan_out(self, pins: List[PinInfo]) -> List[HierarchicalNode]:
        """Detect signal fan-out patterns (1-to-many connections)"""
        fan_out_trees = []
        
        # Group pins by likely signal sources
        source_candidates = self._identify_signal_sources(pins)
        
        for source_pin in source_candidates:
            # Find pins that could be driven by this source
            driven_pins = self._find_driven_pins(source_pin, pins)
            
            if len(driven_pins) >= 2:  # Fan-out requires multiple destinations
                tree = HierarchicalNode(
                    name=f"FANOUT_{source_pin.component_ref}_{source_pin.pin_name}",
                    pins=[source_pin],
                    position=WirePoint(x=source_pin.absolute_x, y=source_pin.absolute_y),
                    node_type="source"
                )
                
                # Create child nodes for each driven pin
                for driven_pin in driven_pins:
                    child = HierarchicalNode(
                        name=f"LOAD_{driven_pin.component_ref}_{driven_pin.pin_name}",
                        pins=[driven_pin],
                        position=WirePoint(x=driven_pin.absolute_x, y=driven_pin.absolute_y),
                        parent=tree,
                        node_type="load"
                    )
                    tree.children.append(child)
                
                fan_out_trees.append(tree)
        
        return fan_out_trees
    
    def _identify_signal_sources(self, pins: List[PinInfo]) -> List[PinInfo]:
        """Identify pins likely to be signal sources"""
        sources = []
        
        for pin in pins:
            # Check pin type and component type
            if pin.pin_type in ['output', 'bidirectional']:
                sources.append(pin)
            elif 'OUT' in pin.pin_name.upper() or 'TX' in pin.pin_name.upper():
                sources.append(pin)
            elif self._get_component_type_from_ref(pin.component_ref) in ['ic', 'microcontroller']:
                sources.append(pin)
        
        return sources
    
    def _find_driven_pins(self, source_pin: PinInfo, all_pins: List[PinInfo]) -> List[PinInfo]:
        """Find pins that could be driven by a source pin"""
        driven = []
        max_distance = 50.0  # Maximum routing distance
        
        for pin in all_pins:
            if pin == source_pin:
                continue
            
            # Check if pin could be a load
            if pin.pin_type in ['input', 'bidirectional']:
                distance = math.sqrt(
                    (pin.absolute_x - source_pin.absolute_x) ** 2 +
                    (pin.absolute_y - source_pin.absolute_y) ** 2
                )
                
                if distance <= max_distance:
                    driven.append(pin)
        
        return driven
    
    def create_signal_fan_out_nets(self, fan_out_tree: HierarchicalNode) -> List[SchematicNet]:
        """Create nets for signal fan-out patterns"""
        nets = []
        
        if not fan_out_tree.children:
            return nets
        
        # Create main fan-out net
        main_net = self._create_fan_out_routing(fan_out_tree)
        nets.append(main_net)
        
        return nets
    
    def _create_fan_out_routing(self, fan_out_tree: HierarchicalNode) -> SchematicNet:
        """Create optimized fan-out routing"""
        source_pos = fan_out_tree.position
        dest_positions = [child.position for child in fan_out_tree.children]
        
        # Calculate optimal fan-out routing
        wires, junctions = self._calculate_fan_out_wires(source_pos, dest_positions, fan_out_tree.name)
        
        # Collect all pins
        all_pins = fan_out_tree.pins.copy()
        for child in fan_out_tree.children:
            all_pins.extend(child.pins)
        
        # Create routing constraints for fan-out
        constraints = RoutingConstraints(
            min_width_mm=0.1,
            priority=6,
            min_clearance_mm=0.1
        )
        
        net = SchematicNet(
            name=fan_out_tree.name,
            wires=wires,
            junctions=junctions,
            pins=[f"{pin.component_ref}_{pin.pin_number}" for pin in all_pins],
            net_type=NetType.SIGNAL,
            is_tree_root=True,
            child_nets=[child.name for child in fan_out_tree.children],
            routing_constraints=constraints
        )
        
        return net
    
    def _calculate_fan_out_wires(self, source: WirePoint, destinations: List[WirePoint], 
                                net_name: str) -> Tuple[List[Wire], List[Junction]]:
        """Calculate wires for fan-out routing"""
        wires = []
        junctions = []
        
        if len(destinations) == 1:
            # Direct connection
            route = self._calculate_power_branch_route(source, destinations[0])
            wire = Wire(net_name=net_name, points=route, width=0.1)
            wires.append(wire)
        else:
            # Star routing from source
            for dest in destinations:
                route = self._calculate_power_branch_route(source, dest)
                wire = Wire(net_name=net_name, points=route, width=0.1)
                wires.append(wire)
            
            # Add junction at source if multiple connections
            if len(destinations) > 1:
                junction = Junction(position=source, diameter=0.254)
                junctions.append(junction)
        
        return wires, junctions