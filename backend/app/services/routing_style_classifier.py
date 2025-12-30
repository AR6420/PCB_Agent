"""
Routing Style Classifier

Intelligent routing style classification system for PCB wire routing.
Implements routing style detection, recommendation, and compatibility validation
as specified in AGENT1_ROUTING_INTELLIGENCE_PROPOSAL.md Section 5.1.

Architecture:
- Multi-objective routing style classification (ORTHOGONAL, DIAGONAL, CURVED, MIXED, AUTO)
- Segment-level style detection with confidence scoring (0-100%)
- Net class-based style recommendations
- Style compatibility validation for multi-segment routes

Author: Agent 5 - Routing Style Classification Implementation
Date: January 2025
"""

import logging
import math
from typing import List, Tuple, Dict, Optional, Set
from dataclasses import dataclass
from enum import Enum

from app.utils.spatial_utils import Position as SpatialPosition

logger = logging.getLogger(__name__)


class RoutingStyle(Enum):
    """
    Wire routing styles for PCB schematic design

    Based on AGENT1_ROUTING_INTELLIGENCE_PROPOSAL.md Section 3.1
    """
    ORTHOGONAL = "orthogonal"      # Manhattan routing (90° angles only)
    DIAGONAL = "diagonal"          # 45° routing (orthogonal + 45° diagonals)
    CURVED = "curved"              # Any-angle routing (arbitrary angles)
    MIXED = "mixed"                # Combination of styles
    AUTO = "auto"                  # Automatic style selection


class StylePriority(Enum):
    """
    Priority level for routing style enforcement

    STRICT: Must use specified style (power nets, critical signals)
    PREFERRED: Should use specified style when possible (control signals)
    FLEXIBLE: Can deviate from style if needed (general connections)
    """
    STRICT = "strict"
    PREFERRED = "preferred"
    FLEXIBLE = "flexible"


class NetClass(Enum):
    """
    Net classification for routing style recommendations

    Based on AGENT1_ROUTING_INTELLIGENCE_PROPOSAL.md Section 4.1
    """
    POWER_GROUND = "power_ground"        # Power/ground nets (VCC, GND)
    CONTROL_SIGNAL = "control_signal"    # Control signals (CLK, RST, EN)
    DATA_SIGNAL = "data_signal"          # Data signals (buses, MISO/MOSI)
    HIGH_SPEED = "high_speed"            # High-speed signals (impedance-controlled)
    RF_SIGNAL = "rf_signal"              # RF signals (curved routing)
    GENERAL = "general"                  # General connections


@dataclass
class SegmentAnalysis:
    """
    Analysis results for a single wire segment

    Attributes:
        style: Detected routing style
        confidence: Confidence score (0-100%)
        angle: Segment angle in degrees (0-360)
        length: Segment length in mm
        is_orthogonal: True if horizontal/vertical (±5° tolerance)
        is_diagonal_45: True if 45° diagonal (±5° tolerance)
    """
    style: RoutingStyle
    confidence: float
    angle: float
    length: float
    is_orthogonal: bool
    is_diagonal_45: bool

    def __repr__(self) -> str:
        return (f"SegmentAnalysis(style={self.style.value}, "
                f"confidence={self.confidence:.1f}%, "
                f"angle={self.angle:.1f}°, "
                f"length={self.length:.2f}mm)")


@dataclass
class StyleRecommendation:
    """
    Routing style recommendation for a net class

    Attributes:
        style: Recommended routing style
        priority: Enforcement priority level
        rationale: Explanation for recommendation
        alternative_styles: Alternative acceptable styles (if priority != STRICT)
    """
    style: RoutingStyle
    priority: StylePriority
    rationale: str
    alternative_styles: List[RoutingStyle]

    def __repr__(self) -> str:
        return (f"StyleRecommendation(style={self.style.value}, "
                f"priority={self.priority.value}, "
                f"alternatives={[s.value for s in self.alternative_styles]})")


@dataclass
class CompatibilityResult:
    """
    Result of style compatibility check

    Attributes:
        compatible: True if styles are compatible
        reason: Explanation of compatibility decision
        recommended_style: Suggested style for resolving conflicts
    """
    compatible: bool
    reason: str
    recommended_style: Optional[RoutingStyle] = None


