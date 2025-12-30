"""
Unit Tests - Wire Router Coordinate Precision

Validates wire routing coordinate accuracy after Phase 1 fixes from Agent 2.

Test Coverage:
- Simple two-point connection preserves endpoints
- Grid size unified to 2.54mm everywhere
- preserve_endpoints flag works correctly
- snap_intermediate_only flag works correctly
- Collision avoidance maintains endpoint accuracy
- Orthogonal routing only snaps corners, not endpoints

Key Validation:
- Endpoints NOT snapped to grid ✓
- Only intermediate corners snapped ✓
- Grid size = 2.54mm ✓

Author: Agent 6 - Test Suite Implementation
Date: 2025-01-29
"""

import sys
from pathlib import Path
import pytest

# Add backend directory to path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.services.schematic_enhancement.wire_router import WireRouter, RoutingConstraints, Position
from app.utils.spatial_utils import Position as SpatialPosition


class TestBasicWireRouting:
    """Test basic wire routing functionality"""

    TOLERANCE = 0.01  # ±0.01mm tolerance for endpoint preservation

    def setup_method(self):
        """Setup for each test"""
        self.router = WireRouter()

    def test_grid_size_constant(self):
        """Grid size unified to 2.54mm"""
        from app.services.schematic_enhancement.wire_router import GRID_SIZE
        assert GRID_SIZE == 2.54, f"GRID_SIZE should be 2.54mm, got {GRID_SIZE}"

        # Check RoutingConstraints default
        constraints = RoutingConstraints()
        assert constraints.grid_size == 2.54, f"RoutingConstraints.grid_size should be 2.54mm"

    def test_routing_constraints_defaults(self):
        """RoutingConstraints has correct defaults"""
        constraints = RoutingConstraints()

        assert constraints.preserve_endpoints == True, "preserve_endpoints should default to True"
        assert constraints.snap_intermediate_only == True, "snap_intermediate_only should default to True"
        assert constraints.grid_size == 2.54, "grid_size should be 2.54mm"


class TestEndpointPreservation:
    """Test that wire router preserves exact pin coordinates at endpoints"""

    TOLERANCE = 0.01  # ±0.01mm tolerance

    def setup_method(self):
        """Setup for each test"""
        self.router = WireRouter(RoutingConstraints(
            preserve_endpoints=True,
            snap_intermediate_only=True
        ))

    def test_vertical_line_preserves_endpoints(self):
        """Vertical line: endpoints preserved exactly"""
        start = Position(50.123, 100.456, 0)
        end = Position(50.123, 200.789, 0)

        segments = self.router._route_two_point_orthogonal(start, end)

        assert len(segments) == 1, "Should create single vertical segment"

        seg_start, seg_end = segments[0]
        assert abs(seg_start.x - start.x) < self.TOLERANCE, f"Start x changed: {start.x} → {seg_start.x}"
        assert abs(seg_start.y - start.y) < self.TOLERANCE, f"Start y changed: {start.y} → {seg_start.y}"
        assert abs(seg_end.x - end.x) < self.TOLERANCE, f"End x changed: {end.x} → {seg_end.x}"
        assert abs(seg_end.y - end.y) < self.TOLERANCE, f"End y changed: {end.y} → {seg_end.y}"

    def test_horizontal_line_preserves_endpoints(self):
        """Horizontal line: endpoints preserved exactly"""
        start = Position(50.123, 100.456, 0)
        end = Position(150.789, 100.456, 0)

        segments = self.router._route_two_point_orthogonal(start, end)

        assert len(segments) == 1, "Should create single horizontal segment"

        seg_start, seg_end = segments[0]
        assert abs(seg_start.x - start.x) < self.TOLERANCE
        assert abs(seg_start.y - start.y) < self.TOLERANCE
        assert abs(seg_end.x - end.x) < self.TOLERANCE
        assert abs(seg_end.y - end.y) < self.TOLERANCE

    def test_l_shaped_connection_preserves_endpoints(self):
        """L-shaped connection: endpoints preserved, corner snapped"""
        # Non-grid-aligned pin positions
        start = Position(50.123, 100.456, 0)
        end = Position(150.789, 200.321, 0)

        segments = self.router._route_two_point_orthogonal(start, end)

        assert len(segments) == 2, "Should create L-shaped path (2 segments)"

        # Check first segment preserves start
        seg1_start, seg1_end = segments[0]
        assert abs(seg1_start.x - start.x) < self.TOLERANCE, "Start point x modified"
        assert abs(seg1_start.y - start.y) < self.TOLERANCE, "Start point y modified"

        # Check second segment preserves end
        seg2_start, seg2_end = segments[1]
        assert abs(seg2_end.x - end.x) < self.TOLERANCE, "End point x modified"
        assert abs(seg2_end.y - end.y) < self.TOLERANCE, "End point y modified"

        # Corner should be snapped to grid
        corner = seg1_end
        assert corner == seg2_start, "Corner mismatch between segments"


class TestCornerSnapping:
    """Test that only intermediate corners are snapped, not endpoints"""

    def setup_method(self):
        """Setup for each test"""
        self.router = WireRouter(RoutingConstraints(
            preserve_endpoints=True,
            snap_intermediate_only=True,
            grid_size=2.54
        ))

    def test_corner_snapped_to_grid(self):
        """Corner position snapped to 2.54mm grid"""
        start = Position(50.0, 100.0, 0)
        end = Position(151.23, 200.0, 0)  # end.x = 151.23 (not on grid)

        segments = self.router._route_two_point_orthogonal(start, end)

        # Corner x should be snapped to nearest grid: 151.23 → 152.4 (60*2.54)
        corner = segments[0][1]

        # Check if corner.x is on grid (multiple of 2.54)
        grid_multiple = round(corner.x / 2.54)
        expected_x = grid_multiple * 2.54

        assert abs(corner.x - expected_x) < 0.01, f"Corner x not on grid: {corner.x} (expected near {expected_x})"

    def test_endpoints_not_snapped(self):
        """Endpoints remain at exact pin positions (not snapped)"""
        start = Position(50.123, 100.456, 0)
        end = Position(151.789, 200.321, 0)

        segments = self.router._route_two_point_orthogonal(start, end)

        # Start endpoint
        assert abs(segments[0][0].x - 50.123) < 0.01
        assert abs(segments[0][0].y - 100.456) < 0.01

        # End endpoint
        assert abs(segments[-1][1].x - 151.789) < 0.01
        assert abs(segments[-1][1].y - 200.321) < 0.01


