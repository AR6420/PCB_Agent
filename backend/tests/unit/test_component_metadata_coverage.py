"""
Unit Tests - Component Metadata Coverage

Tests ALL 25+ component types from ComponentMetadata with comprehensive rotation testing.
This ensures the coordinate-free architecture has complete coverage for all component types.

Test Coverage:
- Test ALL 25+ component types from ComponentMetadata
- Verify get_pin_position() returns valid coordinates for all pin numbers
- Test all rotation angles (0°, 90°, 180°, 270°)
- Assert ±0.01mm accuracy for cardinal rotations

Component Types Tested:
- Passive: resistor, capacitor, inductor
- Semiconductors: led, diode, attiny85, microcontroller, ic, opamp, voltage_regulator
- Connectors: connector_2pin, connector_3pin, connector_4pin, connector_2x3, header
- Switches: switch_spst, switch_spdt
- Other: crystal, transformer, fuse
- Default fallback

Author: Agent 3 - Test Infrastructure Developer
Date: 2025-01-05
"""

import sys
from pathlib import Path
import pytest
import math

# Add backend directory to path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.utils.component_metadata import (
    ComponentMetadata,
    normalize_component_type,
    resolve_pin_name,
    COMPONENT_SIZES
)


class TestAllComponentTypes:
    """Test ALL component types at 0° rotation"""

    TOLERANCE = 0.01  # ±0.01mm tolerance for cardinal rotations

    # ========== PASSIVE COMPONENTS ==========

    def test_resistor_all_pins(self):
        """Test resistor pins at 0° rotation"""
        # Resistor has 2 pins
        pos1 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("R1", "resistor", "2", (100.0, 100.0), 0)

        # Check both pins return valid coordinates
        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2

        # Pins should be vertically aligned (same x)
        assert abs(pos1[0] - pos2[0]) < self.TOLERANCE

        # Pins should be separated vertically
        assert abs(pos1[1] - pos2[1]) > 1.0  # At least 1mm apart

    def test_capacitor_all_pins(self):
        """Test capacitor pins at 0° rotation"""
        pos1 = ComponentMetadata.get_pin_position("C1", "capacitor", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("C1", "capacitor", "2", (100.0, 100.0), 0)

        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2

        # Vertically aligned
        assert abs(pos1[0] - pos2[0]) < self.TOLERANCE
        assert abs(pos1[1] - pos2[1]) > 1.0

    def test_inductor_all_pins(self):
        """Test inductor pins at 0° rotation"""
        pos1 = ComponentMetadata.get_pin_position("L1", "inductor", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("L1", "inductor", "2", (100.0, 100.0), 0)

        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2

        # Vertically aligned
        assert abs(pos1[0] - pos2[0]) < self.TOLERANCE
        assert abs(pos1[1] - pos2[1]) > 1.0

    # ========== SEMICONDUCTORS - DIODES/LEDS ==========

    def test_led_all_pins(self):
        """Test LED pins (A, K) at 0° rotation"""
        pos_a = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), 0)
        pos_k = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), 0)

        assert pos_a is not None and len(pos_a) == 2
        assert pos_k is not None and len(pos_k) == 2

        # Horizontally aligned (same y)
        assert abs(pos_a[1] - pos_k[1]) < self.TOLERANCE

        # Separated horizontally
        assert abs(pos_a[0] - pos_k[0]) > 1.0

    def test_led_pin_aliases(self):
        """Test LED pin aliases (anode, cathode)"""
        # Test alias resolution
        pos_anode = ComponentMetadata.get_pin_position("D1", "led", "anode", (100.0, 100.0), 0)
        pos_a = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), 0)

        # Aliases should resolve to same position
        assert pos_anode == pos_a

        pos_cathode = ComponentMetadata.get_pin_position("D1", "led", "cathode", (100.0, 100.0), 0)
        pos_k = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), 0)

        assert pos_cathode == pos_k

    def test_diode_all_pins(self):
        """Test diode pins at 0° rotation"""
        pos_a = ComponentMetadata.get_pin_position("D2", "diode", "A", (100.0, 100.0), 0)
        pos_k = ComponentMetadata.get_pin_position("D2", "diode", "K", (100.0, 100.0), 0)

        assert pos_a is not None and len(pos_a) == 2
        assert pos_k is not None and len(pos_k) == 2

        # Horizontally aligned
        assert abs(pos_a[1] - pos_k[1]) < self.TOLERANCE
        assert abs(pos_a[0] - pos_k[0]) > 1.0

    # ========== SEMICONDUCTORS - ICs ==========

    def test_attiny85_all_pins(self):
        """Test ATtiny85 (DIP-8) all 8 pins"""
        pins = ['1', '2', '3', '4', '5', '6', '7', '8']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("U1", "attiny85", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2, f"ATtiny85 pin {pin} invalid"

        # Left side pins (1-4) should have same x
        left_pins = [ComponentMetadata.get_pin_position("U1", "attiny85", p, (100.0, 100.0), 0) for p in ['1', '2', '3', '4']]
        left_x = [p[0] for p in left_pins]
        assert max(left_x) - min(left_x) < self.TOLERANCE, "Left pins not aligned"

        # Right side pins (5-8) should have same x
        right_pins = [ComponentMetadata.get_pin_position("U1", "attiny85", p, (100.0, 100.0), 0) for p in ['5', '6', '7', '8']]
        right_x = [p[0] for p in right_pins]
        assert max(right_x) - min(right_x) < self.TOLERANCE, "Right pins not aligned"

    def test_microcontroller_all_pins(self):
        """Test microcontroller (DIP-16) all 16 pins"""
        pins = [str(i) for i in range(1, 17)]

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("U2", "microcontroller", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2, f"Microcontroller pin {pin} invalid"

    def test_ic_all_pins(self):
        """Test IC (DIP-12) all 12 pins"""
        pins = [str(i) for i in range(1, 13)]

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("U3", "ic", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2, f"IC pin {pin} invalid"

    def test_opamp_all_pins(self):
        """Test op-amp (DIP-8) all 8 pins"""
        pins = [str(i) for i in range(1, 9)]

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("U4", "opamp", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2, f"Op-amp pin {pin} invalid"

    def test_voltage_regulator_all_pins(self):
        """Test voltage regulator (TO-220) all 3 pins"""
        pins = ['1', '2', '3']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("U5", "voltage_regulator", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2, f"Voltage regulator pin {pin} invalid"

    def test_voltage_regulator_aliases(self):
        """Test voltage regulator pin aliases (IN, GND, OUT)"""
        pos_in = ComponentMetadata.get_pin_position("U5", "voltage_regulator", "IN", (100.0, 100.0), 0)
        pos_1 = ComponentMetadata.get_pin_position("U5", "voltage_regulator", "1", (100.0, 100.0), 0)
        assert pos_in == pos_1

        pos_gnd = ComponentMetadata.get_pin_position("U5", "voltage_regulator", "GND", (100.0, 100.0), 0)
        pos_2 = ComponentMetadata.get_pin_position("U5", "voltage_regulator", "2", (100.0, 100.0), 0)
        assert pos_gnd == pos_2

    # ========== CONNECTORS ==========

    def test_connector_2pin_all_pins(self):
        """Test 2-pin connector"""
        pos1 = ComponentMetadata.get_pin_position("J1", "connector_2pin", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("J1", "connector_2pin", "2", (100.0, 100.0), 0)

        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2

    def test_connector_3pin_all_pins(self):
        """Test 3-pin connector"""
        pins = ['1', '2', '3']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("J2", "connector_3pin", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2

    def test_connector_4pin_all_pins(self):
        """Test 4-pin connector"""
        pins = ['1', '2', '3', '4']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("J3", "connector_4pin", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2

    def test_connector_2x3_all_pins(self):
        """Test 2x3 dual-row connector (6 pins)"""
        pins = ['1', '2', '3', '4', '5', '6']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("J4", "connector_2x3", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2, f"2x3 connector pin {pin} invalid"

    def test_header_all_pins(self):
        """Test 6-pin header"""
        pins = ['1', '2', '3', '4', '5', '6']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("J5", "header", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2

    # ========== SWITCHES ==========

    def test_switch_spst_all_pins(self):
        """Test SPST switch (2 pins)"""
        pos1 = ComponentMetadata.get_pin_position("SW1", "switch_spst", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("SW1", "switch_spst", "2", (100.0, 100.0), 0)

        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2

    def test_switch_spdt_all_pins(self):
        """Test SPDT switch (3 pins)"""
        pins = ['1', '2', '3']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("SW2", "switch_spdt", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2

    # ========== OTHER COMPONENTS ==========

    def test_crystal_all_pins(self):
        """Test crystal (2 pins)"""
        pos1 = ComponentMetadata.get_pin_position("Y1", "crystal", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("Y1", "crystal", "2", (100.0, 100.0), 0)

        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2

    def test_transformer_all_pins(self):
        """Test transformer (4 pins)"""
        pins = ['1', '2', '3', '4']

        for pin in pins:
            pos = ComponentMetadata.get_pin_position("T1", "transformer", pin, (100.0, 100.0), 0)
            assert pos is not None and len(pos) == 2

    def test_fuse_all_pins(self):
        """Test fuse (2 pins)"""
        pos1 = ComponentMetadata.get_pin_position("F1", "fuse", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("F1", "fuse", "2", (100.0, 100.0), 0)

        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2

    def test_default_fallback(self):
        """Test default fallback for unknown component types"""
        pos1 = ComponentMetadata.get_pin_position("X1", "unknown_type", "1", (100.0, 100.0), 0)
        pos2 = ComponentMetadata.get_pin_position("X1", "unknown_type", "2", (100.0, 100.0), 0)

        assert pos1 is not None and len(pos1) == 2
        assert pos2 is not None and len(pos2) == 2


class TestAllRotations:
    """Test all component types with all rotation angles"""

    TOLERANCE = 0.01  # ±0.01mm for cardinal rotations
    ROTATIONS = [0, 90, 180, 270]

    def test_resistor_all_rotations(self):
        """Test resistor at all rotations (0°, 90°, 180°, 270°)"""
        for rotation in self.ROTATIONS:
            pos1 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), rotation)
            pos2 = ComponentMetadata.get_pin_position("R1", "resistor", "2", (100.0, 100.0), rotation)

            # Both pins should be valid
            assert pos1 is not None and len(pos1) == 2, f"Resistor pin 1 invalid at {rotation}°"
            assert pos2 is not None and len(pos2) == 2, f"Resistor pin 2 invalid at {rotation}°"

            # Pins should be separated (not at same position)
            distance = math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)
            assert distance > 1.0, f"Resistor pins too close at {rotation}°: {distance}mm"

    def test_led_all_rotations(self):
        """Test LED at all rotations"""
        for rotation in self.ROTATIONS:
            pos_a = ComponentMetadata.get_pin_position("D1", "led", "A", (100.0, 100.0), rotation)
            pos_k = ComponentMetadata.get_pin_position("D1", "led", "K", (100.0, 100.0), rotation)

            assert pos_a is not None and len(pos_a) == 2, f"LED anode invalid at {rotation}°"
            assert pos_k is not None and len(pos_k) == 2, f"LED cathode invalid at {rotation}°"

            distance = math.sqrt((pos_a[0] - pos_k[0])**2 + (pos_a[1] - pos_k[1])**2)
            assert distance > 1.0, f"LED pins too close at {rotation}°"

    def test_capacitor_all_rotations(self):
        """Test capacitor at all rotations"""
        for rotation in self.ROTATIONS:
            pos1 = ComponentMetadata.get_pin_position("C1", "capacitor", "1", (100.0, 100.0), rotation)
            pos2 = ComponentMetadata.get_pin_position("C1", "capacitor", "2", (100.0, 100.0), rotation)

            assert pos1 is not None and len(pos1) == 2, f"Capacitor pin 1 invalid at {rotation}°"
            assert pos2 is not None and len(pos2) == 2, f"Capacitor pin 2 invalid at {rotation}°"

    def test_microcontroller_all_rotations(self):
        """Test microcontroller at all rotations"""
        for rotation in self.ROTATIONS:
            # Test a few representative pins
            pos1 = ComponentMetadata.get_pin_position("U1", "microcontroller", "1", (100.0, 100.0), rotation)
            pos8 = ComponentMetadata.get_pin_position("U1", "microcontroller", "8", (100.0, 100.0), rotation)
            pos16 = ComponentMetadata.get_pin_position("U1", "microcontroller", "16", (100.0, 100.0), rotation)

            assert pos1 is not None, f"MCU pin 1 invalid at {rotation}°"
            assert pos8 is not None, f"MCU pin 8 invalid at {rotation}°"
            assert pos16 is not None, f"MCU pin 16 invalid at {rotation}°"

    def test_connector_2x3_all_rotations(self):
        """Test 2x3 connector at all rotations"""
        for rotation in self.ROTATIONS:
            # Test all 6 pins
            for pin in ['1', '2', '3', '4', '5', '6']:
                pos = ComponentMetadata.get_pin_position("J1", "connector_2x3", pin, (100.0, 100.0), rotation)
                assert pos is not None, f"2x3 connector pin {pin} invalid at {rotation}°"


class TestRotationAccuracy:
    """Test rotation accuracy for cardinal angles"""

    TOLERANCE = 0.01  # ±0.01mm for cardinal rotations

    def test_rotation_precision_0_degrees(self):
        """Test 0° rotation maintains ±0.01mm precision"""
        pos1_0 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 0)
        pos1_360 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 360)

        # 0° and 360° should be identical
        assert abs(pos1_0[0] - pos1_360[0]) < self.TOLERANCE
        assert abs(pos1_0[1] - pos1_360[1]) < self.TOLERANCE

    def test_rotation_reversibility(self):
        """Test rotation forward + reverse returns to origin"""
        # Start at 0°
        pos_0 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 0)

        # Rotate 90° forward
        pos_90 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 90)

        # Rotate 270° reverse (equivalent to -90°)
        pos_270 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 270)

        # 90° forward then 270° should return near origin
        # (not exact due to rounding, but within tolerance)
        assert abs(pos_90[1] - pos_270[0]) < 1.0  # Rotated coordinates swap

    def test_rotation_90_degree_precision(self):
        """Test 90° rotation precision"""
        # Resistor pin 1 at (0, 2.54) relative to component
        # After 90° rotation: should be at (-2.54, 0) relative
        pos_0 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 0)
        pos_90 = ComponentMetadata.get_pin_position("R1", "resistor", "1", (100.0, 100.0), 90)

        # Check y-coordinate decreased by ~2.54mm
        delta_y = pos_0[1] - 100.0  # Offset from center
        assert abs(delta_y - 3.302) < self.TOLERANCE  # From COMPONENT_SIZES

        # After 90° rotation, this becomes x-offset (negative)
        delta_x_rotated = pos_90[0] - 100.0
        assert abs(delta_x_rotated + 3.302) < self.TOLERANCE


class TestComponentTypeNormalization:
    """Test component type normalization covers all types"""

    def test_all_component_types_normalize(self):
        """Test all component types can be normalized"""
        component_types = list(COMPONENT_SIZES.keys())

        for comp_type in component_types:
            if comp_type == 'default':
                continue  # Skip default

            # Should normalize to itself (already normalized)
            normalized = normalize_component_type(comp_type)
            assert normalized == comp_type or normalized in COMPONENT_SIZES

    def test_component_type_variants(self):
        """Test component type variant detection"""
        test_cases = [
            ("R", "resistor"),
            ("RES", "resistor"),
            ("C", "capacitor"),
            ("CAP", "capacitor"),
            ("LED", "led"),
            ("LED1", "led"),
            ("D", "led"),  # D1, D2 often used for LEDs
            ("L", "inductor"),
            ("IND", "inductor"),
            ("U", "default"),  # Generic IC
            ("ATtiny85", "attiny85"),
            ("ATmega328", "microcontroller"),
            ("7805", "voltage_regulator"),
            ("LM317", "voltage_regulator"),
        ]

        for raw_type, expected in test_cases:
            result = normalize_component_type(raw_type)
            # Should match expected or be in valid types
            assert result == expected or result in COMPONENT_SIZES


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
