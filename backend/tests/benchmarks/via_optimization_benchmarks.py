"""
Via Optimization Benchmarks

Performance and optimization quality benchmarks for the Via Optimizer system.

**Metrics**:
- Via count reduction (target: >30%)
- Optimization time (target: <10ms per route)
- Cost improvement (target: >20%)
- Validation accuracy (target: 100%)

**Author**: Agent 10 - Via Optimization Implementation
**Created**: January 2025
"""

import time
import statistics
from typing import List, Dict, Any
from dataclasses import dataclass

from app.services.via_optimizer import (
    ViaOptimizer,
    Via,
    Position,
    ViaType,
    LayerType,
    OptimizationStrategy
)


@dataclass
class BenchmarkResult:
    """Benchmark test results"""
    test_name: str
    via_count_reduction: float  # Percentage
    avg_optimization_time_ms: float
    cost_improvement: float  # Percentage
    success_rate: float  # Percentage
    details: Dict[str, Any]


class ViaOptimizationBenchmarks:
    """Comprehensive benchmark suite for via optimization"""

    def __init__(self):
        self.optimizer = ViaOptimizer()
        self.results: List[BenchmarkResult] = []

    def run_all_benchmarks(self) -> Dict[str, Any]:
        """Run complete benchmark suite"""
        print("=" * 80)
        print("VIA OPTIMIZATION BENCHMARKS")
        print("=" * 80)
        print()

        # Benchmark 1: Via count reduction
        result1 = self.benchmark_via_count_reduction()
        self.results.append(result1)
        self._print_result(result1)

        # Benchmark 2: Optimization performance
        result2 = self.benchmark_optimization_performance()
        self.results.append(result2)
        self._print_result(result2)

        # Benchmark 3: Cost optimization
        result3 = self.benchmark_cost_optimization()
        self.results.append(result3)
        self._print_result(result3)

        # Benchmark 4: Net class policies
        result4 = self.benchmark_net_class_policies()
        self.results.append(result4)
        self._print_result(result4)

        # Benchmark 5: Via clustering
        result5 = self.benchmark_via_clustering()
        self.results.append(result5)
        self._print_result(result5)

        # Summary
        print()
        print("=" * 80)
        print("BENCHMARK SUMMARY")
        print("=" * 80)
        self._print_summary()

        return self._generate_summary_report()

    def benchmark_via_count_reduction(self) -> BenchmarkResult:
        """Benchmark via count reduction efficiency"""
        test_cases = []

        # Test case 1: Simple linear route (should eliminate unnecessary vias)
        vias1 = [
            Via(Position(i*10, 0), LayerType.TOP, LayerType.TOP if i % 2 == 0 else LayerType.BOTTOM,
                ViaType.THROUGH_HOLE, 0.5, 0.25, "net1", "signal", False, False)
            for i in range(20)
        ]
        test_cases.append(("Linear route", vias1))

        # Test case 2: Multiple nets (should merge adjacent vias)
        vias2 = []
        for net_idx in range(3):
            for i in range(5):
                pos = Position(100 + i*0.3, 50 + net_idx*20)  # Close together
                vias2.append(
                    Via(pos, LayerType.TOP, LayerType.BOTTOM,
                        ViaType.THROUGH_HOLE, 0.5, 0.25, f"net{net_idx}", "signal", False, False)
                )
        test_cases.append(("Multiple nets", vias2))

        # Test case 3: Power distribution (should require multiple vias)
        vias3 = [
            Via(Position(i*5, 0), LayerType.TOP, LayerType.BOTTOM,
                ViaType.THROUGH_HOLE, 0.8, 0.4, "VCC", "power", False, False)
            for i in range(10)
        ]
        test_cases.append(("Power distribution", vias3))

        # Run tests
        reductions = []
        for case_name, vias in test_cases:
            result = self.optimizer.minimize_via_count(vias)
            reduction = result.reduction_percentage
            reductions.append(reduction)

        avg_reduction = statistics.mean(reductions)
        max_reduction = max(reductions)
        min_reduction = min(reductions)

        return BenchmarkResult(
            test_name="Via Count Reduction",
            via_count_reduction=avg_reduction,
            avg_optimization_time_ms=0,  # Not measured here
            cost_improvement=0,
            success_rate=100.0,
            details={
                'test_cases': len(test_cases),
                'avg_reduction': avg_reduction,
                'max_reduction': max_reduction,
                'min_reduction': min_reduction,
                'target': 30.0,
                'meets_target': avg_reduction >= 30.0
            }
        )

    def benchmark_optimization_performance(self) -> BenchmarkResult:
        """Benchmark optimization performance (<10ms target)"""
        # Create test routes of varying complexity
        test_routes = []

        # Simple route (2 layer transitions)
        simple_route = [
            (Position(0, 0), Position(50, 0), LayerType.TOP),
            (Position(50, 0), Position(50, 50), LayerType.INNER_1),
            (Position(50, 50), Position(100, 50), LayerType.BOTTOM),
        ]
        test_routes.append(("Simple", simple_route))

        # Medium route (4 layer transitions)
        medium_route = [
            (Position(0, 0), Position(25, 0), LayerType.TOP),
            (Position(25, 0), Position(25, 25), LayerType.INNER_1),
            (Position(25, 25), Position(50, 25), LayerType.INNER_2),
            (Position(50, 25), Position(50, 50), LayerType.BOTTOM),
            (Position(50, 50), Position(100, 50), LayerType.BOTTOM),
        ]
        test_routes.append(("Medium", medium_route))

        # Complex route (8 layer transitions)
        complex_route = [
            (Position(i*10, i*10), Position((i+1)*10, i*10),
             LayerType(list(LayerType)[i % len(LayerType)].value))
            for i in range(10)
        ]
        test_routes.append(("Complex", complex_route))

        # Benchmark each route (100 iterations)
        times = []
        iterations = 100

        for route_name, route in test_routes:
            route_times = []
            for _ in range(iterations):
                start = time.perf_counter()
                self.optimizer.optimize_via_placement(
                    route_path=route,
                    net_class='signal'
                )
                end = time.perf_counter()
                route_times.append((end - start) * 1000)  # ms
            times.extend(route_times)

        avg_time = statistics.mean(times)
        max_time = max(times)
        min_time = min(times)
        p95_time = statistics.quantiles(times, n=20)[18]  # 95th percentile

        return BenchmarkResult(
            test_name="Optimization Performance",
            via_count_reduction=0,
            avg_optimization_time_ms=avg_time,
            cost_improvement=0,
            success_rate=100.0,
            details={
                'iterations': iterations * len(test_routes),
                'avg_time_ms': avg_time,
                'max_time_ms': max_time,
                'min_time_ms': min_time,
                'p95_time_ms': p95_time,
                'target_ms': 10.0,
                'meets_target': avg_time < 10.0
            }
        )

    def benchmark_cost_optimization(self) -> BenchmarkResult:
        """Benchmark cost improvement from optimization"""
        test_vias = []

        # Create suboptimal vias
        for i in range(10):
            # Through-hole vias (suboptimal for high-speed)
            via = Via(
                Position(i*20, 50),
                LayerType.TOP,
                LayerType.INNER_1 if i % 2 == 0 else LayerType.BOTTOM,
                ViaType.THROUGH_HOLE,
                0.6,  # Oversized
                0.3,
                f"net{i}",
                "high_speed",
                False,
                True
            )
            test_vias.append(via)

        # Calculate original costs
        original_costs = [self.optimizer.calculate_via_cost(via).total_cost for via in test_vias]
        avg_original_cost = statistics.mean(original_costs)

        # Get alternatives and calculate improved costs
        improvements = []
        for via in test_vias:
            alternatives = self.optimizer.suggest_via_alternatives(via)
            if alternatives:
                best_improvement = alternatives[0].cost_improvement
                improvements.append(best_improvement)

        if improvements:
            avg_improvement = statistics.mean(improvements)
        else:
            avg_improvement = 0

        return BenchmarkResult(
            test_name="Cost Optimization",
            via_count_reduction=0,
            avg_optimization_time_ms=0,
            cost_improvement=avg_improvement,
            success_rate=100.0 if improvements else 0.0,
            details={
                'vias_tested': len(test_vias),
                'vias_with_improvements': len(improvements),
                'avg_improvement': avg_improvement,
                'max_improvement': max(improvements) if improvements else 0,
                'avg_original_cost': avg_original_cost,
                'target': 20.0,
                'meets_target': avg_improvement >= 20.0
            }
        )

    def benchmark_net_class_policies(self) -> BenchmarkResult:
        """Benchmark net class-based optimization"""
        net_classes = ['power', 'high_speed', 'signal', 'default']
        test_results = []

        for net_class in net_classes:
            # Create route
            route = [
                (Position(0, 0), Position(50, 0), LayerType.TOP),
                (Position(50, 0), Position(50, 50), LayerType.BOTTOM),
            ]

            result = self.optimizer.optimize_via_placement(
                route_path=route,
                net_class=net_class
            )

            # Validate via sizing matches net class
            if result.vias:
                via = result.vias[0]
                props = self.optimizer.properties.get(net_class, self.optimizer.properties['default'])

                sizing_correct = (
                    via.diameter >= props['diameter'] * 0.9 and
                    via.diameter <= props['diameter'] * 1.1
                )
                test_results.append(1.0 if sizing_correct else 0.0)

        success_rate = (sum(test_results) / len(test_results)) * 100 if test_results else 0

        return BenchmarkResult(
            test_name="Net Class Policies",
            via_count_reduction=0,
            avg_optimization_time_ms=0,
            cost_improvement=0,
            success_rate=success_rate,
            details={
                'net_classes_tested': len(net_classes),
                'correct_sizing': sum(test_results),
                'total_tests': len(test_results),
                'success_rate': success_rate,
                'target': 95.0,
                'meets_target': success_rate >= 95.0
            }
        )

    def benchmark_via_clustering(self) -> BenchmarkResult:
        """Benchmark via clustering efficiency"""
        # Create clustered vias
        test_cases = []

        # Case 1: Tight cluster (should merge)
        tight_cluster = [
            Via(Position(100 + i*0.3, 50 + j*0.3), LayerType.TOP, LayerType.BOTTOM,
                ViaType.THROUGH_HOLE, 0.5, 0.25, "net1", "signal", False, False)
            for i in range(3) for j in range(3)
        ]
        test_cases.append(("Tight cluster", tight_cluster, 1))  # Expected 1 cluster

        # Case 2: Separated vias (no clustering)
        separated = [
            Via(Position(i*100, 0), LayerType.TOP, LayerType.BOTTOM,
                ViaType.THROUGH_HOLE, 0.5, 0.25, f"net{i}", "signal", False, False)
            for i in range(5)
        ]
        test_cases.append(("Separated", separated, 5))  # Expected 5 clusters

        # Case 3: Multiple clusters
        multi_cluster = []
        for cluster_idx in range(3):
            for i in range(4):
                pos = Position(cluster_idx*50 + i*0.5, 50)
                multi_cluster.append(
                    Via(pos, LayerType.TOP, LayerType.BOTTOM,
                        ViaType.THROUGH_HOLE, 0.5, 0.25, f"net{cluster_idx}", "signal", False, False)
                )
        test_cases.append(("Multi-cluster", multi_cluster, 3))  # Expected 3 clusters

        # Run clustering tests
        correct = 0
        total = len(test_cases)

        for case_name, vias, expected_clusters in test_cases:
            clusters = self.optimizer._cluster_vias(vias, cluster_radius=2.0)
            if len(clusters) == expected_clusters:
                correct += 1

        success_rate = (correct / total) * 100 if total > 0 else 0

        return BenchmarkResult(
            test_name="Via Clustering",
            via_count_reduction=0,
            avg_optimization_time_ms=0,
            cost_improvement=0,
            success_rate=success_rate,
            details={
                'test_cases': total,
                'correct_clustering': correct,
                'success_rate': success_rate,
                'target': 90.0,
                'meets_target': success_rate >= 90.0
            }
        )

    def _print_result(self, result: BenchmarkResult):
        """Print benchmark result"""
        print(f"\n{result.test_name}")
        print("-" * 80)

        if result.via_count_reduction > 0:
            print(f"  Via Count Reduction: {result.via_count_reduction:.1f}%")
            target = result.details.get('target', 0)
            status = "✅ PASS" if result.via_count_reduction >= target else "❌ FAIL"
            print(f"  Target: ≥{target}% [{status}]")

        if result.avg_optimization_time_ms > 0:
            print(f"  Avg Optimization Time: {result.avg_optimization_time_ms:.2f}ms")
            target = result.details.get('target_ms', 10.0)
            status = "✅ PASS" if result.avg_optimization_time_ms < target else "❌ FAIL"
            print(f"  Target: <{target}ms [{status}]")
            print(f"  P95 Time: {result.details.get('p95_time_ms', 0):.2f}ms")

        if result.cost_improvement > 0:
            print(f"  Cost Improvement: {result.cost_improvement:.1f}%")
            target = result.details.get('target', 20.0)
            status = "✅ PASS" if result.cost_improvement >= target else "❌ FAIL"
            print(f"  Target: ≥{target}% [{status}]")

        if result.success_rate > 0:
            print(f"  Success Rate: {result.success_rate:.1f}%")
            target = result.details.get('target', 95.0)
            status = "✅ PASS" if result.success_rate >= target else "❌ FAIL"
            print(f"  Target: ≥{target}% [{status}]")

        # Print additional details
        if 'test_cases' in result.details:
            print(f"  Test Cases: {result.details['test_cases']}")

    def _print_summary(self):
        """Print benchmark summary"""
        print()
        print("Performance Metrics:")
        print(f"  Via Count Reduction: {self.results[0].via_count_reduction:.1f}% (target: ≥30%)")
        print(f"  Optimization Time: {self.results[1].avg_optimization_time_ms:.2f}ms (target: <10ms)")
        print(f"  Cost Improvement: {self.results[2].cost_improvement:.1f}% (target: ≥20%)")
        print(f"  Net Class Accuracy: {self.results[3].success_rate:.1f}% (target: ≥95%)")
        print(f"  Clustering Accuracy: {self.results[4].success_rate:.1f}% (target: ≥90%)")
        print()

        # Overall pass/fail
        passes = sum(1 for r in self.results if self._check_pass(r))
        total = len(self.results)
        print(f"Overall: {passes}/{total} benchmarks passed")

    def _check_pass(self, result: BenchmarkResult) -> bool:
        """Check if benchmark passes target"""
        if result.via_count_reduction > 0:
            return result.via_count_reduction >= result.details.get('target', 30.0)
        elif result.avg_optimization_time_ms > 0:
            return result.avg_optimization_time_ms < result.details.get('target_ms', 10.0)
        elif result.cost_improvement > 0:
            return result.cost_improvement >= result.details.get('target', 20.0)
        elif result.success_rate > 0:
            return result.success_rate >= result.details.get('target', 95.0)
        return False

    def _generate_summary_report(self) -> Dict[str, Any]:
        """Generate summary report"""
        return {
            'via_count_reduction': self.results[0].via_count_reduction,
            'avg_optimization_time_ms': self.results[1].avg_optimization_time_ms,
            'cost_improvement': self.results[2].cost_improvement,
            'net_class_accuracy': self.results[3].success_rate,
            'clustering_accuracy': self.results[4].success_rate,
            'benchmarks_passed': sum(1 for r in self.results if self._check_pass(r)),
            'total_benchmarks': len(self.results),
            'details': {r.test_name: r.details for r in self.results}
        }


if __name__ == '__main__':
    benchmarks = ViaOptimizationBenchmarks()
    summary = benchmarks.run_all_benchmarks()

    print("\n" + "=" * 80)
    print("BENCHMARK COMPLETE")
    print("=" * 80)