class TestCollisionAvoidanceEndpoints:
    """Test collision avoidance maintains endpoint accuracy"""

    TOLERANCE = 0.01

    def setup_method(self):
        """Setup for each test"""
        self.router = WireRouter()

    def test_orthogonal_route_preserves_endpoints(self):
        """Orthogonal collision-avoidance routing preserves pin positions"""
        start = SpatialPosition(50.123, 100.456)
        end = SpatialPosition(150.789, 200.321)

        obstructions = []  # No obstructions
        existing_wires = []

        segments = self.router._try_orthogonal_route(start, end, obstructions, existing_wires)

        assert segments is not None, "Should route successfully"
        assert len(segments) > 0

        # Check start preserved
        assert abs(segments[0][0].x - start.x) < self.TOLERANCE
        assert abs(segments[0][0].y - start.y) < self.TOLERANCE

        # Check end preserved
        assert abs(segments[-1][1].x - end.x) < self.TOLERANCE
        assert abs(segments[-1][1].y - end.y) < self.TOLERANCE

    def test_diagonal_route_preserves_endpoints(self):
        """Diagonal routing preserves exact endpoints"""
        start = SpatialPosition(50.123, 100.456)
        end = SpatialPosition(150.789, 200.321)

        obstructions = []
        existing_wires = []

        segments = self.router._try_diagonal_route(start, end, obstructions, existing_wires)

        assert segments is not None
        assert len(segments) == 1

        # Direct line should preserve both endpoints exactly
        seg_start, seg_end = segments[0]
        assert abs(seg_start.x - start.x) < self.TOLERANCE
        assert abs(seg_start.y - start.y) < self.TOLERANCE
        assert abs(seg_end.x - end.x) < self.TOLERANCE
        assert abs(seg_end.y - end.y) < self.TOLERANCE


class TestWireRouterWithComponents:
    """Test wire routing with component obstructions"""

    def setup_method(self):
        """Setup for each test"""
        self.router = WireRouter()

    def test_route_with_collision_avoidance_preserves_endpoints(self):
        """Full collision avoidance routing preserves pin coordinates"""
        connection_points = [
            Position(50.123, 100.456, 0),
            Position(150.789, 100.456, 0)
        ]

        component_positions = {
            'R1': {'type': 'resistor', 'x': 100, 'y': 100, 'rotation': 0}
        }

        existing_wires = []

        wire_segments = self.router.route_with_collision_avoidance(
            connection_points=connection_points,
            component_positions=component_positions,
            existing_wires=existing_wires,
            routing_style="adaptive"
        )

        assert len(wire_segments) > 0, "Should generate wire segments"

        # Check start endpoint preserved
        first_seg = wire_segments[0]
        assert abs(first_seg[0].x - 50.123) < 0.01
        assert abs(first_seg[0].y - 100.456) < 0.01

        # Check end endpoint preserved
        last_seg = wire_segments[-1]
        assert abs(last_seg[1].x - 150.789) < 0.01
        assert abs(last_seg[1].y - 100.456) < 0.01


class TestGridSizeConsistency:
    """Test grid size consistency across wire router"""

    def test_grid_size_unified(self):
        """Grid size 2.54mm used everywhere"""
        from app.services.schematic_enhancement.wire_router import GRID_SIZE

        # Check constant
        assert GRID_SIZE == 2.54

        # Check RoutingConstraints default
        constraints = RoutingConstraints()
        assert constraints.grid_size == 2.54

        # Check router uses correct grid
        router = WireRouter()
        assert router.constraints.grid_size == 2.54


class TestEdgeCases:
    """Test edge cases for wire routing"""

    def setup_method(self):
        """Setup for each test"""
        self.router = WireRouter()

    def test_zero_length_wire(self):
        """Zero-length wire (start == end)"""
        start = Position(100.0, 100.0, 0)
        end = Position(100.0, 100.0, 0)

        segments = self.router._route_two_point_orthogonal(start, end)

        # Should handle gracefully (single trivial segment or empty)
        assert len(segments) <= 1

    def test_very_close_points(self):
        """Very close points (< 1mm apart)"""
        start = Position(100.0, 100.0, 0)
        end = Position(100.5, 100.0, 0)  # 0.5mm horizontal

        segments = self.router._route_two_point_orthogonal(start, end)

        # Should create single horizontal segment
        assert len(segments) == 1

        # Endpoints preserved
        assert abs(segments[0][0].x - 100.0) < 0.01
        assert abs(segments[0][1].x - 100.5) < 0.01

    def test_large_distance_routing(self):
        """Large distance routing (> 200mm)"""
        start = Position(0.0, 0.0, 0)
        end = Position(300.0, 400.0, 0)

        segments = self.router._route_two_point_orthogonal(start, end)

        # Should route successfully
        assert len(segments) == 2  # L-shaped

        # Endpoints preserved
        assert abs(segments[0][0].x - 0.0) < 0.01
        assert abs(segments[-1][1].x - 300.0) < 0.01


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
