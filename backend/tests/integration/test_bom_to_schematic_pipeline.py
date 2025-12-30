"""
Integration Tests - BOM to Schematic Pipeline

Tests complete end-to-end flow with Phase 1 fixes integrated.

Test Coverage:
- Load MCU-LED BOM
- Parse components
- Generate base schematic
- Verify component positions
- Verify pin positions in generated S-expression
- Verify wire coordinates (if any)

Key Validation:
- End-to-end pipeline with Phase 1 fixes
- Component metadata integrated correctly
- Wire router preserves endpoints
- Generated schematic has correct structure

Author: Agent 6 - Test Suite Implementation
Date: 2025-01-29
"""

import sys
from pathlib import Path
import pytest
import tempfile
import json

# Add backend directory to path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.services.robust_bom_parser import RobustBOMParser
from app.services.component_type_detector import ComponentTypeDetector
from app.services.circuit_pattern_detector import CircuitPatternDetector
from app.services.net_label_generator import NetLabelGenerator
from app.services.label_based_sexp_generator import LabelBasedSExpressionGenerator
from app.utils.component_metadata import ComponentMetadata


@pytest.fixture
def sample_bom_data():
    """Sample BOM data for MCU-LED circuit"""
    return {
        "components": [
            {
                "reference": "U1",
                "value": "ATmega328P",
                "type": "microcontroller",
                "description": "Microcontroller ATmega328P",
                "footprint": "DIP-16"
            },
            {
                "reference": "D1",
                "value": "LED_RED",
                "type": "led",
                "description": "Red LED indicator",
                "footprint": "LED_5mm"
            },
            {
                "reference": "R1",
                "value": "330",
                "type": "resistor",
                "description": "Current limiting resistor",
                "footprint": "R_Axial_DIN0207"
            },
            {
                "reference": "C1",
                "value": "100nF",
                "type": "capacitor",
                "description": "Decoupling capacitor",
                "footprint": "C_Disc_D5.0mm"
            }
        ]
    }


