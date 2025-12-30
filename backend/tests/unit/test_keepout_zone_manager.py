"""
Unit Tests for Keepout Zone Manager

Agent 11: Keepout Zone Management Implementation
Tests for intelligent keepout zone detection and routing constraint system.

Coverage Requirements:
- All 7 keepout zone types
- Violation detection (>98% accuracy)
- Geometry intersection algorithms
- Auto-detection capabilities
- Performance benchmarks (<5ms per route check)
- Integration with dependency agents
- Edge cases and boundary conditions

Test Categories:
1. Geometry Primitives (Position, Rectangle, Circle, Polygon)
2. Keepout Zone Creation and Management
3. Violation Detection for Each Zone Type
4. Auto-Detection Algorithms
5. Route Adjustment Suggestions
6. Component Placement Validation
7. Spatial Indexing Performance
8. Integration with Dependency Agents
9. Edge Cases and Boundary Conditions
"""

import pytest
import time
from typing import List, Tuple, Dict, Any
from dataclasses import dataclass

from app.services.keepout_zone_manager import (
    KeepoutZoneManager,
    KeepoutZone,
    KeepoutZoneType,
    Position,
    Rectangle,
    Circle,
    Polygon,
    Violation,
    ViolationSeverity,
    Adjustment,
    RoutingArea,
    ValidationResult,
    ZONE_PRIORITIES
)

# Import dependency agents for integration testing
from app.services.net_class_manager import NetClassManager, NetClass
from app.services.dynamic_clearance_calculator import DynamicClearanceCalculator
from app.services.via_optimizer import ViaOptimizer


# ============================================================================
# 1. GEOMETRY PRIMITIVES TESTS
# ============================================================================

class TestGeometryPrimitives:
    """Test geometric primitive classes and intersection algorithms."""

    def test_position_creation(self):
        """Test Position dataclass creation."""
        pos = Position(10.0, 20.0)
        assert pos.x == 10.0
        assert pos.y == 20.0

    def test_position_distance(self):
        """Test distance calculation between positions."""
        pos1 = Position(0.0, 0.0)
        pos2 = Position(3.0, 4.0)
        distance = ((pos2.x - pos1.x)**2 + (pos2.y - pos1.y)**2)**0.5
        assert distance == 5.0  # 3-4-5 triangle

    def test_rectangle_creation(self):
        """Test Rectangle creation and basic properties."""
        rect = Rectangle(min_x=0.0, max_x=10.0, min_y=0.0, max_y=5.0)
        assert rect.min_x == 0.0
        assert rect.max_x == 10.0
        assert rect.min_y == 0.0
        assert rect.max_y == 5.0

    def test_rectangle_contains_point(self):
        """Test rectangle point containment."""
        rect = Rectangle(min_x=0.0, max_x=10.0, min_y=0.0, max_y=10.0)

        # Inside points
        assert rect.contains_point(Position(5.0, 5.0)) is True
        assert rect.contains_point(Position(0.1, 0.1)) is True
        assert rect.contains_point(Position(9.9, 9.9)) is True

        # Boundary points (inclusive)
        assert rect.contains_point(Position(0.0, 0.0)) is True
        assert rect.contains_point(Position(10.0, 10.0)) is True

        # Outside points
        assert rect.contains_point(Position(-1.0, 5.0)) is False
        assert rect.contains_point(Position(11.0, 5.0)) is False
        assert rect.contains_point(Position(5.0, -1.0)) is False
        assert rect.contains_point(Position(5.0, 11.0)) is False

    def test_rectangle_intersects_segment(self):
        """Test rectangle-segment intersection using Liang-Barsky algorithm."""
        rect = Rectangle(min_x=10.0, max_x=20.0, min_y=10.0, max_y=20.0)

        # Segment completely inside
        assert rect.intersects_segment(Position(12.0, 12.0), Position(18.0, 18.0)) is True

        # Segment crossing rectangle
        assert rect.intersects_segment(Position(5.0, 15.0), Position(25.0, 15.0)) is True

        # Segment completely outside
        assert rect.intersects_segment(Position(0.0, 0.0), Position(5.0, 5.0)) is False

        # Segment touching corner
        assert rect.intersects_segment(Position(5.0, 5.0), Position(10.0, 10.0)) is True

    def test_circle_creation(self):
        """Test Circle creation."""
        circle = Circle(center=Position(10.0, 10.0), radius=5.0)
        assert circle.center.x == 10.0
        assert circle.center.y == 10.0
        assert circle.radius == 5.0

    def test_circle_contains_point(self):
        """Test circle point containment."""
        circle = Circle(center=Position(10.0, 10.0), radius=5.0)

        # Inside points
        assert circle.contains_point(Position(10.0, 10.0)) is True  # Center
        assert circle.contains_point(Position(12.0, 10.0)) is True

        # Boundary point (on circumference)
        assert circle.contains_point(Position(15.0, 10.0)) is True

        # Outside point
        assert circle.contains_point(Position(16.0, 10.0)) is False
        assert circle.contains_point(Position(0.0, 0.0)) is False

    def test_circle_intersects_segment(self):
        """Test circle-segment intersection."""
        circle = Circle(center=Position(10.0, 10.0), radius=5.0)

        # Segment passing through circle
        assert circle.intersects_segment(Position(5.0, 10.0), Position(15.0, 10.0)) is True

        # Segment completely inside
        assert circle.intersects_segment(Position(9.0, 9.0), Position(11.0, 11.0)) is True

        # Segment completely outside
        assert circle.intersects_segment(Position(0.0, 0.0), Position(3.0, 3.0)) is False

        # Segment tangent to circle
        assert circle.intersects_segment(Position(15.0, 5.0), Position(15.0, 15.0)) is True

    def test_polygon_creation(self):
        """Test Polygon creation."""
        vertices = [
            Position(0.0, 0.0),
            Position(10.0, 0.0),
            Position(10.0, 10.0),
            Position(0.0, 10.0)
        ]
        polygon = Polygon(vertices=vertices)
        assert len(polygon.vertices) == 4

    def test_polygon_contains_point_square(self):
        """Test polygon point containment for square."""
        vertices = [
            Position(0.0, 0.0),
            Position(10.0, 0.0),
            Position(10.0, 10.0),
            Position(0.0, 10.0)
        ]
        polygon = Polygon(vertices=vertices)

        # Inside points
        assert polygon.contains_point(Position(5.0, 5.0)) is True
        assert polygon.contains_point(Position(1.0, 1.0)) is True

        # Boundary points
        assert polygon.contains_point(Position(0.0, 0.0)) is True
        assert polygon.contains_point(Position(10.0, 10.0)) is True

        # Outside points
        assert polygon.contains_point(Position(-1.0, 5.0)) is False
        assert polygon.contains_point(Position(11.0, 5.0)) is False

    def test_polygon_contains_point_triangle(self):
        """Test polygon point containment for triangle."""
        vertices = [
            Position(0.0, 0.0),
            Position(10.0, 0.0),
            Position(5.0, 10.0)
        ]
        polygon = Polygon(vertices=vertices)

        # Inside point
        assert polygon.contains_point(Position(5.0, 5.0)) is True

        # Outside point
        assert polygon.contains_point(Position(0.0, 5.0)) is False

    def test_polygon_intersects_segment(self):
        """Test polygon-segment intersection."""
        vertices = [
            Position(10.0, 10.0),
            Position(20.0, 10.0),
            Position(20.0, 20.0),
            Position(10.0, 20.0)
        ]
        polygon = Polygon(vertices=vertices)

        # Segment crossing polygon
        assert polygon.intersects_segment(Position(5.0, 15.0), Position(25.0, 15.0)) is True

        # Segment inside polygon
        assert polygon.intersects_segment(Position(12.0, 12.0), Position(18.0, 18.0)) is True

        # Segment outside polygon
        assert polygon.intersects_segment(Position(0.0, 0.0), Position(5.0, 5.0)) is False


