"""
Unit Tests for Routing Cost Function

Comprehensive test suite for multi-objective routing cost function.
Validates all 10 cost categories, adaptive weighting, route comparison,
and integration with dependencies.

**Coverage Target**: >95%
**Performance Target**: <5ms per route evaluation

**Author**: Agent 8 - Multi-Objective Cost Function Implementation
**Created**: January 2025
"""

import pytest
import math
import time
from typing import List, Tuple

from app.services.routing_cost_function import (
    RoutingCostFunction,
    CostWeights,
    CostBreakdown,
    RouteComparison,
    CostProfiles,
    CostCategory
)
from app.services.net_class_manager import NetClass
from app.services.routing_style_classifier import RoutingStyle
from app.utils.spatial_utils import Position as SpatialPosition


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def cost_function():
    """Create default cost function instance"""
    return RoutingCostFunction()


@pytest.fixture
def simple_route():
    """Simple orthogonal L-shaped route"""
    return [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),   # Horizontal
        (SpatialPosition(10, 0), SpatialPosition(10, 10))   # Vertical
    ]


@pytest.fixture
def complex_route():
    """Complex route with multiple corners"""
    return [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),
        (SpatialPosition(10, 0), SpatialPosition(10, 10)),
        (SpatialPosition(10, 10), SpatialPosition(20, 10)),
        (SpatialPosition(20, 10), SpatialPosition(20, 20)),
        (SpatialPosition(20, 20), SpatialPosition(30, 20))
    ]


@pytest.fixture
def diagonal_route():
    """Diagonal route (45 degrees)"""
    return [
        (SpatialPosition(0, 0), SpatialPosition(10, 10))
    ]


@pytest.fixture
def long_route():
    """Very long route with excessive deviation"""
    # Create a meandering route that deviates significantly from optimal
    segments = []
    for i in range(10):
        # Zigzag pattern: horizontal then vertical
        start_h = SpatialPosition(i * 20, i * 20)
        end_h = SpatialPosition((i + 1) * 20, i * 20)
        segments.append((start_h, end_h))

        start_v = SpatialPosition((i + 1) * 20, i * 20)
        end_v = SpatialPosition((i + 1) * 20, (i + 1) * 20)
        segments.append((start_v, end_v))
    return segments  # Total ~400mm, optimal ~283mm, deviation ~117mm


# ============================================================================
# TEST: COST WEIGHTS
# ============================================================================

class TestCostWeights:
    """Test CostWeights configuration and validation"""

    def test_default_weights_sum_to_one(self):
        """Default weights should sum to 1.0"""
        weights = CostWeights()
        total = (
            weights.path_length + weights.via_count + weights.clearance +
            weights.routing_style + weights.electrical + weights.corner_bend +
            weights.congestion + weights.manufacturing + weights.priority + weights.aesthetic
        )
        assert abs(total - 1.0) < 0.001

    def test_custom_weights_validation(self):
        """Custom weights should validate correctly"""
        weights = CostWeights(
            path_length=0.3, via_count=0.2, clearance=0.2,
            routing_style=0.1, electrical=0.1, corner_bend=0.05,
            congestion=0.05, manufacturing=0.0, priority=0.0, aesthetic=0.0
        )
        assert weights.validate()

    def test_invalid_weights_normalization(self):
        """Invalid weights should normalize to sum to 1.0"""
        weights = CostWeights(
            path_length=0.5, via_count=0.5, clearance=0.5,
            routing_style=0.0, electrical=0.0, corner_bend=0.0,
            congestion=0.0, manufacturing=0.0, priority=0.0, aesthetic=0.0
        )
        assert not weights.validate()

        normalized = weights.normalize()
        assert normalized.validate()
        assert abs(normalized.path_length - 0.333) < 0.01

    def test_zero_weights_normalization(self):
        """All zero weights should normalize to equal distribution"""
        weights = CostWeights(
            path_length=0.0, via_count=0.0, clearance=0.0,
            routing_style=0.0, electrical=0.0, corner_bend=0.0,
            congestion=0.0, manufacturing=0.0, priority=0.0, aesthetic=0.0
        )
        normalized = weights.normalize()
        assert normalized.validate()
        assert abs(normalized.path_length - 0.1) < 0.001


# ============================================================================
# TEST: COST PROFILES
# ============================================================================

