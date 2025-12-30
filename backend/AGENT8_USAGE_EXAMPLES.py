"""
Agent 8: Multi-Objective Cost Function - Usage Examples

Comprehensive examples demonstrating all features of the routing cost function.

**Author**: Agent 8 - Multi-Objective Cost Function Implementation
**Created**: January 2025
"""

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
# EXAMPLE 1: Basic Cost Calculation
# ============================================================================

def example_basic_cost_calculation():
    """Example 1: Calculate cost for a simple L-shaped route."""
    print("=" * 70)
    print("EXAMPLE 1: Basic Cost Calculation")
    print("=" * 70)

    # Create cost function instance
    cost_function = RoutingCostFunction()

    # Define a simple L-shaped route
    route = [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),    # Horizontal segment
        (SpatialPosition(10, 0), SpatialPosition(10, 10))   # Vertical segment
    ]

    # Calculate cost
    result = cost_function.calculate_path_cost(route)

    # Display results
    print(f"\nRoute: L-shaped (2 segments, 1 corner)")
    print(f"Total Cost: {result.total_cost:.3f}")
    print(f"\nCategory Breakdown:")
    for category, cost in result.category_costs.items():
        print(f"  {category:20s}: {cost:.3f}")

    print(f"\nDetailed Penalty Information:")
    print(f"  Via Count: {result.penalty_details['via_count']['via_count']}")
    print(f"  Path Efficiency: {result.penalty_details['path_length']['efficiency']:.2%}")
    print(f"  Total Length: {result.penalty_details['path_length']['total_length']:.2f}mm")

    print("\n")
    return result


# ============================================================================
# EXAMPLE 2: Adaptive Weighting for Power Nets
# ============================================================================

def example_adaptive_weighting_power():
    """Example 2: Adaptive weighting for power distribution nets."""
    print("=" * 70)
    print("EXAMPLE 2: Adaptive Weighting for Power Nets")
    print("=" * 70)

    cost_function = RoutingCostFunction()

    # Define route
    route = [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),
        (SpatialPosition(10, 0), SpatialPosition(10, 10))
    ]

    # Calculate cost WITHOUT net class context (uses default weights)
    default_result = cost_function.calculate_path_cost(route)

    # Calculate cost WITH power net context (uses POWER_PROFILE)
    power_context = {'net_class': NetClass.POWER_LOW_VOLTAGE}
    power_result = cost_function.calculate_path_cost(route, power_context)

    # Compare results
    print(f"\nRoute: Same L-shaped route")
    print(f"\nDEFAULT WEIGHTS:")
    print(f"  Total Cost: {default_result.total_cost:.3f}")
    print(f"  Path Length Weight: {default_result.metadata['weights_used']['path_length']:.2f}")
    print(f"  Clearance Weight: {default_result.metadata['weights_used']['clearance']:.2f}")

    print(f"\nPOWER PROFILE WEIGHTS:")
    print(f"  Total Cost: {power_result.total_cost:.3f}")
    print(f"  Path Length Weight: {power_result.metadata['weights_used']['path_length']:.2f}")
    print(f"  Clearance Weight: {power_result.metadata['weights_used']['clearance']:.2f}")
    print(f"  Net Class: {power_result.metadata['net_class']}")

    print(f"\nIMPACT:")
    cost_diff = abs(power_result.total_cost - default_result.total_cost)
    print(f"  Cost Difference: {cost_diff:.3f} ({(cost_diff/default_result.total_cost)*100:.1f}%)")

    print("\n")
    return default_result, power_result


# ============================================================================
# EXAMPLE 3: Adaptive Weighting for High-Speed Signals
# ============================================================================