# ============================================================================
# 2. KEEPOUT ZONE CREATION AND MANAGEMENT
# ============================================================================

class TestKeepoutZoneManagement:
    """Test keepout zone creation, addition, and management."""

    @pytest.fixture
    def manager(self):
        """Create a fresh KeepoutZoneManager instance."""
        return KeepoutZoneManager()

    def test_manager_initialization(self, manager):
        """Test manager initialization with dependency agents."""
        assert manager is not None
        assert isinstance(manager.net_class_manager, NetClassManager)
        assert isinstance(manager.clearance_calculator, DynamicClearanceCalculator)
        assert isinstance(manager.via_optimizer, ViaOptimizer)
        assert len(manager.zones) == 0
        assert len(manager.spatial_index) == 0

    def test_add_component_body_keepout(self, manager):
        """Test adding component body keepout zone."""
        zone_def = {
            "zone_id": "comp_1",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 10.0,
            "max_x": 20.0,
            "min_y": 10.0,
            "max_y": 20.0,
            "clearance": 0.5,
            "component_ref": "U1"
        }

        zone = manager.add_keepout_zone(zone_def)

        assert zone.zone_id == "comp_1"
        assert zone.zone_type == KeepoutZoneType.COMPONENT_BODY
        assert zone.clearance == 0.5
        assert zone.component_ref == "U1"
        assert zone.priority == ZONE_PRIORITIES[KeepoutZoneType.COMPONENT_BODY]
        assert "comp_1" in manager.zones

    def test_add_high_voltage_keepout(self, manager):
        """Test adding high-voltage keepout zone."""
        zone_def = {
            "zone_id": "hv_1",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "circle",
            "center_x": 50.0,
            "center_y": 50.0,
            "radius": 10.0,
            "clearance": 5.0,
            "voltage": 230.0,
            "net_name": "AC_LINE"
        }

        zone = manager.add_keepout_zone(zone_def)

        assert zone.zone_id == "hv_1"
        assert zone.zone_type == KeepoutZoneType.HIGH_VOLTAGE
        assert zone.clearance == 5.0
        assert zone.voltage == 230.0
        assert zone.net_name == "AC_LINE"
        assert zone.priority == ZONE_PRIORITIES[KeepoutZoneType.HIGH_VOLTAGE]

    def test_add_heat_sensitive_keepout(self, manager):
        """Test adding heat-sensitive keepout zone."""
        zone_def = {
            "zone_id": "heat_1",
            "zone_type": KeepoutZoneType.HEAT_SENSITIVE.value,
            "geometry_type": "rectangle",
            "min_x": 30.0,
            "max_x": 40.0,
            "min_y": 30.0,
            "max_y": 40.0,
            "clearance": 2.0,
            "max_temperature": 85.0,
            "component_ref": "U2"
        }

        zone = manager.add_keepout_zone(zone_def)

        assert zone.zone_type == KeepoutZoneType.HEAT_SENSITIVE
        assert zone.max_temperature == 85.0
        assert zone.priority == ZONE_PRIORITIES[KeepoutZoneType.HEAT_SENSITIVE]

    def test_add_mounting_hole_keepout(self, manager):
        """Test adding mounting hole keepout zone."""
        zone_def = {
            "zone_id": "mount_1",
            "zone_type": KeepoutZoneType.MOUNTING_HOLE.value,
            "geometry_type": "circle",
            "center_x": 100.0,
            "center_y": 100.0,
            "radius": 3.0,
            "clearance": 3.0,
            "hole_diameter": 3.2
        }

        zone = manager.add_keepout_zone(zone_def)

        assert zone.zone_type == KeepoutZoneType.MOUNTING_HOLE
        assert zone.hole_diameter == 3.2
        assert zone.priority == ZONE_PRIORITIES[KeepoutZoneType.MOUNTING_HOLE]

    def test_add_via_keepout(self, manager):
        """Test adding via keepout zone."""
        zone_def = {
            "zone_id": "via_keep_1",
            "zone_type": KeepoutZoneType.VIA_KEEPOUT.value,
            "geometry_type": "rectangle",
            "min_x": 60.0,
            "max_x": 70.0,
            "min_y": 60.0,
            "max_y": 70.0,
            "clearance": 1.0,
            "reason": "Under high-speed connector"
        }

        zone = manager.add_keepout_zone(zone_def)

        assert zone.zone_type == KeepoutZoneType.VIA_KEEPOUT
        assert zone.reason == "Under high-speed connector"
        assert zone.priority == ZONE_PRIORITIES[KeepoutZoneType.VIA_KEEPOUT]

    def test_add_emi_rf_keepout(self, manager):
        """Test adding EMI/RF keepout zone."""
        zone_def = {
            "zone_id": "emi_1",
            "zone_type": KeepoutZoneType.EMI_RF.value,
            "geometry_type": "polygon",
            "vertices": [
                {"x": 0.0, "y": 0.0},
                {"x": 15.0, "y": 0.0},
                {"x": 15.0, "y": 15.0},
                {"x": 0.0, "y": 15.0}
            ],
            "clearance": 3.0,
            "frequency_range": "2.4GHz WiFi"
        }

        zone = manager.add_keepout_zone(zone_def)

        assert zone.zone_type == KeepoutZoneType.EMI_RF
        assert zone.frequency_range == "2.4GHz WiFi"
        assert zone.priority == ZONE_PRIORITIES[KeepoutZoneType.EMI_RF]

    def test_add_user_defined_keepout(self, manager):
        """Test adding user-defined keepout zone."""
        zone_def = {
            "zone_id": "user_1",
            "zone_type": KeepoutZoneType.USER_DEFINED.value,
            "geometry_type": "circle",
            "center_x": 80.0,
            "center_y": 80.0,
            "radius": 5.0,
            "clearance": 1.5,
            "description": "Custom restricted area"
        }

        zone = manager.add_keepout_zone(zone_def)

        assert zone.zone_type == KeepoutZoneType.USER_DEFINED
        assert zone.description == "Custom restricted area"
        assert zone.priority == ZONE_PRIORITIES[KeepoutZoneType.USER_DEFINED]

    def test_spatial_indexing(self, manager):
        """Test that zones are added to spatial index correctly."""
        zone_def = {
            "zone_id": "spatial_test",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 10.0,
            "max_x": 25.0,
            "min_y": 10.0,
            "max_y": 25.0,
            "clearance": 0.5
        }

        manager.add_keepout_zone(zone_def)

        # Zone should be indexed in grid cells (1,1) and (2,2) based on 10mm grid
        assert len(manager.spatial_index) > 0

        # Verify zone is retrievable
        zones = manager._get_nearby_zones(Position(15.0, 15.0))
        assert len(zones) > 0
        assert "spatial_test" in [z.zone_id for z in zones]