class RoutingStyleClassifier:
    """
    Intelligent routing style classification and recommendation system

    Primary API:
        classify_routing_style(wire_segment, context) -> RoutingStyle
        get_style_recommendations(component_type, net_class) -> List[RoutingStyle]
        validate_style_compatibility(style1, style2) -> bool

    Example:
        classifier = RoutingStyleClassifier()

        # Detect style of existing segment
        segment = (Position(0, 0), Position(10, 10))
        analysis = classifier.classify_wire_segment(segment)
        print(f"Style: {analysis.style}, Confidence: {analysis.confidence}%")

        # Get recommendations for net class
        recommendations = classifier.get_style_recommendations(NetClass.POWER_GROUND)
        print(f"Recommended: {recommendations[0].style}")

        # Validate compatibility
        result = classifier.validate_style_compatibility(
            RoutingStyle.ORTHOGONAL, RoutingStyle.DIAGONAL
        )
        print(f"Compatible: {result.compatible}")
    """

    # Angular tolerance for style classification (degrees)
    ANGLE_TOLERANCE = 5.0

    # Minimum segment length for reliable classification (mm)
    MIN_SEGMENT_LENGTH = 0.1

    # Net class routing style decision matrix
    # Based on AGENT1_ROUTING_INTELLIGENCE_PROPOSAL.md Section 5.1
    STYLE_MATRIX = {
        NetClass.POWER_GROUND: StyleRecommendation(
            style=RoutingStyle.ORTHOGONAL,
            priority=StylePriority.STRICT,
            rationale="Power nets require low-impedance paths with minimal EMI",
            alternative_styles=[]
        ),
        NetClass.CONTROL_SIGNAL: StyleRecommendation(
            style=RoutingStyle.DIAGONAL,
            priority=StylePriority.PREFERRED,
            rationale="Control signals benefit from shorter diagonal routes",
            alternative_styles=[RoutingStyle.ORTHOGONAL]
        ),
        NetClass.DATA_SIGNAL: StyleRecommendation(
            style=RoutingStyle.DIAGONAL,
            priority=StylePriority.PREFERRED,
            rationale="Data signals can use diagonal routing for space efficiency",
            alternative_styles=[RoutingStyle.ORTHOGONAL, RoutingStyle.MIXED]
        ),
        NetClass.HIGH_SPEED: StyleRecommendation(
            style=RoutingStyle.ORTHOGONAL,
            priority=StylePriority.STRICT,
            rationale="High-speed signals require controlled impedance (orthogonal)",
            alternative_styles=[]
        ),
        NetClass.RF_SIGNAL: StyleRecommendation(
            style=RoutingStyle.CURVED,
            priority=StylePriority.STRICT,
            rationale="RF signals require smooth curves to minimize reflections",
            alternative_styles=[]
        ),
        NetClass.GENERAL: StyleRecommendation(
            style=RoutingStyle.AUTO,
            priority=StylePriority.FLEXIBLE,
            rationale="General connections can use any routing style",
            alternative_styles=[RoutingStyle.ORTHOGONAL, RoutingStyle.DIAGONAL, RoutingStyle.MIXED]
        )
    }

    def __init__(self, angle_tolerance: float = ANGLE_TOLERANCE):
        """
        Initialize routing style classifier

        Args:
            angle_tolerance: Angular tolerance for style classification (degrees)
        """
        self.angle_tolerance = angle_tolerance
        logger.debug(f"Initialized RoutingStyleClassifier with tolerance={angle_tolerance}°")

    def classify_wire_segment(
        self,
        wire_segment: Tuple[SpatialPosition, SpatialPosition],
        context: Optional[Dict] = None
    ) -> SegmentAnalysis:
        """
        Classify routing style of a single wire segment

        Algorithm:
        1. Calculate segment angle and length
        2. Detect orthogonal alignment (0°, 90°, 180°, 270° ± tolerance)
        3. Detect 45° diagonal alignment (45°, 135°, 225°, 315° ± tolerance)
        4. Classify as CURVED if neither orthogonal nor diagonal
        5. Calculate confidence score based on angle proximity

        Args:
            wire_segment: Tuple of (start_position, end_position)
            context: Optional routing context (reserved for future use)

        Returns:
            SegmentAnalysis with detected style and confidence

        Example:
            segment = (Position(0, 0), Position(10, 0))  # Horizontal
            analysis = classifier.classify_wire_segment(segment)
            # Returns: SegmentAnalysis(style=ORTHOGONAL, confidence=100%, angle=0°)
        """
        start, end = wire_segment

        # Calculate segment properties
        dx = end.x - start.x
        dy = end.y - start.y
        length = math.sqrt(dx**2 + dy**2)

        # Handle zero-length segments
        if length < self.MIN_SEGMENT_LENGTH:
            logger.warning(f"Segment too short for classification: {length:.3f}mm")
            return SegmentAnalysis(
                style=RoutingStyle.AUTO,
                confidence=0.0,
                angle=0.0,
                length=length,
                is_orthogonal=False,
                is_diagonal_45=False
            )

        # Calculate angle (0-360 degrees)
        angle_rad = math.atan2(dy, dx)
        angle_deg = math.degrees(angle_rad)
        if angle_deg < 0:
            angle_deg += 360

        # Detect orthogonal alignment (0°, 90°, 180°, 270°)
        orthogonal_angles = [0, 90, 180, 270]
        is_orthogonal = any(
            abs(angle_deg - orth_angle) < self.angle_tolerance or
            abs(angle_deg - orth_angle - 360) < self.angle_tolerance
            for orth_angle in orthogonal_angles
        )

        # Detect 45° diagonal alignment (45°, 135°, 225°, 315°)
        diagonal_45_angles = [45, 135, 225, 315]
        is_diagonal_45 = any(
            abs(angle_deg - diag_angle) < self.angle_tolerance
            for diag_angle in diagonal_45_angles
        )

        # Classify routing style
        if is_orthogonal:
            style = RoutingStyle.ORTHOGONAL
            # Calculate confidence based on proximity to nearest orthogonal angle
            min_deviation = min(
                abs(angle_deg - orth_angle) if abs(angle_deg - orth_angle) < 180
                else 360 - abs(angle_deg - orth_angle)
                for orth_angle in orthogonal_angles
            )
            confidence = 100.0 * (1.0 - min_deviation / self.angle_tolerance)
        elif is_diagonal_45:
            style = RoutingStyle.DIAGONAL
            # Calculate confidence based on proximity to nearest 45° angle
            min_deviation = min(
                abs(angle_deg - diag_angle)
                for diag_angle in diagonal_45_angles
            )
            confidence = 100.0 * (1.0 - min_deviation / self.angle_tolerance)
        else:
            style = RoutingStyle.CURVED
            # Confidence decreases as angle deviates from standard angles
            all_standard_angles = orthogonal_angles + diagonal_45_angles
            min_deviation = min(
                abs(angle_deg - std_angle) if abs(angle_deg - std_angle) < 180
                else 360 - abs(angle_deg - std_angle)
                for std_angle in all_standard_angles
            )
            # Inverse confidence: further from standard = higher curved confidence
            confidence = 100.0 * min(min_deviation / 45.0, 1.0)

        # Clamp confidence to [0, 100]
        confidence = max(0.0, min(100.0, confidence))

        logger.debug(
            f"Classified segment: style={style.value}, "
            f"confidence={confidence:.1f}%, angle={angle_deg:.1f}°, "
            f"length={length:.2f}mm"
        )

        return SegmentAnalysis(
            style=style,
            confidence=confidence,
            angle=angle_deg,
            length=length,
            is_orthogonal=is_orthogonal,
            is_diagonal_45=is_diagonal_45
        )

    def classify_routing_style(
        self,
        wire_segments: List[Tuple[SpatialPosition, SpatialPosition]],
        context: Optional[Dict] = None
    ) -> Tuple[RoutingStyle, float, List[SegmentAnalysis]]:
        """
        Classify overall routing style for a multi-segment wire

        Algorithm:
        1. Classify each individual segment
        2. Calculate style consistency across all segments
        3. Determine dominant style (most frequent)
        4. Return MIXED if multiple styles with similar frequency
        5. Calculate overall confidence based on individual confidences

        Args:
            wire_segments: List of (start, end) position tuples
            context: Optional routing context

        Returns:
            Tuple of (overall_style, confidence, segment_analyses)

        Example:
            segments = [
                (Position(0, 0), Position(10, 0)),      # Horizontal
                (Position(10, 0), Position(10, 10)),    # Vertical
                (Position(10, 10), Position(20, 20))    # 45° diagonal
            ]
            style, confidence, analyses = classifier.classify_routing_style(segments)
            # Returns: (MIXED, 75%, [analysis1, analysis2, analysis3])
        """
        if not wire_segments:
            logger.warning("Empty wire segments list for classification")
            return RoutingStyle.AUTO, 0.0, []

        # Classify each segment
        segment_analyses = [
            self.classify_wire_segment(seg, context)
            for seg in wire_segments
        ]

        # Count style occurrences (weighted by segment length)
        style_weights: Dict[RoutingStyle, float] = {}
        total_length = 0.0

        for analysis in segment_analyses:
            if analysis.style not in style_weights:
                style_weights[analysis.style] = 0.0
            style_weights[analysis.style] += analysis.length
            total_length += analysis.length

        # Normalize weights to percentages
        if total_length > 0:
            style_percentages = {
                style: (weight / total_length) * 100.0
                for style, weight in style_weights.items()
            }
        else:
            style_percentages = {}

        # Determine dominant style
        if not style_percentages:
            return RoutingStyle.AUTO, 0.0, segment_analyses

        # Check if mixed style (multiple styles with >20% each)
        significant_styles = [
            style for style, pct in style_percentages.items()
            if pct > 20.0
        ]

        if len(significant_styles) > 1:
            overall_style = RoutingStyle.MIXED
            # Confidence decreases with style diversity
            diversity_penalty = len(significant_styles) / len(RoutingStyle)
            avg_confidence = sum(a.confidence for a in segment_analyses) / len(segment_analyses)
            overall_confidence = avg_confidence * (1.0 - diversity_penalty * 0.5)
        else:
            # Single dominant style
            overall_style = max(style_percentages, key=style_percentages.get)
            # Confidence based on dominance and individual confidences
            dominance = style_percentages[overall_style] / 100.0
            avg_confidence = sum(
                a.confidence for a in segment_analyses
                if a.style == overall_style
            ) / max(1, sum(1 for a in segment_analyses if a.style == overall_style))
            overall_confidence = avg_confidence * dominance

        logger.info(
            f"Classified {len(wire_segments)} segments: "
            f"style={overall_style.value}, confidence={overall_confidence:.1f}%"
        )

        return overall_style, overall_confidence, segment_analyses

    def get_style_recommendations(
        self,
        net_class: NetClass,
        component_type: Optional[str] = None
    ) -> List[StyleRecommendation]:
        """
        Get routing style recommendations for a net class

        Based on AGENT1_ROUTING_INTELLIGENCE_PROPOSAL.md Section 5.1:
        - Power nets → ORTHOGONAL (strict)
        - Signal nets → DIAGONAL (preferred)
        - High-speed → ORTHOGONAL (strict)
        - RF → CURVED (strict)
        - Default → AUTO (flexible)

        Args:
            net_class: Net classification (power, signal, data, etc.)
            component_type: Optional component type for context

        Returns:
            List of StyleRecommendation (primary first, alternatives follow)

        Example:
            recommendations = classifier.get_style_recommendations(
                NetClass.POWER_GROUND
            )
            # Returns: [
            #     StyleRecommendation(
            #         style=ORTHOGONAL, priority=STRICT,
            #         rationale="Power nets require low-impedance paths",
            #         alternative_styles=[]
            #     )
            # ]
        """
        # Get primary recommendation from style matrix
        primary = self.STYLE_MATRIX.get(net_class)

        if not primary:
            logger.warning(f"No style recommendation for net class: {net_class}")
            # Default to flexible general recommendation
            primary = self.STYLE_MATRIX[NetClass.GENERAL]

        # Build recommendation list (primary + alternatives)
        recommendations = [primary]

        # Add alternative recommendations if priority allows
        if primary.alternative_styles and primary.priority != StylePriority.STRICT:
            for alt_style in primary.alternative_styles:
                alt_recommendation = StyleRecommendation(
                    style=alt_style,
                    priority=StylePriority.FLEXIBLE,
                    rationale=f"Alternative to {primary.style.value} for {net_class.value}",
                    alternative_styles=[]
                )
                recommendations.append(alt_recommendation)

        logger.debug(
            f"Style recommendations for {net_class.value}: "
            f"{[r.style.value for r in recommendations]}"
        )

        return recommendations

    def validate_style_compatibility(
        self,
        style1: RoutingStyle,
        style2: RoutingStyle,
        strict_mode: bool = False
    ) -> CompatibilityResult:
        """
        Validate compatibility between two routing styles

        Compatibility Rules:
        - ORTHOGONAL ↔ ORTHOGONAL: Always compatible
        - DIAGONAL ↔ DIAGONAL: Always compatible
        - CURVED ↔ CURVED: Always compatible
        - ORTHOGONAL ↔ DIAGONAL: Compatible (common in mixed routing)
        - ORTHOGONAL/DIAGONAL ↔ CURVED: Incompatible (avoid mixing)
        - MIXED ↔ Any: Compatible in flexible mode, incompatible in strict
        - AUTO ↔ Any: Always compatible

        Args:
            style1: First routing style
            style2: Second routing style
            strict_mode: If True, enforce stricter compatibility rules

        Returns:
            CompatibilityResult with compatibility decision and rationale

        Example:
            result = classifier.validate_style_compatibility(
                RoutingStyle.ORTHOGONAL, RoutingStyle.DIAGONAL
            )
            # Returns: CompatibilityResult(
            #     compatible=True,
            #     reason="Orthogonal and diagonal styles commonly mixed",
            #     recommended_style=MIXED
            # )
        """
        # AUTO is compatible with everything
        if style1 == RoutingStyle.AUTO or style2 == RoutingStyle.AUTO:
            return CompatibilityResult(
                compatible=True,
                reason="AUTO style is compatible with all styles",
                recommended_style=style2 if style1 == RoutingStyle.AUTO else style1
            )

        # Identical styles always compatible
        if style1 == style2:
            return CompatibilityResult(
                compatible=True,
                reason=f"Both segments use {style1.value} routing",
                recommended_style=style1
            )

        # MIXED style compatibility depends on mode
        if style1 == RoutingStyle.MIXED or style2 == RoutingStyle.MIXED:
            if strict_mode:
                return CompatibilityResult(
                    compatible=False,
                    reason="MIXED style not allowed in strict mode",
                    recommended_style=style1 if style2 == RoutingStyle.MIXED else style2
                )
            else:
                return CompatibilityResult(
                    compatible=True,
                    reason="MIXED style allows combination in flexible mode",
                    recommended_style=RoutingStyle.MIXED
                )

        # Orthogonal ↔ Diagonal compatibility
        if {style1, style2} == {RoutingStyle.ORTHOGONAL, RoutingStyle.DIAGONAL}:
            if strict_mode:
                return CompatibilityResult(
                    compatible=False,
                    reason="Strict mode prohibits mixing orthogonal and diagonal",
                    recommended_style=RoutingStyle.ORTHOGONAL  # Default to orthogonal
                )
            else:
                return CompatibilityResult(
                    compatible=True,
                    reason="Orthogonal and diagonal styles commonly mixed",
                    recommended_style=RoutingStyle.MIXED
                )

        # CURVED incompatible with ORTHOGONAL/DIAGONAL
        if RoutingStyle.CURVED in {style1, style2}:
            other_style = style1 if style2 == RoutingStyle.CURVED else style2
            return CompatibilityResult(
                compatible=False,
                reason=f"CURVED routing incompatible with {other_style.value}",
                recommended_style=RoutingStyle.CURVED if strict_mode else RoutingStyle.MIXED
            )

        # Default: incompatible
        return CompatibilityResult(
            compatible=False,
            reason=f"Styles {style1.value} and {style2.value} are incompatible",
            recommended_style=style1  # Default to first style
        )

    def detect_pattern_consistency(
        self,
        wire_routes: List[List[Tuple[SpatialPosition, SpatialPosition]]],
        net_class: Optional[NetClass] = None
    ) -> Dict[str, any]:
        """
        Detect routing style consistency across multiple wires

        Analyzes:
        1. Style distribution across all routes
        2. Adherence to net class recommendations
        3. Style violation detection
        4. Consistency score (0-100%)

        Args:
            wire_routes: List of wire routes (each route is list of segments)
            net_class: Optional net class for recommendation comparison

        Returns:
            Dictionary with consistency analysis:
            {
                'dominant_style': RoutingStyle,
                'consistency_score': float (0-100),
                'style_distribution': Dict[RoutingStyle, float],
                'violations': List[str],
                'recommendation_adherence': float (0-100) if net_class provided
            }

        Example:
            routes = [
                [(Position(0,0), Position(10,0)), (Position(10,0), Position(10,10))],
                [(Position(20,0), Position(30,0)), (Position(30,0), Position(30,10))]
            ]
            consistency = classifier.detect_pattern_consistency(
                routes, NetClass.POWER_GROUND
            )
            # Returns: {
            #     'dominant_style': ORTHOGONAL,
            #     'consistency_score': 95.0,
            #     'style_distribution': {ORTHOGONAL: 100.0},
            #     'violations': [],
            #     'recommendation_adherence': 100.0
            # }
        """
        if not wire_routes:
            return {
                'dominant_style': RoutingStyle.AUTO,
                'consistency_score': 0.0,
                'style_distribution': {},
                'violations': [],
                'recommendation_adherence': 0.0
            }

        # Classify all routes
        all_styles: List[RoutingStyle] = []
        all_confidences: List[float] = []
        total_length = 0.0
        style_lengths: Dict[RoutingStyle, float] = {}

        for route in wire_routes:
            style, confidence, analyses = self.classify_routing_style(route)
            all_styles.append(style)
            all_confidences.append(confidence)

            # Accumulate style-weighted lengths
            route_length = sum(a.length for a in analyses)
            total_length += route_length

            if style not in style_lengths:
                style_lengths[style] = 0.0
            style_lengths[style] += route_length

        # Calculate style distribution
        if total_length > 0:
            style_distribution = {
                style: (length / total_length) * 100.0
                for style, length in style_lengths.items()
            }
        else:
            style_distribution = {}

        # Determine dominant style
        if style_distribution:
            dominant_style = max(style_distribution, key=style_distribution.get)
            dominance_pct = style_distribution[dominant_style]
        else:
            dominant_style = RoutingStyle.AUTO
            dominance_pct = 0.0

        # Calculate consistency score
        # High consistency = one dominant style with high confidence
        avg_confidence = sum(all_confidences) / len(all_confidences) if all_confidences else 0.0
        consistency_score = (dominance_pct / 100.0) * avg_confidence

        # Detect violations
        violations = []

        # Check for mixed styles with low consistency
        if dominant_style == RoutingStyle.MIXED and dominance_pct < 60.0:
            violations.append(
                f"Excessive style mixing: {len(set(all_styles))} different styles"
            )

        # Check for curved routing mixed with orthogonal/diagonal
        if RoutingStyle.CURVED in style_distribution:
            other_styles = set(style_distribution.keys()) - {RoutingStyle.CURVED}
            if other_styles:
                violations.append(
                    f"CURVED routing mixed with incompatible styles: "
                    f"{[s.value for s in other_styles]}"
                )

        # Check recommendation adherence if net class provided
        recommendation_adherence = 0.0
        if net_class:
            recommendations = self.get_style_recommendations(net_class)
            primary_rec = recommendations[0]

            # Calculate adherence based on primary recommendation
            if primary_rec.style == dominant_style:
                recommendation_adherence = 100.0
            elif primary_rec.style in style_distribution:
                recommendation_adherence = style_distribution[primary_rec.style]

            # Check for strict violations
            if primary_rec.priority == StylePriority.STRICT:
                if dominant_style != primary_rec.style:
                    violations.append(
                        f"STRICT violation: {net_class.value} requires "
                        f"{primary_rec.style.value}, found {dominant_style.value}"
                    )

        logger.info(
            f"Pattern consistency: {len(wire_routes)} routes, "
            f"dominant={dominant_style.value}, "
            f"consistency={consistency_score:.1f}%, "
            f"violations={len(violations)}"
        )

        return {
            'dominant_style': dominant_style,
            'consistency_score': consistency_score,
            'style_distribution': style_distribution,
            'violations': violations,
            'recommendation_adherence': recommendation_adherence
        }


# Module-level convenience functions

def classify_segment_style(
    wire_segment: Tuple[SpatialPosition, SpatialPosition]
) -> SegmentAnalysis:
    """
    Convenience function: Classify style of a single wire segment

    Args:
        wire_segment: Tuple of (start_position, end_position)

    Returns:
        SegmentAnalysis with detected style and confidence
    """
    classifier = RoutingStyleClassifier()
    return classifier.classify_wire_segment(wire_segment)


def get_net_class_recommendation(net_class: NetClass) -> StyleRecommendation:
    """
    Convenience function: Get primary style recommendation for net class

    Args:
        net_class: Net classification

    Returns:
        Primary StyleRecommendation
    """
    classifier = RoutingStyleClassifier()
    recommendations = classifier.get_style_recommendations(net_class)
    return recommendations[0]


def validate_styles_compatible(
    style1: RoutingStyle,
    style2: RoutingStyle
) -> bool:
    """
    Convenience function: Check if two routing styles are compatible

    Args:
        style1: First routing style
        style2: Second routing style

    Returns:
        True if compatible, False otherwise
    """
    classifier = RoutingStyleClassifier()
    result = classifier.validate_style_compatibility(style1, style2)
    return result.compatible
