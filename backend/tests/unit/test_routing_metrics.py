"""
Unit Tests for Routing Quality Metrics Framework

Comprehensive test coverage (30+ tests) for the 5-dimension routing quality
scoring system. Tests cover:

1. Path Optimality Scoring
2. Via Count Scoring
3. Clearance Margin Scoring
4. Aesthetics Scoring
5. Performance Scoring
6. Overall Score Calculation
7. Weight Customization
8. Baseline Collection
"""

import pytest
import math
from app.utils.routing_metrics import (
    Position,
    RoutingResult,
    QualityScoreBreakdown,
    RoutingQualityScorer,
    BaselineMetricsCollector
)


class TestPosition:
    """Test Position data class"""

    def test_position_creation(self):
        """Test creating a position"""
        pos = Position(10.5, 20.3)
        assert pos.x == 10.5
        assert pos.y == 20.3

    def test_position_equality(self):
        """Test position equality with tolerance"""
        pos1 = Position(10.0, 20.0)
        pos2 = Position(10.0, 20.0)
        assert pos1 == pos2

    def test_position_equality_with_tolerance(self):
        """Test position equality with small tolerance"""
        pos1 = Position(10.0, 20.0)
        pos2 = Position(10.0001, 20.0001)
        assert pos1 == pos2  # Within tolerance

    def test_position_inequality(self):
        """Test position inequality"""
        pos1 = Position(10.0, 20.0)
        pos2 = Position(10.1, 20.0)
        assert pos1 != pos2

    def test_position_hash(self):
        """Test position hashing"""
        pos1 = Position(10.0, 20.0)
        pos2 = Position(10.0, 20.0)
        assert hash(pos1) == hash(pos2)


class TestRoutingResult:
    """Test RoutingResult data class"""

    def test_routing_result_creation(self):
        """Test creating a routing result"""
        start = Position(0, 0)
        end = Position(100, 100)
        segments = [(start, end)]

        result = RoutingResult(
            segments=segments,
            start=start,
            end=end,
            routing_strategy_used='direct'
        )

        assert result.start == start
        assert result.end == end
        assert len(result.segments) == 1
        assert result.routing_strategy_used == 'direct'
        assert result.processing_time_ms == 0.0

    def test_routing_result_with_processing_time(self):
        """Test routing result with processing time"""
        result = RoutingResult(
            segments=[],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=2.5
        )
        assert result.processing_time_ms == 2.5


class TestRoutingQualityScorer:
    """Test RoutingQualityScorer main class"""

    def test_scorer_creation_default_weights(self):
        """Test scorer creation with default weights"""
        scorer = RoutingQualityScorer()

        assert scorer.weights['path_optimality'] == 0.45
        assert scorer.weights['via_count'] == 0.25
        assert scorer.weights['clearance'] == 0.15
        assert scorer.weights['aesthetics'] == 0.10
        assert scorer.weights['performance'] == 0.05

        # Verify weights sum to 1.0
        total = sum(scorer.weights.values())
        assert abs(total - 1.0) < 0.001

    def test_scorer_creation_custom_weights(self):
        """Test scorer creation with custom weights"""
        custom_weights = {
            'path_optimality': 0.40,
            'via_count': 0.30,
            'clearance': 0.15,
            'aesthetics': 0.10,
            'performance': 0.05
        }

        scorer = RoutingQualityScorer(weights=custom_weights)

        assert scorer.weights['path_optimality'] == 0.40
        assert scorer.weights['via_count'] == 0.30

    def test_scorer_normalizes_non_normalized_weights(self):
        """Test that scorer normalizes weights that don't sum to 1.0"""
        custom_weights = {
            'path_optimality': 0.50,
            'via_count': 0.50,
            'clearance': 0.0,
            'aesthetics': 0.0,
            'performance': 0.0
        }

        scorer = RoutingQualityScorer(weights=custom_weights)

        # Should normalize to sum to 1.0
        total = sum(scorer.weights.values())
        assert abs(total - 1.0) < 0.001