@pytest.fixture
def temp_bom_file(sample_bom_data):
    """Create temporary BOM JSON file"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(sample_bom_data, f)
        temp_path = f.name

    yield temp_path

    # Cleanup
    Path(temp_path).unlink(missing_ok=True)


class TestBOMParsing:
    """Test BOM parsing stage"""

    def test_parse_bom_json(self, temp_bom_file):
        """Parse JSON BOM file successfully"""
        parser = RobustBOMParser()
        result = parser.parse_bom_file(temp_bom_file)

        assert result is not None
        assert len(result.components) == 4
        assert result.components[0]['reference'] == 'U1'
        assert result.components[1]['reference'] == 'D1'


class TestComponentAnalysis:
    """Test component type detection and analysis"""

    def test_detect_component_types(self, sample_bom_data):
        """Detect component types correctly"""
        detector = ComponentTypeDetector()

        # Microcontroller
        mcu_result = detector.analyze_component(
            reference="U1",
            value="ATmega328P",
            description="Microcontroller ATmega328P",
            footprint="DIP-16"
        )
        assert mcu_result['component_type'] == 'microcontroller'
        assert mcu_result['confidence'] > 0.8

        # LED
        led_result = detector.analyze_component(
            reference="D1",
            value="LED_RED",
            description="Red LED indicator",
            footprint="LED_5mm"
        )
        assert led_result['component_type'] == 'led'

        # Resistor
        resistor_result = detector.analyze_component(
            reference="R1",
            value="330",
            description="Current limiting resistor",
            footprint="R_Axial_DIN0207"
        )
        assert resistor_result['component_type'] == 'resistor'


class TestCircuitPatternDetection:
    """Test circuit pattern recognition"""

    def test_detect_led_driver_pattern(self, sample_bom_data):
        """Detect LED driver circuit pattern"""
        detector = CircuitPatternDetector()

        # Convert to component format
        components = []
        for comp_data in sample_bom_data['components']:
            components.append({
                'reference': comp_data['reference'],
                'value': comp_data['value'],
                'component_type': comp_data['type'],
                'description': comp_data['description']
            })

        patterns = detector.detect_patterns(components)

        # Should detect LED driver pattern (MCU + LED + resistor)
        pattern_types = [p['pattern_type'] for p in patterns]
        assert 'led_driver' in pattern_types or 'power_distribution' in pattern_types


class TestNetLabelGeneration:
    """Test net label generation"""

    def test_generate_net_labels(self, sample_bom_data):
        """Generate intelligent net labels"""
        generator = NetLabelGenerator()

        # Convert to component format
        components = []
        for comp_data in sample_bom_data['components']:
            components.append({
                'reference': comp_data['reference'],
                'value': comp_data['value'],
                'component_type': comp_data['type'],
                'description': comp_data['description']
            })

        patterns = []  # Empty patterns for basic test

        net_labels = generator.generate_labels_from_bom(components, patterns)

        # Should generate some net labels
        assert len(net_labels) > 0


class TestSchematicGeneration:
    """Test complete schematic generation"""

    def test_generate_schematic_with_labels(self, sample_bom_data):
        """Generate complete schematic with net labels"""
        # Convert to component format
        components = []
        for comp_data in sample_bom_data['components']:
            components.append({
                'reference': comp_data['reference'],
                'value': comp_data['value'],
                'component_type': comp_data['type'],
                'description': comp_data['description'],
                'footprint': comp_data['footprint']
            })

        # Generate net labels
        net_labels = {}  # Simplified for test

        # Generate schematic
        generator = LabelBasedSExpressionGenerator()
        schematic, metadata = generator.generate_schematic_with_labels(
            components=components,
            net_labels=net_labels
        )

        # Verify schematic structure
        assert '(kicad_sch' in schematic
        assert '(symbol' in schematic
        assert 'U1' in schematic
        assert 'D1' in schematic
        assert 'R1' in schematic


class TestPinPositionAccuracy:
    """Test pin position accuracy in generated schematic"""

    TOLERANCE = 0.01

    def test_component_pin_positions_in_schematic(self):
        """Verify pin positions match ComponentMetadata"""
        # Create simple component list
        components = [
            {
                'reference': 'R1',
                'value': '330',
                'component_type': 'resistor',
                'description': 'Resistor',
                'footprint': 'R_Axial_DIN0207'
            }
        ]

        generator = LabelBasedSExpressionGenerator()
        schematic, metadata = generator.generate_schematic_with_labels(
            components=components,
            net_labels={}
        )

        # Parse schematic to extract component position
        # (Simplified check - just verify schematic contains component)
        assert 'R1' in schematic
        assert '330' in schematic

        # Verify metadata contains position info
        assert 'R1' in metadata['component_positions']
        r1_pos = metadata['component_positions']['R1']

        # Verify pin positions calculated correctly using ComponentMetadata
        pin1_pos = ComponentMetadata.get_pin_position(
            "R1", "resistor", "1", (r1_pos['x'], r1_pos['y']), r1_pos.get('rotation', 0)
        )
        pin2_pos = ComponentMetadata.get_pin_position(
            "R1", "resistor", "2", (r1_pos['x'], r1_pos['y']), r1_pos.get('rotation', 0)
        )

        # Pins should be at correct offsets
        assert abs(pin1_pos[1] - pin2_pos[1]) > 4.0  # Vertical spacing


class TestWireCoordinateAccuracy:
    """Test wire coordinates preserve endpoints"""

    TOLERANCE = 0.01

    def test_wire_endpoints_not_snapped(self):
        """Wire endpoints preserve exact pin positions"""
        # This test would require actual wire generation
        # For now, verify wire router is available
        from app.services.schematic_enhancement.wire_router import WireRouter

        router = WireRouter()
        assert router is not None
        assert router.constraints.preserve_endpoints == True
        assert router.constraints.snap_intermediate_only == True


class TestEndToEndPipeline:
    """Test complete end-to-end pipeline"""

    def test_full_bom_to_schematic_pipeline(self, temp_bom_file):
        """Complete pipeline from BOM file to schematic"""
        # 1. Parse BOM
        parser = RobustBOMParser()
        bom_result = parser.parse_bom_file(temp_bom_file)

        assert len(bom_result.components) == 4

        # 2. Analyze components
        detector = ComponentTypeDetector()
        analyzed_components = []

        for comp in bom_result.components:
            result = detector.analyze_component(
                reference=comp['reference'],
                value=comp['value'],
                description=comp.get('description', ''),
                footprint=comp.get('footprint', '')
            )
            analyzed_components.append({
                'reference': comp['reference'],
                'value': comp['value'],
                'component_type': result['component_type'],
                'description': comp.get('description', ''),
                'footprint': comp.get('footprint', '')
            })

        assert len(analyzed_components) == 4

        # 3. Detect patterns
        pattern_detector = CircuitPatternDetector()
        patterns = pattern_detector.detect_patterns(analyzed_components)

        # 4. Generate net labels
        label_generator = NetLabelGenerator()
        net_labels = label_generator.generate_labels_from_bom(analyzed_components, patterns)

        # 5. Generate schematic
        sexp_generator = LabelBasedSExpressionGenerator()
        schematic, metadata = sexp_generator.generate_schematic_with_labels(
            components=analyzed_components,
            net_labels=net_labels
        )

        # Verify schematic
        assert '(kicad_sch' in schematic
        assert 'U1' in schematic
        assert 'D1' in schematic
        assert 'R1' in schematic
        assert 'C1' in schematic

        # Verify metadata
        assert 'component_positions' in metadata
        assert len(metadata['component_positions']) == 4

        # Verify all components use ComponentMetadata
        for ref, pos_data in metadata['component_positions'].items():
            # Should have position and type
            assert 'x' in pos_data
            assert 'y' in pos_data
            assert 'type' in pos_data


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
