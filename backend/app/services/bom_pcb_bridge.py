"""
BOM to PCB Bridge Service

Bridges BOM data with the PCB routing system by converting BOM to netlist format,
generating component placement suggestions, creating routing constraints, and
maintaining data consistency between BOM and PCB views.
"""

import logging
import asyncio
import uuid
from typing import Dict, List, Optional, Tuple, Any, Set, Union
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime
import json
import math
from collections import defaultdict

from app.models.bom import BOMComponent
from app.models.sexpression import KiCadSchematic, SymbolInstance, Pin, Property, SchematicSettings
from app.types.netlist import Netlist, Component, Net, Node, BoardDimensions
from app.services.component_library import (
    get_component_library, 
    ComponentType, 
    ComponentTypeDetector,
    ComponentMapping
)
from app.services.bom_validator import get_bom_validator, BOMValidationReport

logger = logging.getLogger(__name__)


class PlacementStrategy(Enum):
    """Component placement strategies."""
    FUNCTIONAL_GROUPS = "functional_groups"
    COMPONENT_TYPE = "component_type"
    THERMAL_ZONES = "thermal_zones"
    SIGNAL_FLOW = "signal_flow"
    GRID_LAYOUT = "grid_layout"


class RoutingConstraintType(Enum):
    """Types of routing constraints."""
    TRACE_WIDTH = "trace_width"
    VIA_SIZE = "via_size"
    CLEARANCE = "clearance"
    DIFFERENTIAL_PAIR = "differential_pair"
    LENGTH_MATCHING = "length_matching"
    IMPEDANCE_CONTROL = "impedance_control"
    THERMAL_RELIEF = "thermal_relief"


@dataclass
class PlacementConstraint:
    """Component placement constraint."""
    component_ref: str
    constraint_type: str
    value: Any
    priority: int = 1  # 1=high, 2=medium, 3=low
    description: str = ""
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class RoutingConstraint:
    """Routing constraint specification."""
    constraint_id: str
    constraint_type: RoutingConstraintType
    net_name: Optional[str] = None
    component_refs: Optional[List[str]] = None
    value: Optional[float] = None
    tolerance: Optional[float] = None
    priority: int = 1
    description: str = ""
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ComponentPlacement:
    """Component placement suggestion."""
    reference: str
    position: Tuple[float, float]  # (x, y) in mm
    rotation: float  # degrees
    layer: str  # "top" or "bottom"
    placement_group: Optional[str] = None
    confidence: float = 1.0
    reasoning: str = ""
    constraints: Optional[List[PlacementConstraint]] = None
    
    def __post_init__(self):
        if self.constraints is None:
            self.constraints = []


@dataclass
class NetConnection:
    """Network connection derived from BOM and schematic."""
    net_name: str
    nodes: List[Tuple[str, str]]  # (component_ref, pin_number)
    net_class: str = "default"
    electrical_type: str = "passive"  # passive, power, signal, clock, etc.
    priority: int = 1
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class PCBGenerationResult:
    """Result of BOM to PCB conversion."""
    success: bool
    netlist: Optional[Netlist] = None
    component_placements: Optional[List[ComponentPlacement]] = None
    routing_constraints: Optional[List[RoutingConstraint]] = None
    validation_report: Optional[BOMValidationReport] = None
    warnings: Optional[List[str]] = None
    errors: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
        if self.errors is None:
            self.errors = []
        if self.metadata is None:
            self.metadata = {}