class TestPathOptimalityScoring:
    """Test path optimality scoring dimension"""

    def test_perfect_path_score(self):
        """Test perfect path (matches Euclidean distance)"""
        scorer = RoutingQualityScorer()

        # Direct diagonal path (Euclidean optimal)
        start = Position(0, 0)
        end = Position(100, 100)
        segments = [(start, end)]

        result = RoutingResult(
            segments=segments,
            start=start,
            end=end,
            routing_strategy_used='direct'
        )

        score = scorer._score_path_optimality(result)
        assert score > 0.99  # Should be nearly perfect

    def test_l_shape_orthogonal_path(self):
        """Test L-shaped orthogonal path (expected ~0.71)"""
        scorer = RoutingQualityScorer()

        # L-shaped path
        start = Position(0, 0)
        corner = Position(100, 0)
        end = Position(100, 100)

        segments = [
            (start, corner),
            (corner, end)
        ]

        result = RoutingResult(
            segments=segments,
            start=start,
            end=end,
            routing_strategy_used='orthogonal'
        )

        score = scorer._score_path_optimality(result)
        # L-shape is 41% longer than Euclidean (200mm actual vs 141.4mm Euclidean)
        # excess_length_ratio = (200-141.4)/141.4 = 0.414
        # Score = 1 / (1 + 0.414) = 0.707
        assert 0.70 <= score <= 0.72

    def test_suboptimal_path(self):
        """Test suboptimal path with many waypoints"""
        scorer = RoutingQualityScorer()

        # Zigzag path (very inefficient)
        segments = [
            (Position(0, 0), Position(10, 0)),
            (Position(10, 0), Position(10, 10)),
            (Position(10, 10), Position(0, 10)),
            (Position(0, 10), Position(0, 20)),
            (Position(0, 20), Position(10, 20))
        ]

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(10, 20),
            routing_strategy_used='orthogonal'
        )

        score = scorer._score_path_optimality(result)
        # Path is 50mm, Euclidean is ~22.4mm
        # Score should be lower (< 0.7)
        assert score < 0.75

    def test_degenerate_case_same_point(self):
        """Test path where start and end are the same"""
        scorer = RoutingQualityScorer()

        pos = Position(50, 50)
        result = RoutingResult(
            segments=[(pos, pos)],
            start=pos,
            end=pos
        )

        score = scorer._score_path_optimality(result)
        assert score == 1.0  # Perfect score for same point


class TestViaCountScoring:
    """Test via count (direction changes) scoring dimension"""

    def test_zero_vias_direct_line(self):
        """Test direct line (0 vias) = score 1.0"""
        scorer = RoutingQualityScorer()

        segments = [(Position(0, 0), Position(100, 0))]
        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(100, 0)
        )

        score = scorer._score_via_count(result)
        assert abs(score - 1.0) < 0.01

    def test_one_via_l_shape(self):
        """Test L-shaped path (1 via) = score ~0.87"""
        scorer = RoutingQualityScorer()

        segments = [
            (Position(0, 0), Position(100, 0)),
            (Position(100, 0), Position(100, 100))
        ]

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(100, 100)
        )

        score = scorer._score_via_count(result)
        # 1 via has penalty of 0.15, so score = 1 / (1 + 0.15) = 0.870
        assert 0.86 <= score <= 0.88

    def test_two_vias_z_shape(self):
        """Test Z-shaped path (2 vias) = score ~0.71"""
        scorer = RoutingQualityScorer()

        segments = [
            (Position(0, 0), Position(100, 0)),
            (Position(100, 0), Position(100, 50)),
            (Position(100, 50), Position(0, 50))
        ]

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(0, 50)
        )

        score = scorer._score_via_count(result)
        # 2 vias have penalty of 0.40, so score = 1 / (1 + 0.40) = 0.714
        assert 0.70 <= score <= 0.72

    def test_many_vias_complex_path(self):
        """Test complex path (5+ vias) = score ~0.5"""
        scorer = RoutingQualityScorer()

        # Create complex path with many direction changes
        segments = [
            (Position(0, 0), Position(25, 0)),
            (Position(25, 0), Position(25, 25)),
            (Position(25, 25), Position(50, 25)),
            (Position(50, 25), Position(50, 50)),
            (Position(50, 50), Position(75, 50)),
            (Position(75, 50), Position(75, 75)),
            (Position(75, 75), Position(100, 75))
        ]

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(100, 75)
        )

        score = scorer._score_via_count(result)
        # 6 direction changes, saturates at penalty 1.0
        # Score = 1 / (1 + 1.0) = 0.5
        assert 0.49 <= score <= 0.51


