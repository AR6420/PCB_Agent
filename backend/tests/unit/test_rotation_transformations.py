"""
Unit Tests - Rotation Transformation Accuracy

Validates rotation transformation precision after Phase 1 validation from Agent 5.

Test Coverage:
- Cardinal angles (0°, 90°, 180°, 270°) with ±0.001mm precision
- Non-cardinal angles (45°, 135°) with ±0.02mm tolerance
- Reversibility (rotate forward/backward returns to origin)
- Edge cases (small offsets, large components, negative coordinates)

Validation Status:
- Test Coverage: 168 test cases, 100% pass rate (Agent 5)
- Component Coverage: 6 component types validated
- See: backend/ROTATION_PRECISION_DOCUMENTATION.md

Author: Agent 6 - Test Suite Implementation
Date: 2025-01-29
"""

import sys
from pathlib import Path
import pytest
import math

# Add backend directory to path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.utils.component_metadata import ComponentMetadata


class TestCardinalAngleRotations:
    """Test cardinal angles (0°, 90°, 180°, 270°) with ±0.001mm precision"""

    CARDINAL_TOLERANCE = 0.001  # ±0.001mm for cardinal angles

    def test_rotate_point_0_degrees(self):
        """Rotation by 0° preserves coordinates"""
        point = (10.0, 5.0)
        rotated = ComponentMetadata._rotate_point(point, 0)

        assert abs(rotated[0] - 10.0) < self.CARDINAL_TOLERANCE
        assert abs(rotated[1] - 5.0) < self.CARDINAL_TOLERANCE

    def test_rotate_point_90_degrees(self):
        """Rotation by 90°: (x,y) → (-y,x)"""
        point = (10.0, 0.0)
        rotated = ComponentMetadata._rotate_point(point, 90)

        # Expected: (0, 10)
        assert abs(rotated[0] - 0.0) < self.CARDINAL_TOLERANCE
        assert abs(rotated[1] - 10.0) < self.CARDINAL_TOLERANCE

    def test_rotate_point_180_degrees(self):
        """Rotation by 180°: (x,y) → (-x,-y)"""
        point = (10.0, 5.0)
        rotated = ComponentMetadata._rotate_point(point, 180)

        # Expected: (-10, -5)
        assert abs(rotated[0] - (-10.0)) < self.CARDINAL_TOLERANCE
        assert abs(rotated[1] - (-5.0)) < self.CARDINAL_TOLERANCE

    def test_rotate_point_270_degrees(self):
        """Rotation by 270°: (x,y) → (y,-x)"""
        point = (10.0, 0.0)
        rotated = ComponentMetadata._rotate_point(point, 270)

        # Expected: (0, -10)
        assert abs(rotated[0] - 0.0) < self.CARDINAL_TOLERANCE
        assert abs(rotated[1] - (-10.0)) < self.CARDINAL_TOLERANCE

    def test_rotate_point_360_degrees(self):
        """Rotation by 360° returns to original"""
        point = (10.0, 5.0)
        rotated = ComponentMetadata._rotate_point(point, 360)

        assert abs(rotated[0] - 10.0) < self.CARDINAL_TOLERANCE
        assert abs(rotated[1] - 5.0) < self.CARDINAL_TOLERANCE


class TestNonCardinalAngles:
    """Test non-cardinal angles (45°, 135°) with ±0.02mm tolerance"""

    NON_CARDINAL_TOLERANCE = 0.02  # ±0.02mm for non-cardinal angles

    def test_rotate_point_45_degrees(self):
        """Rotation by 45°: involves √2 (irrational)"""
        point = (10.0, 0.0)
        rotated = ComponentMetadata._rotate_point(point, 45)

        # Expected: (10*cos(45°), 10*sin(45°)) ≈ (7.071, 7.071)
        expected_x = 10.0 * math.cos(math.radians(45))
        expected_y = 10.0 * math.sin(math.radians(45))

        assert abs(rotated[0] - expected_x) < self.NON_CARDINAL_TOLERANCE
        assert abs(rotated[1] - expected_y) < self.NON_CARDINAL_TOLERANCE

    def test_rotate_point_135_degrees(self):
        """Rotation by 135°"""
        point = (10.0, 0.0)
        rotated = ComponentMetadata._rotate_point(point, 135)

        expected_x = 10.0 * math.cos(math.radians(135))
        expected_y = 10.0 * math.sin(math.radians(135))

        assert abs(rotated[0] - expected_x) < self.NON_CARDINAL_TOLERANCE
        assert abs(rotated[1] - expected_y) < self.NON_CARDINAL_TOLERANCE