class NetlistGenerator:
    """Generates netlist from BOM and schematic data."""
    
    def __init__(self):
        self.component_lib = get_component_library()
    
    async def generate_netlist_from_bom(self, 
                                      components: List[BOMComponent],
                                      s_expression: str = None,
                                      project_name: str = "Generated PCB") -> Netlist:
        """Generate netlist from BOM components."""
        
        # Convert BOM components to netlist components
        netlist_components = []
        component_mappings = {}
        
        for bom_comp in components:
            try:
                # Resolve component mapping
                mapping = await self.component_lib.resolve_component(
                    reference=bom_comp.reference or "",
                    value=bom_comp.value or "",
                    footprint=bom_comp.footprint or "",
                    manufacturer=bom_comp.manufacturer or "",
                    part_number=bom_comp.part_number or ""
                )
                
                component_mappings[bom_comp.reference] = mapping
                
                # Create netlist component
                netlist_comp = Component(
                    reference=bom_comp.reference or f"U{len(netlist_components) + 1}",
                    value=bom_comp.value or "Unknown",
                    footprint=mapping.footprint.name if mapping.footprint else "Unknown",
                    position={"x": 0, "y": 0},  # Will be set by placement algorithm
                    rotation=0,
                    layer="top"
                )
                
                netlist_components.append(netlist_comp)
                
            except Exception as e:
                logger.warning(f"Failed to process component {bom_comp.reference}: {e}")
                continue
        
        # Generate nets based on component types and common connections
        nets = self._generate_nets_from_components(components, component_mappings, s_expression)
        
        # Calculate board dimensions based on component count
        board_dims = self._calculate_board_dimensions(len(netlist_components))
        
        return Netlist(
            project_name=project_name,
            version="1.0",
            created_date=datetime.now().isoformat(),
            layer_count=2,  # Default to 2-layer board
            board_dimensions=board_dims,
            components=netlist_components,
            nets=nets
        )
    
    def _generate_nets_from_components(self, 
                                     components: List[BOMComponent],
                                     mappings: Dict[str, ComponentMapping],
                                     s_expression: str = None) -> List[Net]:
        """Generate logical nets from component relationships."""
        nets = []
        
        # Analyze S-expression for actual net connections if available
        if s_expression:
            nets.extend(self._extract_nets_from_sexpression(s_expression))
        
        # If no S-expression or limited nets, generate common power/ground nets
        if not nets:
            nets.extend(self._generate_common_nets(components, mappings))
        
        return nets
    
    def _extract_nets_from_sexpression(self, s_expression: str) -> List[Net]:
        """Extract net information from S-expression schematic."""
        nets = []
        
        # Parse S-expression to find wire connections
        # This is a simplified parser - in practice, you'd use a full S-expression parser
        lines = s_expression.split('\n')
        current_net_nodes = defaultdict(list)
        
        for line in lines:
            line = line.strip()
            
            # Look for wire connections (simplified pattern)
            if 'wire' in line.lower() or 'connection' in line.lower():
                # Extract component and pin references
                # This would need more sophisticated parsing
                pass
            
            # Look for symbol instances and their connections
            if 'symbol' in line and 'ref' in line:
                # Extract component reference and pins
                pass
        
        # For now, return empty list - full S-expression parsing would be complex
        return []
    
    def _generate_common_nets(self, 
                            components: List[BOMComponent],
                            mappings: Dict[str, ComponentMapping]) -> List[Net]:
        """Generate common power and signal nets."""
        nets = []
        
        # Categorize components by type
        power_components = []
        digital_components = []
        analog_components = []
        passive_components = []
        
        for comp in components:
            if not comp.reference:
                continue
                
            comp_type = ComponentTypeDetector.detect_type(
                comp.reference, comp.value or "", comp.footprint or ""
            )
            
            if comp_type == ComponentType.IC:
                if any(keyword in (comp.value or "").lower() 
                      for keyword in ["mcu", "micro", "processor", "atmega", "stm32"]):
                    digital_components.append(comp)
                elif any(keyword in (comp.value or "").lower() 
                        for keyword in ["amp", "opamp", "adc", "dac"]):
                    analog_components.append(comp)
                else:
                    digital_components.append(comp)  # Default to digital
            else:
                passive_components.append(comp)
        
        # Generate VCC/VDD net
        vcc_nodes = []
        for comp in digital_components + analog_components:
            vcc_nodes.append(Node(component=comp.reference, pin="VCC"))
            vcc_nodes.append(Node(component=comp.reference, pin="VDD"))
        
        # Add power supply components
        for comp in passive_components:
            if comp.reference and comp.reference.startswith('C'):
                # Capacitors often connect to power
                vcc_nodes.append(Node(component=comp.reference, pin="1"))
        
        if vcc_nodes:
            nets.append(Net(name="VCC", nodes=vcc_nodes[:10]))  # Limit nodes
        
        # Generate GND net
        gnd_nodes = []
        for comp in components:
            if comp.reference:
                gnd_nodes.append(Node(component=comp.reference, pin="GND"))
                gnd_nodes.append(Node(component=comp.reference, pin="VSS"))
                
                # For capacitors and other passives, add pin 2 to ground
                if comp.reference.startswith(('C', 'R')):
                    gnd_nodes.append(Node(component=comp.reference, pin="2"))
        
        if gnd_nodes:
            nets.append(Net(name="GND", nodes=gnd_nodes[:15]))  # Limit nodes
        
        # Generate signal nets for digital components
        for i, comp in enumerate(digital_components):
            if comp.reference:
                # Create some basic signal nets
                signal_nets = [
                    f"{comp.reference}_CLK",
                    f"{comp.reference}_DATA",
                    f"{comp.reference}_EN"
                ]
                
                for net_name in signal_nets[:2]:  # Limit to 2 per component
                    nodes = [
                        Node(component=comp.reference, pin=str(i+3)),  # Arbitrary pin assignment
                    ]
                    
                    # Connect to some passive components
                    if i < len(passive_components):
                        passive_comp = passive_components[i]
                        if passive_comp.reference:
                            nodes.append(Node(component=passive_comp.reference, pin="1"))
                    
                    nets.append(Net(name=net_name, nodes=nodes))
        
        return nets[:20]  # Limit total nets for performance
    
    def _calculate_board_dimensions(self, component_count: int) -> BoardDimensions:
        """Calculate appropriate board dimensions based on component count."""
        # Rough estimation based on component density
        area_per_component = 100  # mm² per component (rough estimate)
        total_area = component_count * area_per_component
        
        # Add margin
        total_area *= 1.5
        
        # Calculate roughly square dimensions
        side_length = math.sqrt(total_area)
        
        # Round to reasonable PCB sizes
        width = max(20, min(100, round(side_length / 5) * 5))  # Round to 5mm
        height = max(20, min(80, round((total_area / width) / 5) * 5))
        
        return BoardDimensions(width=width, height=height)