def example_adaptive_weighting_high_speed():
    """Example 3: Adaptive weighting for high-speed differential signals."""
    print("=" * 70)
    print("EXAMPLE 3: Adaptive Weighting for High-Speed Signals")
    print("=" * 70)

    cost_function = RoutingCostFunction()

    # Define complex route with multiple corners (bad for high-speed)
    complex_route = [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),
        (SpatialPosition(10, 0), SpatialPosition(10, 10)),
        (SpatialPosition(10, 10), SpatialPosition(20, 10)),
        (SpatialPosition(20, 10), SpatialPosition(20, 20)),
        (SpatialPosition(20, 20), SpatialPosition(30, 20))
    ]

    # Calculate with HIGH_SPEED profile
    context = {'net_class': NetClass.SIGNAL_HIGH_SPEED}
    result = cost_function.calculate_path_cost(complex_route, context)

    print(f"\nRoute: Complex route with {len(complex_route)} segments, {len(complex_route)-1} corners")
    print(f"Total Cost: {result.total_cost:.3f}")
    print(f"\nHIGH-SPEED PROFILE WEIGHTS:")
    print(f"  Electrical Weight: {result.metadata['weights_used']['electrical']:.2f} (HIGH)")
    print(f"  Via Count Weight: {result.metadata['weights_used']['via_count']:.2f} (LOW)")
    print(f"  Path Length Weight: {result.metadata['weights_used']['path_length']:.2f}")

    print(f"\nELECTRICAL COST BREAKDOWN:")
    electrical_details = result.penalty_details['electrical']
    print(f"  Path Length: {electrical_details['path_length']:.2f}mm")
    print(f"  Via Count: {electrical_details['via_count']}")
    print(f"  Via Penalty: {electrical_details['via_penalty']:.3f}")
    print(f"  Total Electrical Cost: {result.category_costs['electrical']:.3f}")

    print(f"\nRECOMMENDATION:")
    if result.category_costs['electrical'] > 0.5:
        print(f"  ⚠️ High electrical cost! Simplify route to reduce signal integrity issues.")
    else:
        print(f"  ✅ Acceptable electrical cost for high-speed signal.")

    print("\n")
    return result


# ============================================================================
# EXAMPLE 4: Route Comparison
# ============================================================================

def example_route_comparison():
    """Example 4: Compare two different routing paths."""
    print("=" * 70)
    print("EXAMPLE 4: Route Comparison")
    print("=" * 70)

    cost_function = RoutingCostFunction()

    # Define two alternative routes
    route1_direct = [
        (SpatialPosition(0, 0), SpatialPosition(10, 10))  # Direct diagonal
    ]

    route2_orthogonal = [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),
        (SpatialPosition(10, 0), SpatialPosition(10, 10))
    ]

    # Calculate costs for both routes
    cost1 = cost_function.calculate_path_cost(route1_direct)
    cost2 = cost_function.calculate_path_cost(route2_orthogonal)

    # Compare routes
    comparison = cost_function.compare_routes(route1_direct, route2_orthogonal)

    print(f"\nROUTE 1 (Direct Diagonal):")
    print(f"  Total Cost: {cost1.total_cost:.3f}")
    print(f"  Segments: {1}, Corners: {0}")
    print(f"  Path Length Cost: {cost1.category_costs['path_length']:.3f}")
    print(f"  Via Count Cost: {cost1.category_costs['via_count']:.3f}")

    print(f"\nROUTE 2 (Orthogonal L-shape):")
    print(f"  Total Cost: {cost2.total_cost:.3f}")
    print(f"  Segments: {2}, Corners: {1}")
    print(f"  Path Length Cost: {cost2.category_costs['path_length']:.3f}")
    print(f"  Via Count Cost: {cost2.category_costs['via_count']:.3f}")

    print(f"\nCOMPARISON RESULTS:")
    print(f"  Better Route: Route {comparison.better_route_index + 1}")
    print(f"  Cost Difference: {comparison.cost_difference:.3f}")
    print(f"  Improvement: {comparison.percentage_improvement:.1f}%")
    print(f"  Recommendation: {comparison.recommendation}")

    print(f"\nCATEGORY WINNERS:")
    for category, winner in list(comparison.category_winners.items())[:5]:
        winner_name = f"Route {winner + 1}"
        print(f"  {category:20s}: {winner_name}")

    print("\n")
    return comparison


# ============================================================================
# EXAMPLE 5: Custom Weight Optimization
# ============================================================================

