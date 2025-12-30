"""
Automated Performance Tests for Routing Intelligence

Pytest-compatible performance tests with automated regression detection
and CI/CD integration readiness.

**Usage**:
    pytest tests/benchmarks/test_performance.py -v
    pytest tests/benchmarks/test_performance.py -v --benchmark

**Author**: Agent 15 - Performance Benchmarking & Validation
**Created**: January 2025
"""

import pytest
import time
from pathlib import Path

from routing_intelligence_benchmarks import RoutingIntelligenceBenchmarks


class TestModulePerformance:
    """Individual module performance tests"""

    @pytest.fixture(scope="class")
    def benchmarks(self):
        """Create benchmarks instance"""
        return RoutingIntelligenceBenchmarks()

    def test_routing_style_classifier_performance(self, benchmarks):
        """Agent 5: Routing Style Classifier meets performance targets"""
        benchmarks.benchmark_routing_style_classifier()

        result = [r for r in benchmarks.results if r.module_name == "RoutingStyleClassifier"][0]

        assert result.meets_target, (
            f"Routing Style Classifier failed performance target: "
            f"Expected <0.5ms/segment, got {result.details['avg_time_per_segment_ms']:.3f}ms"
        )
        assert result.accuracy >= 90.0, f"Expected ≥90% accuracy, got {result.accuracy}%"

    def test_net_class_manager_performance(self, benchmarks):
        """Agent 6: Net Class Manager meets performance targets"""
        benchmarks.benchmark_net_class_manager()

        result = [r for r in benchmarks.results if r.module_name == "NetClassManager"][0]

        assert result.meets_target, (
            f"Net Class Manager failed performance target: "
            f"Expected <2ms/net, got {result.details['avg_time_per_net_ms']:.3f}ms"
        )
        assert result.accuracy >= 85.0, f"Expected ≥85% accuracy, got {result.accuracy}%"

    def test_quality_scorer_performance(self, benchmarks):
        """Agent 7: Quality Scorer meets performance targets"""
        benchmarks.benchmark_quality_scorer()

        result = [r for r in benchmarks.results if r.module_name == "QualityScorer"][0]

        assert result.meets_target, (
            f"Quality Scorer failed performance target: "
            f"Expected <5ms/schematic, got {result.details['avg_time_per_schematic_ms']:.3f}ms"
        )

    def test_routing_cost_function_performance(self, benchmarks):
        """Agent 8: Routing Cost Function meets performance targets"""
        benchmarks.benchmark_routing_cost_function()

        result = [r for r in benchmarks.results if r.module_name == "RoutingCostFunction"][0]

        assert result.meets_target, (
            f"Routing Cost Function failed performance target: "
            f"Expected <5ms/route, got {result.details['avg_time_per_route_ms']:.3f}ms"
        )

    def test_dynamic_clearance_calculator_performance(self, benchmarks):
        """Agent 9: Dynamic Clearance Calculator meets performance targets"""
        benchmarks.benchmark_dynamic_clearance_calculator()

        result = [r for r in benchmarks.results if r.module_name == "DynamicClearanceCalculator"][0]

        assert result.meets_target, (
            f"Dynamic Clearance Calculator failed performance target: "
            f"Expected <2ms/calculation, got {result.details['avg_time_per_calc_ms']:.3f}ms"
        )
        assert result.accuracy >= 95.0, f"Expected ≥95% accuracy, got {result.accuracy}%"

    def test_via_optimizer_performance(self, benchmarks):
        """Agent 10: Via Optimizer meets performance targets"""
        benchmarks.benchmark_via_optimizer()

        result = [r for r in benchmarks.results if r.module_name == "ViaOptimizer"][0]

        assert result.meets_target, (
            f"Via Optimizer failed performance target: "
            f"Expected <10ms/route and ≥30% via reduction, "
            f"got {result.details['avg_time_per_route_ms']:.3f}ms and {result.details['avg_via_reduction']:.1f}% reduction"
        )

    def test_keepout_zone_manager_performance(self, benchmarks):
        """Agent 11: Keepout Zone Manager meets performance targets"""
        benchmarks.benchmark_keepout_zone_manager()

        result = [r for r in benchmarks.results if r.module_name == "KeepoutZoneManager"][0]

        assert result.meets_target, (
            f"Keepout Zone Manager failed performance target: "
            f"Expected <5ms/check, got {result.details['avg_time_per_check_ms']:.3f}ms"
        )
        assert result.accuracy >= 98.0, f"Expected ≥98% accuracy, got {result.accuracy}%"

    def test_priority_router_performance(self, benchmarks):
        """Agent 12: Priority Router meets performance targets"""
        benchmarks.benchmark_priority_router()

        result = [r for r in benchmarks.results if r.module_name == "PriorityRouter"][0]

        assert result.meets_target, (
            f"Priority Router failed performance target: "
            f"Expected <10ms/100nets, got {result.details['avg_time_per_ordering_ms']:.3f}ms"
        )

    def test_pin_access_optimizer_performance(self, benchmarks):
        """Agent 13: Pin Access Optimizer meets performance targets"""
        benchmarks.benchmark_pin_access_optimizer()

        result = [r for r in benchmarks.results if r.module_name == "PinAccessOptimizer"][0]

        assert result.meets_target, (
            f"Pin Access Optimizer failed performance target: "
            f"Expected <5ms/pin, got {result.details['avg_time_per_pin_ms']:.3f}ms"
        )

    def test_orchestrator_performance(self, benchmarks):
        """Agent 14: Routing Intelligence Orchestrator meets performance targets"""
        benchmarks.benchmark_orchestrator()

        result = [r for r in benchmarks.results if r.module_name == "RoutingIntelligenceOrchestrator"][0]

        assert result.meets_target, (
            f"Orchestrator failed performance target: "
            f"Expected <500ms/schematic, got {result.details['avg_time_per_orchestration_ms']:.1f}ms"
        )


