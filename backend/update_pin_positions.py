#!/usr/bin/env python3
"""
Pin Position System Unification Script

Extracts ground truth pin positions from actual KiCad symbol definitions
and updates ComponentMetadata database for accurate schematic generation.

Author: Agent 1 - Pin Position System Unification
Date: 2025-01-29
"""

import sys
from typing import Dict, Tuple

# Ground truth extracted from KiCad symbol definitions
KICAD_SYMBOL_PIN_DEFINITIONS = {
    # ========== Device Library ==========
    "Device:R_Small": {
        "description": "Resistor, small symbol (vertical orientation)",
        "pins": {
            "1": {"at": (0, 2.54), "angle": 270, "length": 0.762, "name": "~"},
            "2": {"at": (0, -2.54), "angle": 90, "length": 0.762, "name": "~"}
        }
    },
    "Device:R": {
        "description": "Resistor, standard symbol (vertical orientation)",
        "pins": {
            "1": {"at": (0, 3.81), "angle": 270, "length": 1.27, "name": "~"},
            "2": {"at": (0, -3.81), "angle": 90, "length": 1.27, "name": "~"}
        }
    },
    "Device:C_Small": {
        "description": "Capacitor, small symbol (vertical orientation)",
        "pins": {
            "1": {"at": (0, 2.54), "angle": 270, "length": 2.032, "name": "~"},
            "2": {"at": (0, -2.54), "angle": 90, "length": 2.032, "name": "~"}
        }
    },
    "Device:C": {
        "description": "Capacitor, standard symbol (vertical orientation)",
        "pins": {
            "1": {"at": (0, 3.81), "angle": 270, "length": 1.27, "name": "~"},
            "2": {"at": (0, -3.81), "angle": 90, "length": 1.27, "name": "~"}
        }
    },
    "Device:L_Small": {
        "description": "Inductor, small symbol (vertical orientation)",
        "pins": {
            "1": {"at": (0, 2.54), "angle": 270, "length": 0.508, "name": "~"},
            "2": {"at": (0, -2.54), "angle": 90, "length": 0.508, "name": "~"}
        }
    },
    "Device:LED": {
        "description": "Light emitting diode (horizontal orientation)",
        "pins": {
            "1": {"at": (-3.81, 0), "angle": 0, "length": 2.54, "name": "K"},  # Cathode (left)
            "2": {"at": (3.81, 0), "angle": 180, "length": 2.54, "name": "A"}  # Anode (right)
        }
    },
    "Device:D": {
        "description": "Diode (horizontal orientation)",
        "pins": {
            "1": {"at": (-3.81, 0), "angle": 0, "length": 2.54, "name": "K"},
            "2": {"at": (3.81, 0), "angle": 180, "length": 2.54, "name": "A"}
        }
    }
}


def generate_component_sizes_dict() -> str:
    """Generate the COMPONENT_SIZES dictionary with accurate pin positions."""

    output = "# Comprehensive component size database (all measurements in mm)\n"
    output += "COMPONENT_SIZES = {\n"

    # Resistor
    output += "    # ========== Passive Components ==========\n"
    output += "    'resistor': {\n"
    output += "        'width': 20.0,\n"
    output += "        'height': 10.0,\n"
    output += "        'pin_spacing': 5.08,  # 2.54mm * 2\n"
    output += "        'pins': {\n"
    output += "            # Based on Device:R_Small\n"
    output += "            '1': {'x': 0.0, 'y': 2.54},   # Pin 1: at (0, 2.54) angle=270° length=0.762\n"
    output += "            '2': {'x': 0.0, 'y': -2.54}   # Pin 2: at (0, -2.54) angle=90° length=0.762\n"
    output += "        }\n"
    output += "    },\n"

    # Capacitor
    output += "    'capacitor': {\n"
    output += "        'width': 8.0,\n"
    output += "        'height': 16.0,\n"
    output += "        'pin_spacing': 5.08,  # 2.54mm * 2\n"
    output += "        'pins': {\n"
    output += "            # Based on Device:C_Small\n"
    output += "            '1': {'x': 0.0, 'y': 2.54},   # Pin 1: at (0, 2.54) angle=270° length=2.032\n"
    output += "            '2': {'x': 0.0, 'y': -2.54}   # Pin 2: at (0, -2.54) angle=90° length=2.032\n"
    output += "        }\n"
    output += "    },\n"

    # Inductor
    output += "    'inductor': {\n"
    output += "        'width': 20.0,\n"
    output += "        'height': 10.0,\n"
    output += "        'pin_spacing': 5.08,  # 2.54mm * 2\n"
    output += "        'pins': {\n"
    output += "            # Based on Device:L_Small\n"
    output += "            '1': {'x': 0.0, 'y': 2.54},   # Pin 1: at (0, 2.54) angle=270° length=0.508\n"
    output += "            '2': {'x': 0.0, 'y': -2.54}   # Pin 2: at (0, -2.54) angle=90° length=0.508\n"
    output += "        }\n"
    output += "    },\n"

    output += "\n"
    output += "    # ========== Semiconductors - Diodes/LEDs ==========\n"

    # LED
    output += "    'led': {\n"
    output += "        'width': 15.0,\n"
    output += "        'height': 12.0,\n"
    output += "        'pin_spacing': 7.62,  # 3.81mm * 2\n"
    output += "        'pins': {\n"
    output += "            # Based on Device:LED (horizontal orientation)\n"
    output += "            'A': {'x': 3.81, 'y': 0.0},   # Anode: at (3.81, 0) angle=180° length=2.54\n"
    output += "            'K': {'x': -3.81, 'y': 0.0}   # Cathode: at (-3.81, 0) angle=0° length=2.54\n"
    output += "        }\n"
    output += "    },\n"

    # Diode
    output += "    'diode': {\n"
    output += "        'width': 15.0,\n"
    output += "        'height': 10.0,\n"
    output += "        'pin_spacing': 7.62,  # 3.81mm * 2\n"
    output += "        'pins': {\n"
    output += "            # Based on Device:D (horizontal orientation)\n"
    output += "            'A': {'x': 3.81, 'y': 0.0},   # Anode\n"
    output += "            'K': {'x': -3.81, 'y': 0.0}   # Cathode\n"
    output += "        }\n"
    output += "    },\n"

    # Keep other components unchanged for now (microcontroller, IC, etc.)
    output += "\n"
    output += "    # ========== Other components remain unchanged ==========\n"
    output += "    # (Microcontroller, IC, OpAmp, Connectors, etc.)\n"
    output += "    # These will be updated in a future phase once we have their symbol definitions\n"
    output += "}\n"

    return output


