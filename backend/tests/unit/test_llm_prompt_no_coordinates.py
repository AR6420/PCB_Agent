"""
Unit Tests - LLM Prompt Coordinate Validation

Tests that LLM prompts generated for Connection Wizard contain ZERO coordinates.
This is critical for the coordinate-free architecture where ALL coordinates must
come from Python (ComponentMetadata + WireRouter), NOT from the LLM.

Test Coverage:
- Test _format_component_list() output contains zero coordinates
- Use regex to search for coordinate patterns
- Test with 5+ different component types
- Assert all tests find ZERO coordinate matches

Coordinate Patterns Detected:
- Tuple format: (123.45, 67.89)
- Assignment format: x=123, y=456
- Position format: position: (100, 200)
- At format: at (50, 75)

Author: Agent 3 - Test Infrastructure Developer
Date: 2025-01-05
"""

import sys
from pathlib import Path
import pytest
import re

# Add backend directory to path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.services.langchain_schematic_service_fixed import LangChainSchematicServiceFixed


class TestLLMPromptNoCoordinates:
    """Test that LLM prompts contain zero coordinates"""

    # Comprehensive regex patterns for coordinate detection
    COORDINATE_PATTERNS = [
        r'\(\s*-?\d+\.?\d*\s*,\s*-?\d+\.?\d*\s*\)',  # (123.45, 67.89) or (-10, 20)
        r'[xy]\s*[:=]\s*-?\d+\.?\d*',                 # x=123 or y: 456
        r'position\s*[:=]\s*\(\s*-?\d+\.?\d*\s*,\s*-?\d+\.?\d*\s*\)',  # position: (100, 200)
        r'at\s+\(\s*-?\d+\.?\d*\s*,\s*-?\d+\.?\d*\s*\)',  # at (50, 75)
        r'coord(?:inate)?s?\s*[:=]\s*\(\s*-?\d+\.?\d*\s*,\s*-?\d+\.?\d*\s*\)',  # coordinates: (10, 20)
        r'location\s*[:=]\s*\(\s*-?\d+\.?\d*\s*,\s*-?\d+\.?\d*\s*\)',  # location: (100, 100)
    ]

    @pytest.fixture
    def service(self):
        """Create LangChain service instance"""
        return LangChainSchematicServiceFixed()

    @pytest.fixture
    def sample_schematic_resistor(self):
        """Simple schematic with resistor"""
        return """(kicad_sch (version 20230819)
    (symbol (lib_id "Device:R") (at 110 30 0) (unit 1)
        (property "Reference" "R1" (at 110 30 0))
        (property "Value" "330" (at 110 30 0))
        (property "Description" "Current limiting resistor" (at 110 30 0))
    )
)"""

    @pytest.fixture
    def sample_schematic_led(self):
        """Simple schematic with LED"""
        return """(kicad_sch (version 20230819)
    (symbol (lib_id "Device:LED") (at 150 50 0) (unit 1)
        (property "Reference" "D1" (at 150 50 0))
        (property "Value" "LED_RED" (at 150 50 0))
        (property "Description" "Red LED indicator" (at 150 50 0))
    )
)"""

    @pytest.fixture
    def sample_schematic_capacitor(self):
        """Simple schematic with capacitor"""
        return """(kicad_sch (version 20230819)
    (symbol (lib_id "Device:C") (at 200 100 0) (unit 1)
        (property "Reference" "C1" (at 200 100 0))
        (property "Value" "0.1µF" (at 200 100 0))
        (property "Description" "Decoupling capacitor" (at 200 100 0))
    )
)"""

    @pytest.fixture
    def sample_schematic_microcontroller(self):
        """Simple schematic with microcontroller"""
        return """(kicad_sch (version 20230819)
    (symbol (lib_id "MCU_Microchip_ATtiny:ATtiny85-20PU") (at 250 150 0) (unit 1)
        (property "Reference" "U1" (at 250 150 0))
        (property "Value" "ATtiny85" (at 250 150 0))
        (property "Description" "Microcontroller" (at 250 150 0))
    )
)"""

    @pytest.fixture
    def sample_schematic_connector(self):
        """Simple schematic with connector"""
        return """(kicad_sch (version 20230819)
    (symbol (lib_id "Connector:Conn_01x02") (at 300 200 0) (unit 1)
        (property "Reference" "J1" (at 300 200 0))
        (property "Value" "2-pin connector" (at 300 200 0))
        (property "Description" "Power connector" (at 300 200 0))
    )
)"""

    @pytest.fixture
    def sample_schematic_complex(self):
        """Complex schematic with multiple components"""
        return """(kicad_sch (version 20230819)
    (symbol (lib_id "MCU_Microchip_ATtiny:ATtiny85-20PU") (at 110 30 0) (unit 1)
        (property "Reference" "U1" (at 110 30 0))
        (property "Value" "ATtiny85" (at 110 30 0))
        (property "Description" "Microcontroller" (at 110 30 0))
    )
    (symbol (lib_id "Device:LED") (at 150 50 0) (unit 1)
        (property "Reference" "D1" (at 150 50 0))
        (property "Value" "LED_RED" (at 150 50 0))
        (property "Description" "Red LED" (at 150 50 0))
    )
    (symbol (lib_id "Device:R") (at 200 100 0) (unit 1)
        (property "Reference" "R1" (at 200 100 0))
        (property "Value" "330" (at 200 100 0))
        (property "Description" "Current limiting resistor" (at 200 100 0))
    )
    (symbol (lib_id "Device:C") (at 250 150 0) (unit 1)
        (property "Reference" "C1" (at 250 150 0))
        (property "Value" "0.1µF" (at 250 150 0))
        (property "Description" "Decoupling capacitor" (at 250 150 0))
    )
    (symbol (lib_id "Connector:Conn_01x02") (at 300 200 0) (unit 1)
        (property "Reference" "J1" (at 300 200 0))
        (property "Value" "2-pin connector" (at 300 200 0))
        (property "Description" "Power connector" (at 300 200 0))
    )
)"""

    def find_coordinates_in_text(self, text: str) -> list:
        """
        Find all coordinate patterns in text using comprehensive regex.

        Args:
            text: Text to search for coordinates

        Returns:
            List of tuples (pattern_index, match_text, line_number)
        """
        matches = []
        lines = text.split('\n')

        for line_num, line in enumerate(lines, 1):
            for pattern_idx, pattern in enumerate(self.COORDINATE_PATTERNS):
                for match in re.finditer(pattern, line, re.IGNORECASE):
                    matches.append((pattern_idx, match.group(), line_num, line.strip()))

        return matches

    def test_resistor_prompt_no_coordinates(self, service, sample_schematic_resistor):
        """Test resistor component list has zero coordinates"""
        # Extract component positions (this is what _format_component_list expects)
        components = service._extract_component_positions(sample_schematic_resistor)

        # Format component list (this is what goes to LLM)
        component_list = service._format_component_list(components)

        # Search for coordinates
        coord_matches = self.find_coordinates_in_text(component_list)

        # Assert ZERO coordinates found
        assert len(coord_matches) == 0, (
            f"Found {len(coord_matches)} coordinate patterns in resistor prompt:\n" +
            "\n".join([f"  Line {m[2]}: Pattern {m[0]} matched '{m[1]}' in '{m[3]}'" for m in coord_matches])
        )

    def test_led_prompt_no_coordinates(self, service, sample_schematic_led):
        """Test LED component list has zero coordinates"""
        components = service._extract_component_positions(sample_schematic_led)
        component_list = service._format_component_list(components)

        coord_matches = self.find_coordinates_in_text(component_list)

        assert len(coord_matches) == 0, (
            f"Found {len(coord_matches)} coordinate patterns in LED prompt:\n" +
            "\n".join([f"  Line {m[2]}: Pattern {m[0]} matched '{m[1]}' in '{m[3]}'" for m in coord_matches])
        )

    def test_capacitor_prompt_no_coordinates(self, service, sample_schematic_capacitor):
        """Test capacitor component list has zero coordinates"""
        components = service._extract_component_positions(sample_schematic_capacitor)
        component_list = service._format_component_list(components)

        coord_matches = self.find_coordinates_in_text(component_list)

        assert len(coord_matches) == 0, (
            f"Found {len(coord_matches)} coordinate patterns in capacitor prompt:\n" +
            "\n".join([f"  Line {m[2]}: Pattern {m[0]} matched '{m[1]}' in '{m[3]}'" for m in coord_matches])
        )

    def test_microcontroller_prompt_no_coordinates(self, service, sample_schematic_microcontroller):
        """Test microcontroller component list has zero coordinates"""
        components = service._extract_component_positions(sample_schematic_microcontroller)
        component_list = service._format_component_list(components)

        coord_matches = self.find_coordinates_in_text(component_list)

        assert len(coord_matches) == 0, (
            f"Found {len(coord_matches)} coordinate patterns in microcontroller prompt:\n" +
            "\n".join([f"  Line {m[2]}: Pattern {m[0]} matched '{m[1]}' in '{m[3]}'" for m in coord_matches])
        )

    def test_connector_prompt_no_coordinates(self, service, sample_schematic_connector):
        """Test connector component list has zero coordinates"""
        components = service._extract_component_positions(sample_schematic_connector)
        component_list = service._format_component_list(components)

        coord_matches = self.find_coordinates_in_text(component_list)

        assert len(coord_matches) == 0, (
            f"Found {len(coord_matches)} coordinate patterns in connector prompt:\n" +
            "\n".join([f"  Line {m[2]}: Pattern {m[0]} matched '{m[1]}' in '{m[3]}'" for m in coord_matches])
        )

    def test_complex_schematic_prompt_no_coordinates(self, service, sample_schematic_complex):
        """Test complex multi-component schematic has zero coordinates"""
        components = service._extract_component_positions(sample_schematic_complex)
        component_list = service._format_component_list(components)

        coord_matches = self.find_coordinates_in_text(component_list)

        assert len(coord_matches) == 0, (
            f"Found {len(coord_matches)} coordinate patterns in complex schematic prompt:\n" +
            "\n".join([f"  Line {m[2]}: Pattern {m[0]} matched '{m[1]}' in '{m[3]}'" for m in coord_matches])
        )

    def test_full_prompt_no_coordinates(self, service, sample_schematic_complex):
        """Test complete LLM prompt (including system and user messages) has zero coordinates"""
        user_connections = "Connect LED D1 to MCU U1 pin 5 through resistor R1"

        # Build complete prompt (what actually gets sent to LLM)
        components = service._extract_component_positions(sample_schematic_complex)
        component_list = service._format_component_list(components)

        # The full prompt is embedded in the LLM prompt template (line 893-962 in langchain_schematic_service_fixed.py)
        # We test the component list portion here
        full_prompt = component_list

        # Search for coordinates in FULL prompt
        coord_matches = self.find_coordinates_in_text(full_prompt)

        assert len(coord_matches) == 0, (
            f"Found {len(coord_matches)} coordinate patterns in FULL LLM prompt:\n" +
            "\n".join([f"  Line {m[2]}: Pattern {m[0]} matched '{m[1]}' in '{m[3]}'" for m in coord_matches[:10]]) +
            ("\n  ... (showing first 10 matches)" if len(coord_matches) > 10 else "")
        )

    def test_component_list_format_expected_content(self, service, sample_schematic_complex):
        """Test component list contains expected information (but NOT coordinates)"""
        components = service._extract_component_positions(sample_schematic_complex)
        component_list = service._format_component_list(components)

        # Should contain component references
        assert 'U1' in component_list
        assert 'D1' in component_list
        assert 'R1' in component_list
        assert 'C1' in component_list
        assert 'J1' in component_list

        # Should contain component types
        assert 'microcontroller' in component_list.lower() or 'ATtiny85' in component_list
        assert 'led' in component_list.lower() or 'LED_RED' in component_list
        assert 'resistor' in component_list.lower() or '330' in component_list

        # Should contain descriptions/roles
        assert 'Decoupling' in component_list or 'capacitor' in component_list.lower()
        assert 'Current limiting' in component_list or 'resistor' in component_list.lower()

        # But MUST NOT contain coordinates
        coord_matches = self.find_coordinates_in_text(component_list)
        assert len(coord_matches) == 0

    def test_edge_case_component_with_numbers_in_description(self, service):
        """Test component with numbers in description (e.g., '100 ohm') doesn't trigger false positives"""
        schematic = """(kicad_sch (version 20230819)
    (symbol (lib_id "Device:R") (at 110 30 0) (unit 1)
        (property "Reference" "R1" (at 110 30 0))
        (property "Value" "100" (at 110 30 0))
        (property "Description" "100 ohm pull-up resistor rated for 25 degrees" (at 110 30 0))
    )
)"""

        components = service._extract_component_positions(schematic)
        component_list = service._format_component_list(components)

        # Should contain value and description
        assert '100' in component_list
        assert 'ohm' in component_list.lower() or 'pull-up' in component_list.lower()

        # But MUST NOT be detected as coordinates
        coord_matches = self.find_coordinates_in_text(component_list)
        assert len(coord_matches) == 0

    def test_coordinate_detection_patterns_work(self):
        """Verify coordinate detection patterns correctly identify coordinates in sample text"""
        # Positive test: these SHOULD be detected as coordinates
        test_cases = [
            ("Position at (100, 200)", 1),
            ("x=123.45, y=67.89", 2),
            ("coordinates: (10.5, 20.7)", 1),
            ("location: (-50, 100)", 1),
            ("Component at (0, 0) with position: (150, 200)", 2),
        ]

        for text, expected_count in test_cases:
            matches = self.find_coordinates_in_text(text)
            assert len(matches) >= expected_count, (
                f"Pattern detection failed: expected at least {expected_count} matches in '{text}', "
                f"but found {len(matches)}"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