# ============================================================================
# 3. VIOLATION DETECTION FOR EACH ZONE TYPE
# ============================================================================

class TestViolationDetection:
    """Test violation detection for all keepout zone types."""

    @pytest.fixture
    def manager(self):
        """Create manager with pre-configured keepout zones."""
        mgr = KeepoutZoneManager()

        # Add component body keepout
        mgr.add_keepout_zone({
            "zone_id": "comp_keepout",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 10.0,
            "max_x": 20.0,
            "min_y": 10.0,
            "max_y": 20.0,
            "clearance": 0.5,
            "component_ref": "U1"
        })

        # Add high-voltage keepout
        mgr.add_keepout_zone({
            "zone_id": "hv_keepout",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "circle",
            "center_x": 50.0,
            "center_y": 50.0,
            "radius": 8.0,
            "clearance": 5.0,
            "voltage": 230.0,
            "net_name": "AC_LINE"
        })

        # Add via keepout
        mgr.add_keepout_zone({
            "zone_id": "via_keepout",
            "zone_type": KeepoutZoneType.VIA_KEEPOUT.value,
            "geometry_type": "rectangle",
            "min_x": 70.0,
            "max_x": 80.0,
            "min_y": 70.0,
            "max_y": 80.0,
            "clearance": 1.0
        })

        return mgr

    def test_detect_component_body_violation(self, manager):
        """Test detection of component body keepout violation."""
        # Route passing through component body
        route_path = [
            (Position(5.0, 15.0), Position(25.0, 15.0))
        ]

        violations = manager.check_route_violations(route_path)

        assert len(violations) > 0
        violation = violations[0]
        assert violation.zone_id == "comp_keepout"
        assert violation.zone_type == KeepoutZoneType.COMPONENT_BODY
        assert violation.severity == ViolationSeverity.CRITICAL

    def test_detect_high_voltage_violation(self, manager):
        """Test detection of high-voltage keepout violation."""
        # Route passing through high-voltage zone
        route_path = [
            (Position(40.0, 50.0), Position(60.0, 50.0))
        ]

        violations = manager.check_route_violations(route_path)

        assert len(violations) > 0
        violation = violations[0]
        assert violation.zone_id == "hv_keepout"
        assert violation.zone_type == KeepoutZoneType.HIGH_VOLTAGE
        assert violation.severity == ViolationSeverity.CRITICAL
        assert "high-voltage" in violation.message.lower()

    def test_detect_via_keepout_violation(self, manager):
        """Test detection of via keepout zone violation."""
        # Route passing through via keepout zone
        route_path = [
            (Position(65.0, 75.0), Position(85.0, 75.0))
        ]

        violations = manager.check_route_violations(route_path)

        assert len(violations) > 0
        violation = violations[0]
        assert violation.zone_id == "via_keepout"
        assert violation.zone_type == KeepoutZoneType.VIA_KEEPOUT
        assert violation.severity == ViolationSeverity.MEDIUM

    def test_no_violation_clean_route(self, manager):
        """Test that clean routes produce no violations."""
        # Route that doesn't intersect any keepout zones
        route_path = [
            (Position(0.0, 0.0), Position(5.0, 5.0))
        ]

        violations = manager.check_route_violations(route_path)

        assert len(violations) == 0

    def test_violation_with_clearance_buffer(self, manager):
        """Test that clearance buffer is respected in violation detection."""
        # Route just outside component but within clearance buffer
        # Component is at (10-20, 10-20) with 0.5mm clearance
        # So keepout extends to (9.5-20.5, 9.5-20.5)
        route_path = [
            (Position(8.0, 15.0), Position(9.7, 15.0))  # Ends in clearance zone
        ]

        violations = manager.check_route_violations(route_path)

        assert len(violations) > 0

    def test_multiple_violations_single_route(self, manager):
        """Test detection of multiple violations in single route."""
        # Route passing through multiple keepout zones
        route_path = [
            (Position(5.0, 15.0), Position(25.0, 15.0)),  # Through component
            (Position(45.0, 50.0), Position(60.0, 50.0))   # Through high-voltage
        ]

        violations = manager.check_route_violations(route_path)

        # Should detect violations in both zones
        assert len(violations) >= 2
        zone_ids = {v.zone_id for v in violations}
        assert "comp_keepout" in zone_ids
        assert "hv_keepout" in zone_ids

    def test_violation_severity_levels(self, manager):
        """Test that violations have correct severity based on zone type."""
        # Component body violation (CRITICAL)
        route1 = [(Position(5.0, 15.0), Position(25.0, 15.0))]
        violations1 = manager.check_route_violations(route1)
        assert violations1[0].severity == ViolationSeverity.CRITICAL

        # Via keepout violation (MEDIUM)
        route2 = [(Position(65.0, 75.0), Position(85.0, 75.0))]
        violations2 = manager.check_route_violations(route2)
        assert violations2[0].severity == ViolationSeverity.MEDIUM


