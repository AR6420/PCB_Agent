#!/usr/bin/env python3
"""
Pre-Deployment Coordinate Source Validation Script

Standalone script that validates 100% of wire coordinates originate from Python functions
(ComponentMetadata + WireRouter), never from LLM-generated content.

Author: Agent 2 - Coordinate Validation Engineer
Date: 2025-01-05
Status: Production Ready

USAGE:
    # Basic usage (validates sample schematic)
    python scripts/validate_coordinate_sources.py

    # Validate specific schematic file
    python scripts/validate_coordinate_sources.py --schematic path/to/schematic.kicad_sch

    # Validate with connections JSON
    python scripts/validate_coordinate_sources.py --schematic file.kicad_sch --connections connections.json

    # Verbose output with detailed trace
    python scripts/validate_coordinate_sources.py --verbose

    # Exit code usage in CI/CD
    python scripts/validate_coordinate_sources.py && echo "PASS" || echo "FAIL"

EXIT CODES:
    0: Validation successful (100% coordinates from Python)
    1: Validation failed (suspicious coordinates detected)
    2: Script error (file not found, parse error, etc.)

VALIDATION CRITERIA:
    - SUCCESS: 0 suspicious coordinates, confidence ≥ 0.95
    - FAILURE: Any suspicious coordinates detected
    - WARNING: Grid-snapped percentage > 50% (still passes, but investigate)
"""

import sys
import os
import json
import argparse
import logging
from pathlib import Path
from typing import Dict, Any, List

# Add backend to path for imports
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))

from app.utils.coordinate_validation import CoordinateValidator, ValidationReport


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_schematic(file_path: str) -> str:
    """
    Load KiCad schematic file.

    Args:
        file_path: Path to .kicad_sch file

    Returns:
        Schematic S-expression content

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is not valid KiCad format
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Schematic file not found: {file_path}")

    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Basic validation
    if not content.startswith('(kicad_sch'):
        raise ValueError(f"Invalid KiCad schematic format: {file_path}")

    return content


def load_connections(file_path: str) -> List[Dict[str, Any]]:
    """
    Load connections JSON file.

    Args:
        file_path: Path to connections JSON file

    Returns:
        List of connection dictionaries

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If JSON is invalid
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Connections file not found: {file_path}")

    with open(file_path, 'r', encoding='utf-8') as f:
        connections = json.load(f)

    if not isinstance(connections, list):
        raise ValueError("Connections must be a JSON array")

    return connections


def generate_sample_data() -> tuple[str, List[Dict[str, Any]]]:
    """
    Generate sample schematic and connections for testing.

    Returns:
        Tuple of (schematic_sexp, connection_list)

    Sample represents a simple LED circuit:
        MCU U1 → Resistor R2 → LED D1 → GND
    """
    schematic_sexp = '''(kicad_sch (version 20230121) (generator eeschema)

  (symbol (lib_id "Device:R") (at 120.0 30.0 0)
    (property "Reference" "R2" (at 121.0 31.0 0))
    (property "Value" "330R" (at 121.0 29.0 0))
  )

  (symbol (lib_id "Device:LED") (at 140.0 30.0 0)
    (property "Reference" "D1" (at 141.0 31.0 0))
    (property "Value" "Red" (at 141.0 29.0 0))
  )

  (symbol (lib_id "MCU_Microchip_ATtiny:ATtiny85-20PU") (at 90.0 30.0 0)
    (property "Reference" "U1" (at 91.0 31.0 0))
    (property "Value" "ATtiny85" (at 91.0 29.0 0))
  )

  (wire (pts (xy 107.54 30.0) (xy 120.0 30.0))
    (stroke (width 0) (type default))
    (uuid abc123)
  )

  (wire (pts (xy 123.302 30.0) (xy 133.65 30.0))
    (stroke (width 0) (type default))
    (uuid def456)
  )

  (wire (pts (xy 146.35 30.0) (xy 150.0 30.0))
    (stroke (width 0) (type default))
    (uuid ghi789)
  )
)'''

    connections = [
        {
            "from_component": "U1",
            "from_pin": "5",
            "to_component": "R2",
            "to_pin": "1",
            "net_name": "MCU_OUT",
            "description": "MCU output to resistor"
        },
        {
            "from_component": "R2",
            "from_pin": "2",
            "to_component": "D1",
            "to_pin": "A",
            "net_name": "LED_ANODE",
            "description": "Resistor to LED anode"
        },
        {
            "from_component": "D1",
            "from_pin": "K",
            "to_component": "GND",
            "to_pin": "1",
            "net_name": "GND",
            "description": "LED cathode to ground"
        }
    ]

    return schematic_sexp, connections


