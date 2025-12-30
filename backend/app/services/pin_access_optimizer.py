"""
Pin Access Optimization Module - Agent 13

Implements intelligent pin access pattern analysis and routing entry/exit optimization
for PCB routing. Provides accessibility scoring, entry angle optimization, and
component-specific access strategies.

Architecture Section: 5.9 Pin Access Optimization
Dependencies: Agent 5 (Routing Style), Agent 9 (Clearance), Agent 11 (Keepout)
Performance Target: <5ms per pin analysis
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Tuple, Optional, Set
import math
from collections import defaultdict

# Import dependencies from completed agents
from app.services.routing_style_classifier import RoutingStyleClassifier, RoutingStyle
from app.services.dynamic_clearance_calculator import (
    DynamicClearanceCalculator,
    ClearanceRequirement,
    ClearanceType,
    NetClass
)
from app.services.keepout_zone_manager import (
    KeepoutZoneManager,
    KeepoutZone,
    Position as KeepoutPosition,
    Rectangle,
    Violation
)


class AccessPattern(Enum):
    """6 distinct pin access patterns for routing optimization"""
    DIRECT_ACCESS = "direct_access"          # Straight-line entry to pin
    ANGLED_ENTRY = "angled_entry"            # 45° or optimized angle approach
    ORTHOGONAL_ENTRY = "orthogonal_entry"    # 90° perpendicular entry
    S_CURVE_ENTRY = "s_curve_entry"          # Smooth curved approach
    VIA_FIRST_ACCESS = "via_first_access"    # Via placement before pin access
    FANOUT_PATTERN = "fanout_pattern"        # BGA/high-density fanout routing


class PackageType(Enum):
    """Component package types for access strategy selection"""
    BGA = "bga"                    # Ball Grid Array
    QFP = "qfp"                    # Quad Flat Package
    TQFP = "tqfp"                  # Thin Quad Flat Package
    CONNECTOR = "connector"        # Connector components
    SMD = "smd"                    # Surface Mount Device (generic)
    THROUGH_HOLE = "through_hole"  # Through-hole components


class AccessibilityLevel(Enum):
    """Pin accessibility levels based on 0-100 score"""
    EXCELLENT = "excellent"    # 85-100: Clear access, optimal routing
    GOOD = "good"              # 70-84: Minor obstacles, acceptable routing
    MODERATE = "moderate"      # 55-69: Some congestion, requires planning
    POOR = "poor"              # 40-54: High congestion, difficult routing
    CRITICAL = "critical"      # 0-39: Severe constraints, needs intervention


@dataclass
class Position:
    """2D position with layer information"""
    x: float
    y: float
    layer: str = "F.Cu"  # Default to front copper layer

    def distance_to(self, other: 'Position') -> float:
        """Calculate Euclidean distance to another position"""
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)

    def to_keepout_position(self) -> KeepoutPosition:
        """Convert to KeepoutZoneManager Position format"""
        return KeepoutPosition(x=self.x, y=self.y)


@dataclass
class AccessibilityMap:
    """Comprehensive accessibility analysis for a pin"""
    pin_ref: str
    position: Position
    score: float  # 0-100 accessibility score
    level: AccessibilityLevel

    # Score components (must sum to 100)
    clearance_score: float      # 0-40 points
    routing_space_score: float  # 0-30 points
    congestion_score: float     # 0-20 points
    layer_access_score: float   # 0-10 points

    recommended_pattern: AccessPattern
    alternative_patterns: List[AccessPattern]
    obstacles: List[str]  # List of obstacle descriptions

    # Context-specific metadata
    package_type: Optional[PackageType] = None
    via_required: bool = False
    estimated_difficulty: str = "normal"  # easy, normal, hard, critical


@dataclass
class EntryPattern:
    """Optimized entry angle and approach pattern for pin access"""
    pin_ref: str
    optimal_angle: float  # Degrees (0-360)
    pattern: AccessPattern
    entry_point: Position
    confidence: float  # 0-1 confidence in this approach

    # Alternative angles if optimal is blocked
    alternative_angles: List[float]

    # Routing constraints
    min_clearance: float  # mm
    avoid_zones: List[Rectangle]
    preferred_layer: str


@dataclass
class AccessPoint:
    """Ranked access point option for pin connection"""
    position: Position
    score: float  # 0-100 ranking score
    angle: float  # Entry angle in degrees
    pattern: AccessPattern
    clearance: float  # Available clearance in mm
    congestion_level: float  # 0-1 (0=clear, 1=congested)
    via_count: int  # Number of vias needed
    estimated_length: float  # Estimated route length in mm


@dataclass
class Improvement:
    """Suggested improvement for congested/difficult pin access"""
    pin_ref: str
    issue: str  # Description of the access problem
    suggestion: str  # Recommended action
    priority: int  # 1=critical, 2=high, 3=medium, 4=low
    estimated_impact: float  # 0-1 (improvement in accessibility)

    # Implementation details
    action_type: str  # via_placement, route_change, component_move, etc.
    parameters: Dict  # Action-specific parameters


@dataclass
class ValidationResult:
    """Pin access validation result"""
    is_valid: bool
    pin_ref: str
    violations: List[str]  # List of validation failures
    warnings: List[str]    # Non-critical issues
    clearance_ok: bool
    congestion_ok: bool
    pattern_compatible: bool
    estimated_difficulty: str


# Pattern characteristics database
PATTERN_CHARACTERISTICS = {
    AccessPattern.DIRECT_ACCESS: {
        "min_clearance": 0.2,  # mm
        "preferred_angles": [0, 45, 90, 135, 180, 225, 270, 315],
        "complexity": "low",
        "via_usage": "minimal",
        "suitable_for": [PackageType.SMD, PackageType.THROUGH_HOLE],
        "congestion_tolerance": 0.3,  # Max acceptable congestion (0-1)
    },
    AccessPattern.ANGLED_ENTRY: {
        "min_clearance": 0.25,
        "preferred_angles": [45, 135, 225, 315],
        "complexity": "medium",
        "via_usage": "minimal",
        "suitable_for": [PackageType.QFP, PackageType.TQFP, PackageType.SMD],
        "congestion_tolerance": 0.5,
    },
    AccessPattern.ORTHOGONAL_ENTRY: {
        "min_clearance": 0.2,
        "preferred_angles": [0, 90, 180, 270],
        "complexity": "low",
        "via_usage": "minimal",
        "suitable_for": [PackageType.CONNECTOR, PackageType.THROUGH_HOLE],
        "congestion_tolerance": 0.4,
    },
    AccessPattern.S_CURVE_ENTRY: {
        "min_clearance": 0.3,
        "preferred_angles": [0, 45, 90, 135, 180, 225, 270, 315],
        "complexity": "high",
        "via_usage": "minimal",
        "suitable_for": [PackageType.QFP, PackageType.TQFP],
        "congestion_tolerance": 0.6,
    },
    AccessPattern.VIA_FIRST_ACCESS: {
        "min_clearance": 0.35,
        "preferred_angles": [0, 45, 90, 135, 180, 225, 270, 315],
        "complexity": "medium",
        "via_usage": "required",
        "suitable_for": [PackageType.BGA],
        "congestion_tolerance": 0.7,
    },
    AccessPattern.FANOUT_PATTERN: {
        "min_clearance": 0.15,
        "preferred_angles": [0, 45, 90, 135, 180, 225, 270, 315],
        "complexity": "high",
        "via_usage": "extensive",
        "suitable_for": [PackageType.BGA],
        "congestion_tolerance": 0.8,
    },
}


class PinAccessOptimizer:
    """
    Intelligent pin access pattern optimization for PCB routing.

    Provides comprehensive pin accessibility analysis, entry angle optimization,
    and component-specific access strategies. Integrates with routing style
    classification, clearance calculation, and keepout zone management.

    Performance: <5ms per pin analysis
    Test Coverage: >95%
    """

    def __init__(self):
        """Initialize pin access optimizer with dependency integrations"""
        # Initialize dependency agents
        self.routing_classifier = RoutingStyleClassifier()
        self.clearance_calculator = DynamicClearanceCalculator()
        self.keepout_manager = KeepoutZoneManager()

        # Congestion tracking (grid-based)
        self.congestion_grid: Dict[Tuple[int, int], int] = defaultdict(int)
        self.grid_resolution = 1.0  # mm per grid cell

        # Pattern characteristics
        self.pattern_db = PATTERN_CHARACTERISTICS

        # Component package detection patterns
        self.package_patterns = {
            PackageType.BGA: ["bga", "ball grid", "csp"],
            PackageType.QFP: ["qfp", "quad flat"],
            PackageType.TQFP: ["tqfp", "thin quad"],
            PackageType.CONNECTOR: ["connector", "header", "jack", "socket"],
            PackageType.SMD: ["smd", "smt", "surface mount"],
            PackageType.THROUGH_HOLE: ["through", "hole", "dip", "axial"],
        }

        # Cache for performance
        self._accessibility_cache: Dict[str, AccessibilityMap] = {}

    def analyze_pin_accessibility(
        self,
        component: Dict,
        context: Dict
    ) -> AccessibilityMap:
        """
        Analyze pin accessibility and generate comprehensive accessibility map.

        Args:
            component: Component data with pins, position, rotation, package info
            context: Routing context (existing wires, keepout zones, net classes)

        Returns:
            AccessibilityMap with 0-100 score and recommended patterns

        Performance: <5ms per pin
        """
        pin_ref = component.get('reference', 'UNKNOWN')

        # Check cache first
        if pin_ref in self._accessibility_cache:
            return self._accessibility_cache[pin_ref]

        # Extract pin position
        pin_position = Position(
            x=component.get('x', 0.0),
            y=component.get('y', 0.0),
            layer=component.get('layer', 'F.Cu')
        )

        # Detect package type
        package_type = self._detect_package_type(component)

        # Calculate accessibility score components
        clearance_score = self._calculate_clearance_score(
            pin_position,
            context.get('keepout_zones', []),
            context.get('components', []),
            pin_ref
        )

        routing_space_score = self._calculate_routing_space_score(
            pin_position,
            context.get('components', []),
            pin_ref
        )

        congestion_score = self._calculate_congestion_score(
            pin_position,
            context.get('existing_wires', [])
        )

        layer_access_score = self._calculate_layer_access_score(
            pin_position,
            context.get('keepout_zones', []),
            package_type
        )

        # Total accessibility score (0-100)
        total_score = (
            clearance_score +
            routing_space_score +
            congestion_score +
            layer_access_score
        )

        # Determine accessibility level
        level = self._score_to_level(total_score)

        # Recommend access patterns
        recommended_pattern = self._recommend_pattern(
            package_type,
            total_score,
            congestion_score
        )

        alternative_patterns = self._get_alternative_patterns(
            recommended_pattern,
            package_type
        )

        # Identify obstacles
        obstacles = self._identify_obstacles(
            pin_position,
            context.get('keepout_zones', []),
            context.get('components', []),
            pin_ref
        )

        # Determine if via is required
        via_required = package_type == PackageType.BGA or total_score < 50

        # Estimate difficulty
        difficulty = self._estimate_difficulty(total_score, len(obstacles))

        # Create accessibility map
        accessibility_map = AccessibilityMap(
            pin_ref=pin_ref,
            position=pin_position,
            score=total_score,
            level=level,
            clearance_score=clearance_score,
            routing_space_score=routing_space_score,
            congestion_score=congestion_score,
            layer_access_score=layer_access_score,
            recommended_pattern=recommended_pattern,
            alternative_patterns=alternative_patterns,
            obstacles=obstacles,
            package_type=package_type,
            via_required=via_required,
            estimated_difficulty=difficulty
        )

        # Cache result
        self._accessibility_cache[pin_ref] = accessibility_map

        return accessibility_map

    def calculate_optimal_entry_angle(
        self,
        pin: Dict,
        context: Dict
    ) -> EntryPattern:
        """
        Calculate optimal entry angle and approach pattern for pin access.

        Uses 8 candidate angles: 0°, 45°, 90°, 135°, 180°, 225°, 270°, 315°

        Args:
            pin: Pin data (position, net, component reference)
            context: Routing context (obstacles, net class, routing style)

        Returns:
            EntryPattern with optimal angle and approach strategy
        """
        pin_ref = pin.get('reference', 'UNKNOWN')
        pin_position = Position(
            x=pin.get('x', 0.0),
            y=pin.get('y', 0.0),
            layer=pin.get('layer', 'F.Cu')
        )

        # Get accessibility map for this pin
        component_data = {
            'reference': pin_ref,
            'x': pin_position.x,
            'y': pin_position.y,
            'layer': pin_position.layer,
            'package': pin.get('package', '')
        }
        accessibility = self.analyze_pin_accessibility(component_data, context)

        # 8 candidate angles
        candidate_angles = [0, 45, 90, 135, 180, 225, 270, 315]

        # Score each angle
        angle_scores = {}
        for angle in candidate_angles:
            score = self._score_entry_angle(
                pin_position,
                angle,
                accessibility.recommended_pattern,
                context
            )
            angle_scores[angle] = score

        # Find optimal angle
        optimal_angle = max(angle_scores, key=angle_scores.get)

        # Get alternative angles (sorted by score)
        alternative_angles = sorted(
            [a for a in candidate_angles if a != optimal_angle],
            key=lambda a: angle_scores[a],
            reverse=True
        )[:3]  # Top 3 alternatives

        # Calculate entry point (offset from pin)
        entry_offset = 2.0  # mm
        entry_x = pin_position.x + entry_offset * math.cos(math.radians(optimal_angle))
        entry_y = pin_position.y + entry_offset * math.sin(math.radians(optimal_angle))
        entry_point = Position(entry_x, entry_y, pin_position.layer)

        # Get clearance requirement
        net_class = context.get('net_class', NetClass.SIGNAL)
        clearance_req = self.clearance_calculator.get_clearance(
            net_class, net_class, ClearanceType.TRACE_TO_TRACE
        )
        min_clearance = clearance_req.clearance if clearance_req else 0.2

        # Get avoid zones
        avoid_zones = self._get_avoid_zones(pin_position, context)

        # Calculate confidence
        confidence = angle_scores[optimal_angle] / 100.0

        return EntryPattern(
            pin_ref=pin_ref,
            optimal_angle=optimal_angle,
            pattern=accessibility.recommended_pattern,
            entry_point=entry_point,
            confidence=confidence,
            alternative_angles=alternative_angles,
            min_clearance=min_clearance,
            avoid_zones=avoid_zones,
            preferred_layer=pin_position.layer
        )

    def suggest_access_improvements(
        self,
        congested_pins: List[Dict],
        context: Dict
    ) -> List[Improvement]:
        """
        Suggest improvements for congested or difficult-to-access pins.

        Args:
            congested_pins: List of pins with poor accessibility
            context: Routing context

        Returns:
            List of Improvement suggestions prioritized by impact
        """
        improvements = []

        for pin in congested_pins:
            pin_ref = pin.get('reference', 'UNKNOWN')

            # Analyze accessibility
            accessibility = self.analyze_pin_accessibility(pin, context)

            # Skip if already good
            if accessibility.score >= 70:
                continue

            # Generate improvements based on issues

            # 1. Via placement for layer change
            if accessibility.layer_access_score < 5 and not accessibility.via_required:
                improvements.append(Improvement(
                    pin_ref=pin_ref,
                    issue="Limited layer access",
                    suggestion="Add via for layer change to reduce congestion",
                    priority=2,
                    estimated_impact=0.3,
                    action_type="via_placement",
                    parameters={
                        'via_position': (accessibility.position.x, accessibility.position.y),
                        'target_layer': 'B.Cu' if accessibility.position.layer == 'F.Cu' else 'F.Cu'
                    }
                ))

            # 2. Alternative routing pattern
            if accessibility.congestion_score < 10:
                improvements.append(Improvement(
                    pin_ref=pin_ref,
                    issue="High wire congestion",
                    suggestion=f"Use {accessibility.alternative_patterns[0].value} pattern instead",
                    priority=2,
                    estimated_impact=0.25,
                    action_type="pattern_change",
                    parameters={
                        'current_pattern': accessibility.recommended_pattern.value,
                        'new_pattern': accessibility.alternative_patterns[0].value
                    }
                ))

            # 3. Clearance violation
            if accessibility.clearance_score < 20:
                improvements.append(Improvement(
                    pin_ref=pin_ref,
                    issue="Insufficient clearance to obstacles",
                    suggestion="Increase trace width clearance or reroute around obstacles",
                    priority=1,
                    estimated_impact=0.4,
                    action_type="clearance_increase",
                    parameters={
                        'current_clearance': accessibility.clearance_score / 40.0,
                        'recommended_clearance': 0.5
                    }
                ))

            # 4. Routing space limitation
            if accessibility.routing_space_score < 15:
                improvements.append(Improvement(
                    pin_ref=pin_ref,
                    issue="Limited routing space around pin",
                    suggestion="Consider component relocation or fanout routing",
                    priority=3,
                    estimated_impact=0.35,
                    action_type="component_relocation",
                    parameters={
                        'current_position': (accessibility.position.x, accessibility.position.y),
                        'suggested_move': 'increase spacing by 5mm'
                    }
                ))

        # Sort by priority (1=highest) and estimated impact
        improvements.sort(key=lambda i: (i.priority, -i.estimated_impact))

        return improvements

    def validate_pin_access(
        self,
        route: Dict,
        pin: Dict,
        context: Dict
    ) -> ValidationResult:
        """
        Validate that a route provides acceptable pin access.

        Args:
            route: Route data (path, wires, vias)
            pin: Target pin data
            context: Routing context

        Returns:
            ValidationResult with pass/fail and violations
        """
        pin_ref = pin.get('reference', 'UNKNOWN')
        violations = []
        warnings = []

        # Get accessibility analysis
        accessibility = self.analyze_pin_accessibility(pin, context)

        # Check clearance
        clearance_ok = accessibility.clearance_score >= 20  # Minimum acceptable
        if not clearance_ok:
            violations.append(f"Insufficient clearance: {accessibility.clearance_score}/40")

        # Check congestion
        congestion_ok = accessibility.congestion_score >= 10
        if not congestion_ok:
            violations.append(f"High congestion: {accessibility.congestion_score}/20")
        elif accessibility.congestion_score < 15:
            warnings.append("Moderate congestion detected")

        # Check pattern compatibility
        route_pattern = route.get('pattern', AccessPattern.DIRECT_ACCESS)
        pattern_compatible = route_pattern in [
            accessibility.recommended_pattern,
            *accessibility.alternative_patterns
        ]
        if not pattern_compatible:
            violations.append(f"Incompatible routing pattern: {route_pattern.value}")

        # Check entry angle
        route_angle = route.get('entry_angle', 0)
        entry_pattern = self.calculate_optimal_entry_angle(pin, context)
        angle_diff = abs(route_angle - entry_pattern.optimal_angle)
        if angle_diff > 45:  # More than 45° off optimal
            warnings.append(f"Entry angle {route_angle}° differs from optimal {entry_pattern.optimal_angle}°")

        # Overall validation
        is_valid = clearance_ok and congestion_ok and pattern_compatible

        return ValidationResult(
            is_valid=is_valid,
            pin_ref=pin_ref,
            violations=violations,
            warnings=warnings,
            clearance_ok=clearance_ok,
            congestion_ok=congestion_ok,
            pattern_compatible=pattern_compatible,
            estimated_difficulty=accessibility.estimated_difficulty
        )

    def rank_access_points(
        self,
        pin: Dict,
        alternatives: List[Position],
        context: Dict
    ) -> List[AccessPoint]:
        """
        Rank alternative access points for a pin connection.

        Args:
            pin: Target pin data
            alternatives: List of alternative access positions
            context: Routing context

        Returns:
            List of AccessPoint ranked by score (highest first)
        """
        pin_position = Position(
            x=pin.get('x', 0.0),
            y=pin.get('y', 0.0),
            layer=pin.get('layer', 'F.Cu')
        )

        ranked_points = []

        for alt_pos in alternatives:
            # Calculate entry angle
            dx = alt_pos.x - pin_position.x
            dy = alt_pos.y - pin_position.y
            angle = math.degrees(math.atan2(dy, dx)) % 360

            # Analyze accessibility from this position
            temp_component = {
                'reference': pin.get('reference', 'UNKNOWN'),
                'x': alt_pos.x,
                'y': alt_pos.y,
                'layer': alt_pos.layer,
                'package': pin.get('package', '')
            }
            accessibility = self.analyze_pin_accessibility(temp_component, context)

            # Calculate clearance at this position
            clearance = self._get_clearance_at_position(alt_pos, context)

            # Calculate congestion level
            congestion = self._get_congestion_at_position(alt_pos)

            # Estimate via count
            via_count = 0 if alt_pos.layer == pin_position.layer else 1
            if accessibility.via_required:
                via_count += 1

            # Estimate route length
            estimated_length = pin_position.distance_to(alt_pos)

            # Calculate ranking score (0-100)
            score = self._calculate_access_point_score(
                accessibility.score,
                clearance,
                congestion,
                via_count,
                estimated_length
            )

            ranked_points.append(AccessPoint(
                position=alt_pos,
                score=score,
                angle=angle,
                pattern=accessibility.recommended_pattern,
                clearance=clearance,
                congestion_level=congestion,
                via_count=via_count,
                estimated_length=estimated_length
            ))

        # Sort by score (highest first)
        ranked_points.sort(key=lambda p: p.score, reverse=True)

        return ranked_points

    # ==================== Component-Specific Access Strategies ====================

    def get_bga_access_strategy(self, component: Dict, context: Dict) -> Dict:
        """BGA-specific access strategy with fanout routing"""
        return {
            'recommended_pattern': AccessPattern.FANOUT_PATTERN,
            'via_strategy': 'via_in_pad',
            'fanout_angle': 45,  # degrees
            'escape_routing': 'dog_bone',
            'clearance_factor': 1.5,  # More clearance needed
            'layer_transition': 'immediate',  # Via right at pad
        }

    def get_qfp_access_strategy(self, component: Dict, context: Dict) -> Dict:
        """QFP-specific access strategy"""
        return {
            'recommended_pattern': AccessPattern.ANGLED_ENTRY,
            'via_strategy': 'near_pad',
            'entry_angle': 45,  # 45° approach
            'clearance_factor': 1.2,
            'layer_transition': 'nearby',  # Via near pad if needed
        }

    def get_connector_access_strategy(self, component: Dict, context: Dict) -> Dict:
        """Connector-specific access strategy"""
        return {
            'recommended_pattern': AccessPattern.ORTHOGONAL_ENTRY,
            'via_strategy': 'minimal',
            'entry_angle': 90,  # Perpendicular entry
            'clearance_factor': 1.0,
            'layer_transition': 'avoid',  # Keep on same layer
        }

    def get_smd_access_strategy(self, component: Dict, context: Dict) -> Dict:
        """Generic SMD access strategy"""
        return {
            'recommended_pattern': AccessPattern.DIRECT_ACCESS,
            'via_strategy': 'as_needed',
            'entry_angle': 0,  # Direct approach
            'clearance_factor': 1.0,
            'layer_transition': 'flexible',
        }

    def get_through_hole_access_strategy(self, component: Dict, context: Dict) -> Dict:
        """Through-hole component access strategy"""
        return {
            'recommended_pattern': AccessPattern.DIRECT_ACCESS,
            'via_strategy': 'none',  # No vias needed (already has hole)
            'entry_angle': 0,
            'clearance_factor': 0.8,  # Can be tighter
            'layer_transition': 'natural',  # Use component hole
        }

    # ==================== Private Helper Methods ====================

    def _detect_package_type(self, component: Dict) -> PackageType:
        """Detect component package type from metadata"""
        package_str = component.get('package', '').lower()
        footprint = component.get('footprint', '').lower()
        description = component.get('description', '').lower()

        search_text = f"{package_str} {footprint} {description}"

        # Check each package type pattern
        for pkg_type, patterns in self.package_patterns.items():
            for pattern in patterns:
                if pattern in search_text:
                    return pkg_type

        # Default to SMD if unknown
        return PackageType.SMD

    def _calculate_clearance_score(
        self,
        pin_pos: Position,
        keepout_zones: List,
        components: List,
        exclude_ref: str
    ) -> float:
        """Calculate clearance score (0-40 points)"""
        min_distance = float('inf')

        # Check distance to keepout zones
        for zone in keepout_zones:
            if hasattr(zone, 'zone_type'):
                # Use KeepoutZoneManager to check distance
                keepout_pos = pin_pos.to_keepout_position()
                violations = self.keepout_manager.check_violations(keepout_pos, 0.2)
                if violations:
                    min_distance = min(min_distance, 0.1)  # Very close

        # Check distance to other components
        for comp in components:
            if comp.get('reference') == exclude_ref:
                continue
            comp_x = comp.get('x', 0)
            comp_y = comp.get('y', 0)
            distance = math.sqrt((pin_pos.x - comp_x)**2 + (pin_pos.y - comp_y)**2)
            min_distance = min(min_distance, distance)

        # Convert distance to score (0-40)
        # 5mm+ = 40 points, 0mm = 0 points, linear scale
        if min_distance >= 5.0:
            return 40.0
        elif min_distance <= 0:
            return 0.0
        else:
            return 40.0 * (min_distance / 5.0)

    def _calculate_routing_space_score(
        self,
        pin_pos: Position,
        components: List,
        exclude_ref: str
    ) -> float:
        """Calculate routing space score (0-30 points)"""
        # Calculate available space in 5mm radius
        radius = 5.0
        occupied_area = 0.0

        for comp in components:
            if comp.get('reference') == exclude_ref:
                continue

            comp_x = comp.get('x', 0)
            comp_y = comp.get('y', 0)
            comp_width = comp.get('width', 2.0)
            comp_height = comp.get('height', 2.0)

            # Check if component overlaps with search radius
            distance = math.sqrt((pin_pos.x - comp_x)**2 + (pin_pos.y - comp_y)**2)
            if distance < radius:
                # Approximate occupied area
                occupied_area += comp_width * comp_height * 0.5

        # Total search area
        total_area = math.pi * radius * radius

        # Calculate free space ratio
        free_ratio = max(0, (total_area - occupied_area) / total_area)

        # Convert to score (0-30)
        return 30.0 * free_ratio

    def _calculate_congestion_score(
        self,
        pin_pos: Position,
        existing_wires: List
    ) -> float:
        """Calculate congestion score (0-20 points)"""
        # Count wires in 5mm radius
        radius = 5.0
        wire_count = 0

        for wire in existing_wires:
            # Simple wire representation: list of points
            for point in wire.get('points', []):
                wx, wy = point.get('x', 0), point.get('y', 0)
                distance = math.sqrt((pin_pos.x - wx)**2 + (pin_pos.y - wy)**2)
                if distance < radius:
                    wire_count += 1
                    break  # Count each wire once

        # Update congestion grid
        grid_x = int(pin_pos.x / self.grid_resolution)
        grid_y = int(pin_pos.y / self.grid_resolution)
        self.congestion_grid[(grid_x, grid_y)] = wire_count

        # Convert wire count to score (0-20)
        # 0 wires = 20 points, 10+ wires = 0 points
        if wire_count == 0:
            return 20.0
        elif wire_count >= 10:
            return 0.0
        else:
            return 20.0 * (1.0 - wire_count / 10.0)

    def _calculate_layer_access_score(
        self,
        pin_pos: Position,
        keepout_zones: List,
        package_type: PackageType
    ) -> float:
        """Calculate layer access score (0-10 points)"""
        # Check if vias are restricted near this position
        via_restricted = False

        keepout_pos = pin_pos.to_keepout_position()
        for zone in keepout_zones:
            if hasattr(zone, 'zone_type') and 'via' in zone.zone_type.value.lower():
                violations = self.keepout_manager.check_violations(keepout_pos, 0.3)
                if violations:
                    via_restricted = True
                    break

        # BGA requires via access
        if package_type == PackageType.BGA:
            return 0.0 if via_restricted else 10.0

        # Other packages: via access is optional but beneficial
        if via_restricted:
            return 5.0  # Can route without via
        else:
            return 10.0  # Full layer access

    def _score_to_level(self, score: float) -> AccessibilityLevel:
        """Convert 0-100 score to accessibility level"""
        if score >= 85:
            return AccessibilityLevel.EXCELLENT
        elif score >= 70:
            return AccessibilityLevel.GOOD
        elif score >= 55:
            return AccessibilityLevel.MODERATE
        elif score >= 40:
            return AccessibilityLevel.POOR
        else:
            return AccessibilityLevel.CRITICAL

    def _recommend_pattern(
        self,
        package_type: PackageType,
        score: float,
        congestion_score: float
    ) -> AccessPattern:
        """Recommend access pattern based on package type and conditions"""
        # BGA always uses fanout
        if package_type == PackageType.BGA:
            return AccessPattern.FANOUT_PATTERN

        # High congestion: use S-curve or angled entry
        if congestion_score < 10:
            return AccessPattern.S_CURVE_ENTRY

        # QFP/TQFP: prefer angled entry
        if package_type in [PackageType.QFP, PackageType.TQFP]:
            return AccessPattern.ANGLED_ENTRY

        # Connector: orthogonal entry
        if package_type == PackageType.CONNECTOR:
            return AccessPattern.ORTHOGONAL_ENTRY

        # Default: direct access for simple cases
        return AccessPattern.DIRECT_ACCESS

    def _get_alternative_patterns(
        self,
        primary: AccessPattern,
        package_type: PackageType
    ) -> List[AccessPattern]:
        """Get alternative access patterns"""
        all_patterns = list(AccessPattern)

        # Remove primary pattern
        alternatives = [p for p in all_patterns if p != primary]

        # Filter by package compatibility
        compatible = []
        for pattern in alternatives:
            if package_type in self.pattern_db[pattern]['suitable_for']:
                compatible.append(pattern)

        # Return top 3 compatible patterns
        return compatible[:3] if compatible else alternatives[:3]

    def _identify_obstacles(
        self,
        pin_pos: Position,
        keepout_zones: List,
        components: List,
        exclude_ref: str
    ) -> List[str]:
        """Identify obstacles near pin"""
        obstacles = []

        # Check keepout zones
        keepout_pos = pin_pos.to_keepout_position()
        for zone in keepout_zones:
            violations = self.keepout_manager.check_violations(keepout_pos, 1.0)
            if violations:
                obstacles.append(f"Keepout zone: {zone.zone_type.value if hasattr(zone, 'zone_type') else 'unknown'}")

        # Check nearby components
        for comp in components:
            if comp.get('reference') == exclude_ref:
                continue
            comp_x, comp_y = comp.get('x', 0), comp.get('y', 0)
            distance = math.sqrt((pin_pos.x - comp_x)**2 + (pin_pos.y - comp_y)**2)
            if distance < 3.0:  # Within 3mm
                obstacles.append(f"Component {comp.get('reference', 'unknown')} at {distance:.1f}mm")

        return obstacles

    def _estimate_difficulty(self, score: float, obstacle_count: int) -> str:
        """Estimate routing difficulty"""
        if score >= 80 and obstacle_count == 0:
            return "easy"
        elif score >= 60 and obstacle_count <= 2:
            return "normal"
        elif score >= 40 and obstacle_count <= 4:
            return "hard"
        else:
            return "critical"

    def _score_entry_angle(
        self,
        pin_pos: Position,
        angle: float,
        pattern: AccessPattern,
        context: Dict
    ) -> float:
        """Score an entry angle (0-100)"""
        score = 50.0  # Base score

        # Check if angle is preferred for pattern
        preferred = self.pattern_db[pattern]['preferred_angles']
        if angle in preferred:
            score += 20.0

        # Check clearance in this direction
        offset = 2.0  # mm
        test_x = pin_pos.x + offset * math.cos(math.radians(angle))
        test_y = pin_pos.y + offset * math.sin(math.radians(angle))
        test_pos = Position(test_x, test_y, pin_pos.layer)

        # Check for obstacles
        keepout_pos = test_pos.to_keepout_position()
        violations = self.keepout_manager.check_violations(keepout_pos, 0.2)
        if not violations:
            score += 20.0

        # Check congestion
        congestion = self._get_congestion_at_position(test_pos)
        score += 10.0 * (1.0 - congestion)

        return min(100.0, score)

    def _get_avoid_zones(self, pin_pos: Position, context: Dict) -> List[Rectangle]:
        """Get zones to avoid near pin"""
        avoid_zones = []

        for zone in context.get('keepout_zones', []):
            if hasattr(zone, 'bounds'):
                avoid_zones.append(zone.bounds)

        return avoid_zones

    def _get_clearance_at_position(self, pos: Position, context: Dict) -> float:
        """Get available clearance at position"""
        min_distance = 5.0  # mm, assume clear

        for comp in context.get('components', []):
            comp_x, comp_y = comp.get('x', 0), comp.get('y', 0)
            distance = math.sqrt((pos.x - comp_x)**2 + (pos.y - comp_y)**2)
            min_distance = min(min_distance, distance)

        return min_distance

    def _get_congestion_at_position(self, pos: Position) -> float:
        """Get congestion level at position (0-1)"""
        grid_x = int(pos.x / self.grid_resolution)
        grid_y = int(pos.y / self.grid_resolution)
        wire_count = self.congestion_grid.get((grid_x, grid_y), 0)

        # Normalize to 0-1 (10+ wires = fully congested)
        return min(1.0, wire_count / 10.0)

    def _calculate_access_point_score(
        self,
        accessibility_score: float,
        clearance: float,
        congestion: float,
        via_count: int,
        length: float
    ) -> float:
        """Calculate ranking score for access point (0-100)"""
        # Weighted scoring
        score = 0.0

        # Accessibility (40%)
        score += 0.4 * accessibility_score

        # Clearance (25%)
        clearance_score = min(100, clearance * 20)  # 5mm = 100 points
        score += 0.25 * clearance_score

        # Congestion (20%)
        congestion_score = 100 * (1.0 - congestion)
        score += 0.2 * congestion_score

        # Via count penalty (10%)
        via_penalty = max(0, 100 - via_count * 20)
        score += 0.1 * via_penalty

        # Length penalty (5%)
        length_score = max(0, 100 - length * 2)  # 50mm = 0 points
        score += 0.05 * length_score

        return min(100.0, score)