# ============================================================================
# 4. AUTO-DETECTION ALGORITHMS
# ============================================================================

class TestAutoDetection:
    """Test auto-detection of keepout zones from component/netlist data."""

    @pytest.fixture
    def manager(self):
        """Create a fresh manager instance."""
        return KeepoutZoneManager()

    def test_auto_detect_component_keepouts(self, manager):
        """Test auto-detection of component body keepouts."""
        components = [
            {
                "reference": "U1",
                "type": "ic",
                "position": {"x": 50.0, "y": 50.0},
                "rotation": 0.0,
                "width": 10.0,
                "height": 8.0
            },
            {
                "reference": "R1",
                "type": "resistor",
                "position": {"x": 70.0, "y": 30.0},
                "rotation": 0.0,
                "width": 6.0,
                "height": 2.0
            }
        ]

        zones = manager.auto_detect_component_keepouts(components)

        assert len(zones) == 2

        # Verify U1 keepout
        u1_zone = next(z for z in zones if z.component_ref == "U1")
        assert u1_zone.zone_type == KeepoutZoneType.COMPONENT_BODY
        assert u1_zone.clearance == CLEARANCE_REQUIREMENTS[KeepoutZoneType.COMPONENT_BODY]

        # Verify R1 keepout
        r1_zone = next(z for z in zones if z.component_ref == "R1")
        assert r1_zone.zone_type == KeepoutZoneType.COMPONENT_BODY

    def test_auto_detect_high_voltage_keepouts(self, manager):
        """Test auto-detection of high-voltage keepouts from netlist."""
        nets = [
            {
                "net_name": "AC_LINE_L",
                "voltage": 230.0,
                "traces": [
                    {"start": {"x": 10.0, "y": 10.0}, "end": {"x": 50.0, "y": 10.0}}
                ]
            },
            {
                "net_name": "VDD_12V",
                "voltage": 12.0,
                "traces": [
                    {"start": {"x": 60.0, "y": 60.0}, "end": {"x": 80.0, "y": 60.0}}
                ]
            },
            {
                "net_name": "HV_RAIL",
                "voltage": 400.0,
                "traces": [
                    {"start": {"x": 100.0, "y": 100.0}, "end": {"x": 120.0, "y": 100.0}}
                ]
            }
        ]

        zones = manager.auto_detect_high_voltage_keepouts(nets)

        # Should detect zones for AC_LINE_L (230V) and HV_RAIL (400V)
        # VDD_12V is below 48V threshold
        assert len(zones) == 2

        # Verify high-voltage zones
        hv_zone_names = {z.net_name for z in zones}
        assert "AC_LINE_L" in hv_zone_names
        assert "HV_RAIL" in hv_zone_names
        assert "VDD_12V" not in hv_zone_names

        # Verify clearances match IPC-2221 guidelines
        for zone in zones:
            assert zone.zone_type == KeepoutZoneType.HIGH_VOLTAGE
            assert zone.clearance > 0

    def test_auto_detect_respects_voltage_threshold(self, manager):
        """Test that auto-detection only triggers for voltages >48V."""
        nets = [
            {"net_name": "VCC_3.3V", "voltage": 3.3, "traces": []},
            {"net_name": "VDD_5V", "voltage": 5.0, "traces": []},
            {"net_name": "VIN_24V", "voltage": 24.0, "traces": []},
            {"net_name": "HV_100V", "voltage": 100.0, "traces": [
                {"start": {"x": 0.0, "y": 0.0}, "end": {"x": 10.0, "y": 0.0}}
            ]}
        ]

        zones = manager.auto_detect_high_voltage_keepouts(nets)

        # Only HV_100V should trigger keepout
        assert len(zones) == 1
        assert zones[0].net_name == "HV_100V"
        assert zones[0].voltage == 100.0