class ComponentPlacer:
    """Generates component placement suggestions."""
    
    def __init__(self, board_dims: BoardDimensions):
        self.board_dims = board_dims
        self.component_lib = get_component_library()
    
    async def generate_placements(self, 
                                components: List[BOMComponent],
                                strategy: PlacementStrategy = PlacementStrategy.FUNCTIONAL_GROUPS,
                                constraints: List[PlacementConstraint] = None) -> List[ComponentPlacement]:
        """Generate component placement suggestions."""
        
        if strategy == PlacementStrategy.FUNCTIONAL_GROUPS:
            return await self._place_by_functional_groups(components, constraints)
        elif strategy == PlacementStrategy.COMPONENT_TYPE:
            return await self._place_by_component_type(components, constraints)
        elif strategy == PlacementStrategy.GRID_LAYOUT:
            return await self._place_in_grid(components, constraints)
        else:
            # Default to grid layout
            return await self._place_in_grid(components, constraints)
    
    async def _place_by_functional_groups(self, 
                                        components: List[BOMComponent],
                                        constraints: List[PlacementConstraint] = None) -> List[ComponentPlacement]:
        """Place components grouped by functional blocks."""
        placements = []
        
        # Group components by function
        groups = self._group_components_by_function(components)
        
        # Define placement areas for each group
        group_areas = self._calculate_group_areas(groups)
        
        for group_name, group_components in groups.items():
            area = group_areas[group_name]
            group_placements = await self._place_group_in_area(
                group_components, area, group_name
            )
            placements.extend(group_placements)
        
        return placements
    
    async def _place_by_component_type(self, 
                                     components: List[BOMComponent],
                                     constraints: List[PlacementConstraint] = None) -> List[ComponentPlacement]:
        """Place components grouped by type (ICs, passives, etc.)."""
        placements = []
        
        # Group by component type
        type_groups = defaultdict(list)
        for comp in components:
            comp_type = ComponentTypeDetector.detect_type(
                comp.reference or "", comp.value or "", comp.footprint or ""
            )
            type_groups[comp_type].append(comp)
        
        # Define placement zones for each type
        zones = self._calculate_type_zones(type_groups)
        
        for comp_type, comps in type_groups.items():
            zone = zones[comp_type]
            type_placements = await self._place_components_in_zone(comps, zone, comp_type.value)
            placements.extend(type_placements)
        
        return placements
    
    async def _place_in_grid(self, 
                           components: List[BOMComponent],
                           constraints: List[PlacementConstraint] = None) -> List[ComponentPlacement]:
        """Place components in a regular grid pattern."""
        placements = []
        
        # Calculate grid parameters
        margin = 5  # mm
        spacing = 8  # mm between components
        
        usable_width = self.board_dims.width - 2 * margin
        usable_height = self.board_dims.height - 2 * margin
        
        cols = max(1, int(usable_width / spacing))
        rows = max(1, int(usable_height / spacing))
        
        x_step = usable_width / max(1, cols - 1) if cols > 1 else 0
        y_step = usable_height / max(1, rows - 1) if rows > 1 else 0
        
        # Place components
        for i, comp in enumerate(components):
            if not comp.reference:
                continue
                
            row = i // cols
            col = i % cols
            
            if row >= rows:
                # Too many components, start overlapping
                row = row % rows
                logger.warning(f"Too many components for board size, overlapping placement for {comp.reference}")
            
            x = margin + col * x_step
            y = margin + row * y_step
            
            # Determine component rotation based on type
            comp_type = ComponentTypeDetector.detect_type(
                comp.reference, comp.value or "", comp.footprint or ""
            )
            rotation = self._get_default_rotation(comp_type)
            
            placement = ComponentPlacement(
                reference=comp.reference,
                position=(x, y),
                rotation=rotation,
                layer="top",
                placement_group="grid",
                confidence=0.8,
                reasoning=f"Grid placement at position ({row}, {col})"
            )
            
            placements.append(placement)
        
        return placements
    
    def _group_components_by_function(self, components: List[BOMComponent]) -> Dict[str, List[BOMComponent]]:
        """Group components by functional blocks."""
        groups = {
            "power": [],
            "mcu": [],
            "analog": [],
            "digital_io": [],
            "passive": [],
            "connectors": [],
            "misc": []
        }
        
        for comp in components:
            if not comp.reference:
                groups["misc"].append(comp)
                continue
            
            comp_type = ComponentTypeDetector.detect_type(
                comp.reference, comp.value or "", comp.footprint or ""
            )
            
            # Categorize by function
            if comp_type == ComponentType.IC:
                value_lower = (comp.value or "").lower()
                if any(keyword in value_lower for keyword in ["regulator", "ldo", "buck", "boost"]):
                    groups["power"].append(comp)
                elif any(keyword in value_lower for keyword in ["mcu", "micro", "atmega", "stm32", "processor"]):
                    groups["mcu"].append(comp)
                elif any(keyword in value_lower for keyword in ["amp", "opamp", "adc", "dac", "analog"]):
                    groups["analog"].append(comp)
                else:
                    groups["digital_io"].append(comp)
            elif comp_type == ComponentType.CONNECTOR:
                groups["connectors"].append(comp)
            elif comp_type in [ComponentType.RESISTOR, ComponentType.CAPACITOR, ComponentType.INDUCTOR]:
                groups["passive"].append(comp)
            else:
                groups["misc"].append(comp)
        
        # Remove empty groups
        return {k: v for k, v in groups.items() if v}
    
    def _calculate_group_areas(self, groups: Dict[str, List[BOMComponent]]) -> Dict[str, Dict[str, float]]:
        """Calculate placement areas for functional groups."""
        total_components = sum(len(comps) for comps in groups.values())
        if total_components == 0:
            return {}
        
        # Define area allocation percentages
        area_allocations = {
            "mcu": 0.15,        # Central area
            "power": 0.20,      # Edge area for heat dissipation
            "analog": 0.15,     # Isolated area
            "digital_io": 0.20, # Distributed
            "passive": 0.20,    # Distributed near other components
            "connectors": 0.10  # Edge area
        }
        
        areas = {}
        
        # MCU in center
        if "mcu" in groups:
            areas["mcu"] = {
                "x_min": self.board_dims.width * 0.3,
                "x_max": self.board_dims.width * 0.7,
                "y_min": self.board_dims.height * 0.3,
                "y_max": self.board_dims.height * 0.7
            }
        
        # Power near edge for thermal management
        if "power" in groups:
            areas["power"] = {
                "x_min": 5,
                "x_max": self.board_dims.width * 0.3,
                "y_min": 5,
                "y_max": self.board_dims.height - 5
            }
        
        # Analog in isolated area
        if "analog" in groups:
            areas["analog"] = {
                "x_min": self.board_dims.width * 0.7,
                "x_max": self.board_dims.width - 5,
                "y_min": 5,
                "y_max": self.board_dims.height * 0.5
            }
        
        # Digital I/O distributed
        if "digital_io" in groups:
            areas["digital_io"] = {
                "x_min": self.board_dims.width * 0.2,
                "x_max": self.board_dims.width * 0.8,
                "y_min": self.board_dims.height * 0.7,
                "y_max": self.board_dims.height - 5
            }
        
        # Passive components near other components
        if "passive" in groups:
            areas["passive"] = {
                "x_min": 5,
                "x_max": self.board_dims.width - 5,
                "y_min": 5,
                "y_max": self.board_dims.height - 5
            }
        
        # Connectors at edges
        if "connectors" in groups:
            areas["connectors"] = {
                "x_min": 0,
                "x_max": self.board_dims.width,
                "y_min": 0,
                "y_max": 10  # Top edge
            }
        
        return areas
    
    def _calculate_type_zones(self, type_groups: Dict[ComponentType, List[BOMComponent]]) -> Dict[ComponentType, Dict[str, float]]:
        """Calculate placement zones for component types."""
        zones = {}
        
        # Simple zone allocation - could be more sophisticated
        zone_height = self.board_dims.height / len(type_groups)
        
        for i, comp_type in enumerate(type_groups.keys()):
            zones[comp_type] = {
                "x_min": 5,
                "x_max": self.board_dims.width - 5,
                "y_min": i * zone_height + 2,
                "y_max": (i + 1) * zone_height - 2
            }
        
        return zones
    
    async def _place_group_in_area(self, 
                                 components: List[BOMComponent],
                                 area: Dict[str, float],
                                 group_name: str) -> List[ComponentPlacement]:
        """Place components within a specific area."""
        placements = []
        
        if not components:
            return placements
        
        # Calculate grid within area
        margin = 2
        spacing = 6
        
        area_width = area["x_max"] - area["x_min"] - 2 * margin
        area_height = area["y_max"] - area["y_min"] - 2 * margin
        
        cols = max(1, int(area_width / spacing))
        rows = max(1, int(area_height / spacing))
        
        x_step = area_width / max(1, cols - 1) if cols > 1 else 0
        y_step = area_height / max(1, rows - 1) if rows > 1 else 0
        
        for i, comp in enumerate(components):
            if not comp.reference:
                continue
            
            row = i // cols
            col = i % cols
            
            if row >= rows:
                row = row % rows
            
            x = area["x_min"] + margin + col * x_step
            y = area["y_min"] + margin + row * y_step
            
            comp_type = ComponentTypeDetector.detect_type(
                comp.reference, comp.value or "", comp.footprint or ""
            )
            
            placement = ComponentPlacement(
                reference=comp.reference,
                position=(x, y),
                rotation=self._get_default_rotation(comp_type),
                layer="top",
                placement_group=group_name,
                confidence=0.9,
                reasoning=f"Functional group placement in {group_name} area"
            )
            
            placements.append(placement)
        
        return placements
    
    async def _place_components_in_zone(self, 
                                      components: List[BOMComponent],
                                      zone: Dict[str, float],
                                      zone_name: str) -> List[ComponentPlacement]:
        """Place components within a type-specific zone."""
        return await self._place_group_in_area(components, zone, f"type_{zone_name}")
    
    def _get_default_rotation(self, comp_type: ComponentType) -> float:
        """Get default rotation for component type."""
        rotations = {
            ComponentType.RESISTOR: 0,
            ComponentType.CAPACITOR: 0,
            ComponentType.INDUCTOR: 0,
            ComponentType.IC: 0,
            ComponentType.CONNECTOR: 90,  # Connectors often along edge
            ComponentType.DIODE: 0,
            ComponentType.LED: 0,
            ComponentType.TRANSISTOR: 0
        }
        return rotations.get(comp_type, 0)