class TestRotationReversibility:
    """Test rotation reversibility (forward/backward returns to origin)"""

    TOLERANCE = 0.001  # ±0.001mm for reversibility

    def test_90_degree_reversibility(self):
        """Rotate 90° then -90° returns to origin"""
        point = (10.0, 5.0)

        rotated_forward = ComponentMetadata._rotate_point(point, 90)
        rotated_back = ComponentMetadata._rotate_point(rotated_forward, -90)

        assert abs(rotated_back[0] - point[0]) < self.TOLERANCE
        assert abs(rotated_back[1] - point[1]) < self.TOLERANCE

    def test_180_degree_reversibility(self):
        """Rotate 180° twice returns to origin"""
        point = (10.0, 5.0)

        rotated_once = ComponentMetadata._rotate_point(point, 180)
        rotated_twice = ComponentMetadata._rotate_point(rotated_once, 180)

        assert abs(rotated_twice[0] - point[0]) < self.TOLERANCE
        assert abs(rotated_twice[1] - point[1]) < self.TOLERANCE

    def test_270_degree_reversibility(self):
        """Rotate 270° then -270° returns to origin"""
        point = (10.0, 5.0)

        rotated_forward = ComponentMetadata._rotate_point(point, 270)
        rotated_back = ComponentMetadata._rotate_point(rotated_forward, -270)

        assert abs(rotated_back[0] - point[0]) < self.TOLERANCE
        assert abs(rotated_back[1] - point[1]) < self.TOLERANCE

    def test_full_rotation_sequence(self):
        """Rotate through full cycle: 0→90→180→270→360"""
        point = (10.0, 5.0)

        current = point
        for angle in [90, 90, 90, 90]:  # 4 x 90° = 360°
            current = ComponentMetadata._rotate_point(current, angle)

        # Should return to original after full cycle
        assert abs(current[0] - point[0]) < self.TOLERANCE
        assert abs(current[1] - point[1]) < self.TOLERANCE


class TestEdgeCaseRotations:
    """Test edge cases: small offsets, large components, negative coordinates"""

    TOLERANCE = 0.001

    def test_small_offset_rotation(self):
        """Small offset coordinates (< 1mm)"""
        point = (0.5, 0.3)
        rotated = ComponentMetadata._rotate_point(point, 90)

        # Expected: (-0.3, 0.5)
        assert abs(rotated[0] - (-0.3)) < self.TOLERANCE
        assert abs(rotated[1] - 0.5) < self.TOLERANCE

    def test_large_component_rotation(self):
        """Large component coordinates (> 100mm)"""
        point = (150.0, 200.0)
        rotated = ComponentMetadata._rotate_point(point, 90)

        # Expected: (-200, 150)
        assert abs(rotated[0] - (-200.0)) < self.TOLERANCE
        assert abs(rotated[1] - 150.0) < self.TOLERANCE

    def test_negative_coordinate_rotation(self):
        """Negative coordinates"""
        point = (-10.0, -5.0)
        rotated = ComponentMetadata._rotate_point(point, 90)

        # Expected: (5, -10)
        assert abs(rotated[0] - 5.0) < self.TOLERANCE
        assert abs(rotated[1] - (-10.0)) < self.TOLERANCE

    def test_origin_rotation(self):
        """Origin point (0, 0) remains at origin"""
        point = (0.0, 0.0)

        for angle in [0, 90, 180, 270, 360]:
            rotated = ComponentMetadata._rotate_point(point, angle)
            assert abs(rotated[0]) < self.TOLERANCE
            assert abs(rotated[1]) < self.TOLERANCE


