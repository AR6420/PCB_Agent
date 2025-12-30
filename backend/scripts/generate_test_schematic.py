#!/usr/bin/env python3
"""
Generate Minimal Test KiCad Schematic

This script generates a minimal working KiCad schematic file with a single resistor
to serve as a baseline for testing and validation. The generated file should be
compatible with KiCad and can be used to identify format issues.
"""

import os
import sys
import argparse
from datetime import datetime
from pathlib import Path

# Add the backend directory to Python path for imports
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

try:
    from app.services.sexpression_generator import SExpressionGenerator, SchematicSettings, ComponentData
    from app.utils.kicad_validator import validate_kicad_content, get_validation_report
except ImportError as e:
    print(f"Error importing modules: {e}")
    print("Make sure you're running this script from the backend directory")
    sys.exit(1)


def create_minimal_component() -> ComponentData:
    """Create a minimal resistor component for testing"""
    return ComponentData(
        reference="R1",
        value="10k",
        footprint="Resistor_SMD:R_0805_2012Metric",
        description="10k ohm resistor",
        datasheet="~",
        manufacturer="Generic",
        part_number="R-10K-0805"
    )


def create_test_settings() -> SchematicSettings:
    """Create test schematic settings"""
    return SchematicSettings(
        title="Minimal Test Schematic",
        company="PCB Agent Test",
        revision="1.0",
        date=datetime.now().strftime("%Y-%m-%d"),
        paper_size="A4",
        grid_spacing=2.54,
        component_spacing=12.7,
        start_x=50.8,  # 2 inches from edge
        start_y=38.1,  # 1.5 inches from edge
        components_per_row=1
    )


def generate_minimal_schematic(output_path: str, validate: bool = True) -> bool:
    """
    Generate a minimal test schematic
    
    Args:
        output_path: Path where to save the .kicad_sch file
        validate: Whether to validate the generated file
        
    Returns:
        True if successful, False otherwise
    """
    
    print("Generating minimal test schematic...")
    
    try:
        # Create settings and component
        settings = create_test_settings()
        component = create_minimal_component()
        
        # Initialize generator
        generator = SExpressionGenerator(settings)
        
        # Generate schematic content
        schematic_content = generator.generate_schematic_sexp([component], settings)
        
        # Validate component data
        warnings = generator.validate_components([component])
        if warnings:
            print(f"Component validation warnings: {len(warnings)}")
            for warning in warnings:
                print(f"  - {warning}")
        
        # Write to file
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(schematic_content)
        
        print(f"✓ Schematic written to: {output_path}")
        
        # Validate the generated file
        if validate:
            print("\nValidating generated schematic...")
            is_valid, issues = validate_kicad_content(schematic_content)
            
            if is_valid:
                print("✓ Validation passed - no errors found")
            else:
                print("✗ Validation failed")
                print(f"Issues found: {len(issues)}")
                for issue in issues:
                    print(f"  [{issue.level.value.upper()}] {issue.message}")
                return False
        
        # Print file statistics
        lines = schematic_content.split('\n')
        print(f"\nFile statistics:")
        print(f"  Lines: {len(lines)}")
        print(f"  Size: {len(schematic_content)} bytes")
        print(f"  Components: 1 (R1)")
        
        # Show key sections
        print(f"\nKey sections:")
        uuid_line = next((line for line in lines if 'uuid' in line and 'kicad_sch' not in line), None)
        if uuid_line:
            print(f"  Main UUID: {uuid_line.strip()}")
        
        symbol_line = next((line for line in lines if 'symbol (lib_id' in line), None)
        if symbol_line:
            print(f"  Symbol: {symbol_line.strip()}")
        
        return True
        
    except Exception as e:
        print(f"Error generating schematic: {e}")
        import traceback
        traceback.print_exc()
        return False


def generate_multiple_test_cases(output_dir: str) -> bool:
    """Generate multiple test cases for comprehensive testing"""
    
    print("Generating multiple test cases...")
    
    test_cases = [
        {
            'name': 'minimal_resistor',
            'components': [ComponentData(
                reference="R1",
                value="10k",
                footprint="Resistor_SMD:R_0805_2012Metric",
                description="10k ohm resistor"
            )],
            'title': 'Minimal Resistor Test'
        },
        {
            'name': 'minimal_capacitor',
            'components': [ComponentData(
                reference="C1",
                value="100nF",
                footprint="Capacitor_SMD:C_0805_2012Metric",
                description="100nF ceramic capacitor"
            )],
            'title': 'Minimal Capacitor Test'
        },
        {
            'name': 'minimal_led',
            'components': [ComponentData(
                reference="LED1",
                value="Red",
                footprint="LED_SMD:LED_0805_2012Metric",
                description="Red LED"
            )],
            'title': 'Minimal LED Test'
        },
        {
            'name': 'two_components',
            'components': [
                ComponentData(
                    reference="R1",
                    value="10k",
                    footprint="Resistor_SMD:R_0805_2012Metric",
                    description="10k ohm resistor"
                ),
                ComponentData(
                    reference="C1",
                    value="100nF",
                    footprint="Capacitor_SMD:C_0805_2012Metric",
                    description="100nF ceramic capacitor"
                )
            ],
            'title': 'Two Component Test'
        }
    ]
    
    success_count = 0
    
    for test_case in test_cases:
        print(f"\nGenerating: {test_case['name']}")
        
        try:
            # Create settings
            settings = create_test_settings()
            settings.title = test_case['title']
            
            # Generate schematic
            generator = SExpressionGenerator(settings)
            schematic_content = generator.generate_schematic_sexp(test_case['components'], settings)
            
            # Write file
            output_path = os.path.join(output_dir, f"{test_case['name']}.kicad_sch")
            os.makedirs(output_dir, exist_ok=True)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(schematic_content)
            
            # Quick validation
            is_valid, issues = validate_kicad_content(schematic_content)
            
            if is_valid:
                print(f"  ✓ {test_case['name']} - Valid")
                success_count += 1
            else:
                print(f"  ✗ {test_case['name']} - Invalid ({len(issues)} issues)")
                for issue in issues[:3]:  # Show first 3 issues
                    print(f"    - {issue.message}")
            
        except Exception as e:
            print(f"  ✗ {test_case['name']} - Error: {e}")
    
    print(f"\nGenerated {success_count}/{len(test_cases)} valid test cases")
    return success_count == len(test_cases)


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Generate minimal test KiCad schematic')
    parser.add_argument('--output', '-o', default='test_output/minimal_test.kicad_sch',
                       help='Output file path (default: test_output/minimal_test.kicad_sch)')
    parser.add_argument('--no-validate', action='store_true',
                       help='Skip validation of generated file')
    parser.add_argument('--multiple', action='store_true',
                       help='Generate multiple test cases')
    parser.add_argument('--output-dir', default='test_output',
                       help='Output directory for multiple test cases')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("KiCad Minimal Test Schematic Generator")
    print("=" * 60)
    
    success = True
    
    if args.multiple:
        success = generate_multiple_test_cases(args.output_dir)
    else:
        success = generate_minimal_schematic(args.output, not args.no_validate)
    
    if success:
        print("\n✓ All operations completed successfully!")
        print("\nNext steps:")
        print("1. Open the generated .kicad_sch file in KiCad")
        print("2. Verify it loads without errors")
        print("3. Check component placement and properties")
        print("4. Use as baseline for format validation")
        
        if args.multiple:
            print(f"\nTest files generated in: {args.output_dir}")
        else:
            print(f"\nTest file generated: {args.output}")
    else:
        print("\n✗ Some operations failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()