def example_custom_weight_optimization():
    """Example 5: Optimize weights based on user priorities."""
    print("=" * 70)
    print("EXAMPLE 5: Custom Weight Optimization")
    print("=" * 70)

    cost_function = RoutingCostFunction()

    # Define user priorities (relative importance, NOT weights)
    priorities = {
        'path_length': 50,      # Highest priority
        'clearance': 30,         # Medium priority
        'routing_style': 20      # Lower priority
        # Other categories will use default 0.1
    }

    print(f"\nUSER PRIORITIES (relative importance):")
    for category, priority in priorities.items():
        print(f"  {category:20s}: {priority}")

    # Optimize weights
    optimized_weights = cost_function.optimize_weights(priorities)

    print(f"\nOPTIMIZED WEIGHTS (normalized to sum to 1.0):")
    print(f"  path_length:  {optimized_weights.path_length:.3f}")
    print(f"  clearance:    {optimized_weights.clearance:.3f}")
    print(f"  routing_style:{optimized_weights.routing_style:.3f}")
    print(f"  via_count:    {optimized_weights.via_count:.3f} (default)")
    print(f"  electrical:   {optimized_weights.electrical:.3f} (default)")

    print(f"\nVALIDATION:")
    total = (
        optimized_weights.path_length + optimized_weights.via_count +
        optimized_weights.clearance + optimized_weights.routing_style +
        optimized_weights.electrical + optimized_weights.corner_bend +
        optimized_weights.congestion + optimized_weights.manufacturing +
        optimized_weights.priority + optimized_weights.aesthetic
    )
    print(f"  Total Weight Sum: {total:.6f}")
    print(f"  Validates: {optimized_weights.validate()}")

    print("\n")
    return optimized_weights


# ============================================================================
# EXAMPLE 6: All Cost Categories Detailed
# ============================================================================

def example_all_cost_categories():
    """Example 6: Detailed breakdown of all 10 cost categories."""
    print("=" * 70)
    print("EXAMPLE 6: All Cost Categories Detailed Breakdown")
    print("=" * 70)

    cost_function = RoutingCostFunction()

    # Define complex route to trigger all cost categories
    complex_route = [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),
        (SpatialPosition(10, 0), SpatialPosition(10, 10)),
        (SpatialPosition(10, 10), SpatialPosition(20, 10)),
        (SpatialPosition(20, 10), SpatialPosition(20, 20))
    ]

    # Add context to trigger all categories
    context = {
        'net_class': NetClass.SIGNAL_SINGLE_ENDED,
        'routing_style': RoutingStyle.ORTHOGONAL,
        'obstructions': [{'x': 5, 'y': 5, 'width': 2, 'height': 2}],
        'net_density': {'x': 10, 'y': 10, 'count': 2},
        'net_priority': 5
    }

    result = cost_function.calculate_path_cost(complex_route, context)

    print(f"\nALL 10 COST CATEGORIES:")
    print(f"{'Category':<20} {'Cost':>8} {'Weight':>8} {'Contribution':>13}")
    print(f"{'-'*60}")

    for category in CostCategory:
        category_name = category.value
        cost = result.category_costs.get(category_name, 0.0)
        weight = result.metadata['weights_used'].get(category_name, 0.0)
        contribution = cost * weight

        print(f"{category_name:<20} {cost:>8.3f} {weight:>8.2f} {contribution:>13.4f}")

    print(f"{'-'*60}")
    print(f"{'TOTAL':<20} {'':<8} {'':<8} {result.total_cost:>13.4f}")

    print(f"\nDETAILED PENALTY INFORMATION:")
    for category, details in list(result.penalty_details.items())[:3]:
        print(f"\n  {category.upper()}:")
        for key, value in details.items():
            if isinstance(value, float):
                print(f"    {key}: {value:.3f}")
            else:
                print(f"    {key}: {value}")

    print("\n")
    return result


# ============================================================================
# EXAMPLE 7: Net Class Recommendations
# ============================================================================