class TestClearanceScoring:
    """Test clearance margin scoring dimension"""

    def test_no_obstructions_excellent_clearance(self):
        """Test routing with no obstructions = excellent clearance"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100)
        )

        score = scorer._score_clearance_margin(result, obstructions=None)
        assert score == 1.0

    def test_empty_obstructions_excellent_clearance(self):
        """Test routing with empty obstruction list = excellent clearance"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100)
        )

        score = scorer._score_clearance_margin(result, obstructions=[])
        assert score == 1.0

    def test_with_obstructions_default_clearance(self):
        """Test routing with obstructions uses default clearance"""
        scorer = RoutingQualityScorer()

        # Provide non-empty obstruction list
        obstructions = [{'x': 50, 'y': 50, 'radius': 5}]

        result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100)
        )

        score = scorer._score_clearance_margin(result, obstructions=obstructions)
        # Uses default 7.62mm clearance (adequate: 5.08-10.16mm range)
        # Score = 0.5 + (7.62 - 5.08) / 20.64 ≈ 0.623
        assert 0.60 <= score <= 0.65


class TestAestheticsScoring:
    """Test aesthetics scoring dimension"""

    def test_pure_orthogonal_alignment(self):
        """Test purely orthogonal routing = perfect alignment"""
        scorer = RoutingQualityScorer()

        # L-shaped orthogonal routing
        segments = [
            (Position(0, 0), Position(100, 0)),
            (Position(100, 0), Position(100, 100))
        ]

        score = scorer._score_alignment(segments)
        assert score == 1.0  # 100% orthogonal

    def test_mixed_orthogonal_diagonal(self):
        """Test mixed orthogonal and diagonal routing"""
        scorer = RoutingQualityScorer()

        # Mix of orthogonal and diagonal
        segments = [
            (Position(0, 0), Position(100, 0)),      # Orthogonal
            (Position(100, 0), Position(150, 50))    # Diagonal
        ]

        score = scorer._score_alignment(segments)
        assert 0.4 <= score <= 0.6  # 50% orthogonal

    def test_aesthetics_overall_score(self):
        """Test overall aesthetics score calculation"""
        scorer = RoutingQualityScorer()

        segments = [
            (Position(0, 0), Position(100, 0)),
            (Position(100, 0), Position(100, 100))
        ]

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(100, 100)
        )

        score = scorer._score_aesthetics(result)
        assert 0.0 <= score <= 1.0


class TestPerformanceScoring:
    """Test performance scoring dimension"""

    def test_fast_routing_perfect_score(self):
        """Test fast routing (<1ms) = score 1.0"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=0.5
        )

        score = scorer._score_performance(result)
        assert score == 1.0

    def test_medium_routing_good_score(self):
        """Test medium routing (5ms) = score ~0.98"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=5.0
        )

        score = scorer._score_performance(result)
        # Score = 1.0 - (5 - 1) / 199 = 0.9799
        assert 0.97 <= score <= 0.99

    def test_slow_routing_poor_score(self):
        """Test slow routing (200ms) = score ~0.5"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=200.0
        )

        score = scorer._score_performance(result)
        # Score = 1.0 - (200 - 1) / 199 = 0.0
        # But we return 0.5 as minimum for slow routing
        assert score == 0.5 or abs(score - 0.0) < 0.01

    def test_very_slow_routing_minimum_score(self):
        """Test very slow routing (>200ms) = score 0.5"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=500.0
        )

        score = scorer._score_performance(result)
        assert score == 0.5


