"""
Spatial Utilities for PCB Wire Routing
=====================================

Comprehensive geometric utilities for collision detection, spatial calculations,
and wire routing in PCB schematics.

Author: PCB Agent v2
Date: January 2025
"""

from dataclasses import dataclass
from typing import Tuple, List, Optional
import math


@dataclass
class Position:
    """2D position in schematic space (mm units)."""
    x: float
    y: float

    def __iter__(self):
        """Allow unpacking: x, y = position"""
        return iter((self.x, self.y))

    def __add__(self, other: 'Position') -> 'Position':
        """Vector addition."""
        return Position(self.x + other.x, self.y + other.y)

    def __sub__(self, other: 'Position') -> 'Position':
        """Vector subtraction."""
        return Position(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> 'Position':
        """Scalar multiplication."""
        return Position(self.x * scalar, self.y * scalar)

    def __repr__(self) -> str:
        return f"Position({self.x:.2f}, {self.y:.2f})"


@dataclass
class BoundingBox:
    """
    Axis-aligned bounding box for components.

    Coordinates represent the center of the box.
    """
    x: float  # center x
    y: float  # center y
    width: float
    height: float

    @property
    def min_x(self) -> float:
        """Left edge of bounding box."""
        return self.x - self.width / 2

    @property
    def max_x(self) -> float:
        """Right edge of bounding box."""
        return self.x + self.width / 2

    @property
    def min_y(self) -> float:
        """Bottom edge of bounding box."""
        return self.y - self.height / 2

    @property
    def max_y(self) -> float:
        """Top edge of bounding box."""
        return self.y + self.height / 2

    def expand(self, amount: float) -> 'BoundingBox':
        """
        Create a new bounding box expanded by the given amount.

        Args:
            amount: Amount to expand in all directions (mm)

        Returns:
            New expanded bounding box
        """
        return BoundingBox(
            x=self.x,
            y=self.y,
            width=self.width + 2 * amount,
            height=self.height + 2 * amount
        )

    def __repr__(self) -> str:
        return f"BBox(center=({self.x:.2f}, {self.y:.2f}), size={self.width:.2f}x{self.height:.2f})"


class SpatialUtils:
    """Utility class for spatial calculations and collision detection."""

    # Component size database (width x height in mm)
    COMPONENT_SIZES = {
        'resistor': (20.0, 10.0),
        'capacitor': (8.0, 16.0),
        'led': (15.0, 12.0),
        'diode': (15.0, 10.0),
        'microcontroller': (30.0, 40.0),
        'ic': (25.0, 30.0),
        'default': (20.0, 20.0)
    }

    @staticmethod
    def calculate_component_bbox(
        component_type: str,
        position: Tuple[float, float],
        rotation: int = 0
    ) -> BoundingBox:
        """
        Calculate bounding box for a component based on its type and rotation.

        Args:
            component_type: Type of component (resistor, capacitor, led, etc.)
            position: (x, y) center position in mm
            rotation: Rotation angle in degrees (0, 90, 180, 270)

        Returns:
            BoundingBox object representing the component's footprint

        Examples:
            >>> bbox = SpatialUtils.calculate_component_bbox('resistor', (50, 100), 0)
            >>> bbox.width, bbox.height
            (20.0, 10.0)
            >>> bbox = SpatialUtils.calculate_component_bbox('resistor', (50, 100), 90)
            >>> bbox.width, bbox.height
            (10.0, 20.0)
        """
        # Normalize component type to lowercase
        comp_type = component_type.lower()

        # Get base dimensions
        width, height = SpatialUtils.COMPONENT_SIZES.get(comp_type, SpatialUtils.COMPONENT_SIZES['default'])

        # Normalize rotation to 0-359 range
        rotation = rotation % 360

        # Swap dimensions for 90/270 degree rotations
        if rotation in (90, 270):
            width, height = height, width

        return BoundingBox(
            x=position[0],
            y=position[1],
            width=width,
            height=height
        )

    @staticmethod
    def line_intersects_line(
        line1_start: Position,
        line1_end: Position,
        line2_start: Position,
        line2_end: Position,
        clearance: float = 0.0
    ) -> bool:
        """
        Check if two line segments intersect using cross-product method.

        Args:
            line1_start: Start point of first line segment
            line1_end: End point of first line segment
            line2_start: Start point of second line segment
            line2_end: End point of second line segment
            clearance: Optional clearance buffer (mm)

        Returns:
            True if segments intersect (within clearance), False otherwise

        Algorithm:
            Uses parametric line representation and cross products to detect
            intersection. Efficient O(1) algorithm.

        Examples:
            >>> p1, p2 = Position(0, 0), Position(10, 10)
            >>> p3, p4 = Position(0, 10), Position(10, 0)
            >>> SpatialUtils.line_intersects_line(p1, p2, p3, p4)
            True
        """
        # Handle clearance by checking distance between segments
        if clearance > 0.0:
            min_dist = SpatialUtils._segment_to_segment_distance(
                line1_start, line1_end, line2_start, line2_end
            )
            return min_dist <= clearance

        # Standard line-line intersection using cross products
        def ccw(A: Position, B: Position, C: Position) -> bool:
            """Check if three points are in counter-clockwise order."""
            return (C.y - A.y) * (B.x - A.x) > (B.y - A.y) * (C.x - A.x)

        # Check if segments intersect
        return (ccw(line1_start, line2_start, line2_end) != ccw(line1_end, line2_start, line2_end) and
                ccw(line1_start, line1_end, line2_start) != ccw(line1_start, line1_end, line2_end))

    @staticmethod
    def line_intersects_bbox(
        line_start: Position,
        line_end: Position,
        bbox: BoundingBox,
        clearance: float = 5.0
    ) -> bool:
        """
        Check if a line segment intersects with a bounding box using Liang-Barsky algorithm.

        Args:
            line_start: Start point of line segment
            line_end: End point of line segment
            bbox: Bounding box to test against
            clearance: Clearance buffer around bbox (mm)

        Returns:
            True if line intersects the (expanded) bounding box

        Algorithm:
            1. Expand bbox by clearance amount
            2. Use Liang-Barsky line clipping algorithm
            3. Return True if any part of line is inside expanded box

        Examples:
            >>> line_start = Position(0, 50)
            >>> line_end = Position(100, 50)
            >>> bbox = BoundingBox(50, 50, 20, 20)
            >>> SpatialUtils.line_intersects_bbox(line_start, line_end, bbox)
            True
        """
        # Expand bbox by clearance
        expanded = bbox.expand(clearance)

        # Liang-Barsky algorithm parameters
        dx = line_end.x - line_start.x
        dy = line_end.y - line_start.y

        # Handle degenerate case (point)
        if abs(dx) < 1e-9 and abs(dy) < 1e-9:
            return SpatialUtils.point_in_bbox(line_start, expanded)

        t_min, t_max = 0.0, 1.0

        # Check against all four edges
        edges = [
            (-dx, line_start.x - expanded.min_x),  # left
            (dx, expanded.max_x - line_start.x),   # right
            (-dy, line_start.y - expanded.min_y),  # bottom
            (dy, expanded.max_y - line_start.y)    # top
        ]

        for p, q in edges:
            if abs(p) < 1e-9:  # Line parallel to edge
                if q < 0:  # Line is outside
                    return False
            else:
                t = q / p
                if p < 0:  # Entering edge
                    t_min = max(t_min, t)
                else:  # Leaving edge
                    t_max = min(t_max, t)

                if t_min > t_max:  # No intersection
                    return False

        return True

    @staticmethod
    def point_to_line_distance(
        point: Position,
        line_start: Position,
        line_end: Position
    ) -> float:
        """
        Calculate perpendicular distance from point to line segment.

        Args:
            point: Point to measure from
            line_start: Start of line segment
            line_end: End of line segment

        Returns:
            Minimum distance from point to line segment (mm)

        Examples:
            >>> point = Position(5, 5)
            >>> line_start = Position(0, 0)
            >>> line_end = Position(10, 0)
            >>> dist = SpatialUtils.point_to_line_distance(point, line_start, line_end)
            >>> abs(dist - 5.0) < 0.01
            True
        """
        # Vector from line_start to line_end
        dx = line_end.x - line_start.x
        dy = line_end.y - line_start.y

        # Handle degenerate case (point)
        length_squared = dx * dx + dy * dy
        if length_squared < 1e-9:
            return SpatialUtils.distance(point, line_start)

        # Calculate projection parameter t
        t = ((point.x - line_start.x) * dx + (point.y - line_start.y) * dy) / length_squared

        # Clamp t to [0, 1] to stay on segment
        t = max(0.0, min(1.0, t))

        # Find closest point on segment
        closest = Position(
            line_start.x + t * dx,
            line_start.y + t * dy
        )

        return SpatialUtils.distance(point, closest)

    @staticmethod
    def distance(p1: Position, p2: Position) -> float:
        """
        Calculate Euclidean distance between two points.

        Args:
            p1: First point
            p2: Second point

        Returns:
            Distance in mm

        Examples:
            >>> p1, p2 = Position(0, 0), Position(3, 4)
            >>> SpatialUtils.distance(p1, p2)
            5.0
        """
        dx = p2.x - p1.x
        dy = p2.y - p1.y
        return math.sqrt(dx * dx + dy * dy)

    @staticmethod
    def grid_snap(position: Position, grid_size: float = 2.54) -> Position:
        """
        Snap position to nearest grid point (KiCad standard 2.54mm grid).

        Args:
            position: Position to snap
            grid_size: Grid spacing in mm (default: 2.54mm = 100mil)

        Returns:
            New position snapped to grid

        Examples:
            >>> pos = Position(12.3, 7.8)
            >>> snapped = SpatialUtils.grid_snap(pos, 2.54)
            >>> (snapped.x, snapped.y)
            (12.7, 7.62)
        """
        return Position(
            x=round(position.x / grid_size) * grid_size,
            y=round(position.y / grid_size) * grid_size
        )

    @staticmethod
    def point_in_bbox(point: Position, bbox: BoundingBox) -> bool:
        """
        Check if point is inside bounding box.

        Args:
            point: Point to test
            bbox: Bounding box

        Returns:
            True if point is inside bbox

        Examples:
            >>> point = Position(50, 50)
            >>> bbox = BoundingBox(50, 50, 20, 20)
            >>> SpatialUtils.point_in_bbox(point, bbox)
            True
        """
        return (bbox.min_x <= point.x <= bbox.max_x and
                bbox.min_y <= point.y <= bbox.max_y)

    @staticmethod
    def _segment_to_segment_distance(
        seg1_start: Position,
        seg1_end: Position,
        seg2_start: Position,
        seg2_end: Position
    ) -> float:
        """
        Calculate minimum distance between two line segments.

        Internal helper function for clearance calculations.

        Args:
            seg1_start: Start of first segment
            seg1_end: End of first segment
            seg2_start: Start of second segment
            seg2_end: End of second segment

        Returns:
            Minimum distance between segments
        """
        # Check if segments intersect
        if SpatialUtils.line_intersects_line(seg1_start, seg1_end, seg2_start, seg2_end, 0.0):
            return 0.0

        # Calculate distances from endpoints to opposite segments
        distances = [
            SpatialUtils.point_to_line_distance(seg1_start, seg2_start, seg2_end),
            SpatialUtils.point_to_line_distance(seg1_end, seg2_start, seg2_end),
            SpatialUtils.point_to_line_distance(seg2_start, seg1_start, seg1_end),
            SpatialUtils.point_to_line_distance(seg2_end, seg1_start, seg1_end)
        ]

        return min(distances)

    @staticmethod
    def bbox_intersects_bbox(bbox1: BoundingBox, bbox2: BoundingBox, clearance: float = 0.0) -> bool:
        """
        Check if two bounding boxes intersect (with optional clearance).

        Args:
            bbox1: First bounding box
            bbox2: Second bounding box
            clearance: Clearance buffer (mm)

        Returns:
            True if bounding boxes intersect

        Examples:
            >>> bbox1 = BoundingBox(50, 50, 20, 20)
            >>> bbox2 = BoundingBox(70, 50, 20, 20)
            >>> SpatialUtils.bbox_intersects_bbox(bbox1, bbox2)
            True
        """
        expanded1 = bbox1.expand(clearance)
        expanded2 = bbox2.expand(clearance)

        return not (expanded1.max_x < expanded2.min_x or
                   expanded2.max_x < expanded1.min_x or
                   expanded1.max_y < expanded2.min_y or
                   expanded2.max_y < expanded1.min_y)


# ============================================================================
# TESTING
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("Spatial Utils Test Suite")
    print("=" * 70)

    # Test 1: Bounding box calculation
    print("\n[TEST 1] Component Bounding Box Calculation")
    print("-" * 70)

    bbox_resistor = SpatialUtils.calculate_component_bbox('resistor', (50, 100), 0)
    print(f"Resistor (0°):   {bbox_resistor}")
    print(f"  Dimensions: {bbox_resistor.width} x {bbox_resistor.height}")
    print(f"  Bounds: x=[{bbox_resistor.min_x}, {bbox_resistor.max_x}], y=[{bbox_resistor.min_y}, {bbox_resistor.max_y}]")

    bbox_resistor_90 = SpatialUtils.calculate_component_bbox('resistor', (50, 100), 90)
    print(f"\nResistor (90°):  {bbox_resistor_90}")
    print(f"  Dimensions: {bbox_resistor_90.width} x {bbox_resistor_90.height}")
    assert bbox_resistor.width == bbox_resistor_90.height, "Rotation should swap dimensions"
    assert bbox_resistor.height == bbox_resistor_90.width, "Rotation should swap dimensions"
    print("  ✅ Rotation dimension swap verified")

    bbox_led = SpatialUtils.calculate_component_bbox('led', (100, 200), 0)
    print(f"\nLED (0°):        {bbox_led}")
    print(f"  Dimensions: {bbox_led.width} x {bbox_led.height}")

    # Test 2: Line-line intersection
    print("\n[TEST 2] Line-Line Intersection")
    print("-" * 70)

    # Intersecting lines (X pattern)
    p1, p2 = Position(0, 0), Position(10, 10)
    p3, p4 = Position(0, 10), Position(10, 0)
    intersects = SpatialUtils.line_intersects_line(p1, p2, p3, p4)
    print(f"Lines (0,0)-(10,10) and (0,10)-(10,0): {'INTERSECT' if intersects else 'NO INTERSECTION'}")
    assert intersects, "X-pattern lines should intersect"
    print("  ✅ Intersection detected")

    # Parallel lines (no intersection)
    p5, p6 = Position(0, 0), Position(10, 0)
    p7, p8 = Position(0, 5), Position(10, 5)
    parallel = SpatialUtils.line_intersects_line(p5, p6, p7, p8)
    print(f"Lines (0,0)-(10,0) and (0,5)-(10,5): {'INTERSECT' if parallel else 'NO INTERSECTION'}")
    assert not parallel, "Parallel lines should not intersect"
    print("  ✅ No intersection for parallel lines")

    # Perpendicular lines (intersecting)
    p9, p10 = Position(5, 0), Position(5, 10)
    p11, p12 = Position(0, 5), Position(10, 5)
    perp = SpatialUtils.line_intersects_line(p9, p10, p11, p12)
    print(f"Lines (5,0)-(5,10) and (0,5)-(10,5): {'INTERSECT' if perp else 'NO INTERSECTION'}")
    assert perp, "Perpendicular crossing lines should intersect"
    print("  ✅ Perpendicular intersection detected")

    # Test 3: Line-bbox intersection
    print("\n[TEST 3] Line-BoundingBox Intersection")
    print("-" * 70)

    bbox = BoundingBox(50, 50, 20, 20)
    print(f"BoundingBox: {bbox}")

    # Line passing through bbox
    line_start = Position(0, 50)
    line_end = Position(100, 50)
    intersects_bbox = SpatialUtils.line_intersects_bbox(line_start, line_end, bbox, clearance=5.0)
    print(f"Line (0,50)-(100,50) vs bbox: {'INTERSECTS' if intersects_bbox else 'NO INTERSECTION'}")
    assert intersects_bbox, "Horizontal line should intersect bbox"
    print("  ✅ Line-bbox intersection detected")

    # Line missing bbox
    line_start2 = Position(0, 100)
    line_end2 = Position(100, 100)
    misses_bbox = SpatialUtils.line_intersects_bbox(line_start2, line_end2, bbox, clearance=5.0)
    print(f"Line (0,100)-(100,100) vs bbox: {'INTERSECTS' if misses_bbox else 'NO INTERSECTION'}")
    assert not misses_bbox, "Line above bbox should not intersect"
    print("  ✅ No intersection for distant line")

    # Test 4: Distance calculations
    print("\n[TEST 4] Distance Calculations")
    print("-" * 70)

    point_a = Position(0, 0)
    point_b = Position(3, 4)
    dist = SpatialUtils.distance(point_a, point_b)
    print(f"Distance (0,0) to (3,4): {dist:.2f} mm")
    assert abs(dist - 5.0) < 0.01, "3-4-5 triangle should give distance 5"
    print("  ✅ Euclidean distance correct")

    # Point to line distance
    point = Position(5, 5)
    line_start = Position(0, 0)
    line_end = Position(10, 0)
    point_dist = SpatialUtils.point_to_line_distance(point, line_start, line_end)
    print(f"Point (5,5) to line (0,0)-(10,0): {point_dist:.2f} mm")
    assert abs(point_dist - 5.0) < 0.01, "Perpendicular distance should be 5"
    print("  ✅ Point-to-line distance correct")

    # Test 5: Grid snapping
    print("\n[TEST 5] Grid Snapping")
    print("-" * 70)

    pos_original = Position(12.3, 7.8)
    pos_snapped = SpatialUtils.grid_snap(pos_original, grid_size=2.54)
    print(f"Original: {pos_original}")
    print(f"Snapped:  {pos_snapped}")
    assert abs(pos_snapped.x - 12.7) < 0.01, "X should snap to 12.7"
    assert abs(pos_snapped.y - 7.62) < 0.01, "Y should snap to 7.62"
    print("  ✅ Grid snapping correct")

    # Test 6: Point in bbox
    print("\n[TEST 6] Point in BoundingBox")
    print("-" * 70)

    bbox_test = BoundingBox(50, 50, 20, 20)
    point_inside = Position(50, 50)
    point_outside = Position(100, 100)

    is_inside = SpatialUtils.point_in_bbox(point_inside, bbox_test)
    is_outside = SpatialUtils.point_in_bbox(point_outside, bbox_test)

    print(f"Point (50,50) in bbox: {is_inside}")
    print(f"Point (100,100) in bbox: {is_outside}")
    assert is_inside, "Center point should be inside"
    assert not is_outside, "Distant point should be outside"
    print("  ✅ Point-in-bbox test correct")

    # Test 7: BBox-BBox intersection
    print("\n[TEST 7] BoundingBox-BoundingBox Intersection")
    print("-" * 70)

    bbox1 = BoundingBox(50, 50, 20, 20)
    bbox2_overlap = BoundingBox(55, 50, 20, 20)
    bbox3_separate = BoundingBox(100, 100, 20, 20)

    overlap = SpatialUtils.bbox_intersects_bbox(bbox1, bbox2_overlap)
    separate = SpatialUtils.bbox_intersects_bbox(bbox1, bbox3_separate)

    print(f"BBox (50,50) vs (55,50): {'OVERLAP' if overlap else 'SEPARATE'}")
    print(f"BBox (50,50) vs (100,100): {'OVERLAP' if separate else 'SEPARATE'}")
    assert overlap, "Overlapping bboxes should intersect"
    assert not separate, "Separate bboxes should not intersect"
    print("  ✅ BBox-BBox intersection correct")

    print("\n" + "=" * 70)
    print("✅ ALL TESTS PASSED")
    print("=" * 70)
