"""
Performance Benchmarks for Wire Routing System

Comprehensive performance testing to ensure the routing algorithms
meet response time targets and scale appropriately.
"""

import pytest
import time
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))

from app.services.schematic_enhancement.wire_router import WireRouter
from app.services.schematic_enhancement.kicad_parser import Position
from app.utils.spatial_utils import Position as SpatialPosition, BoundingBox
from app.utils.pathfinding import AStarPathfinder


class TestPerformanceBenchmarks:
    """Performance benchmarks for routing algorithms"""

    def test_orthogonal_routing_speed(self):
        """Benchmark orthogonal routing performance"""

        router = WireRouter()

        # Create 10 resistors in a line
        components = {
            f'R{i}': {'type': 'resistor', 'x': i * 20, 'y': 50, 'rotation': 0}
            for i in range(10)
        }

        start_time = time.time()

        # Route 10 connections
        total_segments = 0
        for i in range(9):
            segments = router.route_with_collision_avoidance(
                connection_points=[
                    Position(i * 20, 50, 0),
                    Position((i + 1) * 20, 50, 0)
                ],
                component_positions=components,
                existing_wires=[],
                routing_style="orthogonal"
            )
            total_segments += len(segments)

        elapsed = time.time() - start_time

        print(f"\n{'=' * 60}")
        print(f"Orthogonal Routing Performance")
        print(f"{'=' * 60}")
        print(f"  Connections: 9")
        print(f"  Components: 10")
        print(f"  Total segments: {total_segments}")
        print(f"  Time: {elapsed:.3f}s")
        print(f"  Avg per connection: {elapsed / 9 * 1000:.1f}ms")
        print(f"{'=' * 60}")

        assert elapsed < 1.0, f"Should complete in under 1 second, took {elapsed:.3f}s"
        print(f"✅ PASS - Orthogonal routing meets performance target (<1s)")

    def test_astar_pathfinding_speed(self):
        """Benchmark A* pathfinding performance"""

        pathfinder = AStarPathfinder()

        # Create 5x5 grid of obstructions
        obstructions = [
            BoundingBox(x=i * 20, y=j * 20, width=10, height=10)
            for i in range(5) for j in range(5)
        ]

        start_time = time.time()

        path = pathfinder.find_path(
            start=SpatialPosition(0, 0),
            goal=SpatialPosition(100, 100),
            obstructions=obstructions,
            existing_wires=[],
            bounds={'min_x': -50, 'max_x': 150, 'min_y': -50, 'max_y': 150}
        )

        elapsed = time.time() - start_time

        print(f"\n{'=' * 60}")
        print(f"A* Pathfinding Performance")
        print(f"{'=' * 60}")
        print(f"  Obstructions: {len(obstructions)} (5x5 grid)")
        print(f"  Path found: {path is not None}")
        print(f"  Waypoints: {len(path) if path else 0}")
        print(f"  Time: {elapsed:.3f}s")
        print(f"{'=' * 60}")

        assert elapsed < 2.0, f"Should complete in under 2 seconds, took {elapsed:.3f}s"
        assert path is not None, "Should find a path"
        print(f"✅ PASS - A* pathfinding meets performance target (<2s)")

    def test_large_circuit_routing_speed(self):
        """Benchmark routing performance for large circuit (20+ components)"""

        router = WireRouter()

        # Create 20-component circuit (5x4 grid)
        components = {
            f'C{i}': {
                'type': 'capacitor',
                'x': (i % 5) * 40,
                'y': (i // 5) * 40,
                'rotation': 0
            }
            for i in range(20)
        }

        start_time = time.time()

        # Route 15 connections between components
        segments_generated = 0
        existing_wires = []

        for i in range(15):
            from_comp = f'C{i}'
            to_comp = f'C{i + 1}'

            segments = router.route_with_collision_avoidance(
                connection_points=[
                    Position(components[from_comp]['x'], components[from_comp]['y'], 0),
                    Position(components[to_comp]['x'], components[to_comp]['y'], 0)
                ],
                component_positions=components,
                existing_wires=existing_wires,
                routing_style="adaptive"
            )

            segments_generated += len(segments)

            # Add generated segments to existing wires for next iteration
            for start, end in segments:
                existing_wires.append((start, end))

        elapsed = time.time() - start_time

        print(f"\n{'=' * 60}")
        print(f"Large Circuit Routing Performance")
        print(f"{'=' * 60}")
        print(f"  Components: 20 (5x4 grid)")
        print(f"  Connections: 15")
        print(f"  Total segments: {segments_generated}")
        print(f"  Time: {elapsed:.3f}s")
        print(f"  Avg per connection: {elapsed / 15 * 1000:.1f}ms")
        print(f"{'=' * 60}")

        assert elapsed < 5.0, f"Should complete in under 5 seconds, took {elapsed:.3f}s"
        print(f"✅ PASS - Large circuit routing meets performance target (<5s)")

    def test_direct_routing_speed(self):
        """Benchmark direct routing performance (baseline)"""

        router = WireRouter()

        components = {
            'R1': {'type': 'resistor', 'x': 0, 'y': 0, 'rotation': 0},
            'R2': {'type': 'resistor', 'x': 100, 'y': 100, 'rotation': 0}
        }

        # Run multiple iterations for timing accuracy
        iterations = 100
        start_time = time.time()

        for _ in range(iterations):
            segments = router.route_with_collision_avoidance(
                connection_points=[Position(0, 0, 0), Position(100, 100, 0)],
                component_positions=components,
                existing_wires=[],
                routing_style="direct"
            )

        elapsed = time.time() - start_time
        avg_time_ms = (elapsed / iterations) * 1000

        print(f"\n{'=' * 60}")
        print(f"Direct Routing Performance (Baseline)")
        print(f"{'=' * 60}")
        print(f"  Iterations: {iterations}")
        print(f"  Total time: {elapsed:.3f}s")
        print(f"  Avg per routing: {avg_time_ms:.2f}ms")
        print(f"{'=' * 60}")

        assert avg_time_ms < 100, f"Direct routing should be <100ms, got {avg_time_ms:.2f}ms"
        print(f"✅ PASS - Direct routing extremely fast ({avg_time_ms:.2f}ms avg)")

    def test_spatial_utils_performance(self):
        """Benchmark spatial utility functions"""

        from app.utils.spatial_utils import SpatialUtils

        # Test bounding box calculation speed
        iterations = 1000
        start_time = time.time()

        for _ in range(iterations):
            bbox = SpatialUtils.get_component_bounding_box(
                type_str='resistor',
                position=SpatialPosition(100, 50),
                rotation=0
            )

        elapsed_bbox = time.time() - start_time
        avg_bbox_us = (elapsed_bbox / iterations) * 1_000_000

        # Test line intersection speed
        line1_start = SpatialPosition(0, 0)
        line1_end = SpatialPosition(10, 10)
        line2_start = SpatialPosition(0, 10)
        line2_end = SpatialPosition(10, 0)

        start_time = time.time()

        for _ in range(iterations):
            intersects = SpatialUtils.lines_intersect(
                line1_start, line1_end,
                line2_start, line2_end
            )

        elapsed_intersect = time.time() - start_time
        avg_intersect_us = (elapsed_intersect / iterations) * 1_000_000

        print(f"\n{'=' * 60}")
        print(f"Spatial Utilities Performance")
        print(f"{'=' * 60}")
        print(f"  Bounding box calculation: {avg_bbox_us:.1f}μs")
        print(f"  Line intersection test: {avg_intersect_us:.1f}μs")
        print(f"  Iterations: {iterations}")
        print(f"{'=' * 60}")

        assert avg_bbox_us < 1000, "Bounding box calculation should be <1ms"
        assert avg_intersect_us < 100, "Line intersection should be <100μs"
        print(f"✅ PASS - Spatial utilities meet performance targets")

    def test_component_metadata_performance(self):
        """Benchmark component metadata lookups"""

        from app.utils.component_metadata import ComponentMetadata

        iterations = 1000
        start_time = time.time()

        for _ in range(iterations):
            pin_pos = ComponentMetadata.get_pin_position(
                "R1", "resistor", "1", (100, 50), rotation=0
            )

        elapsed = time.time() - start_time
        avg_time_us = (elapsed / iterations) * 1_000_000

        print(f"\n{'=' * 60}")
        print(f"Component Metadata Performance")
        print(f"{'=' * 60}")
        print(f"  Pin position lookup: {avg_time_us:.1f}μs")
        print(f"  Iterations: {iterations}")
        print(f"{'=' * 60}")

        assert avg_time_us < 500, "Pin position lookup should be <500μs"
        print(f"✅ PASS - Component metadata lookups fast ({avg_time_us:.1f}μs avg)")


class TestScalabilityBenchmarks:
    """Test routing system scalability with increasing complexity"""

    def test_scaling_with_component_count(self):
        """Test how routing scales with increasing component count"""

        router = WireRouter()

        results = []

        for component_count in [5, 10, 20, 50]:
            # Create components
            components = {
                f'C{i}': {
                    'type': 'capacitor',
                    'x': (i % 10) * 30,
                    'y': (i // 10) * 30,
                    'rotation': 0
                }
                for i in range(component_count)
            }

            # Route half the components
            connections = component_count // 2

            start_time = time.time()

            for i in range(connections):
                from_comp = f'C{i}'
                to_comp = f'C{min(i + 1, component_count - 1)}'

                segments = router.route_with_collision_avoidance(
                    connection_points=[
                        Position(components[from_comp]['x'], components[from_comp]['y'], 0),
                        Position(components[to_comp]['x'], components[to_comp]['y'], 0)
                    ],
                    component_positions=components,
                    existing_wires=[],
                    routing_style="adaptive"
                )

            elapsed = time.time() - start_time

            results.append({
                'components': component_count,
                'connections': connections,
                'time': elapsed,
                'avg_ms': (elapsed / connections) * 1000
            })

        print(f"\n{'=' * 60}")
        print(f"Scaling Analysis - Component Count")
        print(f"{'=' * 60}")
        for r in results:
            print(f"  {r['components']:2d} components, {r['connections']:2d} connections: "
                  f"{r['time']:5.3f}s (avg {r['avg_ms']:5.1f}ms/conn)")
        print(f"{'=' * 60}")

        # Check that scaling is reasonable (sub-linear or linear)
        # Time per connection should not increase dramatically
        max_avg_ms = max(r['avg_ms'] for r in results)
        min_avg_ms = min(r['avg_ms'] for r in results)

        print(f"\n  Scaling factor: {max_avg_ms / min_avg_ms:.1f}x")
        print(f"  (from {min_avg_ms:.1f}ms to {max_avg_ms:.1f}ms avg)")

        # Allow up to 5x scaling from smallest to largest
        assert max_avg_ms / min_avg_ms < 5.0, "Scaling should be sub-linear"
        print(f"✅ PASS - Routing scales well with component count")


if __name__ == "__main__":
    # Run benchmarks with pytest
    pytest.main([__file__, "-v", "-s"])