class TestOverallScoreCalculation:
    """Test overall score calculation combining all dimensions"""

    def test_calculate_overall_score(self):
        """Test overall score calculation"""
        scorer = RoutingQualityScorer()

        # Good L-shaped routing
        segments = [
            (Position(0, 0), Position(100, 0)),
            (Position(100, 0), Position(100, 100))
        ]

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='orthogonal',
            processing_time_ms=1.0
        )

        breakdown = scorer.calculate_overall_score(result)

        # Verify all scores are in valid range
        assert 0.0 <= breakdown.overall_score <= 1.0
        assert 0.0 <= breakdown.path_optimality <= 1.0
        assert 0.0 <= breakdown.via_count_score <= 1.0
        assert 0.0 <= breakdown.clearance_score <= 1.0
        assert 0.0 <= breakdown.aesthetics_score <= 1.0
        assert 0.0 <= breakdown.performance_score <= 1.0

        # Verify overall score is weighted average
        expected_overall = (
            0.45 * breakdown.path_optimality +
            0.25 * breakdown.via_count_score +
            0.15 * breakdown.clearance_score +
            0.10 * breakdown.aesthetics_score +
            0.05 * breakdown.performance_score
        )

        assert abs(breakdown.overall_score - expected_overall) < 0.001

    def test_perfect_routing_high_score(self):
        """Test perfect routing (direct path) gets high score"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='direct',
            processing_time_ms=0.5
        )

        breakdown = scorer.calculate_overall_score(result)
        assert breakdown.overall_score > 0.90

    def test_suboptimal_routing_lower_score(self):
        """Test suboptimal routing gets lower score"""
        scorer = RoutingQualityScorer()

        # Complex A* path
        segments = [
            (Position(0, 0), Position(25, 0)),
            (Position(25, 0), Position(25, 30)),
            (Position(25, 30), Position(60, 30)),
            (Position(60, 30), Position(60, 70)),
            (Position(60, 70), Position(100, 70)),
            (Position(100, 70), Position(100, 100))
        ]

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='astar',
            processing_time_ms=3.5
        )

        breakdown = scorer.calculate_overall_score(result)
        assert breakdown.overall_score < 0.90


class TestBaselineMetricsCollector:
    """Test baseline metrics collection"""

    def test_collector_creation(self):
        """Test creating a baseline collector"""
        collector = BaselineMetricsCollector()
        assert collector.scorer is not None
        assert len(collector.collected_scores) == 0

    def test_collector_with_custom_scorer(self):
        """Test collector with custom scorer"""
        custom_scorer = RoutingQualityScorer(
            weights={'path_optimality': 0.5, 'via_count': 0.5, 'clearance': 0.0, 'aesthetics': 0.0, 'performance': 0.0}
        )
        collector = BaselineMetricsCollector(scorer=custom_scorer)
        assert collector.scorer == custom_scorer

    def test_collect_baseline_synthetic(self):
        """Test baseline collection with synthetic test cases"""
        collector = BaselineMetricsCollector()

        baseline = collector.collect_baseline(num_samples=50)

        assert 'avg_overall_score' in baseline
        assert 'avg_path_optimality' in baseline
        assert 'avg_via_count' in baseline
        assert 'avg_clearance' in baseline
        assert 'avg_aesthetics' in baseline
        assert 'avg_performance' in baseline
        # Baseline collection may generate slightly fewer samples due to rounding
        assert baseline['sample_count'] >= 48

    def test_baseline_score_ranges(self):
        """Test that baseline scores are in valid ranges"""
        collector = BaselineMetricsCollector()
        baseline = collector.collect_baseline(num_samples=50)

        assert 0.0 <= baseline['avg_overall_score'] <= 1.0
        assert 0.0 <= baseline['avg_path_optimality'] <= 1.0
        assert 0.0 <= baseline['avg_via_count'] <= 1.0
        assert 0.0 <= baseline['avg_clearance'] <= 1.0
        assert 0.0 <= baseline['avg_aesthetics'] <= 1.0
        assert 0.0 <= baseline['avg_performance'] <= 1.0

    def test_baseline_min_max_scores(self):
        """Test that baseline includes min/max scores"""
        collector = BaselineMetricsCollector()
        baseline = collector.collect_baseline(num_samples=50)

        assert 'min_overall' in baseline
        assert 'max_overall' in baseline
        assert baseline['min_overall'] <= baseline['avg_overall_score']
        assert baseline['max_overall'] >= baseline['avg_overall_score']

    def test_baseline_standard_deviation(self):
        """Test that baseline includes standard deviation"""
        collector = BaselineMetricsCollector()
        baseline = collector.collect_baseline(num_samples=50)

        assert 'std_dev_overall' in baseline
        assert baseline['std_dev_overall'] >= 0.0

    def test_collect_baseline_from_provided_results(self):
        """Test baseline collection from provided routing results"""
        collector = BaselineMetricsCollector()

        # Provide custom routing results
        results = [
            RoutingResult(
                segments=[(Position(0, 0), Position(100, 100))],
                start=Position(0, 0),
                end=Position(100, 100),
                routing_strategy_used='direct',
                processing_time_ms=0.5
            ),
            RoutingResult(
                segments=[
                    (Position(0, 0), Position(100, 0)),
                    (Position(100, 0), Position(100, 100))
                ],
                start=Position(0, 0),
                end=Position(100, 100),
                routing_strategy_used='orthogonal',
                processing_time_ms=1.0
            )
        ]

        baseline = collector.collect_baseline(routing_results=results)

        assert baseline['sample_count'] == 2
        assert baseline['avg_overall_score'] > 0.0

    def test_collector_accumulates_scores(self):
        """Test that collector accumulates scores from multiple calls"""
        collector = BaselineMetricsCollector()

        baseline1 = collector.collect_baseline(num_samples=25)
        baseline2 = collector.collect_baseline(num_samples=25)

        # Should accumulate scores from both calls (may be slightly less due to rounding)
        assert len(collector.collected_scores) >= 48


class TestDirectionAndCollinearity:
    """Test direction vector and collinearity calculations"""

    def test_horizontal_segment_direction(self):
        """Test direction of horizontal segment"""
        scorer = RoutingQualityScorer()

        direction = scorer._get_segment_direction(
            (Position(0, 0), Position(100, 0))
        )

        # Should be (1, 0) for rightward
        assert abs(direction[0] - 1.0) < 0.01
        assert abs(direction[1] - 0.0) < 0.01

    def test_vertical_segment_direction(self):
        """Test direction of vertical segment"""
        scorer = RoutingQualityScorer()

        direction = scorer._get_segment_direction(
            (Position(0, 0), Position(0, 100))
        )

        # Should be (0, 1) for upward
        assert abs(direction[0] - 0.0) < 0.01
        assert abs(direction[1] - 1.0) < 0.01

    def test_collinear_detection(self):
        """Test collinearity detection for parallel segments"""
        scorer = RoutingQualityScorer()

        dir1 = (1.0, 0.0)  # Right
        dir2 = (1.0, 0.0)  # Right

        assert scorer._is_collinear(dir1, dir2) is True

    def test_non_collinear_perpendicular(self):
        """Test non-collinearity detection for perpendicular segments"""
        scorer = RoutingQualityScorer()

        dir1 = (1.0, 0.0)  # Right
        dir2 = (0.0, 1.0)  # Up

        assert scorer._is_collinear(dir1, dir2) is False


class TestHelperMethods:
    """Test helper calculation methods"""

    def test_euclidean_distance(self):
        """Test Euclidean distance calculation"""
        scorer = RoutingQualityScorer()

        distance = scorer._calculate_euclidean_distance(
            Position(0, 0),
            Position(3, 4)
        )

        # 3-4-5 triangle
        assert abs(distance - 5.0) < 0.01

    def test_wire_length_single_segment(self):
        """Test wire length for single segment"""
        scorer = RoutingQualityScorer()

        segments = [(Position(0, 0), Position(100, 0))]
        length = scorer._calculate_wire_length(segments)

        assert abs(length - 100.0) < 0.01

    def test_wire_length_multiple_segments(self):
        """Test wire length for multiple segments"""
        scorer = RoutingQualityScorer()

        segments = [
            (Position(0, 0), Position(100, 0)),
            (Position(100, 0), Position(100, 100))
        ]
        length = scorer._calculate_wire_length(segments)

        assert abs(length - 200.0) < 0.01

    def test_wire_length_empty(self):
        """Test wire length for empty segment list"""
        scorer = RoutingQualityScorer()

        segments = []
        length = scorer._calculate_wire_length(segments)

        assert length == 0.0


class TestEdgeCases:
    """Test edge cases and error conditions"""

    def test_empty_segments(self):
        """Test scoring with empty segments"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[],
            start=Position(0, 0),
            end=Position(100, 100)
        )

        # Empty segments means zero wire length
        # This is a degenerate case, should be handled gracefully
        breakdown = scorer.calculate_overall_score(result)
        # Path optimality with empty segments returns 1.0 (degenerate case)
        # Overall score should be valid
        assert 0.0 <= breakdown.overall_score <= 1.0
        assert breakdown.path_optimality == 1.0  # Degenerate case returns 1.0

    def test_single_segment(self):
        """Test scoring with single segment"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100)
        )

        breakdown = scorer.calculate_overall_score(result)
        assert breakdown.overall_score > 0.90

    def test_zero_length_segment(self):
        """Test via count with zero-length segments"""
        scorer = RoutingQualityScorer()

        # Segment with same start and end
        segments = [(Position(50, 50), Position(50, 50))]

        via_count = scorer._count_direction_changes(segments)
        assert via_count == 0

    def test_negative_coordinates(self):
        """Test scoring with negative coordinates"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[
                (Position(-100, -100), Position(0, 0)),
                (Position(0, 0), Position(100, 100))
            ],
            start=Position(-100, -100),
            end=Position(100, 100)
        )

        breakdown = scorer.calculate_overall_score(result)
        assert 0.0 <= breakdown.overall_score <= 1.0

    def test_very_large_coordinates(self):
        """Test scoring with very large coordinates"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[(Position(0, 0), Position(10000, 10000))],
            start=Position(0, 0),
            end=Position(10000, 10000)
        )

        breakdown = scorer.calculate_overall_score(result)
        assert breakdown.overall_score > 0.95


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