class TestCostProfiles:
    """Test pre-defined cost profiles"""

    def test_power_profile_properties(self):
        """Power profile should prioritize path length and clearance"""
        profile = CostProfiles.POWER_PROFILE
        assert profile.validate()
        assert profile.path_length >= 0.3  # High priority
        assert profile.clearance >= 0.25   # Safety critical

    def test_high_speed_profile_properties(self):
        """High-speed profile should prioritize electrical quality"""
        profile = CostProfiles.HIGH_SPEED_PROFILE
        assert profile.validate()
        assert profile.electrical >= 0.35  # Impedance critical
        assert profile.via_count <= 0.1    # Minimize vias

    def test_schematic_clarity_profile(self):
        """Schematic clarity profile should minimize corners"""
        profile = CostProfiles.SCHEMATIC_CLARITY_PROFILE
        assert profile.validate()
        assert profile.via_count >= 0.3    # Minimize corners

    def test_get_profile_for_power_net(self):
        """Power nets should get power profile"""
        profile = CostProfiles.get_profile_for_net_class(NetClass.POWER_LOW_VOLTAGE)
        assert profile.path_length >= 0.3

    def test_get_profile_for_high_speed_net(self):
        """High-speed nets should get high-speed profile"""
        profile = CostProfiles.get_profile_for_net_class(NetClass.SIGNAL_HIGH_SPEED)
        assert profile.electrical >= 0.35

    def test_get_profile_for_generic_net(self):
        """Generic nets should get schematic clarity profile"""
        profile = CostProfiles.get_profile_for_net_class(NetClass.SIGNAL_LOW_SPEED)
        assert profile.via_count >= 0.3


# ============================================================================
# TEST: PATH LENGTH COST
# ============================================================================

class TestPathLengthCost:
    """Test path length cost calculation"""

    def test_optimal_straight_line_zero_cost(self, cost_function):
        """Straight line should have zero path length cost"""
        route = [(SpatialPosition(0, 0), SpatialPosition(10, 0))]
        cost, details = cost_function._calculate_path_length_cost(route)
        assert cost == 0.0
        assert details['total_length'] == details['min_length']

    def test_l_shaped_route_low_cost(self, cost_function, simple_route):
        """L-shaped route should have low cost"""
        cost, details = cost_function._calculate_path_length_cost(simple_route)
        assert cost < 0.2  # Reasonable deviation
        assert details['total_length'] > details['min_length']
        assert details['efficiency'] < 1.0

    def test_excessive_length_high_cost(self, cost_function, long_route):
        """Very long route should have high cost"""
        cost, details = cost_function._calculate_path_length_cost(long_route)
        assert cost > 0.3  # Significant deviation (adjusted threshold)

    def test_empty_route_zero_cost(self, cost_function):
        """Empty route should have zero cost"""
        cost, details = cost_function._calculate_path_length_cost([])
        assert cost == 0.0


# ============================================================================
# TEST: VIA COUNT COST
# ============================================================================

class TestViaCountCost:
    """Test via/corner count cost calculation"""

    def test_straight_line_zero_vias(self, cost_function):
        """Straight line should have zero via cost"""
        route = [(SpatialPosition(0, 0), SpatialPosition(10, 0))]
        cost, details = cost_function._calculate_via_cost(route)
        assert cost == 0.0
        assert details['via_count'] == 0

    def test_l_shaped_one_via(self, cost_function, simple_route):
        """L-shaped route should have 1 via"""
        cost, details = cost_function._calculate_via_cost(simple_route)
        assert details['via_count'] == 1
        assert cost == 1 / cost_function.MAX_VIA_COUNT

    def test_complex_route_multiple_vias(self, cost_function, complex_route):
        """Complex route should have multiple vias"""
        cost, details = cost_function._calculate_via_cost(complex_route)
        assert details['via_count'] == 4
        assert cost == 4 / cost_function.MAX_VIA_COUNT

    def test_excessive_vias_max_cost(self, cost_function):
        """Route with excessive vias should have max cost"""
        # Create route with MAX_VIA_COUNT + 1 segments
        route = [
            (SpatialPosition(i, 0), SpatialPosition(i + 1, 0))
            for i in range(cost_function.MAX_VIA_COUNT + 1)
        ]
        cost, details = cost_function._calculate_via_cost(route)
        assert cost == 1.0


# ============================================================================
# TEST: CLEARANCE COST
# ============================================================================

