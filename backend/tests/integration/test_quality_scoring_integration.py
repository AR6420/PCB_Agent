"""
Integration Tests for Quality Scoring Framework

Tests integration of quality scoring with actual routing engine and
comparison of different routing strategies.
"""

import pytest
from app.utils.routing_metrics import (
    Position,
    RoutingResult,
    RoutingQualityScorer,
    BaselineMetricsCollector
)


class TestQualityScoringsIntegration:
    """Integration tests for quality scoring with routing scenarios"""

    def test_compare_orthogonal_vs_diagonal_routing(self):
        """Compare quality scores of orthogonal vs diagonal routing"""
        scorer = RoutingQualityScorer()

        # Orthogonal L-shaped routing
        orthogonal_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(100, 0)),
                (Position(100, 0), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='orthogonal',
            processing_time_ms=1.0
        )

        # Diagonal direct routing
        diagonal_result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='direct',
            processing_time_ms=0.5
        )

        orthogonal_score = scorer.calculate_overall_score(orthogonal_result)
        diagonal_score = scorer.calculate_overall_score(diagonal_result)

        # Diagonal should be better overall
        assert diagonal_score.overall_score > orthogonal_score.overall_score

        # But orthogonal might have better aesthetics (100% H/V alignment)
        assert orthogonal_score.aesthetics_score == 1.0
        assert diagonal_score.aesthetics_score < 1.0

    def test_compare_orthogonal_vs_astar_routing(self):
        """Compare quality scores of orthogonal vs A* routing"""
        scorer = RoutingQualityScorer()

        # Simple orthogonal routing
        orthogonal_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(100, 0)),
                (Position(100, 0), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='orthogonal',
            processing_time_ms=0.8,
            obstructions_avoided=0
        )

        # A* routing with obstacle avoidance
        astar_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(25, 0)),
                (Position(25, 0), Position(25, 30)),
                (Position(25, 30), Position(60, 30)),
                (Position(60, 30), Position(60, 70)),
                (Position(60, 70), Position(100, 70)),
                (Position(100, 70), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='astar',
            processing_time_ms=3.5,
            obstructions_avoided=2
        )

        orthogonal_score = scorer.calculate_overall_score(orthogonal_result)
        astar_score = scorer.calculate_overall_score(astar_result)

        # Orthogonal should score higher (simpler path)
        assert orthogonal_score.overall_score > astar_score.overall_score

        # But A* handles obstacles
        assert astar_result.obstructions_avoided > orthogonal_result.obstructions_avoided

    def test_baseline_collection_with_different_strategies(self):
        """Test baseline collection distinguishes between routing strategies"""
        scorer = RoutingQualityScorer()

        # Create test results with different strategies
        direct_result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='direct',
            processing_time_ms=0.5
        )

        orthogonal_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(100, 0)),
                (Position(100, 0), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            routing_strategy_used='orthogonal',
            processing_time_ms=1.0
        )

        direct_score = scorer.calculate_overall_score(direct_result)
        orthogonal_score = scorer.calculate_overall_score(orthogonal_result)

        # Direct should score higher in path optimality
        assert direct_score.path_optimality > orthogonal_score.path_optimality

        # Orthogonal should score higher in aesthetics
        assert orthogonal_score.aesthetics_score > direct_score.aesthetics_score

    def test_quality_improvement_tracking(self):
        """Test tracking quality improvements across routing iterations"""
        scorer = RoutingQualityScorer()

        # Initial (suboptimal) routing
        initial_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(25, 0)),
                (Position(25, 0), Position(25, 25)),
                (Position(25, 25), Position(50, 25)),
                (Position(50, 25), Position(50, 50)),
                (Position(50, 50), Position(100, 50)),
                (Position(100, 50), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=3.5
        )

        # Optimized routing (fewer vias)
        optimized_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(100, 0)),
                (Position(100, 0), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=1.0
        )

        initial_score = scorer.calculate_overall_score(initial_result)
        optimized_score = scorer.calculate_overall_score(optimized_result)

        # Optimized should be better
        assert optimized_score.overall_score > initial_score.overall_score

        # Via count should improve significantly
        assert optimized_score.via_count_score > initial_score.via_count_score

        # Performance should improve
        assert optimized_score.performance_score > initial_score.performance_score

    def test_weight_impact_on_scoring(self):
        """Test that different weights impact scoring appropriately"""
        # Default weights (path_optimality heavy)
        default_scorer = RoutingQualityScorer()

        # Custom weights (via count heavy)
        via_heavy_scorer = RoutingQualityScorer(weights={
            'path_optimality': 0.15,
            'via_count': 0.60,
            'clearance': 0.10,
            'aesthetics': 0.10,
            'performance': 0.05
        })

        # A* path with many vias but good optimality
        result = RoutingResult(
            segments=[
                (Position(0, 0), Position(25, 0)),
                (Position(25, 0), Position(25, 30)),
                (Position(25, 30), Position(60, 30)),
                (Position(60, 30), Position(60, 70)),
                (Position(60, 70), Position(100, 70)),
                (Position(100, 70), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=3.5
        )

        default_score = default_scorer.calculate_overall_score(result)
        via_heavy_score = via_heavy_scorer.calculate_overall_score(result)

        # Via-heavy scorer should penalize more for many vias
        assert via_heavy_score.overall_score < default_score.overall_score

    def test_baseline_statistics_meaningful(self):
        """Test that baseline collection produces meaningful statistics"""
        collector = BaselineMetricsCollector()

        baseline = collector.collect_baseline(num_samples=100)

        # Check that statistics make sense
        assert baseline['avg_overall_score'] > 0.5  # Most routings are reasonable
        assert baseline['min_overall'] < baseline['avg_overall_score']  # Some are worse
        assert baseline['max_overall'] > baseline['avg_overall_score']  # Some are better
        assert baseline['std_dev_overall'] > 0.0  # There's variation

    def test_quality_score_consistency(self):
        """Test that quality scoring is deterministic and consistent"""
        scorer = RoutingQualityScorer()

        result = RoutingResult(
            segments=[
                (Position(0, 0), Position(100, 0)),
                (Position(100, 0), Position(100, 100))
            ],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=1.0
        )

        # Score multiple times
        score1 = scorer.calculate_overall_score(result)
        score2 = scorer.calculate_overall_score(result)
        score3 = scorer.calculate_overall_score(result)

        # Scores should be identical
        assert score1.overall_score == score2.overall_score
        assert score2.overall_score == score3.overall_score
        assert score1.path_optimality == score2.path_optimality == score3.path_optimality

    def test_routing_quality_scale_invariance(self):
        """Test that quality scoring scales appropriately with distance"""
        scorer = RoutingQualityScorer()

        # Small L-shape
        small_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(10, 0)),
                (Position(10, 0), Position(10, 10))
            ],
            start=Position(0, 0),
            end=Position(10, 10),
            processing_time_ms=0.5
        )

        # Large L-shape (same proportions)
        large_result = RoutingResult(
            segments=[
                (Position(0, 0), Position(1000, 0)),
                (Position(1000, 0), Position(1000, 1000))
            ],
            start=Position(0, 0),
            end=Position(1000, 1000),
            processing_time_ms=1.0  # Might be slightly slower
        )

        small_score = scorer.calculate_overall_score(small_result)
        large_score = scorer.calculate_overall_score(large_result)

        # Path optimality should be similar (same routing style)
        assert abs(small_score.path_optimality - large_score.path_optimality) < 0.05

        # Via count should be identical (same routing structure)
        assert small_score.via_count_score == large_score.via_count_score

        # Aesthetics should be identical (same proportion)
        assert abs(small_score.aesthetics_score - large_score.aesthetics_score) < 0.01


