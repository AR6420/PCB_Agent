"""
Validation Tests - LLM Response Coordinate Ban

Tests with 50+ varied connection requests to ensure LLM NEVER provides coordinates.
This is critical for enforcing coordinate-free architecture at the LLM boundary.

Test Coverage:
- Test with 50+ varied connection requests
- Ensure LLM NEVER provides coordinates in responses
- Test natural language variations (simple → complex requests)
- Assert zero coordinate patterns in all LLM responses

Test Strategy:
- Mock LLM responses with realistic connection formats
- Validate against coordinate patterns
- Test edge cases and natural language variations
- Ensure coordinate validation catches ALL patterns

Author: Agent 3 - Test Infrastructure Developer
Date: 2025-01-05
"""

import sys
from pathlib import Path
import pytest
import re
from typing import List, Dict

# Add backend directory to path
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.services.langchain_schematic_service_fixed import LangChainSchematicServiceFixed


class TestLLMResponseCoordinateBan:
    """Test that LLM responses NEVER contain coordinates (50+ test cases)"""

    # Comprehensive coordinate detection patterns (same as Agent 1's validation)
    COORDINATE_PATTERNS = [
        r'\(\s*-?\d+\.?\d*\s*,\s*-?\d+\.?\d*\s*\)',  # (123.45, 67.89) or (-10, 20)
        r'\bx\s*[:=]\s*-?\d+\.?\d*\b',                 # x=123 or x: 456
        r'\by\s*[:=]\s*-?\d+\.?\d*\b',                 # y=123 or y: 456
        r'"position"\s*:\s*\[',                         # "position": [x, y]
        r'"coordinates"\s*:\s*\[',                      # "coordinates": [x, y]
        r'"x"\s*:\s*-?\d+\.?\d*',                       # "x": 123.45
        r'"y"\s*:\s*-?\d+\.?\d*',                       # "y": 123.45
    ]

    @pytest.fixture
    def service(self):
        """Create LangChain service instance"""
        return LangChainSchematicServiceFixed()

    # ========== VALID RESPONSES (50+ test cases) ==========
    # These should all PASS validation (no coordinates)

    @pytest.fixture
    def valid_connection_responses(self):
        """50+ valid connection responses WITHOUT coordinates"""
        return [
            # Simple connections
            '{"connections": [{"from_component": "U1", "from_pin": "5", "to_component": "R1", "to_pin": "1", "net_name": "MCU_OUT"}]}',
            '{"connections": [{"from_component": "R1", "from_pin": "2", "to_component": "D1", "to_pin": "A", "net_name": "LED_DRIVE"}]}',
            '{"connections": [{"from_component": "D1", "from_pin": "K", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',
            '{"connections": [{"from_component": "C1", "from_pin": "1", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',
            '{"connections": [{"from_component": "C1", "from_pin": "2", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',

            # Multi-hop connections
            '{"connections": [{"from_component": "U1", "from_pin": "5", "to_component": "R1", "to_pin": "1", "net_name": "GPIO5"}, {"from_component": "R1", "from_pin": "2", "to_component": "D1", "to_pin": "A", "net_name": "GPIO5"}]}',
            '{"connections": [{"from_component": "U1", "from_pin": "8", "to_component": "C1", "to_pin": "1", "net_name": "VCC"}, {"from_component": "C1", "from_pin": "1", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',

            # Power connections
            '{"connections": [{"from_component": "U1", "from_pin": "8", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',
            '{"connections": [{"from_component": "U1", "from_pin": "4", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',
            '{"connections": [{"from_component": "J1", "from_pin": "1", "to_component": "VCC", "to_pin": "1", "net_name": "VCC_IN"}]}',

            # Descriptions without coordinates
            '{"connections": [{"from_component": "U1", "from_pin": "5", "to_component": "R1", "to_pin": "1", "net_name": "MCU_GPIO5", "description": "MCU output to current limiting resistor"}]}',
            '{"connections": [{"from_component": "R1", "from_pin": "2", "to_component": "D1", "to_pin": "A", "net_name": "LED_ANODE", "description": "Connect resistor to LED anode terminal"}]}',
            '{"connections": [{"from_component": "D1", "from_pin": "K", "to_component": "GND", "to_pin": "1", "net_name": "GND", "description": "LED cathode to ground rail"}]}',

            # Complex multi-connection responses
            '{"connections": [{"from_component": "U1", "from_pin": "5", "to_component": "R1", "to_pin": "1", "net_name": "GPIO5"}, {"from_component": "R1", "from_pin": "2", "to_component": "D1", "to_pin": "A", "net_name": "GPIO5"}, {"from_component": "D1", "from_pin": "K", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',

            # Connector connections
            '{"connections": [{"from_component": "J1", "from_pin": "1", "to_component": "U1", "to_pin": "1", "net_name": "RESET"}]}',
            '{"connections": [{"from_component": "J1", "from_pin": "2", "to_component": "U1", "from_pin": "2", "net_name": "SCK"}]}',
            '{"connections": [{"from_component": "J1", "from_pin": "3", "to_component": "U1", "to_pin": "3", "net_name": "MISO"}]}',

            # I2C connections
            '{"connections": [{"from_component": "U1", "from_pin": "7", "to_component": "R2", "to_pin": "1", "net_name": "I2C_SDA"}]}',
            '{"connections": [{"from_component": "U1", "from_pin": "6", "to_component": "R3", "to_pin": "1", "net_name": "I2C_SCL"}]}',

            # SPI connections
            '{"connections": [{"from_component": "U1", "from_pin": "10", "to_component": "U2", "to_pin": "5", "net_name": "SPI_MOSI"}]}',
            '{"connections": [{"from_component": "U1", "from_pin": "11", "to_component": "U2", "to_pin": "6", "net_name": "SPI_MISO"}]}',
            '{"connections": [{"from_component": "U1", "from_pin": "12", "to_component": "U2", "to_pin": "7", "net_name": "SPI_SCK"}]}',

            # Crystal oscillator connections
            '{"connections": [{"from_component": "Y1", "from_pin": "1", "to_component": "U1", "to_pin": "9", "net_name": "XTAL1"}]}',
            '{"connections": [{"from_component": "Y1", "from_pin": "2", "to_component": "U1", "to_pin": "10", "net_name": "XTAL2"}]}',

            # Decoupling capacitor connections
            '{"connections": [{"from_component": "C2", "from_pin": "1", "to_component": "U1", "to_pin": "8", "net_name": "VCC"}]}',
            '{"connections": [{"from_component": "C2", "from_pin": "2", "to_component": "U1", "to_pin": "4", "net_name": "GND"}]}',

            # Switch connections
            '{"connections": [{"from_component": "SW1", "from_pin": "1", "to_component": "U1", "to_pin": "1", "net_name": "RESET"}]}',
            '{"connections": [{"from_component": "SW1", "from_pin": "2", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',

            # Voltage regulator connections
            '{"connections": [{"from_component": "U2", "from_pin": "IN", "to_component": "J1", "to_pin": "1", "net_name": "VIN"}]}',
            '{"connections": [{"from_component": "U2", "from_pin": "OUT", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',
            '{"connections": [{"from_component": "U2", "from_pin": "GND", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',

            # Op-amp connections
            '{"connections": [{"from_component": "U3", "from_pin": "1", "to_component": "R4", "to_pin": "1", "net_name": "OPAMP_IN"}]}',
            '{"connections": [{"from_component": "U3", "from_pin": "2", "to_component": "R5", "to_pin": "1", "net_name": "OPAMP_FB"}]}',
            '{"connections": [{"from_component": "U3", "from_pin": "3", "to_component": "R6", "to_pin": "1", "net_name": "OPAMP_OUT"}]}',

            # Transistor connections
            '{"connections": [{"from_component": "Q1", "from_pin": "B", "to_component": "R7", "to_pin": "2", "net_name": "BASE_DRIVE"}]}',
            '{"connections": [{"from_component": "Q1", "from_pin": "C", "to_component": "D2", "to_pin": "A", "net_name": "COLLECTOR"}]}',
            '{"connections": [{"from_component": "Q1", "from_pin": "E", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',

            # Diode connections
            '{"connections": [{"from_component": "D3", "from_pin": "A", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',
            '{"connections": [{"from_component": "D3", "from_pin": "K", "to_component": "U1", "to_pin": "8", "net_name": "VCC_PROT"}]}',

            # Fuse connections
            '{"connections": [{"from_component": "F1", "from_pin": "1", "to_component": "J1", "to_pin": "1", "net_name": "VIN"}]}',
            '{"connections": [{"from_component": "F1", "from_pin": "2", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',

            # Inductor connections
            '{"connections": [{"from_component": "L1", "from_pin": "1", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',
            '{"connections": [{"from_component": "L1", "from_pin": "2", "to_component": "C3", "to_pin": "1", "net_name": "VCC_FILT"}]}',

            # Transformer connections
            '{"connections": [{"from_component": "T1", "from_pin": "1", "to_component": "J2", "to_pin": "1", "net_name": "PRI_1"}]}',
            '{"connections": [{"from_component": "T1", "from_pin": "2", "to_component": "J2", "to_pin": "2", "net_name": "PRI_2"}]}',

            # Multi-pin connector connections
            '{"connections": [{"from_component": "J3", "from_pin": "1", "to_component": "VCC", "to_pin": "1", "net_name": "VCC"}]}',
            '{"connections": [{"from_component": "J3", "from_pin": "2", "to_component": "U1", "to_pin": "5", "net_name": "TX"}]}',
            '{"connections": [{"from_component": "J3", "from_pin": "3", "to_component": "U1", "to_pin": "6", "net_name": "RX"}]}',
            '{"connections": [{"from_component": "J3", "from_pin": "4", "to_component": "GND", "to_pin": "1", "net_name": "GND"}]}',

            # Header connections
            '{"connections": [{"from_component": "H1", "from_pin": "1", "to_component": "U1", "to_pin": "1", "net_name": "D0"}]}',
            '{"connections": [{"from_component": "H1", "from_pin": "2", "to_component": "U1", "to_pin": "2", "net_name": "D1"}]}',
            '{"connections": [{"from_component": "H1", "from_pin": "3", "to_component": "U1", "to_pin": "3", "net_name": "D2"}]}',

            # Additional complex cases (to reach 50+)
            '{"connections": [{"from_component": "U1", "from_pin": "15", "to_component": "R8", "to_pin": "1", "net_name": "PWM_OUT", "description": "PWM output for motor control"}]}',
            '{"connections": [{"from_component": "R8", "from_pin": "2", "to_component": "Q2", "to_pin": "B", "net_name": "PWM_OUT", "description": "PWM signal to transistor base"}]}',
        ]

    def find_coordinates(self, text: str) -> List[str]:
        """Find all coordinate patterns in text"""
        matches = []
        for pattern in self.COORDINATE_PATTERNS:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                matches.append(match.group())
        return matches

    def test_all_valid_responses_pass(self, service, valid_connection_responses):
        """Test that all 50+ valid responses pass coordinate validation"""
        failed_responses = []

        for idx, response in enumerate(valid_connection_responses, 1):
            # Parse response using service's validation
            try:
                connections = service._parse_connection_response(response)

                # If parsing succeeds, no coordinates were detected (validation passed)
                assert connections is not None, f"Response {idx} failed to parse: {response[:100]}"

            except ValueError as e:
                # If ValueError is raised, it means coordinates were detected
                failed_responses.append((idx, response, str(e)))

        # Assert ALL responses passed
        assert len(failed_responses) == 0, (
            f"{len(failed_responses)} responses failed coordinate validation:\n" +
            "\n".join([f"  Response {idx}: {resp[:100]}... - Error: {err}"
                      for idx, resp, err in failed_responses])
        )

    # ========== INVALID RESPONSES (should FAIL validation) ==========

    @pytest.fixture
    def invalid_responses_with_coordinates(self):
        """Invalid responses containing coordinates (should be REJECTED)"""
        return [
            # Direct coordinates in connection
            '{"connections": [{"from_component": "U1", "from_pin": "5", "from_position": [110, 30], "to_component": "R1", "to_pin": "1", "to_position": [150, 50]}]}',

            # Coordinates in description
            '{"connections": [{"from_component": "U1", "from_pin": "5", "to_component": "R1", "to_pin": "1", "description": "Wire from (110, 30) to (150, 50)"}]}',

            # X/Y format coordinates
            '{"connections": [{"from_component": "U1", "from_pin": "5", "from_x": 110, "from_y": 30, "to_component": "R1", "to_pin": "1"}]}',

            # Position array
            '{"connections": [{"from_component": "U1", "from_pin": "5", "position": [110.0, 30.0], "to_component": "R1", "to_pin": "1"}]}',

            # Coordinates in net_name (weird but should be caught)
            '{"connections": [{"from_component": "U1", "from_pin": "5", "to_component": "R1", "to_pin": "1", "net_name": "NET_110_30"}]}',

            # Mixed format
            '{"connections": [{"from_component": "U1", "from_pin": "5", "to_component": "R1", "to_pin": "1", "wire_path": {"start": [110, 30], "end": [150, 50]}}]}',
        ]

    def test_invalid_responses_rejected(self, service, invalid_responses_with_coordinates):
        """Test that responses with coordinates are REJECTED"""
        passed_responses = []

        for idx, response in enumerate(invalid_responses_with_coordinates, 1):
            try:
                # This should raise ValueError due to coordinate detection
                connections = service._parse_connection_response(response)

                # If we get here, validation FAILED to catch coordinates
                passed_responses.append((idx, response))

            except ValueError as e:
                # Expected behavior - coordinates detected and rejected
                assert "COORDINATE" in str(e).upper() or "coordinate" in str(e), (
                    f"ValueError raised but not for coordinates: {e}"
                )

        # Assert ALL invalid responses were rejected
        assert len(passed_responses) == 0, (
            f"{len(passed_responses)} invalid responses were NOT rejected:\n" +
            "\n".join([f"  Response {idx}: {resp[:100]}..." for idx, resp in passed_responses])
        )

    def test_natural_language_variations(self, service):
        """Test natural language connection requests (no coordinates in any)"""
        natural_requests = [
            "Connect LED to resistor",
            "Connect the LED anode to resistor pin 1",
            "Wire MCU pin 5 to LED through resistor",
            "Connect power to VCC rail",
            "Link ground pins together",
            "Connect I2C SDA and SCL with pull-up resistors",
            "Wire up the crystal oscillator",
            "Connect decoupling capacitor between VCC and GND",
            "Hook up the reset button",
            "Connect UART TX and RX pins",
        ]

        # These are user requests, not LLM responses
        # We test that they don't accidentally contain coordinate patterns
        for request in natural_requests:
            coords = self.find_coordinates(request)
            assert len(coords) == 0, f"Natural language request contains coordinates: {request} -> {coords}"

    def test_edge_cases_with_numbers(self, service):
        """Test edge cases where numbers appear but are NOT coordinates"""
        edge_case_responses = [
            # Component values with numbers
            '{"connections": [{"from_component": "R1", "from_pin": "1", "to_component": "C1", "to_pin": "1", "description": "330 ohm resistor to 0.1uF capacitor"}]}',

            # Pin numbers that might look like coordinates
            '{"connections": [{"from_component": "U1", "from_pin": "10", "to_component": "U2", "to_pin": "20", "net_name": "BUS_10_20"}]}',

            # Descriptions with measurements
            '{"connections": [{"from_component": "R1", "from_pin": "1", "to_component": "C1", "to_pin": "1", "description": "Wire length should be less than 10 mm"}]}',

            # Component types with numbers
            '{"connections": [{"from_component": "U1", "from_pin": "1", "to_component": "Q1", "to_pin": "1", "description": "ATtiny85 to 2N2222 transistor"}]}',
        ]

        for response in edge_case_responses:
            # These should all PASS (no coordinate patterns)
            connections = service._parse_connection_response(response)
            assert connections is not None and len(connections) > 0

    def test_coordinate_pattern_detection_accuracy(self):
        """Verify coordinate pattern detection is accurate (no false positives)"""
        # These should NOT be detected as coordinates
        false_positive_tests = [
            ("Pin 10", 0),
            ("Value: 100 ohms", 0),
            ("ATtiny85", 0),
            ("2N2222 transistor", 0),
            ("Bus width: 8 bits", 0),
            ("Voltage: 3.3V", 0),
        ]

        for text, expected_count in false_positive_tests:
            matches = self.find_coordinates(text)
            assert len(matches) == expected_count, (
                f"False positive detected in '{text}': found {matches}"
            )

        # These SHOULD be detected as coordinates
        true_positive_tests = [
            ("Position at (100, 200)", 1),
            ("x=123, y=456", 2),
            ('{"position": [10, 20]}', 1),
            ("Coordinates: (50.5, 75.3)", 1),
        ]

        for text, min_expected in true_positive_tests:
            matches = self.find_coordinates(text)
            assert len(matches) >= min_expected, (
                f"Coordinate pattern NOT detected in '{text}': expected >={min_expected}, found {len(matches)}"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