def example_net_class_recommendations():
    """Example 7: Get recommended weights for different net classes."""
    print("=" * 70)
    print("EXAMPLE 7: Net Class Weight Recommendations")
    print("=" * 70)

    cost_function = RoutingCostFunction()

    # Get recommendations for different net classes
    net_classes = [
        NetClass.POWER_LOW_VOLTAGE,
        NetClass.SIGNAL_HIGH_SPEED,
        NetClass.USB_DATA,
        NetClass.SIGNAL_SINGLE_ENDED
    ]

    print(f"\nRECOMMENDED WEIGHTS BY NET CLASS:\n")
    print(f"{'Net Class':<30} {'Path':>6} {'Via':>6} {'Clear':>6} {'Elec':>6}")
    print(f"{'-'*60}")

    for net_class in net_classes:
        weights = cost_function.get_cost_recommendations(net_class)
        print(f"{net_class.value:<30} {weights.path_length:>6.2f} {weights.via_count:>6.2f} "
              f"{weights.clearance:>6.2f} {weights.electrical:>6.2f}")

    print("\n")


# ============================================================================
# EXAMPLE 8: Performance Benchmark
# ============================================================================

def example_performance_benchmark():
    """Example 8: Performance benchmarking."""
    print("=" * 70)
    print("EXAMPLE 8: Performance Benchmark")
    print("=" * 70)

    import time

    cost_function = RoutingCostFunction()

    # Simple route
    simple_route = [
        (SpatialPosition(0, 0), SpatialPosition(10, 0)),
        (SpatialPosition(10, 0), SpatialPosition(10, 10))
    ]

    # Complex route
    complex_route = [
        (SpatialPosition(i, 0), SpatialPosition(i + 1, 0))
        for i in range(10)
    ]

    # Benchmark simple route
    iterations = 1000
    start = time.time()
    for _ in range(iterations):
        cost_function.calculate_path_cost(simple_route)
    simple_time = (time.time() - start) / iterations * 1000

    # Benchmark complex route
    start = time.time()
    for _ in range(iterations):
        cost_function.calculate_path_cost(complex_route)
    complex_time = (time.time() - start) / iterations * 1000

    # Benchmark route comparison
    start = time.time()
    for _ in range(iterations):
        cost_function.compare_routes(simple_route, complex_route)
    comparison_time = (time.time() - start) / iterations * 1000

    print(f"\nPERFORMANCE RESULTS ({iterations} iterations):")
    print(f"  Simple Route Cost:     {simple_time:.4f}ms (target: <5ms)")
    print(f"  Complex Route Cost:    {complex_time:.4f}ms (target: <5ms)")
    print(f"  Route Comparison:      {comparison_time:.4f}ms (target: <10ms)")

    print(f"\nSTATUS:")
    print(f"  Simple Route:  {'✅ PASS' if simple_time < 5.0 else '❌ FAIL'}")
    print(f"  Complex Route: {'✅ PASS' if complex_time < 5.0 else '❌ FAIL'}")
    print(f"  Comparison:    {'✅ PASS' if comparison_time < 10.0 else '❌ FAIL'}")

    print("\n")


# ============================================================================
# MAIN: RUN ALL EXAMPLES
# ============================================================================

def main():
    """Run all usage examples."""
    print("\n")
    print("╔" + "═" * 68 + "╗")
    print("║" + " " * 68 + "║")
    print("║" + "  Agent 8: Multi-Objective Cost Function - Usage Examples  ".center(68) + "║")
    print("║" + " " * 68 + "║")
    print("╚" + "═" * 68 + "╝")
    print("\n")

    # Run all examples
    example_basic_cost_calculation()
    example_adaptive_weighting_power()
    example_adaptive_weighting_high_speed()
    example_route_comparison()
    example_custom_weight_optimization()
    example_all_cost_categories()
    example_net_class_recommendations()
    example_performance_benchmark()

    print("=" * 70)
    print("ALL EXAMPLES COMPLETED SUCCESSFULLY")
    print("=" * 70)
    print("\n")


if __name__ == '__main__':
    main()