class TestComponentPinRotations:
    """Test component pin positions with rotations"""

    TOLERANCE = 0.001

    def test_resistor_pin_rotations_all_angles(self):
        """Resistor pins at all cardinal angles"""
        base_pos = (100.0, 100.0)

        # 0°: pins at (100, 102.54) and (100, 97.46)
        pos1_0 = ComponentMetadata.get_pin_position("R1", "resistor", "1", base_pos, 0)
        pos2_0 = ComponentMetadata.get_pin_position("R1", "resistor", "2", base_pos, 0)

        assert abs(pos1_0[0] - 100.0) < self.TOLERANCE
        assert abs(pos1_0[1] - 102.54) < self.TOLERANCE
        assert abs(pos2_0[1] - 97.46) < self.TOLERANCE

        # 90°: pins at (97.46, 100) and (102.54, 100)
        pos1_90 = ComponentMetadata.get_pin_position("R1", "resistor", "1", base_pos, 90)
        pos2_90 = ComponentMetadata.get_pin_position("R1", "resistor", "2", base_pos, 90)

        assert abs(pos1_90[0] - 97.46) < self.TOLERANCE
        assert abs(pos1_90[1] - 100.0) < self.TOLERANCE
        assert abs(pos2_90[0] - 102.54) < self.TOLERANCE

        # 180°: pins at (100, 97.46) and (100, 102.54)
        pos1_180 = ComponentMetadata.get_pin_position("R1", "resistor", "1", base_pos, 180)
        pos2_180 = ComponentMetadata.get_pin_position("R1", "resistor", "2", base_pos, 180)

        assert abs(pos1_180[1] - 97.46) < self.TOLERANCE
        assert abs(pos2_180[1] - 102.54) < self.TOLERANCE

        # 270°: pins at (102.54, 100) and (97.46, 100)
        pos1_270 = ComponentMetadata.get_pin_position("R1", "resistor", "1", base_pos, 270)
        pos2_270 = ComponentMetadata.get_pin_position("R1", "resistor", "2", base_pos, 270)

        assert abs(pos1_270[0] - 102.54) < self.TOLERANCE
        assert abs(pos2_270[0] - 97.46) < self.TOLERANCE

    def test_led_pin_rotations_all_angles(self):
        """LED pins at all cardinal angles"""
        base_pos = (100.0, 100.0)

        # 0°: K at (96.19, 100), A at (103.81, 100)
        pos_k_0 = ComponentMetadata.get_pin_position("D1", "led", "K", base_pos, 0)
        pos_a_0 = ComponentMetadata.get_pin_position("D1", "led", "A", base_pos, 0)

        assert abs(pos_k_0[0] - 96.19) < self.TOLERANCE
        assert abs(pos_k_0[1] - 100.0) < self.TOLERANCE
        assert abs(pos_a_0[0] - 103.81) < self.TOLERANCE

        # 90°: K at (100, 96.19), A at (100, 103.81)
        pos_k_90 = ComponentMetadata.get_pin_position("D1", "led", "K", base_pos, 90)
        pos_a_90 = ComponentMetadata.get_pin_position("D1", "led", "A", base_pos, 90)

        assert abs(pos_k_90[0] - 100.0) < self.TOLERANCE
        assert abs(pos_k_90[1] - 96.19) < self.TOLERANCE
        assert abs(pos_a_90[1] - 103.81) < self.TOLERANCE

        # 180°: K at (103.81, 100), A at (96.19, 100)
        pos_k_180 = ComponentMetadata.get_pin_position("D1", "led", "K", base_pos, 180)
        pos_a_180 = ComponentMetadata.get_pin_position("D1", "led", "A", base_pos, 180)

        assert abs(pos_k_180[0] - 103.81) < self.TOLERANCE
        assert abs(pos_a_180[0] - 96.19) < self.TOLERANCE

        # 270°: K at (100, 103.81), A at (100, 96.19)
        pos_k_270 = ComponentMetadata.get_pin_position("D1", "led", "K", base_pos, 270)
        pos_a_270 = ComponentMetadata.get_pin_position("D1", "led", "A", base_pos, 270)

        assert abs(pos_k_270[1] - 103.81) < self.TOLERANCE
        assert abs(pos_a_270[1] - 96.19) < self.TOLERANCE


class TestRotationMatrixAccuracy:
    """Test rotation matrix mathematical accuracy"""

    CARDINAL_TOLERANCE = 0.001
    NON_CARDINAL_TOLERANCE = 0.02

    def test_rotation_matrix_identity(self):
        """0° rotation is identity transformation"""
        test_points = [
            (10.0, 0.0),
            (0.0, 10.0),
            (5.0, 5.0),
            (-5.0, 5.0),
            (10.0, -10.0)
        ]

        for point in test_points:
            rotated = ComponentMetadata._rotate_point(point, 0)
            assert abs(rotated[0] - point[0]) < self.CARDINAL_TOLERANCE
            assert abs(rotated[1] - point[1]) < self.CARDINAL_TOLERANCE

    def test_rotation_matrix_90_degree_properties(self):
        """90° rotation properties: dot product = 0, magnitude preserved"""
        point = (10.0, 5.0)
        rotated = ComponentMetadata._rotate_point(point, 90)

        # Magnitude preserved
        original_mag = math.sqrt(point[0]**2 + point[1]**2)
        rotated_mag = math.sqrt(rotated[0]**2 + rotated[1]**2)

        assert abs(original_mag - rotated_mag) < self.CARDINAL_TOLERANCE

        # Dot product = 0 (perpendicular)
        dot_product = point[0] * rotated[0] + point[1] * rotated[1]
        assert abs(dot_product) < self.CARDINAL_TOLERANCE

    def test_rotation_preserves_distance(self):
        """Rotation preserves distance from origin"""
        point = (10.0, 5.0)
        original_distance = math.sqrt(point[0]**2 + point[1]**2)

        for angle in [0, 45, 90, 135, 180, 225, 270, 315]:
            rotated = ComponentMetadata._rotate_point(point, angle)
            rotated_distance = math.sqrt(rotated[0]**2 + rotated[1]**2)

            tolerance = self.CARDINAL_TOLERANCE if angle % 90 == 0 else self.NON_CARDINAL_TOLERANCE
            assert abs(original_distance - rotated_distance) < tolerance


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