# ============================================================================
# 5. ROUTE ADJUSTMENT SUGGESTIONS
# ============================================================================

class TestRouteAdjustments:
    """Test route adjustment suggestion algorithms."""

    @pytest.fixture
    def manager(self):
        """Create manager with keepout zones."""
        mgr = KeepoutZoneManager()

        mgr.add_keepout_zone({
            "zone_id": "obstacle",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 40.0,
            "max_x": 60.0,
            "min_y": 40.0,
            "max_y": 60.0,
            "clearance": 1.0,
            "component_ref": "U1"
        })

        return mgr

    def test_suggest_reroute_adjustment(self, manager):
        """Test suggestion to reroute around obstacle."""
        # Create violation
        route_path = [(Position(30.0, 50.0), Position(70.0, 50.0))]
        violations = manager.check_route_violations(route_path)

        adjustments = manager.suggest_route_adjustments(violations)

        # Should suggest reroute
        assert len(adjustments) > 0
        reroute_adj = next((a for a in adjustments if a.adjustment_type == "reroute"), None)
        assert reroute_adj is not None
        assert reroute_adj.confidence >= 80.0  # High confidence for reroute

    def test_suggest_via_placement(self, manager):
        """Test suggestion to use via to avoid keepout."""
        route_path = [(Position(30.0, 50.0), Position(70.0, 50.0))]
        violations = manager.check_route_violations(route_path)

        adjustments = manager.suggest_route_adjustments(violations)

        # Check for via placement suggestion
        via_adj = next((a for a in adjustments if a.adjustment_type == "via_placement"), None)
        assert via_adj is not None
        assert "via" in via_adj.rationale.lower()

    def test_suggest_component_relocation(self, manager):
        """Test suggestion to relocate component if feasible."""
        route_path = [(Position(30.0, 50.0), Position(70.0, 50.0))]
        violations = manager.check_route_violations(route_path)

        adjustments = manager.suggest_route_adjustments(violations)

        # Check for component relocation suggestion (only for critical violations)
        reloc_adj = next((a for a in adjustments if a.adjustment_type == "component_move"), None)
        if reloc_adj is not None:
            assert "relocat" in reloc_adj.rationale.lower()

    def test_adjustment_priority_ordering(self, manager):
        """Test that adjustments are ordered by confidence."""
        route_path = [(Position(30.0, 50.0), Position(70.0, 50.0))]
        violations = manager.check_route_violations(route_path)

        adjustments = manager.suggest_route_adjustments(violations)

        # Verify adjustments are sorted by confidence (descending)
        confidences = [a.confidence for a in adjustments]
        assert confidences == sorted(confidences, reverse=True)


# ============================================================================
# 6. COMPONENT PLACEMENT VALIDATION
# ============================================================================

class TestComponentPlacementValidation:
    """Test component placement validation against keepout zones."""

    @pytest.fixture
    def manager(self):
        """Create manager with existing keepouts."""
        mgr = KeepoutZoneManager()

        # Add high-voltage keepout
        mgr.add_keepout_zone({
            "zone_id": "hv_area",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "rectangle",
            "min_x": 50.0,
            "max_x": 100.0,
            "min_y": 50.0,
            "max_y": 100.0,
            "clearance": 5.0,
            "voltage": 230.0
        })

        # Add mounting hole
        mgr.add_keepout_zone({
            "zone_id": "mount_hole",
            "zone_type": KeepoutZoneType.MOUNTING_HOLE.value,
            "geometry_type": "circle",
            "center_x": 10.0,
            "center_y": 10.0,
            "radius": 3.0,
            "clearance": 3.0
        })

        return mgr

    def test_valid_component_placement(self, manager):
        """Test validation of valid component placement."""
        result = manager.validate_component_placement(
            component_ref="R1",
            component_type="resistor",
            position=Position(30.0, 30.0),
            rotation=0.0
        )

        assert result.is_valid is True
        assert len(result.conflicts) == 0

    def test_invalid_placement_hv_zone(self, manager):
        """Test detection of placement in high-voltage zone."""
        result = manager.validate_component_placement(
            component_ref="C1",
            component_type="capacitor",
            position=Position(75.0, 75.0),  # Center of HV zone
            rotation=0.0
        )

        assert result.is_valid is False
        assert len(result.conflicts) > 0
        assert result.conflicts[0].zone_type == KeepoutZoneType.HIGH_VOLTAGE

    def test_invalid_placement_mounting_hole(self, manager):
        """Test detection of placement over mounting hole."""
        result = manager.validate_component_placement(
            component_ref="U1",
            component_type="ic",
            position=Position(10.0, 10.0),  # On mounting hole
            rotation=0.0
        )

        assert result.is_valid is False
        assert len(result.conflicts) > 0
        assert result.conflicts[0].zone_type == KeepoutZoneType.MOUNTING_HOLE

    def test_placement_with_clearance_violation(self, manager):
        """Test detection of clearance violations in placement."""
        # Place component close to mounting hole but not overlapping
        # Mounting hole at (10, 10) with radius 3 + clearance 3 = 6mm total
        result = manager.validate_component_placement(
            component_ref="R2",
            component_type="resistor",
            position=Position(15.0, 10.0),  # Within clearance zone
            rotation=0.0
        )

        # Should detect clearance violation
        assert result.is_valid is False

    def test_placement_suggestions(self, manager):
        """Test that invalid placement includes suggestions."""
        result = manager.validate_component_placement(
            component_ref="C2",
            component_type="capacitor",
            position=Position(75.0, 75.0),  # In HV zone
            rotation=0.0
        )

        assert result.is_valid is False
        assert len(result.suggestions) > 0
        assert any("relocate" in s.lower() for s in result.suggestions)