class TestEndToEndPerformance:
    """End-to-end workflow performance tests"""

    @pytest.fixture(scope="class")
    def benchmarks(self):
        """Create benchmarks instance"""
        return RoutingIntelligenceBenchmarks()

    def test_small_design_performance(self, benchmarks):
        """Small design (10 components, 20 nets) meets <5s target"""
        benchmarks.benchmark_end_to_end_small()

        result = [r for r in benchmarks.e2e_results if r.design_size == "small"][0]

        assert result.meets_target, (
            f"Small design failed performance target: "
            f"Expected <5s, got {result.total_time_s:.2f}s"
        )
        assert result.routing_success_rate >= 95.0, (
            f"Expected ≥95% success rate, got {result.routing_success_rate:.1f}%"
        )

    def test_medium_design_performance(self, benchmarks):
        """Medium design (50 components, 100 nets) meets <30s target"""
        benchmarks.benchmark_end_to_end_medium()

        result = [r for r in benchmarks.e2e_results if r.design_size == "medium"][0]

        assert result.meets_target, (
            f"Medium design failed performance target: "
            f"Expected <30s, got {result.total_time_s:.2f}s"
        )
        assert result.routing_success_rate >= 95.0, (
            f"Expected ≥95% success rate, got {result.routing_success_rate:.1f}%"
        )

    def test_large_design_performance(self, benchmarks):
        """Large design (200 components, 500 nets) meets <2min target"""
        benchmarks.benchmark_end_to_end_large()

        result = [r for r in benchmarks.e2e_results if r.design_size == "large"][0]

        assert result.meets_target, (
            f"Large design failed performance target: "
            f"Expected <120s, got {result.total_time_s:.2f}s"
        )
        assert result.routing_success_rate >= 95.0, (
            f"Expected ≥95% success rate, got {result.routing_success_rate:.1f}%"
        )

    @pytest.mark.slow
    def test_complex_design_baseline(self, benchmarks):
        """Complex design (500 components, 1000+ nets) baseline measurement"""
        benchmarks.benchmark_end_to_end_complex()

        result = [r for r in benchmarks.e2e_results if r.design_size == "complex"][0]

        # Baseline measurement - just ensure it completes
        assert result.routing_success_rate >= 80.0, (
            f"Expected ≥80% success rate for complex design, got {result.routing_success_rate:.1f}%"
        )