def print_validation_report(report: ValidationReport, verbose: bool = False):
    """
    Print formatted validation report to stdout.

    Args:
        report: ValidationReport object
        verbose: If True, print detailed coordinate traces
    """
    print("\n" + "=" * 80)
    print("COORDINATE SOURCE VALIDATION REPORT")
    print("=" * 80)

    # Summary
    print("\n[SUMMARY]")
    print("-" * 80)
    print(f"Total Wires: {report.total_wires}")
    print(f"Total Coordinates: {report.total_coordinates}")
    print(f"Validation Status: {'✅ PASS' if report.is_valid else '❌ FAIL'}")
    print(f"Confidence Score: {report.confidence_score:.2f}")

    # Breakdown by source
    print("\n[COORDINATE SOURCES]")
    print("-" * 80)

    metadata_pct = (report.metadata_count / report.total_coordinates * 100) if report.total_coordinates > 0 else 0
    router_pct = (report.router_count / report.total_coordinates * 100) if report.total_coordinates > 0 else 0
    grid_pct = (report.grid_snapped_count / report.total_coordinates * 100) if report.total_coordinates > 0 else 0
    suspicious_pct = (report.suspicious_count / report.total_coordinates * 100) if report.total_coordinates > 0 else 0

    print(f"ComponentMetadata:    {report.metadata_count:4d} ({metadata_pct:5.1f}%) ✅")
    print(f"WireRouter:           {report.router_count:4d} ({router_pct:5.1f}%) ✅")
    print(f"Grid-Snapped Points:  {report.grid_snapped_count:4d} ({grid_pct:5.1f}%) ⚠️")
    print(f"Suspicious/Unknown:   {report.suspicious_count:4d} ({suspicious_pct:5.1f}%) {'❌ CRITICAL' if report.suspicious_count > 0 else '✅'}")

    # Validation errors and warnings
    if report.validation_errors:
        print("\n[ERRORS]")
        print("-" * 80)
        for error in report.validation_errors:
            print(f"❌ {error}")

    if report.validation_warnings:
        print("\n[WARNINGS]")
        print("-" * 80)
        for warning in report.validation_warnings:
            print(f"⚠️  {warning}")

    # Detailed trace (verbose mode)
    if verbose:
        if report.metadata_coordinates:
            print("\n[COMPONENT METADATA COORDINATES]")
            print("-" * 80)
            for coord in report.metadata_coordinates[:10]:  # Limit to first 10
                print(f"  ({coord.x:.2f}, {coord.y:.2f}) → {coord.component_ref}.{coord.pin_number}")
                print(f"    Reasoning: {coord.reasoning}")

        if report.router_coordinates:
            print("\n[WIRE ROUTER COORDINATES]")
            print("-" * 80)
            for coord in report.router_coordinates[:10]:  # Limit to first 10
                print(f"  ({coord.x:.2f}, {coord.y:.2f}) → Segment {coord.wire_segment_id}")
                print(f"    Reasoning: {coord.reasoning}")

        if report.grid_snapped_coordinates:
            print("\n[GRID-SNAPPED COORDINATES]")
            print("-" * 80)
            for coord in report.grid_snapped_coordinates[:10]:  # Limit to first 10
                print(f"  ({coord.x:.2f}, {coord.y:.2f})")
                print(f"    Reasoning: {coord.reasoning}")

        if report.suspicious_coordinates:
            print("\n[SUSPICIOUS COORDINATES - INVESTIGATE]")
            print("-" * 80)
            for coord in report.suspicious_coordinates:
                print(f"  ❌ ({coord.x:.2f}, {coord.y:.2f})")
                print(f"    Reasoning: {coord.reasoning}")

    # Final verdict
    print("\n" + "=" * 80)
    if report.is_valid:
        if report.suspicious_count == 0:
            print("✅ VALIDATION PASSED: 100% coordinates from Python functions")
        else:
            print("⚠️  VALIDATION PASSED WITH WARNINGS: Review suspicious coordinates")
    else:
        print("❌ VALIDATION FAILED: Suspicious coordinates detected")
        print("   ACTION REQUIRED: Review LLM integration for coordinate generation")

    print("=" * 80 + "\n")


def main():
    """
    Main entry point for validation script.

    Returns:
        Exit code (0=success, 1=failure, 2=error)
    """
    parser = argparse.ArgumentParser(
        description='Validate coordinate sources in KiCad schematic',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        '--schematic',
        type=str,
        help='Path to KiCad schematic file (.kicad_sch)'
    )

    parser.add_argument(
        '--connections',
        type=str,
        help='Path to connections JSON file'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Print detailed coordinate traces'
    )

    parser.add_argument(
        '--json-output',
        type=str,
        help='Save validation report to JSON file'
    )

    args = parser.parse_args()

    try:
        # Load schematic and connections
        if args.schematic:
            logger.info(f"Loading schematic from: {args.schematic}")
            schematic_sexp = load_schematic(args.schematic)

            if args.connections:
                logger.info(f"Loading connections from: {args.connections}")
                connections = load_connections(args.connections)
            else:
                logger.warning("No connections file provided - using empty list")
                connections = []
        else:
            logger.info("No schematic provided - using sample data")
            schematic_sexp, connections = generate_sample_data()

        # Run validation
        logger.info("Running coordinate source validation...")
        validator = CoordinateValidator()
        report = validator.validate_coordinate_sources(schematic_sexp, connections)

        # Print report
        print_validation_report(report, verbose=args.verbose)

        # Save JSON output if requested
        if args.json_output:
            report_dict = report.to_dict()
            with open(args.json_output, 'w', encoding='utf-8') as f:
                json.dump(report_dict, f, indent=2)
            logger.info(f"Validation report saved to: {args.json_output}")

        # Return exit code
        if report.is_valid and report.suspicious_count == 0:
            return 0  # SUCCESS
        else:
            return 1  # FAILURE

    except FileNotFoundError as e:
        logger.error(f"File not found: {e}")
        return 2  # ERROR

    except ValueError as e:
        logger.error(f"Validation error: {e}")
        return 2  # ERROR

    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return 2  # ERROR


if __name__ == "__main__":
    sys.exit(main())