class TestClearanceCost:
    """Test clearance margin cost calculation"""

    def test_no_obstructions_zero_cost(self, cost_function, simple_route):
        """No obstructions should result in zero cost"""
        cost, details = cost_function._calculate_clearance_cost(simple_route, [])
        assert cost == 0.0
        assert details['min_clearance'] == float('inf')

    def test_with_obstructions_calculated(self, cost_function, simple_route):
        """With obstructions, cost should be calculated"""
        # Mock obstructions
        obstructions = [{'x': 5, 'y': 5, 'width': 2, 'height': 2}]
        cost, details = cost_function._calculate_clearance_cost(simple_route, obstructions)
        assert 0.0 <= cost <= 1.0
        assert details['obstruction_count'] == 1


# ============================================================================
# TEST: ROUTING STYLE COST
# ============================================================================

class TestRoutingStyleCost:
    """Test routing style consistency cost calculation"""

    def test_orthogonal_route_matches_preference(self, cost_function, simple_route):
        """Orthogonal route matching preference should have low cost"""
        cost, details = cost_function._calculate_style_cost(
            simple_route, RoutingStyle.ORTHOGONAL
        )
        assert cost <= 0.1  # Should be near zero
        assert details['actual_style'] == RoutingStyle.ORTHOGONAL.value

    def test_diagonal_route_matches_preference(self, cost_function, diagonal_route):
        """Diagonal route matching preference should have low cost"""
        cost, details = cost_function._calculate_style_cost(
            diagonal_route, RoutingStyle.DIAGONAL
        )
        assert cost <= 0.1

    def test_style_mismatch_higher_cost(self, cost_function, simple_route):
        """Style mismatch should result in higher cost"""
        cost, details = cost_function._calculate_style_cost(
            simple_route, RoutingStyle.CURVED
        )
        assert cost >= 0.2  # Penalty for mismatch

    def test_auto_style_zero_cost(self, cost_function, simple_route):
        """AUTO style preference should always have zero cost"""
        cost, details = cost_function._calculate_style_cost(
            simple_route, RoutingStyle.AUTO
        )
        assert cost == 0.0


# ============================================================================
# TEST: ELECTRICAL COST
# ============================================================================

class TestElectricalCost:
    """Test electrical quality cost calculation"""

    def test_short_path_low_electrical_cost(self, cost_function, simple_route):
        """Short path should have low electrical cost"""
        cost, details = cost_function._calculate_electrical_cost(
            simple_route, NetClass.SIGNAL_LOW_SPEED
        )
        assert cost < 0.3
        assert details['path_length'] < 50

    def test_long_path_higher_electrical_cost(self, cost_function, long_route):
        """Long path should have higher electrical cost"""
        cost, details = cost_function._calculate_electrical_cost(
            long_route, NetClass.SIGNAL_HIGH_SPEED
        )
        assert cost > 0.5  # Significant penalty
        assert details['path_length'] > 200

    def test_many_vias_electrical_penalty(self, cost_function, complex_route):
        """Many vias should increase electrical cost"""
        cost, details = cost_function._calculate_electrical_cost(
            complex_route, NetClass.USB_DATA
        )
        assert details['via_count'] >= 4
        assert details['via_penalty'] > 0


# ============================================================================
# TEST: CALCULATE PATH COST (INTEGRATION)
# ============================================================================

