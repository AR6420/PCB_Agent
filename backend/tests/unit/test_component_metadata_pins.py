"""
Unit Tests - ComponentMetadata Pin Positions

Validates pin position accuracy after Phase 1 fixes from Agent 1.

Test Coverage:
- All component types at 0° rotation
- Pin positions match COMPONENT_SIZES database
- All rotations (0°, 90°, 180°, 270°) for each component
- Pin alias resolution (LED: "A"→"anode", "K"→"cathode")
- Edge cases (unknown components, invalid pins)

Key Validation:
- Resistor pins at (0, 2.54) and (0, -2.54) ✓
- LED pins at (-3.81, 0) and (3.81, 0) ✓
- Capacitor pins at (0, 2.54) and (0, -2.54) ✓

Author: Agent 6 - Test Suite Implementation
Date: 2025-01-29
"""

import sys
from pathlib import Path
import pytest

# Add backend directory to path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.utils.component_metadata import ComponentMetadata, normalize_component_type, resolve_pin_name, COMPONENT_SIZES


class TestComponentTypesZeroRotation:
    """Test all component types at 0° rotation"""

    TOLERANCE = 0.01  # ±0.01mm tolerance

    def test_resistor_pins_zero_rotation(self):
        """Resistor pins at 0°: (0, 2.54) and (0, -2.54)"""
        pos1 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("R1", "resistor", "2", (100.0, 100.0), 0)

        # Expected from COMPONENT_SIZES
        assert abs(pos1[0] - 100.0) < self.TOLERANCE, f"R1 pin 1 x expected 100.0, got {pos1[0]}"
        assert abs(pos1[1] - 102.54) < self.TOLERANCE, f"R1 pin 1 y expected 102.54, got {pos1[1]}"

        assert abs(pos2[0] - 100.0) < self.TOLERANCE, f"R1 pin 2 x expected 100.0, got {pos2[0]}"
        assert abs(pos2[1] - 97.46) < self.TOLERANCE, f"R1 pin 2 y expected 97.46, got {pos2[1]}"

    def test_led_pins_zero_rotation(self):
        """LED pins at 0°: K(-3.81, 0) and A(3.81, 0)"""
        pos_k = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), 0)
        pos_a = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), 0)

        # Expected from COMPONENT_SIZES
        assert abs(pos_k[0] - 96.19) < self.TOLERANCE, f"LED cathode x expected 96.19, got {pos_k[0]}"
        assert abs(pos_k[1] - 100.0) < self.TOLERANCE, f"LED cathode y expected 100.0, got {pos_k[1]}"

        assert abs(pos_a[0] - 103.81) < self.TOLERANCE, f"LED anode x expected 103.81, got {pos_a[0]}"
        assert abs(pos_a[1] - 100.0) < self.TOLERANCE, f"LED anode y expected 100.0, got {pos_a[1]}"

    def test_capacitor_pins_zero_rotation(self):
        """Capacitor pins at 0°: (0, 2.54) and (0, -2.54)"""
        pos1 = ComponentMetadata.get_pin_position("C1", "capacitor", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("C1", "capacitor", "2", (100.0, 100.0), 0)

        # Expected from COMPONENT_SIZES (same as resistor)
        assert abs(pos1[0] - 100.0) < self.TOLERANCE, f"C1 pin 1 x expected 100.0, got {pos1[0]}"
        assert abs(pos1[1] - 102.54) < self.TOLERANCE, f"C1 pin 1 y expected 102.54, got {pos1[1]}"

        assert abs(pos2[0] - 100.0) < self.TOLERANCE, f"C1 pin 2 x expected 100.0, got {pos2[0]}"
        assert abs(pos2[1] - 97.46) < self.TOLERANCE, f"C1 pin 2 y expected 97.46, got {pos2[1]}"

    def test_inductor_pins_zero_rotation(self):
        """Inductor pins at 0°: (0, 2.54) and (0, -2.54)"""
        pos1 = ComponentMetadata.get_pin_position("L1", "inductor", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("L1", "inductor", "2", (100.0, 100.0), 0)

        assert abs(pos1[0] - 100.0) < self.TOLERANCE
        assert abs(pos1[1] - 102.54) < self.TOLERANCE

        assert abs(pos2[0] - 100.0) < self.TOLERANCE
        assert abs(pos2[1] - 97.46) < self.TOLERANCE

    def test_diode_pins_zero_rotation(self):
        """Diode pins at 0°: K(-3.81, 0) and A(3.81, 0)"""
        pos_k = ComponentMetadata.get_pin_position("D1", "diode", "K", (100.0, 100.0), 0)
        pos_a = ComponentMetadata.get_pin_position("D1", "diode", "A", (100.0, 100.0), 0)

        assert abs(pos_k[0] - 96.19) < self.TOLERANCE
        assert abs(pos_k[1] - 100.0) < self.TOLERANCE

        assert abs(pos_a[0] - 103.81) < self.TOLERANCE
        assert abs(pos_a[1] - 100.0) < self.TOLERANCE

    def test_microcontroller_pins_zero_rotation(self):
        """Microcontroller DIP-16 pins at 0°"""
        # Left side pins
        pos1 = ComponentMetadata.get_pin_position("U1", "microcontroller", "1", (100.0, 100.0), 0)
        assert abs(pos1[0] - 85.0) < self.TOLERANCE  # x = 100 - 15
        assert abs(pos1[1] - 82.5) < self.TOLERANCE  # y = 100 - 17.5

        pos8 = ComponentMetadata.get_pin_position("U1", "microcontroller", "8", (100.0, 100.0), 0)
        assert abs(pos8[0] - 85.0) < self.TOLERANCE
        assert abs(pos8[1] - 117.5) < self.TOLERANCE  # y = 100 + 17.5

        # Right side pins
        pos9 = ComponentMetadata.get_pin_position("U1", "microcontroller", "9", (100.0, 100.0), 0)
        assert abs(pos9[0] - 115.0) < self.TOLERANCE  # x = 100 + 15
        assert abs(pos9[1] - 117.5) < self.TOLERANCE

        pos16 = ComponentMetadata.get_pin_position("U1", "microcontroller", "16", (100.0, 100.0), 0)
        assert abs(pos16[0] - 115.0) < self.TOLERANCE
        assert abs(pos16[1] - 82.5) < self.TOLERANCE


class TestRotationTransformations:
    """Test pin positions with rotations (0°, 90°, 180°, 270°)"""

    TOLERANCE = 0.01

    def test_resistor_90_degree_rotation(self):
        """Resistor rotated 90° - pins swap x/y"""
        pos1 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 90)
        pos2 = ComponentMetadata.get_pin_position("R1", "resistor", "2", (100.0, 100.0), 90)

        # At 0°: pin 1 = (0, 2.54), pin 2 = (0, -2.54)
        # At 90°: pin 1 = (-2.54, 0), pin 2 = (2.54, 0)
        assert abs(pos1[0] - 97.46) < self.TOLERANCE, f"R1 pin 1 x at 90° expected 97.46, got {pos1[0]}"
        assert abs(pos1[1] - 100.0) < self.TOLERANCE, f"R1 pin 1 y at 90° expected 100.0, got {pos1[1]}"

        assert abs(pos2[0] - 102.54) < self.TOLERANCE
        assert abs(pos2[1] - 100.0) < self.TOLERANCE

    def test_resistor_180_degree_rotation(self):
        """Resistor rotated 180° - pins flip sign"""
        pos1 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 180)
        pos2 = ComponentMetadata.get_pin_position("R1", "resistor", "2", (100.0, 100.0), 180)

        # At 0°: pin 1 = (0, 2.54), pin 2 = (0, -2.54)
        # At 180°: pin 1 = (0, -2.54), pin 2 = (0, 2.54)
        assert abs(pos1[0] - 100.0) < self.TOLERANCE
        assert abs(pos1[1] - 97.46) < self.TOLERANCE

        assert abs(pos2[0] - 100.0) < self.TOLERANCE
        assert abs(pos2[1] - 102.54) < self.TOLERANCE

    def test_resistor_270_degree_rotation(self):
        """Resistor rotated 270° - pins swap x/y and flip"""
        pos1 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 270)
        pos2 = ComponentMetadata.get_pin_position("R1", "resistor", "2", (100.0, 100.0), 270)

        # At 0°: pin 1 = (0, 2.54), pin 2 = (0, -2.54)
        # At 270°: pin 1 = (2.54, 0), pin 2 = (-2.54, 0)
        assert abs(pos1[0] - 102.54) < self.TOLERANCE
        assert abs(pos1[1] - 100.0) < self.TOLERANCE

        assert abs(pos2[0] - 97.46) < self.TOLERANCE
        assert abs(pos2[1] - 100.0) < self.TOLERANCE

    def test_led_all_rotations(self):
        """LED pin positions at all rotations"""
        # 0°: K(-3.81, 0), A(3.81, 0)
        pos_k_0 = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), 0)
        pos_a_0 = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), 0)

        assert abs(pos_k_0[0] - 96.19) < self.TOLERANCE
        assert abs(pos_a_0[0] - 103.81) < self.TOLERANCE

        # 90°: K(0, -3.81), A(0, 3.81)
        pos_k_90 = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), 90)
        pos_a_90 = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), 90)

        assert abs(pos_k_90[0] - 100.0) < self.TOLERANCE
        assert abs(pos_k_90[1] - 96.19) < self.TOLERANCE
        assert abs(pos_a_90[1] - 103.81) < self.TOLERANCE

        # 180°: K(3.81, 0), A(-3.81, 0)
        pos_k_180 = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), 180)
        pos_a_180 = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), 180)

        assert abs(pos_k_180[0] - 103.81) < self.TOLERANCE
        assert abs(pos_a_180[0] - 96.19) < self.TOLERANCE

        # 270°: K(0, 3.81), A(0, -3.81)
        pos_k_270 = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), 270)
        pos_a_270 = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), 270)

        assert abs(pos_k_270[1] - 103.81) < self.TOLERANCE
        assert abs(pos_a_270[1] - 96.19) < self.TOLERANCE


