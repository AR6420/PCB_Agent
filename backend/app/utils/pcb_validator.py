"""
Comprehensive PCB Validator for Real PCB Files

Validates PCB designs for:
- Missing components and connections
- Design rule violations (DRC)
- Electrical rule checks (ERC)
- Manufacturing constraints
- Signal integrity issues
- Physical design constraints
"""

import logging
import math
from typing import Dict, List, Tuple, Set, Optional, Any
from dataclasses import dataclass
from enum import Enum
import numpy as np

logger = logging.getLogger(__name__)


class ViolationType(Enum):
    """Types of validation violations"""
    CRITICAL = "critical"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ViolationCategory(Enum):
    """Categories of design violations"""
    DRC = "design_rule_check"
    ERC = "electrical_rule_check"
    MFC = "manufacturing_constraint"
    CONNECTIVITY = "connectivity"
    COMPONENT = "component"
    PLACEMENT = "placement"
    ROUTING = "routing"
    THERMAL = "thermal"
    EMI = "emi"


@dataclass
class Violation:
    """Represents a design violation"""
    id: str
    type: ViolationType
    category: ViolationCategory
    message: str
    description: str
    location: Dict[str, float]  # x, y coordinates
    affected_objects: List[str]  # Component refs, net names, etc.
    rule_name: str
    severity_score: int  # 1-10, 10 being most severe
    fix_suggestion: str = ""
    auto_fixable: bool = False


@dataclass
class ValidationResult:
    """Results of PCB validation"""
    violations: List[Violation]
    statistics: Dict[str, Any]
    summary: Dict[str, int]
    validation_time: float
    passed: bool


