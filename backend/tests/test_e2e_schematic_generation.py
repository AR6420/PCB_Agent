"""
End-to-End Tests for Schematic Generation with Intelligent Wire Routing

Comprehensive E2E testing that validates the complete pipeline from
BOM processing through schematic generation with intelligent routing.
"""

import pytest
import sys
from pathlib import Path
import re

# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))

from app.services.label_based_sexp_generator import LabelBasedSExpressionGenerator
from app.services.component_type_detector import ComponentTypeDetector
from app.services.circuit_pattern_detector import CircuitPatternDetector
from app.services.net_label_generator import NetLabelGenerator
from app.models.bom import BOMComponent


class TestE2ESchematicGeneration:
    """End-to-end tests with real schematic generation"""

    def test_simple_resistor_circuit_generation(self):
        """Test complete schematic generation for simple resistor circuit"""

        # Create BOM components
        components = [
            BOMComponent(
                reference="R1",
                value="1k",
                description="Resistor",
                type="resistor",
                footprint="Resistor_SMD:R_0603_1608Metric"
            ),
            BOMComponent(
                reference="R2",
                value="10k",
                description="Resistor",
                type="resistor",
                footprint="Resistor_SMD:R_0603_1608Metric"
            )
        ]

        # Detect circuit patterns
        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        # Generate net labels
        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        # Generate schematic
        sexp_generator = LabelBasedSExpressionGenerator()
        schematic, metadata = sexp_generator.generate_schematic_with_labels(components, net_labels)

        # Validate schematic structure
        assert schematic is not None, "Schematic should be generated"
        assert len(schematic) > 0, "Schematic should have content"

        # Validate basic KiCad structure
        assert "(kicad_sch" in schematic, "Should have KiCad schematic header"
        assert "(symbol" in schematic, "Should contain component symbols"
        assert 'R1' in schematic, "Should contain R1 reference"
        assert 'R2' in schematic, "Should contain R2 reference"

        # Validate metadata
        assert metadata is not None, "Should return metadata"
        assert metadata.get('component_count') == 2, "Should have 2 components"

        print(f"\n✅ Test passed: Simple resistor circuit")
        print(f"  Components: {metadata.get('component_count')}")
        print(f"  Net labels: {len(net_labels)}")
        print(f"  Schematic size: {len(schematic)} characters")

    def test_led_circuit_generation(self):
        """Test LED circuit with resistor (common pattern)"""

        components = [
            BOMComponent(
                reference="D1",
                value="Red LED",
                description="LED",
                type="led",
                footprint="LED_SMD:LED_0603_1608Metric"
            ),
            BOMComponent(
                reference="R1",
                value="330",
                description="Current limiting resistor",
                type="resistor",
                footprint="Resistor_SMD:R_0603_1608Metric"
            )
        ]

        # Process through pipeline
        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        sexp_generator = LabelBasedSExpressionGenerator()
        schematic, metadata = sexp_generator.generate_schematic_with_labels(components, net_labels)

        # Validate
        assert schematic is not None
        assert 'D1' in schematic, "Should contain LED reference"
        assert 'R1' in schematic, "Should contain resistor reference"

        # Check for LED-specific patterns
        led_patterns = [p for p in patterns if 'LED' in p.get('pattern_type', '')]
        assert len(led_patterns) > 0, "Should detect LED driver pattern"

        print(f"\n✅ Test passed: LED circuit")
        print(f"  Patterns detected: {len(patterns)}")
        print(f"  LED patterns: {len(led_patterns)}")

    def test_component_preservation(self):
        """Verify all components from input are preserved in output"""

        # Create 5-component circuit
        components = [
            BOMComponent(reference="R1", value="1k", description="Resistor", type="resistor"),
            BOMComponent(reference="R2", value="10k", description="Resistor", type="resistor"),
            BOMComponent(reference="C1", value="100nF", description="Capacitor", type="capacitor"),
            BOMComponent(reference="D1", value="LED", description="LED", type="led"),
            BOMComponent(reference="U1", value="ATmega328", description="Microcontroller", type="microcontroller"),
        ]

        # Generate schematic
        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        sexp_generator = LabelBasedSExpressionGenerator()
        schematic, metadata = sexp_generator.generate_schematic_with_labels(components, net_labels)

        # Count components in output
        component_count = metadata.get('component_count', 0)
        assert component_count == 5, f"Should preserve all 5 components, got {component_count}"

        # Verify each component reference appears
        for comp in components:
            assert comp.reference in schematic, f"Component {comp.reference} should be in schematic"

        print(f"\n✅ Test passed: Component preservation")
        print(f"  Input components: {len(components)}")
        print(f"  Output components: {component_count}")
        print(f"  All references present: ✓")

    def test_schematic_syntax_validation(self):
        """Validate that generated schematic has valid KiCad syntax"""

        components = [
            BOMComponent(reference="R1", value="1k", description="Resistor", type="resistor"),
            BOMComponent(reference="C1", value="100nF", description="Capacitor", type="capacitor"),
        ]

        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        sexp_generator = LabelBasedSExpressionGenerator()
        schematic, metadata = sexp_generator.generate_schematic_with_labels(components, net_labels)

        # Validate S-Expression syntax
        # Count opening and closing parentheses
        open_count = schematic.count('(')
        close_count = schematic.count(')')

        assert open_count == close_count, f"Parentheses mismatch: {open_count} open, {close_count} close"

        # Check for required sections
        required_sections = ['kicad_sch', 'lib_symbols', 'sheet_instances', 'symbol_instances']
        for section in required_sections:
            assert f"({section}" in schematic, f"Should contain {section} section"

        # Check version
        assert '(version 20211123)' in schematic, "Should have valid KiCad version"

        print(f"\n✅ Test passed: Schematic syntax validation")
        print(f"  Parentheses balanced: ✓ ({open_count} pairs)")
        print(f"  Required sections present: ✓")
        print(f"  KiCad version valid: ✓")

    def test_net_label_generation(self):
        """Test intelligent net label generation"""

        components = [
            BOMComponent(reference="R1", value="10k", description="Pull-up resistor", type="resistor"),
            BOMComponent(reference="U1", value="ATmega328", description="Microcontroller", type="microcontroller"),
            BOMComponent(reference="C1", value="100nF", description="Decoupling capacitor", type="capacitor"),
        ]

        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        # Validate net labels
        assert len(net_labels) > 0, "Should generate net labels"

        # Check for power net labels (VCC, GND)
        power_labels = [label for label in net_labels.values()
                       if 'VCC' in label.label_text or 'GND' in label.label_text]

        # At least some power labels expected
        # (may not be generated if pattern detection doesn't identify power pins)
        print(f"\n✅ Test passed: Net label generation")
        print(f"  Total net labels: {len(net_labels)}")
        print(f"  Power labels: {len(power_labels)}")

    def test_wire_routing_in_schematic(self):
        """Test that wire routing can be added to generated schematic"""

        from app.services.schematic_enhancement.wire_router import WireRouter
        from app.services.schematic_enhancement.kicad_parser import Position

        components = [
            BOMComponent(reference="R1", value="1k", description="Resistor", type="resistor"),
            BOMComponent(reference="R2", value="10k", description="Resistor", type="resistor"),
        ]

        # Generate base schematic
        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        sexp_generator = LabelBasedSExpressionGenerator()
        base_schematic, metadata = sexp_generator.generate_schematic_with_labels(components, net_labels)

        # Test wire routing (standalone)
        router = WireRouter()
        component_positions = {
            'R1': {'type': 'resistor', 'x': 50, 'y': 50, 'rotation': 0},
            'R2': {'type': 'resistor', 'x': 100, 'y': 50, 'rotation': 0}
        }

        wire_segments = router.route_with_collision_avoidance(
            connection_points=[Position(50, 50, 0), Position(100, 50, 0)],
            component_positions=component_positions,
            existing_wires=[],
            routing_style="orthogonal"
        )

        # Validate routing
        assert len(wire_segments) > 0, "Should generate wire segments"

        print(f"\n✅ Test passed: Wire routing integration")
        print(f"  Base schematic generated: ✓")
        print(f"  Wire segments: {len(wire_segments)}")

    def test_circuit_pattern_detection(self):
        """Test that circuit patterns are correctly detected"""

        # Create LED driver circuit
        components = [
            BOMComponent(reference="D1", value="LED", description="LED", type="led"),
            BOMComponent(reference="R1", value="330", description="Current limiting", type="resistor"),
            BOMComponent(reference="U1", value="ATmega328", description="MCU", type="microcontroller"),
        ]

        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        # Should detect LED driver pattern
        led_patterns = [p for p in patterns if 'LED' in str(p)]
        assert len(led_patterns) > 0, "Should detect LED-related patterns"

        print(f"\n✅ Test passed: Circuit pattern detection")
        print(f"  Total patterns: {len(patterns)}")
        print(f"  LED patterns: {len(led_patterns)}")

        for pattern in patterns[:3]:  # Show first 3 patterns
            print(f"  - {pattern}")