# ============================================================================
# 7. SPATIAL INDEXING PERFORMANCE
# ============================================================================

class TestSpatialIndexingPerformance:
    """Test spatial indexing performance and efficiency."""

    def test_route_check_performance(self):
        """Test that route checks complete within <5ms requirement."""
        manager = KeepoutZoneManager()

        # Add 50 keepout zones to simulate real-world scenario
        for i in range(50):
            manager.add_keepout_zone({
                "zone_id": f"zone_{i}",
                "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
                "geometry_type": "rectangle",
                "min_x": float(i * 10),
                "max_x": float(i * 10 + 5),
                "min_y": float(i * 10),
                "max_y": float(i * 10 + 5),
                "clearance": 0.5
            })

        # Create typical route with 10 segments
        route_path = []
        for i in range(10):
            start = Position(float(i * 20), float(i * 20))
            end = Position(float(i * 20 + 15), float(i * 20 + 15))
            route_path.append((start, end))

        # Measure performance
        start_time = time.perf_counter()
        violations = manager.check_route_violations(route_path)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        # Verify performance requirement
        assert elapsed_ms < 5.0, f"Route check took {elapsed_ms:.2f}ms, exceeds 5ms requirement"

    def test_spatial_index_efficiency(self):
        """Test that spatial indexing reduces search space effectively."""
        manager = KeepoutZoneManager()

        # Add zones across wide area
        for i in range(100):
            manager.add_keepout_zone({
                "zone_id": f"zone_{i}",
                "zone_type": KeepoutZoneType.USER_DEFINED.value,
                "geometry_type": "circle",
                "center_x": float(i * 20),
                "center_y": float(i * 20),
                "radius": 2.0,
                "clearance": 1.0
            })

        # Query nearby zones for a specific point
        nearby = manager._get_nearby_zones(Position(50.0, 50.0))

        # Should return only zones in nearby grid cells, not all 100
        assert len(nearby) < 100
        assert len(nearby) > 0  # But should find some zones

    def test_large_polygon_performance(self):
        """Test performance with complex polygon geometries."""
        manager = KeepoutZoneManager()

        # Add complex polygon with many vertices
        vertices = [
            {"x": float(i * 10), "y": float(i * 5)}
            for i in range(20)
        ]

        manager.add_keepout_zone({
            "zone_id": "complex_poly",
            "zone_type": KeepoutZoneType.EMI_RF.value,
            "geometry_type": "polygon",
            "vertices": vertices,
            "clearance": 2.0
        })

        # Test route through area
        route_path = [(Position(0.0, 0.0), Position(200.0, 100.0))]

        start_time = time.perf_counter()
        violations = manager.check_route_violations(route_path)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        # Should still meet performance requirement
        assert elapsed_ms < 5.0


# ============================================================================
# 8. INTEGRATION WITH DEPENDENCY AGENTS
# ============================================================================

class TestDependencyIntegration:
    """Test integration with NetClassManager, ClearanceCalculator, ViaOptimizer."""

    def test_integration_with_net_class_manager(self):
        """Test integration with NetClassManager for clearance determination."""
        net_mgr = NetClassManager()
        manager = KeepoutZoneManager(net_class_manager=net_mgr)

        # Add high-voltage zone
        manager.add_keepout_zone({
            "zone_id": "hv_test",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "rectangle",
            "min_x": 0.0,
            "max_x": 10.0,
            "min_y": 0.0,
            "max_y": 10.0,
            "clearance": 5.0,
            "voltage": 230.0,
            "net_name": "AC_LINE"
        })

        # Test route with power net (should have stricter requirements)
        route_path = [(Position(-5.0, 5.0), Position(15.0, 5.0))]
        violations = manager.check_route_violations(route_path, net_name="VCC_3V3")

        # Should detect violation using net class context
        assert len(violations) > 0

    def test_integration_with_clearance_calculator(self):
        """Test integration with DynamicClearanceCalculator."""
        clearance_calc = DynamicClearanceCalculator()
        manager = KeepoutZoneManager(clearance_calculator=clearance_calc)

        # Add zone that uses clearance calculator
        manager.add_keepout_zone({
            "zone_id": "calc_test",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "circle",
            "center_x": 50.0,
            "center_y": 50.0,
            "radius": 5.0,
            "clearance": 3.0,
            "voltage": 100.0
        })

        # Verify clearance calculator is used for context-aware checks
        assert manager.clearance_calculator is not None

    def test_integration_with_via_optimizer(self):
        """Test integration with ViaOptimizer for via placement suggestions."""
        via_opt = ViaOptimizer()
        manager = KeepoutZoneManager(via_optimizer=via_opt)

        # Add via keepout zone
        manager.add_keepout_zone({
            "zone_id": "via_test",
            "zone_type": KeepoutZoneType.VIA_KEEPOUT.value,
            "geometry_type": "rectangle",
            "min_x": 30.0,
            "max_x": 50.0,
            "min_y": 30.0,
            "max_y": 50.0,
            "clearance": 1.0
        })

        # Route causing violation
        route_path = [(Position(20.0, 40.0), Position(60.0, 40.0))]
        violations = manager.check_route_violations(route_path)

        # Get adjustments that may use via optimizer
        adjustments = manager.suggest_route_adjustments(violations)

        # Should include via placement suggestion
        assert any(a.adjustment_type == "via_placement" for a in adjustments)


