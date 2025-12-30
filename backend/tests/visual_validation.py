"""
Visual Validation Script for Intelligent Wire Routing

Generates test schematics for manual verification in KiCad.
This script creates multiple test cases showcasing different routing scenarios.
"""

import sys
import asyncio
from pathlib import Path
from datetime import datetime

# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))


def generate_simple_base_schematic() -> str:
    """Generate a simple base schematic with 2 resistors"""
    return '''(kicad_sch (version 20211123) (generator eeschema)

  (uuid 75a00714-f6f9-47f1-a9f5-8fe63119fca8)

  (paper "A4")

  (lib_symbols
    (symbol "Device:R" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "R" (id 0) (at 2.032 0 90)
        (effects (font (size 1.27 1.27))))
      (property "Value" "R" (id 1) (at 0 0 90)
        (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (id 2) (at -1.778 0 90)
        (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (id 3) (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide))
      (symbol "R_0_1"
        (rectangle (start -1.016 -2.54) (end 1.016 2.54)
          (stroke (width 0.254) (type default) (color 0 0 0 0))
          (fill (type none))))
      (symbol "R_1_1"
        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27)))))))
  )

  (symbol (lib_id "Device:R") (at 50.8 50.8 0) (unit 1)
    (in_bom yes) (on_board yes) (fields_autoplaced)
    (uuid 11111111-1111-1111-1111-111111111111)
    (property "Reference" "R1" (id 0) (at 53.34 50.1649 0)
      (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "1k" (id 1) (at 53.34 52.7049 0)
      (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "" (id 2) (at 49.022 50.8 90)
      (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (id 3) (at 50.8 50.8 0)
      (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid 11111111-1111-1111-1111-111111111112))
    (pin "2" (uuid 11111111-1111-1111-1111-111111111113)))

  (symbol (lib_id "Device:R") (at 100.8 50.8 0) (unit 1)
    (in_bom yes) (on_board yes) (fields_autoplaced)
    (uuid 22222222-2222-2222-2222-222222222222)
    (property "Reference" "R2" (id 0) (at 103.34 50.1649 0)
      (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "10k" (id 1) (at 103.34 52.7049 0)
      (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "" (id 2) (at 99.022 50.8 90)
      (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (id 3) (at 100.8 50.8 0)
      (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid 22222222-2222-2222-2222-222222222223))
    (pin "2" (uuid 22222222-2222-2222-2222-222222222224)))

  (sheet_instances
    (path "/" (page "1")))

  (symbol_instances
    (path "/11111111-1111-1111-1111-111111111111"
      (reference "R1") (unit 1) (value "1k") (footprint ""))
    (path "/22222222-2222-2222-2222-222222222222"
      (reference "R2") (unit 1) (value "10k") (footprint "")))
)
'''


def generate_test_schematics():
    """Generate multiple test schematics for visual validation"""

    output_dir = Path(__file__).parent.parent / "test_outputs" / "visual_validation"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    test_cases = [
        {
            "name": f"simple_two_resistor_{timestamp}",
            "description": "Simple routing between two resistors (no obstructions)",
            "base_schematic": generate_simple_base_schematic(),
        }
    ]

    print("=" * 80)
    print("Visual Validation Schematic Generator")
    print("=" * 80)
    print(f"\nGenerating test schematics to: {output_dir}")
    print(f"Timestamp: {timestamp}\n")

    for test_case in test_cases:
        print(f"Generating: {test_case['name']}")
        print(f"  Description: {test_case['description']}")

        # Save base schematic
        output_file = output_dir / f"{test_case['name']}.kicad_sch"
        with open(output_file, 'w') as f:
            f.write(test_case['base_schematic'])

        print(f"  ✅ Saved: {output_file}")

    print("\n" + "=" * 80)
    print("VISUAL VALIDATION INSTRUCTIONS")
    print("=" * 80)
    print("\n1. Navigate to the output directory:")
    print(f"   {output_dir}")
    print("\n2. Open each .kicad_sch file in KiCad Schematic Editor")
    print("\n3. Visual Inspection Checklist:")
    print("   □ All components are present and correctly placed")
    print("   □ Component symbols are properly rendered")
    print("   □ Component references (R1, R2, etc.) are visible")
    print("   □ Component values (1k, 10k, etc.) are visible")
    print("   □ No visual artifacts or rendering errors")
    print("\n4. If wire routing has been added:")
    print("   □ Wires do NOT overlap with component bodies")
    print("   □ Wires maintain proper clearance (5mm from components)")
    print("   □ Wires are properly routed (orthogonal or diagonal)")
    print("   □ Wire connections are at correct pin positions")
    print("   □ No floating wire segments")
    print("\n5. Run Electrical Rules Checker (Tools → Electrical Rules Checker):")
    print("   □ No critical errors (red)")
    print("   □ Connection warnings are acceptable (yellow)")
    print("   □ Document any unexpected errors or warnings")
    print("\n6. Export Test Results:")
    print("   □ Take screenshots of problematic areas")
    print("   □ Note any visual discrepancies")
    print("   □ Save ERC report if errors found")
    print("\n" + "=" * 80)
    print("\nTest Scenarios:")
    print("-" * 80)
    for i, test_case in enumerate(test_cases, 1):
        print(f"{i}. {test_case['name']}")
        print(f"   {test_case['description']}")
    print("=" * 80)


if __name__ == "__main__":
    generate_test_schematics()