class RoutingConstraintGenerator:
    """Generates routing constraints based on BOM specifications."""
    
    def __init__(self):
        self.constraint_rules = self._load_constraint_rules()
    
    def generate_constraints(self, 
                           components: List[BOMComponent],
                           nets: List[Net]) -> List[RoutingConstraint]:
        """Generate routing constraints from BOM and nets."""
        constraints = []
        
        # Generate constraints based on component types
        constraints.extend(self._generate_component_constraints(components))
        
        # Generate net-based constraints
        constraints.extend(self._generate_net_constraints(nets))
        
        # Generate power constraints
        constraints.extend(self._generate_power_constraints(components, nets))
        
        # Generate signal integrity constraints
        constraints.extend(self._generate_signal_constraints(components, nets))
        
        return constraints
    
    def _generate_component_constraints(self, components: List[BOMComponent]) -> List[RoutingConstraint]:
        """Generate constraints based on component specifications."""
        constraints = []
        
        for comp in components:
            if not comp.reference:
                continue
            
            comp_type = ComponentTypeDetector.detect_type(
                comp.reference, comp.value or "", comp.footprint or ""
            )
            
            # Power component constraints
            if comp_type == ComponentType.IC:
                value_lower = (comp.value or "").lower()
                
                if any(keyword in value_lower for keyword in ["regulator", "ldo", "buck", "boost"]):
                    # Power regulator constraints
                    constraints.append(RoutingConstraint(
                        constraint_id=f"{comp.reference}_power_trace",
                        constraint_type=RoutingConstraintType.TRACE_WIDTH,
                        component_refs=[comp.reference],
                        value=0.5,  # mm
                        priority=1,
                        description=f"Wide traces for power regulator {comp.reference}"
                    ))
                
                elif any(keyword in value_lower for keyword in ["mcu", "micro", "processor"]):
                    # MCU constraints
                    constraints.append(RoutingConstraint(
                        constraint_id=f"{comp.reference}_clearance",
                        constraint_type=RoutingConstraintType.CLEARANCE,
                        component_refs=[comp.reference],
                        value=0.15,  # mm
                        priority=2,
                        description=f"Standard clearance for MCU {comp.reference}"
                    ))
            
            # High-speed digital constraints
            if comp.footprint and any(pkg in comp.footprint.upper() for pkg in ["QFP", "BGA", "LGA"]):
                constraints.append(RoutingConstraint(
                    constraint_id=f"{comp.reference}_via_size",
                    constraint_type=RoutingConstraintType.VIA_SIZE,
                    component_refs=[comp.reference],
                    value=0.2,  # mm
                    priority=2,
                    description=f"Small vias for fine-pitch component {comp.reference}"
                ))
        
        return constraints
    
    def _generate_net_constraints(self, nets: List[Net]) -> List[RoutingConstraint]:
        """Generate constraints based on net characteristics."""
        constraints = []
        
        for net in nets:
            net_name_lower = net.name.lower()
            
            # Clock nets
            if any(keyword in net_name_lower for keyword in ["clk", "clock", "osc"]):
                constraints.append(RoutingConstraint(
                    constraint_id=f"{net.name}_length_match",
                    constraint_type=RoutingConstraintType.LENGTH_MATCHING,
                    net_name=net.name,
                    value=0.1,  # mm tolerance
                    priority=1,
                    description=f"Length matching for clock net {net.name}"
                ))
                
                constraints.append(RoutingConstraint(
                    constraint_id=f"{net.name}_impedance",
                    constraint_type=RoutingConstraintType.IMPEDANCE_CONTROL,
                    net_name=net.name,
                    value=50.0,  # ohms
                    tolerance=10.0,
                    priority=1,
                    description=f"50Ω impedance control for clock net {net.name}"
                ))
            
            # Differential pairs
            if any(keyword in net_name_lower for keyword in ["diff", "p", "n", "dp", "dn"]):
                # Find matching differential pair
                pair_net = self._find_differential_pair(net, nets)
                if pair_net:
                    constraints.append(RoutingConstraint(
                        constraint_id=f"{net.name}_diff_pair",
                        constraint_type=RoutingConstraintType.DIFFERENTIAL_PAIR,
                        net_name=net.name,
                        value=100.0,  # ohms differential impedance
                        tolerance=10.0,
                        priority=1,
                        description=f"Differential pair constraint for {net.name}",
                        metadata={"pair_net": pair_net.name}
                    ))
        
        return constraints
    
    def _generate_power_constraints(self, 
                                  components: List[BOMComponent],
                                  nets: List[Net]) -> List[RoutingConstraint]:
        """Generate power-specific routing constraints."""
        constraints = []
        
        # Find power nets
        power_nets = [net for net in nets if any(
            keyword in net.name.upper() for keyword in ["VCC", "VDD", "VIN", "VOUT", "+5V", "+3V3", "+12V"]
        )]
        
        for net in power_nets:
            # Wide traces for power
            constraints.append(RoutingConstraint(
                constraint_id=f"{net.name}_power_width",
                constraint_type=RoutingConstraintType.TRACE_WIDTH,
                net_name=net.name,
                value=0.4,  # mm
                priority=1,
                description=f"Wide trace for power net {net.name}"
            ))
            
            # Thermal relief for power connections
            constraints.append(RoutingConstraint(
                constraint_id=f"{net.name}_thermal_relief",
                constraint_type=RoutingConstraintType.THERMAL_RELIEF,
                net_name=net.name,
                value=1.0,  # Use thermal relief
                priority=2,
                description=f"Thermal relief for power net {net.name}"
            ))
        
        # Ground nets
        ground_nets = [net for net in nets if any(
            keyword in net.name.upper() for keyword in ["GND", "VSS", "AGND", "DGND"]
        )]
        
        for net in ground_nets:
            constraints.append(RoutingConstraint(
                constraint_id=f"{net.name}_ground_width",
                constraint_type=RoutingConstraintType.TRACE_WIDTH,
                net_name=net.name,
                value=0.3,  # mm
                priority=1,
                description=f"Wide trace for ground net {net.name}"
            ))
        
        return constraints
    
    def _generate_signal_constraints(self, 
                                   components: List[BOMComponent],
                                   nets: List[Net]) -> List[RoutingConstraint]:
        """Generate signal integrity constraints."""
        constraints = []
        
        # High-speed signal nets
        high_speed_nets = [net for net in nets if any(
            keyword in net.name.upper() for keyword in ["SPI", "I2C", "UART", "USB", "DATA", "ADDR"]
        )]
        
        for net in high_speed_nets:
            # Controlled impedance
            constraints.append(RoutingConstraint(
                constraint_id=f"{net.name}_impedance_control",
                constraint_type=RoutingConstraintType.IMPEDANCE_CONTROL,
                net_name=net.name,
                value=50.0,  # ohms
                tolerance=10.0,
                priority=2,
                description=f"Impedance control for signal {net.name}"
            ))
            
            # Length matching for buses
            if any(keyword in net.name.upper() for keyword in ["DATA", "ADDR"]):
                constraints.append(RoutingConstraint(
                    constraint_id=f"{net.name}_length_match",
                    constraint_type=RoutingConstraintType.LENGTH_MATCHING,
                    net_name=net.name,
                    value=0.5,  # mm tolerance
                    priority=2,
                    description=f"Length matching for bus signal {net.name}"
                ))
        
        return constraints
    
    def _find_differential_pair(self, net: Net, all_nets: List[Net]) -> Optional[Net]:
        """Find the matching differential pair net."""
        net_name = net.name.upper()
        
        # Common differential pair naming patterns
        if net_name.endswith('_P'):
            pair_name = net_name[:-2] + '_N'
        elif net_name.endswith('_N'):
            pair_name = net_name[:-2] + '_P'
        elif net_name.endswith('P'):
            pair_name = net_name[:-1] + 'N'
        elif net_name.endswith('N'):
            pair_name = net_name[:-1] + 'P'
        else:
            return None
        
        for other_net in all_nets:
            if other_net.name.upper() == pair_name:
                return other_net
        
        return None
    
    def _load_constraint_rules(self) -> Dict[str, Any]:
        """Load constraint rules configuration."""
        return {
            "default_trace_width": 0.15,  # mm
            "default_clearance": 0.1,     # mm
            "default_via_size": 0.3,      # mm
            "power_trace_width": 0.4,     # mm
            "clock_impedance": 50.0,      # ohms
            "differential_impedance": 100.0,  # ohms
        }