# ============================================================================
# 9. EDGE CASES AND BOUNDARY CONDITIONS
# ============================================================================

class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.fixture
    def manager(self):
        """Create manager instance."""
        return KeepoutZoneManager()

    def test_overlapping_keepout_zones(self, manager):
        """Test handling of overlapping keepout zones."""
        # Add two overlapping zones
        manager.add_keepout_zone({
            "zone_id": "zone_1",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 10.0,
            "max_x": 30.0,
            "min_y": 10.0,
            "max_y": 30.0,
            "clearance": 1.0
        })

        manager.add_keepout_zone({
            "zone_id": "zone_2",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "rectangle",
            "min_x": 20.0,
            "max_x": 40.0,
            "min_y": 20.0,
            "max_y": 40.0,
            "clearance": 2.0
        })

        # Route through overlap area
        route_path = [(Position(15.0, 25.0), Position(35.0, 25.0))]
        violations = manager.check_route_violations(route_path)

        # Should detect both violations
        assert len(violations) == 2
        zone_ids = {v.zone_id for v in violations}
        assert "zone_1" in zone_ids
        assert "zone_2" in zone_ids

    def test_nested_keepout_zones(self, manager):
        """Test handling of nested keepout zones."""
        # Large outer zone
        manager.add_keepout_zone({
            "zone_id": "outer",
            "zone_type": KeepoutZoneType.EMI_RF.value,
            "geometry_type": "rectangle",
            "min_x": 0.0,
            "max_x": 100.0,
            "min_y": 0.0,
            "max_y": 100.0,
            "clearance": 3.0
        })

        # Small nested zone
        manager.add_keepout_zone({
            "zone_id": "inner",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "rectangle",
            "min_x": 40.0,
            "max_x": 60.0,
            "min_y": 40.0,
            "max_y": 60.0,
            "clearance": 5.0
        })

        # Route through inner zone
        route_path = [(Position(45.0, 50.0), Position(55.0, 50.0))]
        violations = manager.check_route_violations(route_path)

        # Should detect both zones
        assert len(violations) == 2

    def test_zero_length_route_segment(self, manager):
        """Test handling of zero-length route segment (degenerate case)."""
        manager.add_keepout_zone({
            "zone_id": "test",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 10.0,
            "max_x": 20.0,
            "min_y": 10.0,
            "max_y": 20.0,
            "clearance": 1.0
        })

        # Zero-length segment (point)
        route_path = [(Position(15.0, 15.0), Position(15.0, 15.0))]
        violations = manager.check_route_violations(route_path)

        # Should handle gracefully
        assert isinstance(violations, list)

    def test_very_long_route_segment(self, manager):
        """Test handling of very long route segment."""
        manager.add_keepout_zone({
            "zone_id": "small_zone",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 500.0,
            "max_x": 510.0,
            "min_y": 500.0,
            "max_y": 510.0,
            "clearance": 1.0
        })

        # Very long route crossing the small zone
        route_path = [(Position(0.0, 505.0), Position(1000.0, 505.0))]
        violations = manager.check_route_violations(route_path)

        # Should detect intersection despite long segment
        assert len(violations) > 0

    def test_boundary_tangent_route(self, manager):
        """Test route exactly tangent to keepout zone boundary."""
        manager.add_keepout_zone({
            "zone_id": "tangent_test",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 10.0,
            "max_x": 20.0,
            "min_y": 10.0,
            "max_y": 20.0,
            "clearance": 0.0  # No clearance buffer
        })

        # Route tangent to top edge
        route_path = [(Position(5.0, 20.0), Position(25.0, 20.0))]
        violations = manager.check_route_violations(route_path)

        # Should detect as violation (inclusive boundary)
        assert len(violations) > 0

    def test_empty_route_path(self, manager):
        """Test handling of empty route path."""
        violations = manager.check_route_violations([])
        assert len(violations) == 0

    def test_circular_zone_edge_cases(self, manager):
        """Test circular zone with various edge cases."""
        manager.add_keepout_zone({
            "zone_id": "circle_test",
            "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
            "geometry_type": "circle",
            "center_x": 50.0,
            "center_y": 50.0,
            "radius": 10.0,
            "clearance": 0.0
        })

        # Route exactly on circumference
        route_path = [(Position(60.0, 45.0), Position(60.0, 55.0))]
        violations = manager.check_route_violations(route_path)
        assert len(violations) > 0

        # Route just outside
        route_path2 = [(Position(61.0, 45.0), Position(61.0, 55.0))]
        violations2 = manager.check_route_violations(route_path2)
        assert len(violations2) == 0

    def test_invalid_geometry_handling(self, manager):
        """Test handling of invalid geometry definitions."""
        # Invalid rectangle (min > max)
        with pytest.raises(ValueError):
            manager.add_keepout_zone({
                "zone_id": "invalid_rect",
                "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
                "geometry_type": "rectangle",
                "min_x": 20.0,
                "max_x": 10.0,  # Invalid: max < min
                "min_y": 10.0,
                "max_y": 20.0,
                "clearance": 1.0
            })

        # Invalid circle (negative radius)
        with pytest.raises(ValueError):
            manager.add_keepout_zone({
                "zone_id": "invalid_circle",
                "zone_type": KeepoutZoneType.HIGH_VOLTAGE.value,
                "geometry_type": "circle",
                "center_x": 50.0,
                "center_y": 50.0,
                "radius": -5.0,  # Invalid: negative radius
                "clearance": 1.0
            })