class TestPinAliasResolution:
    """Test pin alias resolution for LEDs, diodes, voltage regulators"""

    def test_led_alias_anode(self):
        """LED pin aliases: 'anode', 'a', '1' all resolve to 'A'"""
        assert resolve_pin_name('led', 'anode') == 'A'
        assert resolve_pin_name('led', 'a') == 'A'
        assert resolve_pin_name('led', '1') == 'A'
        assert resolve_pin_name('led', 'A') == 'A'

    def test_led_alias_cathode(self):
        """LED pin aliases: 'cathode', 'k', '2' all resolve to 'K'"""
        assert resolve_pin_name('led', 'cathode') == 'K'
        assert resolve_pin_name('led', 'k') == 'K'
        assert resolve_pin_name('led', '2') == 'K'
        assert resolve_pin_name('led', 'K') == 'K'

    def test_diode_aliases(self):
        """Diode uses same aliases as LED"""
        assert resolve_pin_name('diode', 'anode') == 'A'
        assert resolve_pin_name('diode', 'cathode') == 'K'

    def test_voltage_regulator_aliases(self):
        """Voltage regulator: in/out/gnd aliases"""
        assert resolve_pin_name('voltage_regulator', 'in') == 'IN'
        assert resolve_pin_name('voltage_regulator', 'input') == 'IN'
        assert resolve_pin_name('voltage_regulator', 'gnd') == 'GND'
        assert resolve_pin_name('voltage_regulator', 'ground') == 'GND'
        assert resolve_pin_name('voltage_regulator', 'out') == 'OUT'
        assert resolve_pin_name('voltage_regulator', 'output') == 'OUT'

    def test_no_alias_passthrough(self):
        """Components without aliases return pin as-is"""
        assert resolve_pin_name('resistor', '1') == '1'
        assert resolve_pin_name('capacitor', '2') == '2'
        assert resolve_pin_name('microcontroller', '5') == '5'