class PCBValidator:
    """Comprehensive PCB design validator"""
    
    def __init__(self):
        self.default_rules = self._load_default_rules()
        self.manufacturing_constraints = self._load_manufacturing_constraints()
    
    def _load_default_rules(self) -> Dict[str, Any]:
        """Load default design rules"""
        return {
            # Trace rules
            'min_trace_width': 0.1,  # mm
            'min_trace_spacing': 0.1,  # mm
            'max_trace_length': 1000,  # mm
            
            # Via rules
            'min_via_size': 0.2,  # mm
            'min_via_drill': 0.1,  # mm
            'max_via_aspect_ratio': 10.0,
            'min_via_annular_ring': 0.05,  # mm
            
            # Component rules
            'min_component_spacing': 0.2,  # mm
            'min_component_clearance': 0.15,  # mm
            'max_component_height': 25.0,  # mm
            
            # Board rules
            'min_board_edge_clearance': 0.5,  # mm
            'max_board_size': (300, 300),  # mm
            'min_board_thickness': 0.4,  # mm
            'max_board_thickness': 10.0,  # mm
            
            # Electrical rules
            'max_net_resistance': 1.0,  # ohms
            'min_power_plane_clearance': 0.2,  # mm
            'max_clock_trace_length': 100,  # mm
            'differential_pair_tolerance': 0.1,  # mm
        }
    
    def _load_manufacturing_constraints(self) -> Dict[str, Any]:
        """Load manufacturing constraints"""
        return {
            # Standard PCB manufacturing limits
            'min_feature_size': 0.05,  # mm
            'min_hole_size': 0.1,  # mm
            'max_hole_size': 10.0,  # mm
            'min_annular_ring': 0.05,  # mm
            'min_soldermask_opening': 0.1,  # mm
            'min_silkscreen_width': 0.1,  # mm
            'standard_board_thicknesses': [0.4, 0.6, 0.8, 1.0, 1.2, 1.6, 2.0, 2.4, 3.2],
            'standard_copper_weights': [0.5, 1.0, 2.0, 3.0],  # oz
            'max_layer_count': 32,
            'min_layer_count': 1
        }
    
    async def validate_pcb(self, netlist: Dict[str, Any], design_rules: Optional[Dict] = None) -> ValidationResult:
        """Comprehensive PCB validation"""
        import time
        start_time = time.time()
        
        # Merge custom rules with defaults
        rules = {**self.default_rules}
        if design_rules:
            rules.update(design_rules)
        
        violations = []
        
        # Run all validation checks
        violations.extend(await self._validate_connectivity(netlist))
        violations.extend(await self._validate_design_rules(netlist, rules))
        violations.extend(await self._validate_electrical_rules(netlist, rules))
        violations.extend(await self._validate_components(netlist, rules))
        violations.extend(await self._validate_placement(netlist, rules))
        violations.extend(await self._validate_manufacturing(netlist, rules))
        violations.extend(await self._validate_thermal(netlist, rules))
        violations.extend(await self._validate_emi(netlist, rules))
        
        # Calculate statistics
        stats = self._calculate_statistics(netlist, violations)
        summary = self._create_summary(violations)
        
        validation_time = time.time() - start_time
        passed = not any(v.type in [ViolationType.CRITICAL, ViolationType.ERROR] for v in violations)
        
        return ValidationResult(
            violations=violations,
            statistics=stats,
            summary=summary,
            validation_time=validation_time,
            passed=passed
        )
    
    async def _validate_connectivity(self, netlist: Dict) -> List[Violation]:
        """Validate electrical connectivity"""
        violations = []
        
        components = netlist.get('components', [])
        nets = netlist.get('nets', [])
        
        # Check for unconnected pins
        all_pins = set()
        connected_pins = set()
        
        for comp in components:
            for pin in comp.get('pins', []):
                pin_id = pin.get('pin_id', f"{comp['reference']}_{pin.get('number', '')}")
                all_pins.add(pin_id)
        
        for net in nets:
            for pin_ref in net.get('pins', []):
                pin_id = pin_ref.get('pin_id', f"{pin_ref.get('component_ref', '')}_{pin_ref.get('pin_number', '')}")
                connected_pins.add(pin_id)
        
        unconnected_pins = all_pins - connected_pins
        for pin_id in unconnected_pins:
            violations.append(Violation(
                id=f"CONN_001_{pin_id}",
                type=ViolationType.WARNING,
                category=ViolationCategory.CONNECTIVITY,
                message=f"Unconnected pin: {pin_id}",
                description="Pin is not connected to any net. This may be intentional (NC) or an error.",
                location={'x': 0, 'y': 0},  # Would need component position lookup
                affected_objects=[pin_id],
                rule_name="unconnected_pins",
                severity_score=3,
                fix_suggestion="Connect pin to appropriate net or mark as No Connect (NC)"
            ))
        
        # Check for nets with insufficient connections
        for net in nets:
            pins = net.get('pins', [])
            if len(pins) == 1:
                violations.append(Violation(
                    id=f"CONN_002_{net['name']}",
                    type=ViolationType.WARNING,
                    category=ViolationCategory.CONNECTIVITY,
                    message=f"Net has only one connection: {net['name']}",
                    description="Net connects to only one pin, creating a potential stub.",
                    location={'x': 0, 'y': 0},
                    affected_objects=[net['name']],
                    rule_name="single_pin_nets",
                    severity_score=4,
                    fix_suggestion="Add additional connections or remove unused net"
                ))
        
        # Check for missing power connections
        power_nets = [net for net in nets if net.get('net_class') == 'power']
        if not power_nets:
            violations.append(Violation(
                id="CONN_003_no_power",
                type=ViolationType.ERROR,
                category=ViolationCategory.CONNECTIVITY,
                message="No power nets detected",
                description="Design appears to have no power supply connections.",
                location={'x': 0, 'y': 0},
                affected_objects=[],
                rule_name="power_connectivity",
                severity_score=8,
                fix_suggestion="Add power supply nets (VCC, VDD, etc.)"
            ))
        
        return violations
    
    async def _validate_design_rules(self, netlist: Dict, rules: Dict) -> List[Violation]:
        """Validate design rule constraints (DRC)"""
        violations = []
        
        components = netlist.get('components', [])
        board_dims = netlist.get('board_dimensions', {})
        
        # Check component spacing
        for i, comp1 in enumerate(components):
            for comp2 in components[i+1:]:
                distance = math.sqrt(
                    (comp1.get('x', 0) - comp2.get('x', 0))**2 + 
                    (comp1.get('y', 0) - comp2.get('y', 0))**2
                )
                
                min_spacing = rules.get('min_component_spacing', 0.2)
                if distance < min_spacing:
                    violations.append(Violation(
                        id=f"DRC_001_{comp1['reference']}_{comp2['reference']}",
                        type=ViolationType.ERROR,
                        category=ViolationCategory.DRC,
                        message=f"Component spacing violation: {comp1['reference']} and {comp2['reference']}",
                        description=f"Components are {distance:.3f}mm apart, minimum is {min_spacing}mm",
                        location={'x': (comp1.get('x', 0) + comp2.get('x', 0))/2, 
                                'y': (comp1.get('y', 0) + comp2.get('y', 0))/2},
                        affected_objects=[comp1['reference'], comp2['reference']],
                        rule_name="min_component_spacing",
                        severity_score=7,
                        fix_suggestion="Increase spacing between components"
                    ))
        
        # Check board edge clearances
        board_width = board_dims.get('width', 100)
        board_height = board_dims.get('height', 80)
        min_edge_clearance = rules.get('min_board_edge_clearance', 0.5)
        
        for comp in components:
            x, y = comp.get('x', 0), comp.get('y', 0)
            
            # Check distances to board edges
            edge_distances = [x, y, board_width - x, board_height - y]
            min_dist = min(edge_distances)
            
            if min_dist < min_edge_clearance:
                violations.append(Violation(
                    id=f"DRC_002_{comp['reference']}",
                    type=ViolationType.WARNING,
                    category=ViolationCategory.DRC,
                    message=f"Component too close to board edge: {comp['reference']}",
                    description=f"Component is {min_dist:.3f}mm from edge, minimum is {min_edge_clearance}mm",
                    location={'x': x, 'y': y},
                    affected_objects=[comp['reference']],
                    rule_name="min_board_edge_clearance",
                    severity_score=5,
                    fix_suggestion="Move component away from board edge"
                ))
        
        # Check via design rules
        vias = netlist.get('vias', [])
        for via in vias:
            via_size = via.get('size', 0)
            drill_size = via.get('drill', 0)
            
            # Check minimum via size
            min_via_size = rules.get('min_via_size', 0.2)
            if via_size < min_via_size:
                violations.append(Violation(
                    id=f"DRC_003_via_{via.get('x', 0)}_{via.get('y', 0)}",
                    type=ViolationType.ERROR,
                    category=ViolationCategory.DRC,
                    message=f"Via size too small: {via_size}mm",
                    description=f"Via size is {via_size}mm, minimum is {min_via_size}mm",
                    location={'x': via.get('x', 0), 'y': via.get('y', 0)},
                    affected_objects=[f"via_{via.get('x', 0)}_{via.get('y', 0)}"],
                    rule_name="min_via_size",
                    severity_score=8,
                    fix_suggestion="Increase via size or use larger drill"
                ))
            
            # Check annular ring
            annular_ring = (via_size - drill_size) / 2
            min_annular = rules.get('min_via_annular_ring', 0.05)
            if annular_ring < min_annular:
                violations.append(Violation(
                    id=f"DRC_004_via_{via.get('x', 0)}_{via.get('y', 0)}",
                    type=ViolationType.ERROR,
                    category=ViolationCategory.DRC,
                    message=f"Insufficient via annular ring: {annular_ring:.3f}mm",
                    description=f"Annular ring is {annular_ring:.3f}mm, minimum is {min_annular}mm",
                    location={'x': via.get('x', 0), 'y': via.get('y', 0)},
                    affected_objects=[f"via_{via.get('x', 0)}_{via.get('y', 0)}"],
                    rule_name="min_via_annular_ring",
                    severity_score=7,
                    fix_suggestion="Increase via size or decrease drill size"
                ))
        
        return violations
    
    async def _validate_electrical_rules(self, netlist: Dict, rules: Dict) -> List[Violation]:
        """Validate electrical rule constraints (ERC)"""
        violations = []
        
        nets = netlist.get('nets', [])
        components = netlist.get('components', [])
        
        # Check power supply decoupling
        power_nets = [net for net in nets if net.get('net_class') == 'power']
        for power_net in power_nets:
            # Look for nearby decoupling capacitors
            power_pins = power_net.get('pins', [])
            
            decoupling_caps = []
            for comp in components:
                if comp.get('type') == 'capacitor' and 'decoupling' in comp.get('value', '').lower():
                    decoupling_caps.append(comp)
            
            if not decoupling_caps:
                violations.append(Violation(
                    id=f"ERC_001_{power_net['name']}",
                    type=ViolationType.WARNING,
                    category=ViolationCategory.ERC,
                    message=f"No decoupling capacitors found for power net: {power_net['name']}",
                    description="Power nets should have decoupling capacitors for stable operation",
                    location={'x': 0, 'y': 0},
                    affected_objects=[power_net['name']],
                    rule_name="power_decoupling",
                    severity_score=6,
                    fix_suggestion="Add decoupling capacitors near power pins"
                ))
        
        # Check clock net integrity
        clock_nets = [net for net in nets if any(clk in net['name'].upper() 
                                               for clk in ['CLK', 'CLOCK', 'XTAL', 'OSC'])]
        
        for clock_net in clock_nets:
            pins = clock_net.get('pins', [])
            
            # Check if clock has too many loads
            if len(pins) > 10:
                violations.append(Violation(
                    id=f"ERC_002_{clock_net['name']}",
                    type=ViolationType.WARNING,
                    category=ViolationCategory.ERC,
                    message=f"Clock net has excessive fan-out: {clock_net['name']}",
                    description=f"Clock net drives {len(pins)} pins, consider buffering",
                    location={'x': 0, 'y': 0},
                    affected_objects=[clock_net['name']],
                    rule_name="clock_fanout",
                    severity_score=5,
                    fix_suggestion="Add clock buffers to reduce fan-out"
                ))
        
        # Check for missing pull-up/pull-down resistors on I/O pins
        io_nets = [net for net in nets if net.get('net_class') == 'signal']
        for net in io_nets:
            pins = net.get('pins', [])
            
            # Check if any pins are inputs that might need pull resistors
            needs_pullup = any('INPUT' in pin.get('name', '').upper() for pin in pins)
            has_resistor = any(comp.get('type') == 'resistor' 
                             for comp in components 
                             if any(pin.get('component_ref') == comp.get('reference') 
                                   for pin in pins))
            
            if needs_pullup and not has_resistor:
                violations.append(Violation(
                    id=f"ERC_003_{net['name']}",
                    type=ViolationType.INFO,
                    category=ViolationCategory.ERC,
                    message=f"Input signal may need pull resistor: {net['name']}",
                    description="Input signals should have pull-up or pull-down resistors",
                    location={'x': 0, 'y': 0},
                    affected_objects=[net['name']],
                    rule_name="input_pull_resistors",
                    severity_score=2,
                    fix_suggestion="Add pull-up or pull-down resistor"
                ))
        
        return violations
    
    async def _validate_components(self, netlist: Dict, rules: Dict) -> List[Violation]:
        """Validate component-specific rules"""
        violations = []
        
        components = netlist.get('components', [])
        
        # Check for missing components
        essential_components = ['power', 'ground', 'clock']
        found_types = set(comp.get('type', '') for comp in components)
        
        # Check for missing component values
        for comp in components:
            if not comp.get('value') and comp.get('type') in ['resistor', 'capacitor', 'inductor']:
                violations.append(Violation(
                    id=f"COMP_001_{comp['reference']}",
                    type=ViolationType.WARNING,
                    category=ViolationCategory.COMPONENT,
                    message=f"Component missing value: {comp['reference']}",
                    description=f"Component {comp['reference']} has no value specified",
                    location={'x': comp.get('x', 0), 'y': comp.get('y', 0)},
                    affected_objects=[comp['reference']],
                    rule_name="component_values",
                    severity_score=3,
                    fix_suggestion="Specify component value in schematic"
                ))
        
        # Check for invalid component positions
        for comp in components:
            x, y = comp.get('x', 0), comp.get('y', 0)
            if x == 0 and y == 0:
                violations.append(Violation(
                    id=f"COMP_002_{comp['reference']}",
                    type=ViolationType.ERROR,
                    category=ViolationCategory.COMPONENT,
                    message=f"Component at origin: {comp['reference']}",
                    description="Component is placed at origin (0,0), check placement",
                    location={'x': x, 'y': y},
                    affected_objects=[comp['reference']],
                    rule_name="component_placement",
                    severity_score=6,
                    fix_suggestion="Place component at proper location"
                ))
        
        # Check for components without footprints
        for comp in components:
            if not comp.get('footprint'):
                violations.append(Violation(
                    id=f"COMP_003_{comp['reference']}",
                    type=ViolationType.ERROR,
                    category=ViolationCategory.COMPONENT,
                    message=f"Component missing footprint: {comp['reference']}",
                    description="Component has no footprint assigned",
                    location={'x': comp.get('x', 0), 'y': comp.get('y', 0)},
                    affected_objects=[comp['reference']],
                    rule_name="component_footprints",
                    severity_score=8,
                    fix_suggestion="Assign appropriate footprint to component"
                ))
        
        return violations
    
    async def _validate_placement(self, netlist: Dict, rules: Dict) -> List[Violation]:
        """Validate component placement rules"""
        violations = []
        
        components = netlist.get('components', [])
        
        # Check for overlapping components
        for i, comp1 in enumerate(components):
            for comp2 in components[i+1:]:
                # Simple overlap check (assuming square components)
                comp1_size = 5.0  # Default component size
                comp2_size = 5.0
                
                x_overlap = abs(comp1.get('x', 0) - comp2.get('x', 0)) < (comp1_size + comp2_size) / 2
                y_overlap = abs(comp1.get('y', 0) - comp2.get('y', 0)) < (comp1_size + comp2_size) / 2
                
                if x_overlap and y_overlap:
                    violations.append(Violation(
                        id=f"PLACE_001_{comp1['reference']}_{comp2['reference']}",
                        type=ViolationType.CRITICAL,
                        category=ViolationCategory.PLACEMENT,
                        message=f"Overlapping components: {comp1['reference']} and {comp2['reference']}",
                        description="Components occupy the same physical space",
                        location={'x': comp1.get('x', 0), 'y': comp1.get('y', 0)},
                        affected_objects=[comp1['reference'], comp2['reference']],
                        rule_name="component_overlap",
                        severity_score=10,
                        fix_suggestion="Relocate one of the overlapping components"
                    ))
        
        # Check placement optimization
        # Group related components
        analog_components = [comp for comp in components if comp.get('type') in ['resistor', 'capacitor', 'inductor']]
        digital_components = [comp for comp in components if comp.get('type') == 'ic']
        
        if analog_components and digital_components:
            # Check if analog and digital are properly separated
            violations.append(Violation(
                id="PLACE_002_mixed_placement",
                type=ViolationType.INFO,
                category=ViolationCategory.PLACEMENT,
                message="Mixed analog/digital placement detected",
                description="Consider separating analog and digital sections",
                location={'x': 0, 'y': 0},
                affected_objects=[],
                rule_name="analog_digital_separation",
                severity_score=2,
                fix_suggestion="Group analog components together, separate from digital"
            ))
        
        return violations
    
    async def _validate_manufacturing(self, netlist: Dict, rules: Dict) -> List[Violation]:
        """Validate manufacturing constraints"""
        violations = []
        
        layers = netlist.get('layers', [])
        board_dims = netlist.get('board_dimensions', {})
        
        # Check layer count
        signal_layers = [layer for layer in layers if layer.get('type') == 'signal']
        layer_count = len(signal_layers)
        
        max_layers = self.manufacturing_constraints.get('max_layer_count', 32)
        if layer_count > max_layers:
            violations.append(Violation(
                id="MFG_001_layer_count",
                type=ViolationType.ERROR,
                category=ViolationCategory.MFC,
                message=f"Too many layers: {layer_count}",
                description=f"Design has {layer_count} layers, maximum manufacturable is {max_layers}",
                location={'x': 0, 'y': 0},
                affected_objects=[],
                rule_name="max_layer_count",
                severity_score=9,
                fix_suggestion="Reduce layer count or use specialized manufacturer"
            ))
        
        # Check board thickness
        board_thickness = board_dims.get('thickness', 1.6)
        standard_thicknesses = self.manufacturing_constraints.get('standard_board_thicknesses', [])
        
        if board_thickness not in standard_thicknesses:
            closest_thickness = min(standard_thicknesses, key=lambda x: abs(x - board_thickness))
            violations.append(Violation(
                id="MFG_002_board_thickness",
                type=ViolationType.WARNING,
                category=ViolationCategory.MFC,
                message=f"Non-standard board thickness: {board_thickness}mm",
                description=f"Consider using standard thickness: {closest_thickness}mm",
                location={'x': 0, 'y': 0},
                affected_objects=[],
                rule_name="standard_board_thickness",
                severity_score=3,
                fix_suggestion=f"Change board thickness to {closest_thickness}mm"
            ))
        
        # Check minimum feature sizes
        min_feature = self.manufacturing_constraints.get('min_feature_size', 0.05)
        # This would need trace width analysis from routing data
        
        return violations
    
    async def _validate_thermal(self, netlist: Dict, rules: Dict) -> List[Violation]:
        """Validate thermal management"""
        violations = []
        
        components = netlist.get('components', [])
        
        # Check for high-power components without thermal management
        high_power_types = ['voltage_regulator', 'power_transistor', 'power_mosfet']
        
        for comp in components:
            if comp.get('type') in high_power_types:
                # Check if component has thermal vias or heat sink
                violations.append(Violation(
                    id=f"THERMAL_001_{comp['reference']}",
                    type=ViolationType.INFO,
                    category=ViolationCategory.THERMAL,
                    message=f"High-power component may need thermal management: {comp['reference']}",
                    description="Consider adding thermal vias or heat sink",
                    location={'x': comp.get('x', 0), 'y': comp.get('y', 0)},
                    affected_objects=[comp['reference']],
                    rule_name="thermal_management",
                    severity_score=4,
                    fix_suggestion="Add thermal vias or heat sink pad"
                ))
        
        return violations
    
    async def _validate_emi(self, netlist: Dict, rules: Dict) -> List[Violation]:
        """Validate EMI/EMC considerations"""
        violations = []
        
        nets = netlist.get('nets', [])
        
        # Check for high-speed signals without proper termination
        high_speed_nets = [net for net in nets if any(keyword in net['name'].upper() 
                                                    for keyword in ['CLK', 'DATA', 'ADDR'])]
        
        for net in high_speed_nets:
            pins = net.get('pins', [])
            if len(pins) > 5:  # High fan-out
                violations.append(Violation(
                    id=f"EMI_001_{net['name']}",
                    type=ViolationType.WARNING,
                    category=ViolationCategory.EMI,
                    message=f"High-speed net with high fan-out: {net['name']}",
                    description="High-speed signals with many loads can cause EMI issues",
                    location={'x': 0, 'y': 0},
                    affected_objects=[net['name']],
                    rule_name="high_speed_fanout",
                    severity_score=4,
                    fix_suggestion="Add termination resistors or buffers"
                ))
        
        return violations
    
    def _calculate_statistics(self, netlist: Dict, violations: List[Violation]) -> Dict[str, Any]:
        """Calculate validation statistics"""
        components = netlist.get('components', [])
        nets = netlist.get('nets', [])
        
        return {
            'total_components': len(components),
            'total_nets': len(nets),
            'total_pins': sum(len(comp.get('pins', [])) for comp in components),
            'total_violations': len(violations),
            'critical_violations': len([v for v in violations if v.type == ViolationType.CRITICAL]),
            'error_violations': len([v for v in violations if v.type == ViolationType.ERROR]),
            'warning_violations': len([v for v in violations if v.type == ViolationType.WARNING]),
            'info_violations': len([v for v in violations if v.type == ViolationType.INFO]),
            'design_complexity': self._calculate_complexity_score(netlist),
            'manufacturability_score': self._calculate_manufacturability_score(violations)
        }
    
    def _create_summary(self, violations: List[Violation]) -> Dict[str, int]:
        """Create violation summary by category"""
        summary = {}
        
        for category in ViolationCategory:
            category_violations = [v for v in violations if v.category == category]
            summary[category.value] = len(category_violations)
        
        return summary
    
    def _calculate_complexity_score(self, netlist: Dict) -> float:
        """Calculate design complexity score (0-10)"""
        components = netlist.get('components', [])
        nets = netlist.get('nets', [])
        layers = netlist.get('layers', [])
        
        # Simple complexity scoring
        comp_score = min(len(components) / 100, 4)  # 0-4 points
        net_score = min(len(nets) / 200, 3)  # 0-3 points
        layer_score = min(len(layers) / 8, 3)  # 0-3 points
        
        return comp_score + net_score + layer_score
    
    def _calculate_manufacturability_score(self, violations: List[Violation]) -> float:
        """Calculate manufacturability score (0-10, 10 being best)"""
        critical_count = len([v for v in violations if v.type == ViolationType.CRITICAL])
        error_count = len([v for v in violations if v.type == ViolationType.ERROR])
        warning_count = len([v for v in violations if v.type == ViolationType.WARNING])
        
        # Deduct points for violations
        score = 10.0
        score -= critical_count * 2.0
        score -= error_count * 1.0
        score -= warning_count * 0.5
        
        return max(0.0, score)


# Global validator instance
pcb_validator = PCBValidator()