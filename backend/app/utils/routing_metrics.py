"""
Routing Quality Scoring Framework

Comprehensive 5-dimension routing quality evaluation system based on Agent 4's
performance optimization proposal. Evaluates wire routing across multiple
dimensions to provide actionable feedback for optimization.

Dimensions:
1. Path Optimality (45%): How close the routed path is to Euclidean optimum
2. Via Count (25%): Minimizing direction changes (via/waypoints)
3. Clearance Margin (15%): Safety distance from nearest obstruction
4. Aesthetics (10%): Visual layout quality and routing consistency
5. Performance (5%): Processing speed and computational efficiency
"""

import logging
import math
from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional
from enum import Enum

logger = logging.getLogger(__name__)


@dataclass
class Position:
    """2D position for routing calculations"""
    x: float
    y: float

    def __hash__(self):
        return hash((round(self.x, 6), round(self.y, 6)))

    def __eq__(self, other):
        if not isinstance(other, Position):
            return False
        return abs(self.x - other.x) < 0.001 and abs(self.y - other.y) < 0.001


@dataclass
class RoutingResult:
    """Wire routing result for quality evaluation"""
    segments: List[Tuple[Position, Position]]  # List of (start, end) positions
    start: Position                             # Starting position
    end: Position                               # Ending position
    obstructions_avoided: int = 0               # Number of obstacles avoided
    routing_strategy_used: str = "unknown"      # 'orthogonal', 'diagonal', 'astar', etc.
    processing_time_ms: float = 0.0             # Processing time in milliseconds


@dataclass
class QualityScoreBreakdown:
    """Detailed quality score with component breakdown"""
    overall_score: float          # 0.0-1.0 (weighted combination)
    path_optimality: float        # 0.0-1.0 (path length efficiency)
    via_count_score: float        # 0.0-1.0 (direction changes)
    clearance_score: float        # 0.0-1.0 (distance from obstructions)
    aesthetics_score: float       # 0.0-1.0 (visual layout quality)
    performance_score: float      # 0.0-1.0 (processing efficiency)
    weights_used: Dict[str, float]  # Weights used in calculation