class BOMPCBBridge:
    """Main service bridging BOM data with PCB routing system."""
    
    def __init__(self):
        self.netlist_generator = NetlistGenerator()
        self.constraint_generator = RoutingConstraintGenerator()
        self.validator = get_bom_validator()
    
    async def convert_bom_to_pcb(self, 
                               components: List[BOMComponent],
                               s_expression: str = None,
                               project_name: str = "Generated PCB",
                               placement_strategy: PlacementStrategy = PlacementStrategy.FUNCTIONAL_GROUPS,
                               board_width: float = None,
                               board_height: float = None) -> PCBGenerationResult:
        """Convert BOM to complete PCB data with netlist, placements, and constraints."""
        
        try:
            warnings = []
            errors = []
            
            # Validate BOM first
            validation_report = await self.validator.validate_bom(components)
            
            # Check for critical issues
            critical_issues = sum(1 for result in validation_report.component_results 
                                for issue in result.issues 
                                if issue.severity.value == "critical")
            
            if critical_issues > 0:
                errors.append(f"Found {critical_issues} critical BOM validation issues")
            
            # Generate netlist
            logger.info("Generating netlist from BOM...")
            netlist = await self.netlist_generator.generate_netlist_from_bom(
                components, s_expression, project_name
            )
            
            # Override board dimensions if provided
            if board_width and board_height:
                netlist.board_dimensions = BoardDimensions(width=board_width, height=board_height)
            
            # Generate component placements
            logger.info("Generating component placements...")
            placer = ComponentPlacer(netlist.board_dimensions)
            placements = await placer.generate_placements(components, placement_strategy)
            
            # Update netlist component positions
            placement_dict = {p.reference: p for p in placements}
            for component in netlist.components:
                if component.reference in placement_dict:
                    placement = placement_dict[component.reference]
                    component.position = {"x": placement.position[0], "y": placement.position[1]}
                    component.rotation = placement.rotation
                    component.layer = placement.layer
            
            # Generate routing constraints
            logger.info("Generating routing constraints...")
            constraints = self.constraint_generator.generate_constraints(components, netlist.nets)
            
            # Calculate success metrics
            success = len(errors) == 0
            
            if validation_report.overall_score < 70:
                warnings.append(f"BOM validation score is low ({validation_report.overall_score:.1f}%)")
            
            metadata = {
                "generation_timestamp": datetime.now().isoformat(),
                "total_components": len(components),
                "generated_nets": len(netlist.nets),
                "placement_strategy": placement_strategy.value,
                "validation_score": validation_report.overall_score,
                "routing_constraints": len(constraints)
            }
            
            return PCBGenerationResult(
                success=success,
                netlist=netlist,
                component_placements=placements,
                routing_constraints=constraints,
                validation_report=validation_report,
                warnings=warnings,
                errors=errors,
                metadata=metadata
            )
            
        except Exception as e:
            logger.error(f"BOM to PCB conversion failed: {e}")
            return PCBGenerationResult(
                success=False,
                errors=[f"Conversion failed: {str(e)}"]
            )
    
    async def update_pcb_from_bom_changes(self, 
                                        original_netlist: Netlist,
                                        updated_components: List[BOMComponent]) -> PCBGenerationResult:
        """Update existing PCB design based on BOM changes."""
        
        # This would implement incremental updates to minimize disruption
        # For now, perform full regeneration
        return await self.convert_bom_to_pcb(
            updated_components,
            project_name=original_netlist.project_name
        )
    
    def analyze_bom_pcb_consistency(self, 
                                  bom_components: List[BOMComponent],
                                  netlist: Netlist) -> Dict[str, Any]:
        """Analyze consistency between BOM and PCB netlist."""
        
        # Extract component references
        bom_refs = {comp.reference for comp in bom_components if comp.reference}
        netlist_refs = {comp.reference for comp in netlist.components}
        
        # Find mismatches
        missing_in_netlist = bom_refs - netlist_refs
        missing_in_bom = netlist_refs - bom_refs
        
        # Check component values and footprints
        value_mismatches = []
        footprint_mismatches = []
        
        for bom_comp in bom_components:
            if bom_comp.reference:
                netlist_comp = next(
                    (nc for nc in netlist.components if nc.reference == bom_comp.reference),
                    None
                )
                
                if netlist_comp:
                    if bom_comp.value != netlist_comp.value:
                        value_mismatches.append({
                            "reference": bom_comp.reference,
                            "bom_value": bom_comp.value,
                            "netlist_value": netlist_comp.value
                        })
                    
                    if bom_comp.footprint != netlist_comp.footprint:
                        footprint_mismatches.append({
                            "reference": bom_comp.reference,
                            "bom_footprint": bom_comp.footprint,
                            "netlist_footprint": netlist_comp.footprint
                        })
        
        return {
            "consistent": len(missing_in_netlist) == 0 and len(missing_in_bom) == 0 and 
                         len(value_mismatches) == 0 and len(footprint_mismatches) == 0,
            "missing_in_netlist": list(missing_in_netlist),
            "missing_in_bom": list(missing_in_bom),
            "value_mismatches": value_mismatches,
            "footprint_mismatches": footprint_mismatches,
            "total_components_bom": len(bom_components),
            "total_components_netlist": len(netlist.components)
        }


# Global bridge instance
_bom_pcb_bridge: Optional[BOMPCBBridge] = None


def get_bom_pcb_bridge() -> BOMPCBBridge:
    """Get the global BOM PCB bridge instance."""
    global _bom_pcb_bridge
    if _bom_pcb_bridge is None:
        _bom_pcb_bridge = BOMPCBBridge()
    return _bom_pcb_bridge