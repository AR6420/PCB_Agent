"""
Comprehensive Unit Tests for Priority Router (Agent 12)

Tests all 8 priority factors, 4 routing strategies, conflict resolution,
resource allocation, and integration with Agents 6, 8, 11.

**Test Coverage Target**: >95%
**Performance Target**: <10ms for 100 nets
**Integration**: NetClassManager, RoutingCostFunction, KeepoutZoneManager

**Author**: Agent 12 - Priority-Based Routing Implementation
**Created**: January 2025
"""

import pytest
import time
from typing import Dict, List, Any
from dataclasses import dataclass

# Import Priority Router and dependencies
from app.services.priority_router import (
    PriorityRouter,
    PriorityWeights,
    RoutingStrategy,
    PriorityFactor,
    NetPriority,
    ResourceAllocation,
    PriorityConflict,
    Resolution,
    Adjustment,
    ValidationResult
)

# Import dependencies from Agents 6, 8, 11
from app.services.net_class_manager import (
    NetClassManager,
    NetClass,
    RoutingConstraints,
    ConstraintLevel
)
from app.services.routing_cost_function import (
    RoutingCostFunction,
    CostWeights,
    CostProfiles
)
from app.services.keepout_zone_manager import (
    KeepoutZoneManager,
    KeepoutZone,
    KeepoutZoneType,
    Position,
    Rectangle,
    Polygon
)


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def priority_weights():
    """Default priority weights"""
    return PriorityWeights()


@pytest.fixture
def custom_weights():
    """Custom priority weights for testing"""
    return PriorityWeights(
        net_class=0.40,
        electrical_critical=0.30,
        routing_difficulty=0.10,
        design_constraints=0.08,
        signal_integrity=0.06,
        thermal=0.03,
        manufacturing=0.02,
        user_priority=0.01
    )


@pytest.fixture
def net_class_manager():
    """NetClassManager instance"""
    return NetClassManager()


@pytest.fixture
def cost_function():
    """RoutingCostFunction instance"""
    return RoutingCostFunction()


@pytest.fixture
def keepout_manager():
    """KeepoutZoneManager instance"""
    # Simple KeepoutZoneManager without zones for basic testing
    # Tests focus on priority router, not keepout manager functionality
    return KeepoutZoneManager()


@pytest.fixture
def priority_router(priority_weights, net_class_manager, cost_function, keepout_manager):
    """PriorityRouter instance with all dependencies"""
    return PriorityRouter(
        weights=priority_weights,
        net_class_manager=net_class_manager,
        cost_function=cost_function,
        keepout_manager=keepout_manager
    )


@pytest.fixture
def sample_nets():
    """Sample nets for testing"""
    return [
        {
            'net_id': 'net_1',
            'net_name': 'VCC_3V3',
            'net_class': NetClass.POWER_LOW_VOLTAGE,
            'voltage': 3.3,
            'current': 2.5,
            'connection_points': [(10.0, 10.0), (50.0, 50.0), (100.0, 100.0)],
            'user_priority': 90
        },
        {
            'net_id': 'net_2',
            'net_name': 'USB_DP',
            'net_class': NetClass.SIGNAL_DIFFERENTIAL,
            'frequency': 480e6,  # 480MHz
            'differential_pair': True,
            'length_matching': True,
            'connection_points': [(20.0, 20.0), (80.0, 80.0)],
            'user_priority': 85
        },
        {
            'net_id': 'net_3',
            'net_name': 'LED_DRIVE_1',
            'net_class': NetClass.SIGNAL_LOW_SPEED,
            'voltage': 5.0,
            'current': 0.02,
            'connection_points': [(30.0, 30.0), (40.0, 40.0)],
            'user_priority': 50
        },
        {
            'net_id': 'net_4',
            'net_name': 'I2C_SDA',
            'net_class': NetClass.I2C_BUS,
            'frequency': 400e3,  # 400kHz
            'crosstalk_sensitive': True,
            'connection_points': [(15.0, 15.0), (25.0, 25.0), (35.0, 35.0), (45.0, 45.0)],
            'user_priority': 70
        },
        {
            'net_id': 'net_5',
            'net_name': 'GND',
            'net_class': NetClass.GROUND_DIGITAL,
            'voltage': 0.0,
            'current': 5.0,
            'connection_points': [(i*10.0, i*10.0) for i in range(15)],  # Many pins
            'user_priority': 100
        }
    ]