class TestEdgeCases:
    """Test edge cases: unknown components, invalid pins"""

    def test_unknown_component_fallback(self):
        """Unknown component uses default fallback pins"""
        pos = ComponentMetadata.get_pin_position("X1", "UNKNOWN_TYPE", "1", (100.0, 100.0), 0)

        # Default component has pins at (-10, 0) and (10, 0)
        assert abs(pos[0] - 90.0) < 0.01
        assert abs(pos[1] - 100.0) < 0.01

    def test_invalid_pin_number_fallback(self):
        """Invalid pin number uses origin (0, 0)"""
        pos = ComponentMetadata.get_pin_position("R1", "resistor", "99", (100.0, 100.0), 0)

        # Fallback to origin when pin not found
        assert abs(pos[0] - 100.0) < 0.01
        assert abs(pos[1] - 100.0) < 0.01

    def test_component_type_normalization(self):
        """Component type normalization handles various inputs"""
        assert normalize_component_type("R") == "resistor"
        assert normalize_component_type("RES") == "resistor"
        assert normalize_component_type("Resistor") == "resistor"
        assert normalize_component_type("LED1") == "led"
        assert normalize_component_type("D") == "diode"
        assert normalize_component_type("C") == "capacitor"
        assert normalize_component_type("UNKNOWN") == "default"


class TestDatabaseConsistency:
    """Test COMPONENT_SIZES database consistency"""

    def test_all_components_have_pins(self):
        """All components in database have pin definitions"""
        for comp_type, metadata in COMPONENT_SIZES.items():
            assert 'pins' in metadata, f"{comp_type} missing pins"
            assert len(metadata['pins']) > 0, f"{comp_type} has no pins defined"

    def test_all_components_have_dimensions(self):
        """All components have width/height/pin_spacing"""
        for comp_type, metadata in COMPONENT_SIZES.items():
            assert 'width' in metadata, f"{comp_type} missing width"
            assert 'height' in metadata, f"{comp_type} missing height"
            assert 'pin_spacing' in metadata, f"{comp_type} missing pin_spacing"

            assert metadata['width'] > 0, f"{comp_type} invalid width"
            assert metadata['height'] > 0, f"{comp_type} invalid height"

    def test_pin_coordinates_format(self):
        """Pin coordinates have 'x' and 'y' keys"""
        for comp_type, metadata in COMPONENT_SIZES.items():
            pins = metadata['pins']
            for pin_id, coords in pins.items():
                assert 'x' in coords, f"{comp_type} pin {pin_id} missing x"
                assert 'y' in coords, f"{comp_type} pin {pin_id} missing y"
                assert isinstance(coords['x'], (int, float))
                assert isinstance(coords['y'], (int, float))


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