def compare_pin_positions():
    """Generate comparison report of old vs new pin positions."""

    print("=" * 80)
    print("PIN POSITION COMPARISON REPORT")
    print("=" * 80)
    print()

    comparisons = [
        {
            "component": "Resistor",
            "old": "1=(-10.0, 0.0), 2=(10.0, 0.0)",
            "new": "1=(0.0, 2.54), 2=(0.0, -2.54)",
            "change": "Horizontal → Vertical orientation, values corrected",
            "impact": "HIGH - All resistor net labels will shift"
        },
        {
            "component": "Capacitor",
            "old": "1=(0.0, -8.0), 2=(0.0, 8.0)",
            "new": "1=(0.0, 2.54), 2=(0.0, -2.54)",
            "change": "Polarity reversed, values corrected",
            "impact": "HIGH - All capacitor net labels will shift"
        },
        {
            "component": "Inductor",
            "old": "1=(-10.0, 0.0), 2=(10.0, 0.0)",
            "new": "1=(0.0, 2.54), 2=(0.0, -2.54)",
            "change": "Horizontal → Vertical orientation, values corrected",
            "impact": "MEDIUM - Inductor net labels will shift"
        },
        {
            "component": "LED",
            "old": "A=(-7.5, 0.0), K=(7.5, 0.0)",
            "new": "A=(3.81, 0.0), K=(-3.81, 0.0)",
            "change": "Polarity corrected, values adjusted to KiCad standard",
            "impact": "HIGH - LED polarity was reversed!"
        },
        {
            "component": "Diode",
            "old": "A=(-7.5, 0.0), K=(7.5, 0.0)",
            "new": "A=(3.81, 0.0), K=(-3.81, 0.0)",
            "change": "Polarity corrected, values adjusted to KiCad standard",
            "impact": "HIGH - Diode polarity was reversed!"
        }
    ]

    for comp in comparisons:
        print(f"Component: {comp['component']}")
        print(f"  Old Positions: {comp['old']}")
        print(f"  New Positions: {comp['new']}")
        print(f"  Change:        {comp['change']}")
        print(f"  Impact:        {comp['impact']}")
        print()

    print("=" * 80)
    print("CRITICAL FINDINGS")
    print("=" * 80)
    print()
    print("1. ORIENTATION MISMATCH:")
    print("   - Resistors/Inductors were horizontal, should be vertical")
    print("   - This affects all horizontal placement and wire routing")
    print()
    print("2. POLARITY REVERSAL:")
    print("   - LED/Diode anode and cathode were swapped!")
    print("   - This is a CRITICAL ERROR that would cause circuit failures")
    print()
    print("3. VALUE CORRECTIONS:")
    print("   - Pin offsets now match actual KiCad symbol definitions")
    print("   - Net labels will now align correctly with component pins")
    print()
    print("=" * 80)


def main():
    print("Pin Position System Unification")
    print("=" * 80)
    print()

    # Generate comparison report
    compare_pin_positions()

    # Generate updated COMPONENT_SIZES
    print("\n\nGenerated Component Sizes Dictionary:")
    print("=" * 80)
    updated_dict = generate_component_sizes_dict()
    print(updated_dict)

    print("\n\n" + "=" * 80)
    print("NEXT STEPS")
    print("=" * 80)
    print()
    print("1. Update backend/app/utils/component_metadata.py:")
    print("   - Replace COMPONENT_SIZES resistor/capacitor/inductor/led/diode entries")
    print("   - Verify pin name aliases match new structure")
    print()
    print("2. Test updated pin positions:")
    print("   - Run python backend/app/utils/component_metadata.py")
    print("   - Verify pin position calculations")
    print()
    print("3. Update label_based_sexp_generator.py:")
    print("   - Replace PinPositionExtractor calls with ComponentMetadata.get_pin_position()")
    print("   - Remove hardcoded _get_pin_offset() method")
    print()
    print("4. Deprecate pin_position_extractor.py:")
    print("   - Add @deprecated decorator to get_pin_world_position()")
    print("   - Keep symbol parsing methods for validation")
    print()
    print("=" * 80)


if __name__ == "__main__":
    main()