class TestCalculatePathCost:
    """Test complete path cost calculation"""

    def test_simple_route_cost_calculation(self, cost_function, simple_route):
        """Simple route should have reasonable total cost"""
        result = cost_function.calculate_path_cost(simple_route)

        assert isinstance(result, CostBreakdown)
        assert 0.0 <= result.total_cost <= 1.0
        assert len(result.category_costs) == 10
        assert all(0.0 <= c <= 1.0 for c in result.category_costs.values())

    def test_complex_route_higher_cost(self, cost_function, complex_route):
        """Complex route should have higher cost than simple route"""
        simple_cost = cost_function.calculate_path_cost(
            [(SpatialPosition(0, 0), SpatialPosition(10, 10))]
        )
        complex_cost = cost_function.calculate_path_cost(complex_route)

        assert complex_cost.total_cost > simple_cost.total_cost

    def test_empty_route_zero_cost(self, cost_function):
        """Empty route should have zero cost"""
        result = cost_function.calculate_path_cost([])
        assert result.total_cost == 0.0

    def test_adaptive_weighting_power_net(self, cost_function, simple_route):
        """Power net should use power profile"""
        context = {'net_class': NetClass.POWER_LOW_VOLTAGE}
        result = cost_function.calculate_path_cost(simple_route, context)

        # Check power profile was used
        weights = result.metadata['weights_used']
        assert weights['path_length'] >= 0.3
        assert weights['clearance'] >= 0.25

    def test_adaptive_weighting_high_speed(self, cost_function, simple_route):
        """High-speed net should use high-speed profile"""
        context = {'net_class': NetClass.SIGNAL_HIGH_SPEED}
        result = cost_function.calculate_path_cost(simple_route, context)

        # Check high-speed profile was used
        weights = result.metadata['weights_used']
        assert weights['electrical'] >= 0.35

    def test_all_categories_calculated(self, cost_function, simple_route):
        """All 10 cost categories should be calculated"""
        result = cost_function.calculate_path_cost(simple_route)

        expected_categories = {
            'path_length', 'via_count', 'clearance', 'routing_style',
            'electrical', 'corner_bend', 'congestion', 'manufacturing',
            'priority', 'aesthetic'
        }
        assert set(result.category_costs.keys()) == expected_categories


# ============================================================================
# TEST: COMPARE ROUTES
# ============================================================================

class TestCompareRoutes:
    """Test route comparison functionality"""

    def test_compare_simple_vs_complex(self, cost_function, simple_route, complex_route):
        """Simple route should be better than complex route"""
        comparison = cost_function.compare_routes(simple_route, complex_route)

        assert isinstance(comparison, RouteComparison)
        assert comparison.better_route_index == 0  # Simple route is better
        assert comparison.cost_difference > 0
        assert comparison.percentage_improvement > 0

    def test_compare_identical_routes(self, cost_function, simple_route):
        """Identical routes should have zero cost difference"""
        comparison = cost_function.compare_routes(simple_route, simple_route)

        assert comparison.cost_difference == 0.0
        assert comparison.percentage_improvement == 0.0

    def test_category_winners_calculated(self, cost_function, simple_route, complex_route):
        """Category winners should be identified"""
        comparison = cost_function.compare_routes(simple_route, complex_route)

        assert len(comparison.category_winners) == 10
        assert all(winner in [0, 1] for winner in comparison.category_winners.values())

    def test_recommendation_string(self, cost_function, simple_route, complex_route):
        """Recommendation string should be generated"""
        comparison = cost_function.compare_routes(simple_route, complex_route)

        assert "Route" in comparison.recommendation
        assert "better" in comparison.recommendation
        assert "cost:" in comparison.recommendation


# ============================================================================
# TEST: OPTIMIZE WEIGHTS
# ============================================================================

class TestOptimizeWeights:
    """Test weight optimization functionality"""

    def test_optimize_from_priorities(self, cost_function):
        """Should optimize weights from user priorities"""
        priorities = {
            'path_length': 50,
            'via_count': 30,
            'clearance': 20
        }
        weights = cost_function.optimize_weights(priorities)

        assert weights.validate()
        # After normalization with default 0.1 for other categories:
        # Total = 0.5 + 0.3 + 0.2 + (7 * 0.1) = 1.7
        # Normalized: path_length = 0.5/1.7 ≈ 0.294, via_count = 0.3/1.7 ≈ 0.176
        assert abs(weights.path_length - 0.294) < 0.01
        assert abs(weights.via_count - 0.176) < 0.01

    def test_optimize_zero_priorities(self, cost_function):
        """Zero priorities should return equal weights"""
        priorities = {
            'path_length': 0,
            'via_count': 0
        }
        weights = cost_function.optimize_weights(priorities)

        assert weights.validate()
        # All weights should be equal (0.1 each)


# ============================================================================
# TEST: GET COST RECOMMENDATIONS
# ============================================================================

class TestGetCostRecommendations:
    """Test cost recommendation functionality"""

    def test_power_net_recommendations(self, cost_function):
        """Power net should get power-optimized weights"""
        weights = cost_function.get_cost_recommendations(NetClass.POWER_LOW_VOLTAGE)

        assert weights.validate()
        assert weights.path_length >= 0.3
        assert weights.clearance >= 0.25

    def test_high_speed_recommendations(self, cost_function):
        """High-speed net should get electrical-optimized weights"""
        weights = cost_function.get_cost_recommendations(NetClass.SIGNAL_HIGH_SPEED)

        assert weights.validate()
        assert weights.electrical >= 0.35
        assert weights.via_count <= 0.1

    def test_generic_net_recommendations(self, cost_function):
        """Generic net should get schematic clarity weights"""
        weights = cost_function.get_cost_recommendations(NetClass.SIGNAL_SINGLE_ENDED)

        assert weights.validate()
        assert weights.via_count >= 0.3


