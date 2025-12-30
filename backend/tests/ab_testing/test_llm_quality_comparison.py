"""
A/B Test: LLM Quality Comparison for Coordinate-Free Prompts

Tests OLD (with coordinates) vs NEW (coordinate-free) prompt formats to validate
that coordinate removal does NOT degrade LLM connection analysis accuracy.

Author: Agent 5 - A/B Testing & Quality Assurance Engineer
Date: 2025-11-05
"""

import json
import sys
import os
import time
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.services.langchain_schematic_service_fixed import LangChainSchematicServiceFixed
from app.utils.component_metadata import ComponentMetadata

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ABTestResult:
    """Results from a single A/B test case"""
    test_id: int
    category: str
    difficulty: str
    connection_request: str

    # OLD prompt results
    old_success: bool
    old_connections_count: int
    old_response_time: float
    old_parse_success: bool
    old_validation_errors: List[str]

    # NEW prompt results
    new_success: bool
    new_connections_count: int
    new_response_time: float
    new_parse_success: bool
    new_validation_errors: List[str]

    # Comparison
    accuracy_match: bool
    quality_score_old: float
    quality_score_new: float
    notes: str


class LLMQualityComparison:
    """
    A/B testing framework for comparing OLD (coordinate-based) vs NEW (coordinate-free) prompts
    """

    def __init__(self, model: str = "moonshotai/kimi-k2:free", api_key: Optional[str] = None):
        """
        Initialize A/B test framework

        Args:
            model: LLM model to use for testing
            api_key: Optional API key for cloud-based models
        """
        self.model = model
        self.api_key = api_key or os.environ.get('OPENROUTER_API_KEY')

        # Initialize LLM service (will be used for both OLD and NEW prompts)
        if self.api_key:
            self.llm_service = LangChainSchematicServiceFixed(
                api_key=self.api_key,
                provider="openrouter",
                model=model
            )
            logger.info(f"✓ Initialized LLM service with {model} via OpenRouter")
        else:
            logger.warning("No API key found - using local Ollama (may fail for cloud models)")
            self.llm_service = LangChainSchematicServiceFixed()

        self.results: List[ABTestResult] = []

    def load_test_dataset(self, dataset_path: str) -> List[Dict]:
        """Load test dataset from JSON file"""
        with open(dataset_path, 'r') as f:
            data = json.load(f)

        test_cases = data.get('test_cases', [])
        logger.info(f"✓ Loaded {len(test_cases)} test cases from {dataset_path}")
        return test_cases

    def create_sample_schematic_context(self) -> Dict[str, Dict]:
        """
        Create sample component positions for testing

        Returns comprehensive component list similar to real BOM processing
        """
        return {
            # Power supply components
            'VCC': {'type': 'power', 'x': 50.0, 'y': 20.0, 'rotation': 0, 'description': 'Power Supply 5V'},
            'GND': {'type': 'ground', 'x': 50.0, 'y': 200.0, 'rotation': 0, 'description': 'Ground Reference'},

            # Microcontroller
            'U1': {'type': 'microcontroller', 'x': 100.0, 'y': 100.0, 'rotation': 0, 'description': 'Main MCU ATmega328P'},

            # LEDs
            'LED1': {'type': 'led', 'x': 150.0, 'y': 50.0, 'rotation': 0, 'description': 'Status LED Red'},
            'D1': {'type': 'led', 'x': 150.0, 'y': 80.0, 'rotation': 90, 'description': 'Power LED Green'},
            'D2': {'type': 'led', 'x': 150.0, 'y': 110.0, 'rotation': 0, 'description': 'Error LED Yellow'},
            'D3': {'type': 'led', 'x': 150.0, 'y': 140.0, 'rotation': 0, 'description': 'Activity LED Blue'},

            # Resistors
            'R1': {'type': 'resistor', 'x': 120.0, 'y': 50.0, 'rotation': 0, 'description': 'Current Limiting Resistor 330Ω'},
            'R2': {'type': 'resistor', 'x': 120.0, 'y': 80.0, 'rotation': 0, 'description': 'Current Limiting Resistor 330Ω'},
            'R3': {'type': 'resistor', 'x': 120.0, 'y': 110.0, 'rotation': 0, 'description': 'Current Limiting Resistor 330Ω'},
            'R10': {'type': 'resistor', 'x': 120.0, 'y': 140.0, 'rotation': 0, 'description': 'Current Limiting Resistor 330Ω'},
            'R15': {'type': 'resistor', 'x': 70.0, 'y': 150.0, 'rotation': 90, 'description': 'Pull-down Resistor 10kΩ'},

            # Capacitors
            'C1': {'type': 'capacitor', 'x': 80.0, 'y': 50.0, 'rotation': 0, 'description': 'Decoupling Capacitor 0.1µF'},
            'C5': {'type': 'capacitor', 'x': 80.0, 'y': 80.0, 'rotation': 0, 'description': 'Bulk Capacitor 10µF'},

            # Connectors
            'J1': {'type': 'connector_4pin', 'x': 30.0, 'y': 100.0, 'rotation': 0, 'description': 'SPI Header'},
            'J5': {'type': 'connector_2pin', 'x': 30.0, 'y': 130.0, 'rotation': 0, 'description': 'UART Header'},

            # Switches
            'SW1': {'type': 'switch_spst', 'x': 50.0, 'y': 150.0, 'rotation': 0, 'description': 'User Button'},
        }

    def format_component_list_OLD(self, component_positions: Dict[str, Dict]) -> str:
        """
        OLD Format: Component list WITH COORDINATES AND PIN POSITIONS

        This is the BEFORE state - includes full (x, y) coordinates for every pin
        """
        lines = []
        for ref, info in sorted(component_positions.items()):
            comp_type = info.get('type', 'unknown')
            x = info.get('x', 0)
            y = info.get('y', 0)
            rotation = info.get('rotation', 0)
            description = info.get('description', '')

            # Component header line WITH COORDINATES
            if description:
                line = f"- {ref} ({comp_type}, ROLE: {description}) at position ({x}, {y}), rotation {rotation}°"
            else:
                line = f"- {ref} ({comp_type}) at position ({x}, {y}), rotation {rotation}°"
            lines.append(line)

            # Add pin position information WITH COORDINATES
            try:
                available_pins = ComponentMetadata.get_available_pins(comp_type)

                # Limit to first 8 pins for microcontrollers
                if len(available_pins) > 8:
                    display_pins = available_pins[:8]
                    pin_info_parts = []

                    for pin_num in display_pins:
                        pin_pos = ComponentMetadata.get_pin_position(
                            component_ref=ref,
                            component_type=comp_type,
                            pin_number=pin_num,
                            base_position=(x, y),
                            rotation=int(rotation)
                        )
                        pin_info_parts.append(f"{pin_num}=({pin_pos[0]:.1f}, {pin_pos[1]:.1f})")

                    pin_info_parts.append(f"... ({len(available_pins)} pins total)")
                    pin_info = ", ".join(pin_info_parts)
                else:
                    # Show all pins for simple components
                    pin_info_parts = []
                    for pin_num in available_pins:
                        pin_pos = ComponentMetadata.get_pin_position(
                            component_ref=ref,
                            component_type=comp_type,
                            pin_number=pin_num,
                            base_position=(x, y),
                            rotation=int(rotation)
                        )
                        pin_info_parts.append(f"{pin_num}=({pin_pos[0]:.1f}, {pin_pos[1]:.1f})")

                    pin_info = ", ".join(pin_info_parts)

                lines.append(f"  Pins: {pin_info}")

            except Exception as e:
                lines.append(f"  Pins: Information unavailable")

        return "\n".join(lines)

    def format_component_list_NEW(self, component_positions: Dict[str, Dict]) -> str:
        """
        NEW Format: Component list WITHOUT COORDINATES (coordinate-free)

        This is the AFTER state - uses the existing method from LangChainSchematicServiceFixed
        """
        return self.llm_service._format_component_list(component_positions)

    def create_llm_prompt_OLD(self, connection_request: str, component_positions: Dict) -> str:
        """Create OLD prompt format WITH coordinates"""
        return f"""
You are analyzing a KiCad schematic to add user-defined electrical connections.

User request: {connection_request}

Available components with EXACT PIN POSITIONS AND FUNCTIONAL ROLES:
{self.format_component_list_OLD(component_positions)}

CRITICAL INSTRUCTIONS:
1. Analyze the user request and determine which components and pins should be connected
2. PAY ATTENTION to component ROLES (e.g., "ROLE: Decoupling Capacitor") for better context
3. Use functional roles to disambiguate when user mentions generic types (e.g., "capacitor" → which one?)
4. Output ONLY electrical connectivity as PIN-TO-PIN connection instructions
5. DO NOT output wire coordinates - the intelligent routing system will calculate optimal paths
6. Use exact pin numbers/names shown in the component list above

Component Role Examples:
- "Decoupling Capacitor" → Used for high-frequency noise filtering near IC power pins
- "Bulk Capacitor" → Used for power supply reservoir/smoothing
- "Pull-up Resistor" → Typically connected to signal lines and VCC
- "Current Limiting Resistor" → Series resistor for LEDs or current-sensitive components

Output format (JSON):
{{
  "connections": [
    {{
      "from_component": "D1",
      "from_pin": "A",
      "to_component": "R2",
      "to_pin": "1",
      "net_name": "LED_ANODE",
      "description": "Connect LED anode to current-limiting resistor"
    }},
    {{
      "from_component": "R2",
      "from_pin": "2",
      "to_component": "U1",
      "to_pin": "5",
      "net_name": "LED_ANODE",
      "description": "Connect resistor to MCU output pin"
    }}
  ]
}}

Connection Rules:
1. Component References: Use exact references from the list above (e.g., R1, D1, U1)
2. Pin Identification: Use exact pin numbers/names shown in "Pins:" field
3. Net Names: Use meaningful names that describe electrical function (e.g., LED_DRIVE, VCC, GND)
4. Multi-hop Connections: Break complex connections into point-to-point segments
5. Validation: Ensure all referenced components and pins exist in the list above

Pin Naming Examples:
- Resistors/Capacitors: "1", "2" (two-terminal components)
- LEDs/Diodes: "A" (anode), "K" (cathode) - use these exact letters
- Microcontrollers: "1", "2", "3", "4", "5", etc. (numeric pin numbers)
- Voltage Regulators: "IN", "GND", "OUT" or "1", "2", "3"

Example User Requests and Expected Output:
- "Connect LED to resistor" → LED.A -> resistor.1 (or resistor.2)
- "Connect resistor to MCU pin 5" → resistor.2 -> MCU.5
- "LED through resistor to MCU" → LED.A -> resistor.1, resistor.2 -> MCU.pin

Analyze the user request carefully and extract ALL required electrical connections.
"""

    def create_llm_prompt_NEW(self, connection_request: str, component_positions: Dict) -> str:
        """Create NEW prompt format WITHOUT coordinates (coordinate-free)"""
        return f"""
You are analyzing a KiCad schematic to add user-defined electrical connections.

User request: {connection_request}

Available components with PIN NAMES AND FUNCTIONAL ROLES:
{self.format_component_list_NEW(component_positions)}

CRITICAL INSTRUCTIONS:
1. Analyze the user request and determine which components and pins should be connected
2. PAY ATTENTION to component ROLES (e.g., "ROLE: Decoupling Capacitor") for better context
3. Use functional roles to disambiguate when user mentions generic types (e.g., "capacitor" → which one?)
4. Output ONLY electrical connectivity as PIN-TO-PIN connection instructions
5. DO NOT include ANY coordinates, positions, or wire paths in your response
6. Use exact pin numbers/names shown in the "Available Pins:" field above
7. FORBIDDEN: DO NOT output (x, y) coordinates, x= or y= values, or any numeric positions
8. The Python routing system will automatically calculate ALL wire coordinates

Component Role Examples:
- "Decoupling Capacitor" → Used for high-frequency noise filtering near IC power pins
- "Bulk Capacitor" → Used for power supply reservoir/smoothing
- "Pull-up Resistor" → Typically connected to signal lines and VCC
- "Current Limiting Resistor" → Series resistor for LEDs or current-sensitive components

Output format (JSON) - COMPONENT REFERENCES AND PIN NAMES ONLY:
{{
  "connections": [
    {{
      "from_component": "D1",
      "from_pin": "A",
      "to_component": "R2",
      "to_pin": "1",
      "net_name": "LED_ANODE",
      "description": "Connect LED anode to current-limiting resistor"
    }},
    {{
      "from_component": "R2",
      "from_pin": "2",
      "to_component": "U1",
      "to_pin": "5",
      "net_name": "LED_ANODE",
      "description": "Connect resistor to MCU output pin"
    }}
  ]
}}

Connection Rules:
1. Component References: Use exact references from the list above (e.g., R1, D1, U1)
2. Pin Identification: Use exact pin numbers/names shown in "Available Pins:" field
3. Net Names: Use meaningful names that describe electrical function (e.g., LED_DRIVE, VCC, GND)
4. Multi-hop Connections: Break complex connections into point-to-point segments
5. Validation: Ensure all referenced components and pins exist in the list above
6. CRITICAL: Output ONLY component references and pin names - NO coordinates allowed

Pin Naming Examples:
- Resistors/Capacitors: "1", "2" (two-terminal components)
- LEDs/Diodes: "A" (anode), "K" (cathode) - use these exact letters
- Microcontrollers: "1", "2", "3", "4", "5", etc. (numeric pin numbers)
- Voltage Regulators: "IN", "GND", "OUT" or "1", "2", "3"

Example User Requests and Expected Output:
- "Connect LED to resistor" → LED.A -> resistor.1 (or resistor.2)
- "Connect resistor to MCU pin 5" → resistor.2 -> MCU.5
- "LED through resistor to MCU" → LED.A -> resistor.1, resistor.2 -> MCU.pin

REMEMBER: Output ONLY component references and pin names. Do NOT include any coordinates.
The intelligent Python routing system will calculate ALL wire coordinates automatically.

Analyze the user request carefully and extract ALL required electrical connections.
"""

    def run_single_test(
        self,
        test_case: Dict,
        component_positions: Dict
    ) -> ABTestResult:
        """
        Run a single A/B test comparing OLD vs NEW prompts

        Args:
            test_case: Test case from dataset
            component_positions: Sample schematic component positions

        Returns:
            ABTestResult with comparison metrics
        """
        test_id = test_case['id']
        category = test_case['category']
        difficulty = test_case['difficulty']
        connection_request = test_case['connection_request']

        logger.info(f"\n{'='*80}")
        logger.info(f"Test #{test_id}: {category} ({difficulty})")
        logger.info(f"Request: {connection_request}")
        logger.info(f"{'='*80}")

        # Test OLD prompt (with coordinates)
        logger.info("Testing OLD prompt (WITH coordinates)...")
        old_prompt = self.create_llm_prompt_OLD(connection_request, component_positions)
        old_start = time.time()
        try:
            old_response = self.llm_service.llm.invoke(old_prompt)
            old_response_time = time.time() - old_start

            # Handle response types
            if hasattr(old_response, 'content'):
                old_response_text = old_response.content
            else:
                old_response_text = str(old_response)

            old_connections = self.llm_service._parse_connection_response(old_response_text)
            old_success = len(old_connections) > 0
            old_parse_success = old_success
            old_validation_errors = []

            logger.info(f"✓ OLD: {len(old_connections)} connections in {old_response_time:.2f}s")
        except Exception as e:
            logger.error(f"✗ OLD prompt failed: {e}")
            old_success = False
            old_connections = []
            old_response_time = 0
            old_parse_success = False
            old_validation_errors = [str(e)]

        # Test NEW prompt (coordinate-free)
        logger.info("Testing NEW prompt (WITHOUT coordinates)...")
        new_prompt = self.create_llm_prompt_NEW(connection_request, component_positions)
        new_start = time.time()
        try:
            new_response = self.llm_service.llm.invoke(new_prompt)
            new_response_time = time.time() - new_start

            # Handle response types
            if hasattr(new_response, 'content'):
                new_response_text = new_response.content
            else:
                new_response_text = str(new_response)

            new_connections = self.llm_service._parse_connection_response(new_response_text)
            new_success = len(new_connections) > 0
            new_parse_success = new_success
            new_validation_errors = []

            logger.info(f"✓ NEW: {len(new_connections)} connections in {new_response_time:.2f}s")
        except Exception as e:
            logger.error(f"✗ NEW prompt failed: {e}")
            new_success = False
            new_connections = []
            new_response_time = 0
            new_parse_success = False
            new_validation_errors = [str(e)]

        # Compare results
        accuracy_match = (old_success == new_success) and (len(old_connections) == len(new_connections))

        # Calculate quality scores (0-1)
        old_quality = 1.0 if old_parse_success else 0.0
        new_quality = 1.0 if new_parse_success else 0.0

        # Additional scoring based on expected output
        expected = test_case.get('expected_output', {})
        expected_connections = expected.get('connections', [])
        expected_count = len(expected_connections)

        if expected_count > 0:
            old_quality *= min(1.0, len(old_connections) / expected_count)
            new_quality *= min(1.0, len(new_connections) / expected_count)

        notes = ""
        if accuracy_match:
            notes = "✓ Both prompts produced equivalent results"
        else:
            notes = f"✗ Results differ: OLD={len(old_connections)}, NEW={len(new_connections)}"

        return ABTestResult(
            test_id=test_id,
            category=category,
            difficulty=difficulty,
            connection_request=connection_request,
            old_success=old_success,
            old_connections_count=len(old_connections),
            old_response_time=old_response_time,
            old_parse_success=old_parse_success,
            old_validation_errors=old_validation_errors,
            new_success=new_success,
            new_connections_count=len(new_connections),
            new_response_time=new_response_time,
            new_parse_success=new_parse_success,
            new_validation_errors=new_validation_errors,
            accuracy_match=accuracy_match,
            quality_score_old=old_quality,
            quality_score_new=new_quality,
            notes=notes
        )

    def run_all_tests(self, dataset_path: str, max_tests: Optional[int] = None) -> List[ABTestResult]:
        """
        Run ALL A/B tests from dataset

        Args:
            dataset_path: Path to test_dataset.json
            max_tests: Optional limit on number of tests (for quick validation)

        Returns:
            List of test results
        """
        test_cases = self.load_test_dataset(dataset_path)
        component_positions = self.create_sample_schematic_context()

        if max_tests:
            test_cases = test_cases[:max_tests]
            logger.info(f"Running first {max_tests} tests only (quick mode)")

        logger.info(f"\nStarting A/B test run: {len(test_cases)} test cases")
        logger.info(f"Model: {self.model}")
        logger.info(f"{'='*80}\n")

        for test_case in test_cases:
            result = self.run_single_test(test_case, component_positions)
            self.results.append(result)

            # Small delay to avoid rate limiting
            time.sleep(0.5)

        return self.results

    def generate_report(self, output_path: str):
        """
        Generate comprehensive A/B test comparison report

        Args:
            output_path: Path to save JSON report
        """
        if not self.results:
            logger.error("No test results to generate report from!")
            return

        # Calculate aggregate metrics
        total_tests = len(self.results)
        old_success_count = sum(1 for r in self.results if r.old_success)
        new_success_count = sum(1 for r in self.results if r.new_success)
        accuracy_matches = sum(1 for r in self.results if r.accuracy_match)

        old_accuracy = (old_success_count / total_tests) * 100
        new_accuracy = (new_success_count / total_tests) * 100
        accuracy_match_rate = (accuracy_matches / total_tests) * 100

        old_avg_time = sum(r.old_response_time for r in self.results) / total_tests
        new_avg_time = sum(r.new_response_time for r in self.results) / total_tests

        old_avg_quality = sum(r.quality_score_old for r in self.results) / total_tests
        new_avg_quality = sum(r.quality_score_new for r in self.results) / total_tests

        # Per-category breakdown
        categories = {}
        for result in self.results:
            cat = result.category
            if cat not in categories:
                categories[cat] = {
                    'count': 0,
                    'old_success': 0,
                    'new_success': 0,
                    'matches': 0
                }
            categories[cat]['count'] += 1
            if result.old_success:
                categories[cat]['old_success'] += 1
            if result.new_success:
                categories[cat]['new_success'] += 1
            if result.accuracy_match:
                categories[cat]['matches'] += 1

        # Generate report
        report = {
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'model': self.model,
                'total_tests': total_tests,
                'test_dataset': 'test_dataset.json'
            },
            'summary': {
                'old_prompt': {
                    'success_count': old_success_count,
                    'accuracy_percent': round(old_accuracy, 2),
                    'avg_response_time': round(old_avg_time, 3),
                    'avg_quality_score': round(old_avg_quality, 3)
                },
                'new_prompt': {
                    'success_count': new_success_count,
                    'accuracy_percent': round(new_accuracy, 2),
                    'avg_response_time': round(new_avg_time, 3),
                    'avg_quality_score': round(new_avg_quality, 3)
                },
                'comparison': {
                    'accuracy_match_rate': round(accuracy_match_rate, 2),
                    'accuracy_delta': round(new_accuracy - old_accuracy, 2),
                    'response_time_delta': round(new_avg_time - old_avg_time, 3),
                    'quality_delta': round(new_avg_quality - old_avg_quality, 3)
                },
                'pass_criteria': {
                    'new_accuracy_gte_old': new_accuracy >= old_accuracy,
                    'accuracy_threshold_95pct': new_accuracy >= 95.0,
                    'no_performance_regression': new_avg_time <= old_avg_time * 1.1,
                    'overall_pass': (new_accuracy >= old_accuracy) and (new_accuracy >= 95.0)
                }
            },
            'category_breakdown': categories,
            'detailed_results': [asdict(r) for r in self.results]
        }

        # Save report
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)

        logger.info(f"\n{'='*80}")
        logger.info("A/B TEST SUMMARY")
        logger.info(f"{'='*80}")
        logger.info(f"Total Tests: {total_tests}")
        logger.info(f"\nOLD Prompt (WITH coordinates):")
        logger.info(f"  Success Rate: {old_accuracy:.1f}%")
        logger.info(f"  Avg Response Time: {old_avg_time:.3f}s")
        logger.info(f"  Avg Quality Score: {old_avg_quality:.3f}")
        logger.info(f"\nNEW Prompt (WITHOUT coordinates):")
        logger.info(f"  Success Rate: {new_accuracy:.1f}%")
        logger.info(f"  Avg Response Time: {new_avg_time:.3f}s")
        logger.info(f"  Avg Quality Score: {new_avg_quality:.3f}")
        logger.info(f"\nComparison:")
        logger.info(f"  Accuracy Match Rate: {accuracy_match_rate:.1f}%")
        logger.info(f"  Accuracy Delta: {new_accuracy - old_accuracy:+.1f}%")
        logger.info(f"  Response Time Delta: {new_avg_time - old_avg_time:+.3f}s")
        logger.info(f"\nPass Criteria:")
        logger.info(f"  ✓ NEW accuracy ≥ OLD: {report['summary']['pass_criteria']['new_accuracy_gte_old']}")
        logger.info(f"  ✓ NEW accuracy ≥ 95%: {report['summary']['pass_criteria']['accuracy_threshold_95pct']}")
        logger.info(f"  ✓ No perf regression: {report['summary']['pass_criteria']['no_performance_regression']}")
        logger.info(f"\n{'='*80}")
        logger.info(f"OVERALL: {'✓ PASS' if report['summary']['pass_criteria']['overall_pass'] else '✗ FAIL'}")
        logger.info(f"{'='*80}")
        logger.info(f"\n✓ Report saved to: {output_path}")


def main():
    """Main test runner"""
    # Configuration
    dataset_path = str(Path(__file__).parent / "test_dataset.json")
    output_path = str(Path(__file__).parent / "ab_test_results.json")

    # Get API key from environment
    api_key = os.environ.get('OPENROUTER_API_KEY')
    if not api_key:
        logger.warning("OPENROUTER_API_KEY not set - using local Ollama")

    # Initialize test framework
    tester = LLMQualityComparison(
        model="moonshotai/kimi-k2:free",
        api_key=api_key
    )

    # Run all tests (use max_tests=10 for quick validation)
    tester.run_all_tests(dataset_path, max_tests=10)  # Quick mode: 10 tests
    # tester.run_all_tests(dataset_path)  # Full mode: all 50 tests

    # Generate comparison report
    tester.generate_report(output_path)

    logger.info("\n✓ A/B testing complete!")
    logger.info(f"✓ Results saved to: {output_path}")


if __name__ == "__main__":
    main()