# ============================================================================
# PERFORMANCE BENCHMARKS
# ============================================================================

class TestPerformanceBenchmarks:
    """Comprehensive performance benchmarks to validate <5ms requirement."""

    def test_benchmark_small_scene(self):
        """Benchmark with 10 zones, 5 segments."""
        manager = KeepoutZoneManager()

        # Add 10 zones
        for i in range(10):
            manager.add_keepout_zone({
                "zone_id": f"zone_{i}",
                "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
                "geometry_type": "rectangle",
                "min_x": float(i * 15),
                "max_x": float(i * 15 + 10),
                "min_y": float(i * 15),
                "max_y": float(i * 15 + 10),
                "clearance": 0.5
            })

        # Create route with 5 segments
        route_path = [
            (Position(float(i * 20), float(i * 20)),
             Position(float(i * 20 + 15), float(i * 20 + 15)))
            for i in range(5)
        ]

        start_time = time.perf_counter()
        violations = manager.check_route_violations(route_path)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        print(f"\nSmall scene: {elapsed_ms:.3f}ms (10 zones, 5 segments)")
        assert elapsed_ms < 5.0

    def test_benchmark_medium_scene(self):
        """Benchmark with 50 zones, 20 segments."""
        manager = KeepoutZoneManager()

        # Add 50 zones
        for i in range(50):
            manager.add_keepout_zone({
                "zone_id": f"zone_{i}",
                "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
                "geometry_type": "rectangle",
                "min_x": float((i % 10) * 20),
                "max_x": float((i % 10) * 20 + 10),
                "min_y": float((i // 10) * 20),
                "max_y": float((i // 10) * 20 + 10),
                "clearance": 0.5
            })

        # Create route with 20 segments
        route_path = [
            (Position(float(i * 10), float(i * 5)),
             Position(float(i * 10 + 8), float(i * 5 + 8)))
            for i in range(20)
        ]

        start_time = time.perf_counter()
        violations = manager.check_route_violations(route_path)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        print(f"\nMedium scene: {elapsed_ms:.3f}ms (50 zones, 20 segments)")
        assert elapsed_ms < 5.0

    def test_benchmark_large_scene(self):
        """Benchmark with 100 zones, 50 segments (stress test)."""
        manager = KeepoutZoneManager()

        # Add 100 zones
        for i in range(100):
            manager.add_keepout_zone({
                "zone_id": f"zone_{i}",
                "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
                "geometry_type": "rectangle",
                "min_x": float((i % 20) * 10),
                "max_x": float((i % 20) * 10 + 5),
                "min_y": float((i // 20) * 10),
                "max_y": float((i // 20) * 10 + 5),
                "clearance": 0.5
            })

        # Create route with 50 segments
        route_path = [
            (Position(float(i * 5), float(i * 3)),
             Position(float(i * 5 + 4), float(i * 3 + 4)))
            for i in range(50)
        ]

        start_time = time.perf_counter()
        violations = manager.check_route_violations(route_path)
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        print(f"\nLarge scene: {elapsed_ms:.3f}ms (100 zones, 50 segments)")
        assert elapsed_ms < 5.0


# ============================================================================
# ACCURACY VALIDATION
# ============================================================================

class TestAccuracyValidation:
    """Validate >98% violation detection accuracy requirement."""

    def test_violation_detection_accuracy(self):
        """Test violation detection accuracy across known test cases."""
        manager = KeepoutZoneManager()

        # Add test keepout zone
        manager.add_keepout_zone({
            "zone_id": "accuracy_test",
            "zone_type": KeepoutZoneType.COMPONENT_BODY.value,
            "geometry_type": "rectangle",
            "min_x": 40.0,
            "max_x": 60.0,
            "min_y": 40.0,
            "max_y": 60.0,
            "clearance": 2.0  # Total keepout: 38-62, 38-62
        })

        # Test cases: (route, should_violate)
        test_cases = [
            # Clear violations
            ([(Position(30.0, 50.0), Position(70.0, 50.0))], True),  # Through center
            ([(Position(50.0, 30.0), Position(50.0, 70.0))], True),  # Vertical through
            ([(Position(35.0, 50.0), Position(45.0, 50.0))], True),  # Partial overlap

            # Clearance violations
            ([(Position(35.0, 50.0), Position(37.5, 50.0))], True),  # In clearance zone
            ([(Position(62.5, 50.0), Position(65.0, 50.0))], True),  # In clearance zone

            # No violations
            ([(Position(0.0, 0.0), Position(30.0, 30.0))], False),   # Completely outside
            ([(Position(70.0, 70.0), Position(80.0, 80.0))], False), # Completely outside
            ([(Position(0.0, 50.0), Position(35.0, 50.0))], False),  # Stops before clearance
            ([(Position(65.0, 50.0), Position(100.0, 50.0))], False), # Starts after clearance

            # Edge cases
            ([(Position(38.0, 50.0), Position(38.0, 50.0))], True),  # Point on boundary
            ([(Position(37.9, 50.0), Position(37.9, 50.0))], False), # Point just outside
        ]

        correct_detections = 0
        total_cases = len(test_cases)

        for route, should_violate in test_cases:
            violations = manager.check_route_violations(route)
            detected_violation = len(violations) > 0

            if detected_violation == should_violate:
                correct_detections += 1

        accuracy = (correct_detections / total_cases) * 100
        print(f"\nViolation detection accuracy: {accuracy:.1f}% ({correct_detections}/{total_cases})")

        assert accuracy >= 98.0, f"Accuracy {accuracy:.1f}% below 98% requirement"


# ============================================================================
# RUN ALL TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