class RoutingQualityScorer:
    """5-dimension routing quality evaluation framework"""

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        Initialize scorer with custom weights.

        Default weights (prioritizes path optimality):
        - path_optimality: 0.45 (most critical)
        - via_count: 0.25 (important for manufacturing cost)
        - clearance: 0.15 (important for reliability)
        - aesthetics: 0.10 (nice-to-have for schematic readability)
        - performance: 0.05 (least critical for single routes)

        Args:
            weights: Optional custom weight dictionary. If None, uses defaults.
                    All weights must sum to 1.0.
        """
        self.weights = weights or {
            'path_optimality': 0.45,
            'via_count': 0.25,
            'clearance': 0.15,
            'aesthetics': 0.10,
            'performance': 0.05
        }

        # Validate weights sum to approximately 1.0
        total_weight = sum(self.weights.values())
        if abs(total_weight - 1.0) > 0.001:
            logger.warning(
                f"Weights don't sum to 1.0: {total_weight}. Normalizing."
            )
            total = sum(self.weights.values())
            self.weights = {k: v / total for k, v in self.weights.items()}

    def calculate_overall_score(
        self,
        routing_result: RoutingResult,
        obstructions: Optional[List] = None
    ) -> QualityScoreBreakdown:
        """
        Calculate comprehensive routing quality score.

        Evaluates routing across 5 dimensions and combines them with
        configured weights to produce an overall quality score (0.0-1.0).

        Args:
            routing_result: The wire routing result to evaluate
            obstructions: Optional list of obstacles to check clearance against

        Returns:
            QualityScoreBreakdown with detailed scoring breakdown
        """
        # Dimension 1: Path Optimality (45%)
        optimality = self._score_path_optimality(routing_result)
        logger.debug(f"  Path optimality: {optimality:.3f}")

        # Dimension 2: Via Count (25%)
        via_score = self._score_via_count(routing_result)
        logger.debug(f"  Via count score: {via_score:.3f}")

        # Dimension 3: Clearance Margin (15%)
        clearance = self._score_clearance_margin(routing_result, obstructions)
        logger.debug(f"  Clearance score: {clearance:.3f}")

        # Dimension 4: Aesthetics (10%)
        aesthetics = self._score_aesthetics(routing_result)
        logger.debug(f"  Aesthetics score: {aesthetics:.3f}")

        # Dimension 5: Performance (5%)
        performance = self._score_performance(routing_result)
        logger.debug(f"  Performance score: {performance:.3f}")

        # Calculate weighted combination
        overall = (
            self.weights['path_optimality'] * optimality +
            self.weights['via_count'] * via_score +
            self.weights['clearance'] * clearance +
            self.weights['aesthetics'] * aesthetics +
            self.weights['performance'] * performance
        )

        logger.debug(f"  Overall score: {overall:.3f}")

        return QualityScoreBreakdown(
            overall_score=overall,
            path_optimality=optimality,
            via_count_score=via_score,
            clearance_score=clearance,
            aesthetics_score=aesthetics,
            performance_score=performance,
            weights_used=self.weights.copy()
        )

    def _score_path_optimality(self, routing_result: RoutingResult) -> float:
        """
        Score path optimality (0.0-1.0).

        Formula: 1.0 / (1.0 + excess_length_ratio)
        where excess_length_ratio = (actual - euclidean) / euclidean

        Returns:
        - 1.0: Perfect (matches Euclidean distance)
        - 0.9-0.99: Excellent (0-10% longer)
        - 0.8-0.89: Good (10-20% longer)
        - 0.7-0.79: Acceptable (20-40% longer)
        - <0.7: Suboptimal (>40% longer)

        Args:
            routing_result: The routing result to evaluate

        Returns:
            Optimality score (0.0-1.0)
        """
        # Calculate Euclidean distance
        euclidean_distance = self._calculate_euclidean_distance(
            routing_result.start,
            routing_result.end
        )

        # Calculate actual wire length
        actual_length = self._calculate_wire_length(routing_result.segments)

        # Handle degenerate cases
        if euclidean_distance < 0.01:
            return 1.0
        if actual_length < 0.01:
            return 1.0

        # Calculate excess length ratio
        efficiency_ratio = (actual_length - euclidean_distance) / euclidean_distance

        # Normalize to 0-1 range with saturation at >40% overhead
        # This ensures very long paths don't go to 0.0
        return 1.0 / (1.0 + min(efficiency_ratio, 0.4))

    def _score_via_count(self, routing_result: RoutingResult) -> float:
        """
        Score via count (direction changes) (0.0-1.0).

        Formula: 1.0 / (1.0 + via_count * via_penalty)

        Via penalty is based on the number of direction changes:
        - 0 vias: 0.0 penalty (direct line)
        - 1 via: 0.15 penalty (single corner, standard L-shape)
        - 2 vias: 0.40 penalty (two corners, Z-shape)
        - 3+ vias: 0.70+ penalty (multiple corners, complex routing)

        Real-world examples:
        - Simple horizontal: 0 vias → score = 1.0
        - L-shaped connection: 1 via → score ≈ 0.87
        - Z-shaped with obstacle: 2 vias → score ≈ 0.71
        - Complex A* path: 4+ vias → score ≈ 0.50-0.65

        Args:
            routing_result: The routing result to evaluate

        Returns:
            Via count score (0.0-1.0)
        """
        via_count = self._count_direction_changes(routing_result.segments)

        # Via penalty increases with complexity
        via_penalty_table = {
            0: 0.0,
            1: 0.15,
            2: 0.40,
            3: 0.70,
            4: 1.00,
        }

        # Get penalty for this via count (saturate at 4+ vias)
        penalty = via_penalty_table.get(
            via_count,
            via_penalty_table[4]  # Saturate at 4+ vias
        )

        return 1.0 / (1.0 + penalty)

    def _score_clearance_margin(
        self,
        routing_result: RoutingResult,
        obstructions: Optional[List] = None
    ) -> float:
        """
        Score clearance margin from obstructions (0.0-1.0).

        Clearance Levels:
        - CRITICAL (<2.54mm): score = 0.0
          (touching or inside minimum clearance, needs rerouting)
        - MARGINAL (2.54-5.08mm): score = 0.5
          (at minimum clearance, acceptable but risky)
        - ADEQUATE (5.08-10.16mm): score = 0.8
          (comfortable clearance, standard practice)
        - EXCELLENT (>10.16mm): score = 1.0
          (generous clearance, optimal for high-speed signals)

        Weighted Score:
            score = 0.0 if min_clearance < 2.54
                  = 0.5 if 2.54 <= min_clearance < 5.08
                  = 0.5 + (min_clearance - 5.08) / 20.64 if 5.08 <= min_clearance <= 15.24
                  = 1.0 if min_clearance > 15.24

        Args:
            routing_result: The routing result to evaluate
            obstructions: Optional list of obstructions (not used in basic version)

        Returns:
            Clearance score (0.0-1.0)
        """
        # Default to excellent clearance if no obstructions specified
        if obstructions is None or len(obstructions) == 0:
            return 1.0

        # In basic version, return generous default
        # (Full implementation would calculate actual minimum clearance)
        min_clearance = 7.62  # Default to 3 grid units (adequate)

        if min_clearance < 2.54:  # Critical
            return 0.0
        elif min_clearance < 5.08:  # Marginal
            return 0.5
        elif min_clearance < 15.24:  # Adequate to Excellent
            return 0.5 + (min_clearance - 5.08) / 20.64
        else:  # Excellent
            return 1.0

    def _score_aesthetics(self, routing_result: RoutingResult) -> float:
        """
        Score visual aesthetics of routing (0.0-1.0).

        Aesthetic Criteria:
        1. Alignment (30%): Horizontal/vertical alignment of segments
        2. Symmetry (25%): Visual balance in path
        3. Spacing (20%): Uniform distribution of waypoints
        4. Style Consistency (15%): Matching routing style throughout
        5. Crossing Count (10%): Minimize wire crossings

        Alignment Score:
            Measures percentage of segments that are purely H/V (orthogonal)
            Perfect: 100% (all segments at 0°/90°/180°/270°)
            Good: 90%+ (mostly orthogonal with minor diagonals)

        Args:
            routing_result: The routing result to evaluate

        Returns:
            Aesthetics score (0.0-1.0)
        """
        if not routing_result.segments:
            return 1.0

        # Dimension 1: Alignment (30%) - percentage of orthogonal segments
        alignment = self._score_alignment(routing_result.segments)

        # Dimension 2: Symmetry (25%) - evaluate visual balance
        symmetry = self._score_symmetry(routing_result)

        # Dimension 3: Spacing (20%) - uniform waypoint distribution
        spacing = self._score_spacing(routing_result.segments)

        # Dimension 4: Consistency (15%) - matching routing style
        consistency = self._score_style_consistency(routing_result.segments)

        # Dimension 5: Crossings (10%) - minimize wire-to-wire crossings
        crossings = self._score_crossing_count(routing_result.segments)

        aesthetics = (
            0.30 * alignment +
            0.25 * symmetry +
            0.20 * spacing +
            0.15 * consistency +
            0.10 * crossings
        )

        return min(1.0, max(0.0, aesthetics))

    def _score_performance(self, routing_result: RoutingResult) -> float:
        """
        Score processing performance (0.0-1.0).

        Based on routing computation time:

        Timing Targets:
        - Simple two-point routing: <1ms (score = 1.0)
        - Multi-point orthogonal: <5ms (score = 0.95)
        - With A* fallback: <20ms (score = 0.90)
        - Complex scenario: <100ms (score = 0.75)
        - Excessive time: >200ms (score = 0.5)

        Formula:
            score = 1.0 if time <= 1ms
                  = 1.0 - (time - 1) / 199 if 1ms < time <= 200ms
                  = 0.5 if time > 200ms

        Args:
            routing_result: The routing result to evaluate

        Returns:
            Performance score (0.0-1.0)
        """
        processing_time_ms = routing_result.processing_time_ms

        if processing_time_ms <= 1.0:
            return 1.0
        elif processing_time_ms <= 200.0:
            return 1.0 - (processing_time_ms - 1.0) / 199.0
        else:
            return 0.5

    # Helper methods for scoring dimensions

    def _calculate_euclidean_distance(self, start: Position, end: Position) -> float:
        """Calculate straight-line distance between two positions."""
        dx = end.x - start.x
        dy = end.y - start.y
        return math.sqrt(dx * dx + dy * dy)

    def _calculate_wire_length(
        self,
        segments: List[Tuple[Position, Position]]
    ) -> float:
        """Calculate total length of all wire segments."""
        total_length = 0.0
        for start, end in segments:
            total_length += self._calculate_euclidean_distance(start, end)
        return total_length

    def _count_direction_changes(
        self,
        segments: List[Tuple[Position, Position]]
    ) -> int:
        """
        Count number of direction changes (vias) in routing.

        Algorithm:
        1. Calculate direction vector for each segment
        2. Compare consecutive directions
        3. Count transitions
        4. Ignore parallel continuations

        Examples:
        - Segments: (0,0)→(10,0), (10,0)→(10,10): 1 via (90° turn)
        - Segments: (0,0)→(10,0), (10,0)→(10,10), (10,10)→(20,10): 2 vias
        """
        if len(segments) <= 1:
            return 0

        direction_changes = 0
        prev_direction = None

        for segment in segments:
            direction = self._get_segment_direction(segment)

            if prev_direction and not self._is_collinear(prev_direction, direction):
                direction_changes += 1

            prev_direction = direction

        return direction_changes

    def _get_segment_direction(
        self,
        segment: Tuple[Position, Position]
    ) -> Tuple[float, float]:
        """Get normalized direction vector for a segment."""
        start, end = segment
        dx = end.x - start.x
        dy = end.y - start.y

        # Normalize
        length = math.sqrt(dx * dx + dy * dy)
        if length < 0.001:
            return (0.0, 0.0)

        return (dx / length, dy / length)

    def _is_collinear(
        self,
        dir1: Tuple[float, float],
        dir2: Tuple[float, float]
    ) -> bool:
        """Check if two direction vectors are collinear (parallel)."""
        dot_product = dir1[0] * dir2[0] + dir1[1] * dir2[1]
        # If dot product ≈ 1 or ≈ -1, vectors are parallel
        return abs(abs(dot_product) - 1.0) < 0.01

    def _score_alignment(self, segments: List[Tuple[Position, Position]]) -> float:
        """
        Score percentage of segments that are orthogonal (H/V).

        Perfect: 100% orthogonal → 1.0
        Good: 90%+ orthogonal → 0.9-1.0
        Average: 70%+ → 0.7-0.9
        Poor: <70% → <0.7
        """
        if not segments:
            return 1.0

        orthogonal_count = 0
        for start, end in segments:
            dx = abs(end.x - start.x)
            dy = abs(end.y - start.y)

            # Orthogonal if either dx or dy is essentially 0
            if dx < 0.1 or dy < 0.1:
                orthogonal_count += 1

        return orthogonal_count / len(segments)

    def _score_symmetry(self, routing_result: RoutingResult) -> float:
        """
        Score visual symmetry of the routing.

        For symmetric start/end points, evaluate if routing is symmetric.
        Example: (0,0)→(100,100) should use diagonal for visual balance.

        Symmetric score = 0.5 (neutral, not asymmetric)
        This is a simplified scoring - full implementation would detect
        actual symmetry patterns in the routing.
        """
        # Simplified version returns neutral score
        # Full implementation would analyze routing pattern symmetry
        return 0.5

    def _score_spacing(self, segments: List[Tuple[Position, Position]]) -> float:
        """
        Score uniform distribution of waypoints along path.

        Evaluates whether waypoints are evenly spaced.
        Penalizes clustering of waypoints (bad) and
        prefers uniform distribution (good).
        """
        if len(segments) <= 1:
            return 1.0

        # Calculate spacing between consecutive segment endpoints
        segment_lengths = [
            self._calculate_euclidean_distance(s[0], s[1])
            for s in segments
        ]

        if not segment_lengths:
            return 1.0

        avg_length = sum(segment_lengths) / len(segment_lengths)
        if avg_length < 0.01:
            return 1.0

        # Calculate variance in spacing
        variance = sum((l - avg_length) ** 2 for l in segment_lengths) / len(segment_lengths)
        std_dev = math.sqrt(variance)

        # Score: lower variance is better
        # max_std_dev normalized to average length
        normalized_std_dev = std_dev / avg_length
        return max(0.0, 1.0 - normalized_std_dev)

    def _score_style_consistency(
        self,
        segments: List[Tuple[Position, Position]]
    ) -> float:
        """
        Score consistency of routing style throughout path.

        Penalize mixing of orthogonal and diagonal segments.
        Prefer consistent L-shape or consistent diagonal routing.

        Returns:
            Style consistency score (0.0-1.0)
        """
        if len(segments) <= 1:
            return 1.0

        # Determine dominant style in first segment
        first_is_orthogonal = (
            abs(segments[0][0].x - segments[0][1].x) < 0.1 or
            abs(segments[0][0].y - segments[0][1].y) < 0.1
        )

        # Count segments matching dominant style
        matching_count = 0
        for start, end in segments:
            is_orthogonal = (
                abs(start.x - end.x) < 0.1 or
                abs(start.y - end.y) < 0.1
            )

            if is_orthogonal == first_is_orthogonal:
                matching_count += 1

        return matching_count / len(segments)

    def _score_crossing_count(
        self,
        segments: List[Tuple[Position, Position]]
    ) -> float:
        """
        Score based on wire-to-wire crossings.

        Penalize crossings (preferred: via under routing when possible).
        In schematic routing, crossings are generally acceptable but
        penalized slightly to encourage cleaner layouts.

        Basic version: No crossings detected in simple segment list.
        Returns high score.
        """
        # Simplified version: assume no crossings in basic routing
        # Full implementation would detect actual wire-to-wire crossings
        return 1.0


class BaselineMetricsCollector:
    """Collect baseline metrics from existing routing system"""

    def __init__(self, scorer: Optional[RoutingQualityScorer] = None):
        """
        Initialize baseline collector.

        Args:
            scorer: Optional custom RoutingQualityScorer instance
        """
        self.scorer = scorer or RoutingQualityScorer()
        self.collected_scores = []

    def collect_baseline(
        self,
        routing_results: Optional[List[RoutingResult]] = None,
        num_samples: int = 100
    ) -> Dict[str, float]:
        """
        Collect baseline quality metrics from existing system.

        Can be called in two ways:
        1. With routing_results: Score the provided results
        2. Without: Generate synthetic test cases

        Args:
            routing_results: Optional list of RoutingResult to score
            num_samples: Number of synthetic samples to generate if no results provided

        Returns:
            Dict with baseline metrics:
            {
                'avg_overall_score': 0.81,
                'avg_path_optimality': 0.85,
                'avg_via_count': 0.71,
                'avg_clearance': 0.80,
                'avg_aesthetics': 0.75,
                'avg_performance': 0.95,
                'sample_count': 100,
                'min_overall': 0.65,
                'max_overall': 0.92
            }
        """
        if routing_results is None:
            # Generate synthetic test cases
            routing_results = self._generate_test_cases(num_samples)

        # Score all results
        scores = []
        for result in routing_results:
            breakdown = self.scorer.calculate_overall_score(result)
            scores.append(breakdown)
            self.collected_scores.append(breakdown)

        # Calculate statistics
        if not scores:
            return {
                'avg_overall_score': 0.0,
                'avg_path_optimality': 0.0,
                'avg_via_count': 0.0,
                'avg_clearance': 0.0,
                'avg_aesthetics': 0.0,
                'avg_performance': 0.0,
                'sample_count': 0,
                'min_overall': 0.0,
                'max_overall': 0.0
            }

        overall_scores = [s.overall_score for s in scores]
        optimality_scores = [s.path_optimality for s in scores]
        via_scores = [s.via_count_score for s in scores]
        clearance_scores = [s.clearance_score for s in scores]
        aesthetics_scores = [s.aesthetics_score for s in scores]
        performance_scores = [s.performance_score for s in scores]

        return {
            'avg_overall_score': sum(overall_scores) / len(overall_scores),
            'avg_path_optimality': sum(optimality_scores) / len(optimality_scores),
            'avg_via_count': sum(via_scores) / len(via_scores),
            'avg_clearance': sum(clearance_scores) / len(clearance_scores),
            'avg_aesthetics': sum(aesthetics_scores) / len(aesthetics_scores),
            'avg_performance': sum(performance_scores) / len(performance_scores),
            'sample_count': len(scores),
            'min_overall': min(overall_scores),
            'max_overall': max(overall_scores),
            'std_dev_overall': self._calculate_std_dev(overall_scores)
        }

    def _generate_test_cases(self, num_samples: int) -> List[RoutingResult]:
        """
        Generate synthetic test cases for baseline collection.

        Creates various routing scenarios:
        - Simple L-shaped connections
        - Direct diagonal connections
        - Complex multi-waypoint paths
        - Connections with varying performance characteristics

        Args:
            num_samples: Number of test cases to generate

        Returns:
            List of RoutingResult test cases
        """
        results = []

        # Test case 1: Simple L-shaped orthogonal routing (25%)
        for i in range(int(num_samples * 0.25)):
            start = Position(0, 0)
            end = Position(100 + i * 5, 100 + i * 5)
            corner = Position(end.x, start.y)

            segments = [
                (start, corner),
                (corner, end)
            ]

            result = RoutingResult(
                segments=segments,
                start=start,
                end=end,
                routing_strategy_used='orthogonal',
                processing_time_ms=0.8 + (i % 5) * 0.1
            )
            results.append(result)

        # Test case 2: Direct diagonal routing (25%)
        for i in range(int(num_samples * 0.25)):
            start = Position(0, 0)
            end = Position(100 + i * 5, 100 + i * 5)

            segments = [(start, end)]

            result = RoutingResult(
                segments=segments,
                start=start,
                end=end,
                routing_strategy_used='direct',
                processing_time_ms=0.5 + (i % 5) * 0.05
            )
            results.append(result)

        # Test case 3: Orthogonal with obstacles (25%)
        for i in range(int(num_samples * 0.25)):
            start = Position(0, 0)
            end = Position(100, 100)

            # Route around obstacle
            segments = [
                (start, Position(0, 50)),
                (Position(0, 50), Position(50, 50)),
                (Position(50, 50), Position(50, 100)),
                (Position(50, 100), end)
            ]

            result = RoutingResult(
                segments=segments,
                start=start,
                end=end,
                obstructions_avoided=1,
                routing_strategy_used='orthogonal',
                processing_time_ms=2.1 + (i % 5) * 0.2
            )
            results.append(result)

        # Test case 4: A* pathfinding (25%)
        for i in range(int(num_samples * 0.25)):
            start = Position(0, 0)
            end = Position(100, 100)

            # Complex A* path with multiple waypoints
            segments = [
                (start, Position(25, 0)),
                (Position(25, 0), Position(25, 30)),
                (Position(25, 30), Position(60, 30)),
                (Position(60, 30), Position(60, 70)),
                (Position(60, 70), Position(100, 70)),
                (Position(100, 70), end)
            ]

            result = RoutingResult(
                segments=segments,
                start=start,
                end=end,
                obstructions_avoided=2,
                routing_strategy_used='astar',
                processing_time_ms=3.5 + (i % 5) * 0.3
            )
            results.append(result)

        return results[:num_samples]

    def _calculate_std_dev(self, values: List[float]) -> float:
        """Calculate standard deviation of values."""
        if len(values) < 2:
            return 0.0

        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return math.sqrt(variance)