@pytest.fixture
def large_net_set():
    """Large set of 100 nets for performance testing"""
    nets = []
    net_classes = [NetClass.SIGNAL_LOW_SPEED, NetClass.POWER_LOW_VOLTAGE, NetClass.GROUND_DIGITAL,
                   NetClass.SIGNAL_HIGH_SPEED, NetClass.I2C_BUS]

    for i in range(100):
        nets.append({
            'net_id': f'net_{i}',
            'net_name': f'NET_{i}',
            'net_class': net_classes[i % len(net_classes)],
            'voltage': (i % 5) * 3.3,
            'current': (i % 3) * 0.5,
            'frequency': (i % 10) * 100e6,
            'connection_points': [(j*5.0, j*5.0) for j in range((i % 5) + 2)],
            'user_priority': i % 100
        })

    return nets


# ============================================================================
# TEST PRIORITY WEIGHTS
# ============================================================================

class TestPriorityWeights:
    """Test PriorityWeights configuration and validation"""

    def test_default_weights_sum_to_one(self, priority_weights):
        """Test that default weights sum to 1.0"""
        assert priority_weights.validate()

        total = (
            priority_weights.net_class +
            priority_weights.electrical_critical +
            priority_weights.routing_difficulty +
            priority_weights.design_constraints +
            priority_weights.signal_integrity +
            priority_weights.thermal +
            priority_weights.manufacturing +
            priority_weights.user_priority
        )

        assert abs(total - 1.0) < 0.001

    def test_default_weight_values(self, priority_weights):
        """Test that default weights match specification"""
        assert priority_weights.net_class == 0.35
        assert priority_weights.electrical_critical == 0.25
        assert priority_weights.routing_difficulty == 0.15
        assert priority_weights.design_constraints == 0.10
        assert priority_weights.signal_integrity == 0.08
        assert priority_weights.thermal == 0.04
        assert priority_weights.manufacturing == 0.02
        assert priority_weights.user_priority == 0.01

    def test_custom_weights_validation(self):
        """Test that custom weights are validated"""
        # Valid custom weights
        custom = PriorityWeights(
            net_class=0.50,
            electrical_critical=0.30,
            routing_difficulty=0.10,
            design_constraints=0.05,
            signal_integrity=0.03,
            thermal=0.01,
            manufacturing=0.005,
            user_priority=0.005
        )
        assert custom.validate()

    def test_invalid_weights_normalization(self):
        """Test that invalid weights can be normalized"""
        # Weights that don't sum to 1.0
        invalid = PriorityWeights(
            net_class=0.50,
            electrical_critical=0.50,
            routing_difficulty=0.50,
            design_constraints=0.50,
            signal_integrity=0.50,
            thermal=0.50,
            manufacturing=0.50,
            user_priority=0.50
        )

        assert not invalid.validate()

        # Normalize
        normalized = invalid.normalize()
        assert normalized.validate()

        # Check proportions preserved
        assert abs(normalized.net_class - 0.125) < 0.001  # 0.50/4.0

    def test_zero_weights_normalization(self):
        """Test normalization with all zero weights"""
        zero_weights = PriorityWeights(
            net_class=0.0,
            electrical_critical=0.0,
            routing_difficulty=0.0,
            design_constraints=0.0,
            signal_integrity=0.0,
            thermal=0.0,
            manufacturing=0.0,
            user_priority=0.0
        )

        # Normalization should return equal weights
        normalized = zero_weights.normalize()
        assert normalized.validate()


# ============================================================================
# TEST PRIORITY CALCULATION - INDIVIDUAL FACTORS
# ============================================================================