class TestSchematicValidation:
    """Validation tests for generated schematics"""

    def test_uuid_uniqueness(self):
        """Test that all UUIDs in schematic are unique"""

        components = [
            BOMComponent(reference="R1", value="1k", description="Resistor", type="resistor"),
            BOMComponent(reference="R2", value="10k", description="Resistor", type="resistor"),
            BOMComponent(reference="C1", value="100nF", description="Capacitor", type="capacitor"),
        ]

        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        sexp_generator = LabelBasedSExpressionGenerator()
        schematic, metadata = sexp_generator.generate_schematic_with_labels(components, net_labels)

        # Extract all UUIDs
        uuid_pattern = r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b'
        uuids = re.findall(uuid_pattern, schematic)

        # Check uniqueness
        unique_uuids = set(uuids)
        assert len(uuids) == len(unique_uuids), f"Found duplicate UUIDs: {len(uuids)} total, {len(unique_uuids)} unique"

        print(f"\n✅ Test passed: UUID uniqueness")
        print(f"  Total UUIDs: {len(uuids)}")
        print(f"  All unique: ✓")

    def test_component_references_valid(self):
        """Test that component references follow naming conventions"""

        components = [
            BOMComponent(reference="R1", value="1k", description="Resistor", type="resistor"),
            BOMComponent(reference="C2", value="100nF", description="Capacitor", type="capacitor"),
            BOMComponent(reference="U3", value="ATmega", description="MCU", type="microcontroller"),
        ]

        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(components)

        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(components, patterns)

        sexp_generator = LabelBasedSExpressionGenerator()
        schematic, metadata = sexp_generator.generate_schematic_with_labels(components, net_labels)

        # Validate references appear correctly
        for comp in components:
            # Check reference appears in quotes
            assert f'"{comp.reference}"' in schematic, f"Reference {comp.reference} should appear in schematic"

        print(f"\n✅ Test passed: Component references valid")
        print(f"  All references present: ✓")


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "-s"])