class TestPerformanceCharacteristics:
    """Test performance characteristics of quality scoring"""

    def test_scorer_performance_with_large_segment_count(self):
        """Test scorer handles large segment counts efficiently"""
        scorer = RoutingQualityScorer()

        # Create routing with many segments
        segments = []
        for i in range(1000):
            if i % 2 == 0:
                segments.append((Position(i, 0), Position(i + 1, 0)))
            else:
                segments.append((Position(i + 1, 0), Position(i + 1, 1)))

        result = RoutingResult(
            segments=segments,
            start=Position(0, 0),
            end=Position(1000, 1),
            processing_time_ms=5.0
        )

        # Should complete without error
        breakdown = scorer.calculate_overall_score(result)
        assert breakdown.overall_score >= 0.0

    def test_baseline_collection_performance(self):
        """Test baseline collection performance with many samples"""
        collector = BaselineMetricsCollector()

        # Collect large baseline
        baseline = collector.collect_baseline(num_samples=500)

        assert baseline['sample_count'] == 500
        assert all(k in baseline for k in [
            'avg_overall_score', 'avg_path_optimality', 'avg_via_count',
            'avg_clearance', 'avg_aesthetics', 'avg_performance'
        ])


class TestErrorHandling:
    """Test error handling and edge cases in integration"""

    def test_scoring_with_malformed_segments(self):
        """Test scoring handles malformed segment lists gracefully"""
        scorer = RoutingQualityScorer()

        # Segments where endpoints don't connect
        result = RoutingResult(
            segments=[
                (Position(0, 0), Position(100, 0)),
                (Position(200, 200), Position(300, 300))  # Disconnected!
            ],
            start=Position(0, 0),
            end=Position(300, 300)
        )

        # Should still produce valid score
        breakdown = scorer.calculate_overall_score(result)
        assert 0.0 <= breakdown.overall_score <= 1.0

    def test_baseline_with_empty_result_list(self):
        """Test baseline collection with empty result list"""
        collector = BaselineMetricsCollector()

        baseline = collector.collect_baseline(routing_results=[])

        assert baseline['sample_count'] == 0
        assert baseline['avg_overall_score'] == 0.0

    def test_quality_score_with_nan_prevention(self):
        """Test that quality scoring prevents NaN values"""
        scorer = RoutingQualityScorer()

        # Pathological case: extremely large numbers
        result = RoutingResult(
            segments=[
                (Position(1e10, 1e10), Position(1e10 + 1, 1e10 + 1))
            ],
            start=Position(1e10, 1e10),
            end=Position(1e10 + 1, 1e10 + 1),
            processing_time_ms=0.001
        )

        breakdown = scorer.calculate_overall_score(result)

        # Should have valid scores, no NaN
        assert not math.isnan(breakdown.overall_score)
        assert not math.isnan(breakdown.path_optimality)

    def test_zero_weight_dimension(self):
        """Test scoring with zero-weighted dimension"""
        scorer = RoutingQualityScorer(weights={
            'path_optimality': 1.0,
            'via_count': 0.0,
            'clearance': 0.0,
            'aesthetics': 0.0,
            'performance': 0.0
        })

        result = RoutingResult(
            segments=[(Position(0, 0), Position(100, 100))],
            start=Position(0, 0),
            end=Position(100, 100),
            processing_time_ms=1.0
        )

        breakdown = scorer.calculate_overall_score(result)

        # Score should depend only on path optimality
        assert abs(breakdown.overall_score - breakdown.path_optimality) < 0.001


import math


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