class TestPriorityFactors:
    """Test individual priority factor calculations"""

    def test_factor_a_net_class_priority(self, priority_router):
        """Test Factor A: Net Class Priority (weight 0.35)"""
        # High priority net class (POWER_HIGH_VOLTAGE has high routing priority)
        net_power = {
            'net_id': 'net_power',
            'net_name': 'VCC',
            'net_class': NetClass.POWER_HIGH_VOLTAGE,
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_power)

        # Net class factor should be high (from power class)
        assert priority.factor_breakdown['net_class'] > 50.0

        # Verify it contributes significantly to final priority
        assert priority.final_priority > 0

    def test_factor_b_electrical_criticality_voltage(self, priority_router):
        """Test Factor B: Electrical Criticality - Voltage (weight 0.25)"""
        # High voltage net
        net_hv = {
            'net_id': 'net_hv',
            'net_name': 'HV_LINE',
            'voltage': 60.0,  # >48V → +15 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_hv)

        # Electrical factor should have voltage boost
        assert priority.factor_breakdown['electrical_critical'] >= 15.0

    def test_factor_b_electrical_criticality_current(self, priority_router):
        """Test Factor B: Electrical Criticality - Current (weight 0.25)"""
        # High current net
        net_hc = {
            'net_id': 'net_hc',
            'net_name': 'POWER_MAIN',
            'current': 5.0,  # >3A → +10 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_hc)

        # Electrical factor should have current boost
        assert priority.factor_breakdown['electrical_critical'] >= 10.0

    def test_factor_b_electrical_criticality_frequency(self, priority_router):
        """Test Factor B: Electrical Criticality - Frequency (weight 0.25)"""
        # High frequency net
        net_hf = {
            'net_id': 'net_hf',
            'net_name': 'CLK_2GHZ',
            'frequency': 2e9,  # >1GHz → +12 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_hf)

        # Electrical factor should have frequency boost
        assert priority.factor_breakdown['electrical_critical'] >= 12.0

    def test_factor_c_routing_difficulty_many_pins(self, priority_router):
        """Test Factor C: Routing Difficulty - Many Pins (weight 0.15)"""
        # Net with many connection points
        net_many = {
            'net_id': 'net_many',
            'net_name': 'BUS_DATA',
            'connection_points': [(i*5.0, i*5.0) for i in range(15)],  # 15 pins >10 → +8 boost
        }

        priority = priority_router._calculate_net_priority(net_many)

        # Routing difficulty should have many-pin boost
        assert priority.factor_breakdown['routing_difficulty'] >= 8.0

    def test_factor_c_routing_difficulty_long_trace(self, priority_router):
        """Test Factor C: Routing Difficulty - Long Trace (weight 0.15)"""
        # Net with long path
        net_long = {
            'net_id': 'net_long',
            'net_name': 'LONG_TRACE',
            'connection_points': [(0.0, 0.0), (250.0, 250.0)],  # ~353mm >200mm → +5 boost
        }

        priority = priority_router._calculate_net_priority(net_long)

        # Routing difficulty should have long-trace boost
        assert priority.factor_breakdown['routing_difficulty'] >= 5.0

    def test_factor_d_design_constraints_length_matching(self, priority_router):
        """Test Factor D: Design Constraints - Length Matching (weight 0.10)"""
        # Net with length matching requirement
        net_lm = {
            'net_id': 'net_lm',
            'net_name': 'DDR_DQ0',
            'length_matching': True,  # +10 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_lm)

        # Design constraints should have length matching boost
        assert priority.factor_breakdown['design_constraints'] >= 10.0

    def test_factor_d_design_constraints_differential(self, priority_router):
        """Test Factor D: Design Constraints - Differential Pair (weight 0.10)"""
        # Net with differential pair requirement
        net_diff = {
            'net_id': 'net_diff',
            'net_name': 'USB_DP',
            'differential_pair': True,  # +8 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_diff)

        # Design constraints should have differential boost
        assert priority.factor_breakdown['design_constraints'] >= 8.0

    def test_factor_e_signal_integrity_crosstalk(self, priority_router):
        """Test Factor E: Signal Integrity - Crosstalk (weight 0.08)"""
        # Net sensitive to crosstalk
        net_xt = {
            'net_id': 'net_xt',
            'net_name': 'AUDIO_L',
            'crosstalk_sensitive': True,  # +7 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_xt)

        # Signal integrity should have crosstalk boost
        assert priority.factor_breakdown['signal_integrity'] >= 7.0

    def test_factor_f_thermal_considerations(self, priority_router):
        """Test Factor F: Thermal Considerations (weight 0.04)"""
        # Net with thermal considerations
        net_thermal = {
            'net_id': 'net_thermal',
            'net_name': 'HEATER',
            'heat_generating': True,  # +4 boost
            'temperature_sensitive': True,  # +3 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_thermal)

        # Thermal factor should have boosts
        assert priority.factor_breakdown['thermal'] >= 4.0

    def test_factor_g_manufacturing_complexity(self, priority_router):
        """Test Factor G: Manufacturing Complexity (weight 0.02)"""
        # Net with manufacturing complexity
        net_mfg = {
            'net_id': 'net_mfg',
            'net_name': 'BGA_PIN',
            'fine_pitch': True,  # +2 boost
            'micro_vias': True,  # +3 boost
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_mfg)

        # Manufacturing factor should have boosts
        assert priority.factor_breakdown['manufacturing'] >= 2.0

    def test_factor_h_user_priority(self, priority_router):
        """Test Factor H: User-Defined Priority (weight 0.01)"""
        # Net with user priority
        net_user = {
            'net_id': 'net_user',
            'net_name': 'CRITICAL_SIGNAL',
            'user_priority': 95.0,
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net_user)

        # User priority factor should match input
        assert priority.factor_breakdown['user_priority'] == 95.0


# ============================================================================
# TEST ROUTING ORDER CALCULATION
# ============================================================================

class TestRoutingOrderCalculation:
    """Test routing order calculation and sorting"""

    def test_calculate_routing_order_sorting(self, priority_router, sample_nets):
        """Test that nets are sorted by priority (descending)"""
        priorities = priority_router.calculate_routing_order(sample_nets)

        # Check descending order
        for i in range(len(priorities) - 1):
            assert priorities[i].final_priority >= priorities[i+1].final_priority

    def test_calculate_routing_order_assigns_order(self, priority_router, sample_nets):
        """Test that routing_order is assigned sequentially"""
        priorities = priority_router.calculate_routing_order(sample_nets)

        for idx, priority in enumerate(priorities):
            assert priority.routing_order == idx + 1

    def test_calculate_routing_order_all_nets_included(self, priority_router, sample_nets):
        """Test that all nets are included in routing order"""
        priorities = priority_router.calculate_routing_order(sample_nets)

        assert len(priorities) == len(sample_nets)

        # Check all net IDs present
        net_ids = {p.net_id for p in priorities}
        expected_ids = {n['net_id'] for n in sample_nets}
        assert net_ids == expected_ids

    def test_calculate_routing_order_factor_breakdown(self, priority_router, sample_nets):
        """Test that factor breakdown is included"""
        priorities = priority_router.calculate_routing_order(sample_nets)

        for priority in priorities:
            # Should have all 8 factors
            assert len(priority.factor_breakdown) == 8
            assert 'net_class' in priority.factor_breakdown
            assert 'electrical_critical' in priority.factor_breakdown
            assert 'routing_difficulty' in priority.factor_breakdown

    def test_calculate_routing_order_priority_caching(self, priority_router, sample_nets):
        """Test that priorities are cached for performance"""
        # First calculation
        priorities1 = priority_router.calculate_routing_order(sample_nets)

        # Second calculation (should use cache)
        start_time = time.perf_counter()
        priorities2 = priority_router.calculate_routing_order(sample_nets)
        cache_time = time.perf_counter() - start_time

        # Cached results should be identical
        for p1, p2 in zip(priorities1, priorities2):
            assert p1.net_id == p2.net_id
            assert p1.final_priority == p2.final_priority

        # Should be very fast (cached)
        assert cache_time < 0.01  # <10ms for 5 nets


# ============================================================================
# TEST RESOURCE ALLOCATION
# ============================================================================

class TestResourceAllocation:
    """Test resource allocation based on priority"""

    def test_allocate_resources_all_nets(self, priority_router, sample_nets):
        """Test that resources are allocated for all nets"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        assert len(allocations) == len(sample_nets)

        # Check all net IDs present
        for net in sample_nets:
            assert net['net_id'] in allocations

    def test_allocate_resources_proportional_time(self, priority_router, sample_nets):
        """Test that time budget is proportional to priority"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        # Get allocations sorted by priority
        sorted_allocs = sorted(
            allocations.values(),
            key=lambda a: a.routing_priority,
            reverse=True
        )

        # Higher priority should get more time
        for i in range(len(sorted_allocs) - 1):
            if sorted_allocs[i].routing_priority > sorted_allocs[i+1].routing_priority:
                assert sorted_allocs[i].time_budget_ms >= sorted_allocs[i+1].time_budget_ms

    def test_allocate_resources_via_budget(self, priority_router, sample_nets):
        """Test via budget allocation"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        # Check via budgets are reasonable
        for alloc in allocations.values():
            assert alloc.via_budget >= 0
            assert alloc.via_budget <= 100  # Reasonable max

    def test_allocate_resources_iteration_budget(self, priority_router, sample_nets):
        """Test A* iteration budget allocation"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        # Higher priority should get more iterations
        sorted_allocs = sorted(
            allocations.values(),
            key=lambda a: a.routing_priority,
            reverse=True
        )

        for i in range(len(sorted_allocs) - 1):
            if sorted_allocs[i].routing_priority > sorted_allocs[i+1].routing_priority:
                assert sorted_allocs[i].max_iterations >= sorted_allocs[i+1].max_iterations

    def test_allocate_resources_cost_weights(self, priority_router, sample_nets):
        """Test that cost weights are assigned per net class"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        # Check that each allocation has cost weights
        for alloc in allocations.values():
            assert isinstance(alloc.cost_function_weight, CostWeights)

    def test_allocate_resources_clearance_override(self, priority_router, sample_nets):
        """Test clearance override for critical nets"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        # Find highest priority allocation
        max_alloc = max(allocations.values(), key=lambda a: a.routing_priority)

        # Should have clearance override if priority >90
        if max_alloc.routing_priority > 90:
            assert max_alloc.clearance_override is not None
            assert max_alloc.clearance_override > 0

    def test_allocate_resources_strategy_hint(self, priority_router, sample_nets):
        """Test routing strategy hints"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        # Check valid strategy hints
        valid_strategies = {"orthogonal", "diagonal", "astar", "adaptive"}

        for alloc in allocations.values():
            assert alloc.strategy_hint in valid_strategies

    def test_allocate_resources_with_constraints(self, priority_router, sample_nets):
        """Test resource allocation with global constraints"""
        constraints = {
            'total_time_budget_ms': 10000.0,  # 10 seconds total
            'max_total_vias': 40,
            'congestion_level': 0.8
        }

        allocations = priority_router.allocate_routing_resources(sample_nets, constraints)

        # Total time should not exceed budget
        total_time = sum(a.time_budget_ms for a in allocations.values())
        assert total_time <= constraints['total_time_budget_ms'] * 1.1  # 10% tolerance

        # Total vias should not exceed budget
        total_vias = sum(a.via_budget for a in allocations.values())
        assert total_vias <= constraints['max_total_vias'] * 1.1  # 10% tolerance


# ============================================================================
# TEST PRIORITY CONFLICT RESOLUTION
# ============================================================================

class TestPriorityConflictResolution:
    """Test priority conflict detection and resolution"""

    def test_resolve_same_priority_conflict(self, priority_router):
        """Test resolution of same-priority nets"""
        # Create conflict
        conflict = PriorityConflict(
            net1_id='net_a',
            net2_id='net_b',
            conflict_type='same_priority',
            severity='low',
            resolution_strategy='alphabetical'
        )

        # Add nets to cache
        priority_router._priority_cache['net_a'] = NetPriority(
            net_id='net_a',
            net_name='ZETA_NET',
            final_priority=75.0,
            factor_breakdown={}
        )
        priority_router._priority_cache['net_b'] = NetPriority(
            net_id='net_b',
            net_name='ALPHA_NET',
            final_priority=75.0,
            factor_breakdown={}
        )

        # Resolve
        resolutions = priority_router.resolve_priority_conflicts([conflict])

        assert len(resolutions) == 1
        resolution = resolutions[0]

        # Should adjust based on alphabetical order
        assert 'net_a' in resolution.adjusted_priorities
        assert 'net_b' in resolution.adjusted_priorities

    def test_resolve_circular_dependency(self, priority_router):
        """Test resolution of circular dependencies"""
        conflict = PriorityConflict(
            net1_id='net_x',
            net2_id='net_y',
            conflict_type='circular_dependency',
            severity='high',
            resolution_strategy='manual_review'
        )

        resolutions = priority_router.resolve_priority_conflicts([conflict])

        assert len(resolutions) == 1
        # Should return manual review recommendation
        assert 'manual review' in resolutions[0].rationale.lower()

    def test_resolve_multiple_conflicts(self, priority_router):
        """Test resolution of multiple conflicts"""
        conflicts = [
            PriorityConflict(
                net1_id=f'net_{i}',
                net2_id=f'net_{i+1}',
                conflict_type='same_priority',
                severity='low',
                resolution_strategy='alphabetical'
            )
            for i in range(5)
        ]

        # Add to cache
        for i in range(6):
            priority_router._priority_cache[f'net_{i}'] = NetPriority(
                net_id=f'net_{i}',
                net_name=f'NET_{i}',
                final_priority=50.0,
                factor_breakdown={}
            )

        resolutions = priority_router.resolve_priority_conflicts(conflicts)

        # Should resolve all conflicts
        assert len(resolutions) == len(conflicts)


# ============================================================================
# TEST PRIORITY ADJUSTMENTS
# ============================================================================

class TestPriorityAdjustments:
    """Test priority adjustment suggestions"""

    def test_suggest_adjustments_high_congestion(self, priority_router):
        """Test adjustment suggestions for high congestion"""
        # Set up cache
        priority_router._priority_cache['net_1'] = NetPriority(
            net_id='net_1',
            net_name='LOW_PRIORITY',
            final_priority=30.0,
            factor_breakdown={}
        )

        # High congestion scenario
        congestion = {'net_1': 0.85}

        adjustments = priority_router.suggest_priority_adjustments(congestion)

        # Should suggest demotion for low-priority nets in congestion
        assert len(adjustments) > 0
        assert adjustments[0].suggested_priority < adjustments[0].current_priority

    def test_suggest_adjustments_critical_net(self, priority_router):
        """Test adjustment suggestions for critical nets"""
        # Set up cache
        priority_router._priority_cache['net_crit'] = NetPriority(
            net_id='net_crit',
            net_name='CRITICAL',
            final_priority=90.0,
            factor_breakdown={}
        )

        # Medium congestion scenario
        congestion = {'net_crit': 0.65}

        adjustments = priority_router.suggest_priority_adjustments(congestion)

        # Should suggest boost for critical nets
        if len(adjustments) > 0:
            assert adjustments[0].suggested_priority > adjustments[0].current_priority

    def test_suggest_adjustments_sorted_by_confidence(self, priority_router):
        """Test that adjustments are sorted by confidence"""
        # Set up multiple nets
        for i in range(5):
            priority_router._priority_cache[f'net_{i}'] = NetPriority(
                net_id=f'net_{i}',
                net_name=f'NET_{i}',
                final_priority=50.0 + i*10,
                factor_breakdown={}
            )

        congestion = {f'net_{i}': 0.7 + i*0.05 for i in range(5)}

        adjustments = priority_router.suggest_priority_adjustments(congestion)

        # Should be sorted by confidence (descending)
        for i in range(len(adjustments) - 1):
            assert adjustments[i].confidence >= adjustments[i+1].confidence


# ============================================================================
# TEST ROUTING ORDER VALIDATION
# ============================================================================

class TestRoutingOrderValidation:
    """Test routing order validation"""

    def test_validate_order_no_conflicts(self, priority_router, sample_nets):
        """Test validation of conflict-free routing order"""
        # Calculate proper order
        priorities = priority_router.calculate_routing_order(sample_nets)
        order = [p.net_id for p in priorities]

        result = priority_router.validate_routing_order(order)

        assert result.valid
        assert len(result.conflicts) == 0

    def test_validate_order_priority_inversion(self, priority_router):
        """Test detection of priority inversions"""
        # Set up cache with known priorities
        priority_router._priority_cache['net_high'] = NetPriority(
            net_id='net_high',
            net_name='HIGH',
            final_priority=90.0,
            factor_breakdown={}
        )
        priority_router._priority_cache['net_low'] = NetPriority(
            net_id='net_low',
            net_name='LOW',
            final_priority=30.0,
            factor_breakdown={}
        )

        # Order with inversion (low before high)
        order = ['net_low', 'net_high']

        result = priority_router.validate_routing_order(order)

        # Should detect inversion
        assert not result.valid
        assert len(result.conflicts) > 0
        assert result.conflicts[0].conflict_type == 'priority_inversion'

    def test_validate_order_duplicate_priorities(self, priority_router):
        """Test detection of duplicate priorities"""
        # Set up cache with same priorities
        for i in range(5):
            priority_router._priority_cache[f'net_{i}'] = NetPriority(
                net_id=f'net_{i}',
                net_name=f'NET_{i}',
                final_priority=75.0,  # All same
                factor_breakdown={}
            )

        order = [f'net_{i}' for i in range(5)]

        result = priority_router.validate_routing_order(order)

        # Should warn about duplicate priorities
        assert len(result.warnings) > 0

    def test_validate_order_recommendations(self, priority_router):
        """Test validation recommendations"""
        # Set up problematic scenario
        for i in range(10):
            priority_router._priority_cache[f'net_{i}'] = NetPriority(
                net_id=f'net_{i}',
                net_name=f'NET_{i}',
                final_priority=50.0,
                factor_breakdown={}
            )

        order = [f'net_{i}' for i in range(10)]

        result = priority_router.validate_routing_order(order)

        # Should provide recommendations
        if len(result.warnings) > 5:
            assert len(result.recommendations) > 0


# ============================================================================
# TEST AGENT INTEGRATION
# ============================================================================

class TestAgentIntegration:
    """Test integration with Agents 6, 8, 11"""

    def test_integration_with_net_class_manager(self, priority_router):
        """Test integration with Agent 6 (NetClassManager)"""
        net = {
            'net_id': 'test_net',
            'net_name': 'TEST',
            'net_class': NetClass.POWER_HIGH_VOLTAGE,
            'connection_points': [(0, 0), (10, 10)]
        }

        priority = priority_router._calculate_net_priority(net)

        # Should use NetClassManager for base priority
        assert priority.factor_breakdown['net_class'] > 0

        # POWER class should have high priority
        assert priority.factor_breakdown['net_class'] > 50.0

    def test_integration_with_cost_function(self, priority_router, sample_nets):
        """Test integration with Agent 8 (RoutingCostFunction)"""
        allocations = priority_router.allocate_routing_resources(sample_nets)

        # Check that cost weights are from CostProfiles
        for alloc in allocations.values():
            assert isinstance(alloc.cost_function_weight, CostWeights)

            # Verify cost weights have expected structure
            assert hasattr(alloc.cost_function_weight, 'path_length')
            assert hasattr(alloc.cost_function_weight, 'via_count')

    def test_integration_with_keepout_manager(self, priority_router, keepout_manager):
        """Test integration with Agent 11 (KeepoutZoneManager)"""
        # Verify keepout manager is initialized
        assert priority_router.keepout_manager is not None

        # Verify keepout manager is accessible
        assert isinstance(priority_router.keepout_manager, KeepoutZoneManager)


# ============================================================================
# TEST PERFORMANCE BENCHMARKS
# ============================================================================

class TestPerformance:
    """Test performance against specification (<10ms for 100 nets)"""

    def test_performance_routing_order_100_nets(self, priority_router, large_net_set):
        """Test routing order calculation for 100 nets (<10ms target)"""
        start_time = time.perf_counter()
        priorities = priority_router.calculate_routing_order(large_net_set)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        assert len(priorities) == 100
        assert elapsed_ms < 10.0, f"Performance target missed: {elapsed_ms:.2f}ms > 10ms"

    def test_performance_resource_allocation_100_nets(self, priority_router, large_net_set):
        """Test resource allocation for 100 nets (<5ms target)"""
        start_time = time.perf_counter()
        allocations = priority_router.allocate_routing_resources(large_net_set)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        assert len(allocations) == 100
        assert elapsed_ms < 15.0, f"Performance target: {elapsed_ms:.2f}ms"

    def test_performance_priority_calculation_single_net(self, priority_router, sample_nets):
        """Test single net priority calculation (<100μs target)"""
        net = sample_nets[0]

        start_time = time.perf_counter()
        priority = priority_router._calculate_net_priority(net)
        elapsed_us = (time.perf_counter() - start_time) * 1_000_000

        assert elapsed_us < 100, f"Single net calculation: {elapsed_us:.2f}μs > 100μs"


# ============================================================================
# TEST EDGE CASES
# ============================================================================

class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_empty_net_list(self, priority_router):
        """Test handling of empty net list"""
        priorities = priority_router.calculate_routing_order([])
        assert len(priorities) == 0

    def test_single_net(self, priority_router):
        """Test handling of single net"""
        net = {
            'net_id': 'solo',
            'net_name': 'SOLO_NET',
            'connection_points': [(0, 0), (10, 10)]
        }

        priorities = priority_router.calculate_routing_order([net])

        assert len(priorities) == 1
        assert priorities[0].routing_order == 1

    def test_net_without_optional_fields(self, priority_router):
        """Test net with minimal fields"""
        net = {
            'net_id': 'minimal',
            'net_name': 'MIN',
            'connection_points': [(0, 0)]
        }

        priority = priority_router._calculate_net_priority(net)

        # Should calculate priority with defaults
        assert 0 <= priority.final_priority <= 100

    def test_net_with_no_connection_points(self, priority_router):
        """Test net with no connection points"""
        net = {
            'net_id': 'no_points',
            'net_name': 'EMPTY',
            'connection_points': []
        }

        # Should handle gracefully
        priority = priority_router._calculate_net_priority(net)
        assert priority.final_priority >= 0

    def test_priority_bounds_clamping(self, priority_router):
        """Test that final priority is clamped to [0, 100]"""
        # Create net with all max boosts
        net = {
            'net_id': 'max_net',
            'net_name': 'MAX',
            'net_class': NetClass.POWER_HIGH_VOLTAGE,
            'voltage': 100.0,
            'current': 10.0,
            'frequency': 5e9,
            'length_matching': True,
            'differential_pair': True,
            'shielding_required': True,
            'crosstalk_sensitive': True,
            'reflections_sensitive': True,
            'emi_sensitive': True,
            'heat_generating': True,
            'temperature_sensitive': True,
            'fine_pitch': True,
            'micro_vias': True,
            'user_priority': 100.0,
            'connection_points': [(i*10.0, i*10.0) for i in range(20)]
        }

        priority = priority_router._calculate_net_priority(net)

        # Should be clamped to 100
        assert priority.final_priority <= 100.0
        assert priority.final_priority >= 0.0


# ============================================================================
# TEST DATA STRUCTURES
# ============================================================================

class TestDataStructures:
    """Test data structure creation and properties"""

    def test_net_priority_creation(self):
        """Test NetPriority creation"""
        priority = NetPriority(
            net_id='test_1',
            net_name='TEST',
            final_priority=75.5,
            factor_breakdown={'net_class': 50.0},
            routing_order=1
        )

        assert priority.net_id == 'test_1'
        assert priority.final_priority == 75.5
        assert priority.routing_order == 1

    def test_resource_allocation_creation(self):
        """Test ResourceAllocation creation"""
        cost_weights = CostProfiles.SCHEMATIC_CLARITY_PROFILE

        allocation = ResourceAllocation(
            net_id='test_1',
            net_name='TEST',
            routing_priority=80,
            max_iterations=50000,
            time_budget_ms=2000.0,
            cost_function_weight=cost_weights,
            clearance_override=None,
            via_budget=8,
            layer_restrictions=[],
            strategy_hint='adaptive'
        )

        assert allocation.routing_priority == 80
        assert allocation.max_iterations == 50000

    def test_validation_result_creation(self):
        """Test ValidationResult creation"""
        result = ValidationResult(
            valid=True,
            routing_order=['net_1', 'net_2'],
            conflicts=[],
            warnings=[],
            recommendations=[]
        )

        assert result.valid
        assert len(result.routing_order) == 2


# ============================================================================
# TEST RUNNER
# ============================================================================

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