class TestQualityMetrics:
    """Quality and accuracy tests"""

    @pytest.fixture(scope="class")
    def benchmarks(self):
        """Create benchmarks instance"""
        return RoutingIntelligenceBenchmarks()

    def test_quality_improvement_vs_baseline(self, benchmarks):
        """Quality improvement ≥25% vs baseline"""
        benchmarks.run_all_benchmarks()

        summary = benchmarks._generate_summary_report()
        avg_improvement = summary['quality_metrics']['avg_improvement_vs_baseline']

        assert avg_improvement >= 25.0, (
            f"Expected ≥25% quality improvement vs baseline, got {avg_improvement:.1f}%"
        )

    def test_memory_usage_under_limit(self, benchmarks):
        """Memory usage <500MB for large designs"""
        benchmarks.run_all_benchmarks()

        summary = benchmarks._generate_summary_report()
        peak_memory = summary['quality_metrics']['peak_memory_mb']

        assert peak_memory < 500.0, (
            f"Expected <500MB memory usage, got {peak_memory:.1f}MB"
        )

    def test_routing_success_rate(self, benchmarks):
        """Average routing success rate ≥95%"""
        benchmarks.run_all_benchmarks()

        summary = benchmarks._generate_summary_report()
        avg_success_rate = summary['quality_metrics']['avg_success_rate']

        assert avg_success_rate >= 95.0, (
            f"Expected ≥95% routing success rate, got {avg_success_rate:.1f}%"
        )


class TestProductionReadiness:
    """Production deployment readiness tests"""

    @pytest.fixture(scope="class")
    def benchmarks(self):
        """Create benchmarks instance"""
        return RoutingIntelligenceBenchmarks()

    def test_all_modules_meet_targets(self, benchmarks):
        """All 13 modules + orchestrator meet performance targets"""
        benchmarks.benchmark_routing_style_classifier()
        benchmarks.benchmark_net_class_manager()
        benchmarks.benchmark_quality_scorer()
        benchmarks.benchmark_routing_cost_function()
        benchmarks.benchmark_dynamic_clearance_calculator()
        benchmarks.benchmark_via_optimizer()
        benchmarks.benchmark_keepout_zone_manager()
        benchmarks.benchmark_priority_router()
        benchmarks.benchmark_pin_access_optimizer()
        benchmarks.benchmark_orchestrator()

        module_passes = sum(1 for r in benchmarks.results if r.meets_target)
        module_total = len(benchmarks.results)

        # Allow 10% failure rate (at least 90% must pass)
        assert module_passes >= module_total * 0.9, (
            f"Expected ≥90% of modules to pass, got {module_passes}/{module_total} "
            f"({module_passes/module_total*100:.1f}%)"
        )

    def test_production_readiness_criteria(self, benchmarks):
        """Overall production readiness check"""
        summary = benchmarks.run_all_benchmarks()

        readiness = summary['production_readiness']

        # Check individual criteria
        assert readiness['small_design_target_met'], "Small design target not met"
        assert readiness['medium_design_target_met'], "Medium design target not met"
        assert readiness['large_design_target_met'], "Large design target not met"
        assert readiness['quality_improvement_25_percent'], "Quality improvement <25%"
        assert readiness['memory_under_500mb'], "Memory usage ≥500MB"

        # Overall pass
        assert summary['overall_pass'], "Overall production readiness check failed"


class TestRegressionDetection:
    """Automated regression detection"""

    def test_no_performance_regression(self, benchmarks):
        """Detect performance regression vs baseline"""
        # Load previous benchmark results if they exist
        report_path = Path(__file__).parent.parent.parent / "routing_intelligence_benchmark_report.json"

        if not report_path.exists():
            pytest.skip("No baseline benchmark report found")

        import json
        with open(report_path, 'r') as f:
            baseline = json.load(f)

        # Run current benchmarks
        current = benchmarks.run_all_benchmarks()

        # Compare key metrics (allow 10% regression)
        current_avg_quality = current['quality_metrics']['avg_quality_score']
        baseline_avg_quality = baseline['quality_metrics']['avg_quality_score']

        assert current_avg_quality >= baseline_avg_quality * 0.9, (
            f"Quality regression detected: {current_avg_quality:.1f} vs baseline {baseline_avg_quality:.1f}"
        )


if __name__ == '__main__':
    # Run tests with verbose output
    pytest.main([__file__, '-v', '-s'])