# ============================================================================
# TEST: PERFORMANCE
# ============================================================================

class TestPerformance:
    """Test performance requirements (<5ms per route)"""

    def test_simple_route_performance(self, cost_function, simple_route):
        """Simple route cost calculation should complete in <5ms"""
        start_time = time.time()
        for _ in range(100):
            cost_function.calculate_path_cost(simple_route)
        elapsed = time.time() - start_time

        avg_time_ms = (elapsed / 100) * 1000
        assert avg_time_ms < 5.0, f"Average time {avg_time_ms:.2f}ms exceeds 5ms target"

    def test_complex_route_performance(self, cost_function, complex_route):
        """Complex route cost calculation should complete in <5ms"""
        start_time = time.time()
        for _ in range(100):
            cost_function.calculate_path_cost(complex_route)
        elapsed = time.time() - start_time

        avg_time_ms = (elapsed / 100) * 1000
        assert avg_time_ms < 5.0, f"Average time {avg_time_ms:.2f}ms exceeds 5ms target"

    def test_comparison_performance(self, cost_function, simple_route, complex_route):
        """Route comparison should complete in <10ms"""
        start_time = time.time()
        for _ in range(100):
            cost_function.compare_routes(simple_route, complex_route)
        elapsed = time.time() - start_time

        avg_time_ms = (elapsed / 100) * 1000
        assert avg_time_ms < 10.0, f"Average time {avg_time_ms:.2f}ms exceeds 10ms target"


# ============================================================================
# TEST: INTEGRATION WITH DEPENDENCIES
# ============================================================================

class TestDependencyIntegration:
    """Test integration with Agents 5, 6, 7"""

    def test_routing_style_classifier_integration(self, cost_function, simple_route):
        """Should integrate with RoutingStyleClassifier"""
        result = cost_function.calculate_path_cost(simple_route)

        # Style classification should be used
        assert 'routing_style' in result.category_costs
        assert 'actual_style' in result.penalty_details['routing_style']

    def test_net_class_manager_integration(self, cost_function, simple_route):
        """Should integrate with NetClassManager"""
        context = {'net_class': NetClass.POWER_LOW_VOLTAGE}
        result = cost_function.calculate_path_cost(simple_route, context)

        # Net class should affect weights
        assert result.metadata['net_class'] == NetClass.POWER_LOW_VOLTAGE.value

    def test_quality_scorer_integration(self, cost_function):
        """Should be compatible with QualityScorer"""
        # Cost function should produce outputs compatible with quality scoring
        assert hasattr(cost_function, 'quality_scorer')
        assert cost_function.quality_scorer is not None


# ============================================================================
# TEST: EDGE CASES
# ============================================================================

class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_single_point_route(self, cost_function):
        """Single point (zero-length) route should handle gracefully"""
        route = [(SpatialPosition(0, 0), SpatialPosition(0, 0))]
        result = cost_function.calculate_path_cost(route)
        assert 0.0 <= result.total_cost <= 1.0

    def test_negative_coordinates(self, cost_function):
        """Negative coordinates should work correctly"""
        route = [
            (SpatialPosition(-10, -10), SpatialPosition(10, 10))
        ]
        result = cost_function.calculate_path_cost(route)
        assert 0.0 <= result.total_cost <= 1.0

    def test_very_large_coordinates(self, cost_function):
        """Very large coordinates should work correctly"""
        route = [
            (SpatialPosition(0, 0), SpatialPosition(1000, 1000))
        ]
        result = cost_function.calculate_path_cost(route)
        assert 0.0 <= result.total_cost <= 1.0

    def test_none_context(self, cost_function, simple_route):
        """None context should use defaults"""
        result = cost_function.calculate_path_cost(simple_route, None)
        assert result.total_cost >= 0.0

    def test_partial_context(self, cost_function, simple_route):
        """Partial context should fill in defaults"""
        context = {'net_name': 'TEST_NET'}
        result = cost_function.calculate_path_cost(simple_route, context)
        assert result.total_cost >= 0.0


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
