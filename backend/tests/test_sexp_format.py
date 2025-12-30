"""
Test S-expression format validation against reference KiCad files.

This test module validates that our generated S-expressions match the format 
and structure of actual KiCad schematic files, ensuring compatibility.
"""

import unittest
import os
import sys
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple

# Add the backend app to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.sexpression_generator import generate_kicad_schematic, SchematicSettings
from app.utils.sexp_validator import validate_kicad_schematic, format_validation_report


class TestSExpressionFormat(unittest.TestCase):
    """Test S-expression format against reference KiCad files"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test class with reference files"""
        cls.reference_dir = Path(__file__).parent.parent / "reference"
        cls.reference_file = cls.reference_dir / "minimal_kicad.kicad_sch"
        
        # Load reference file
        if cls.reference_file.exists():
            with open(cls.reference_file, 'r', encoding='utf-8') as f:
                cls.reference_content = f.read()
        else:
            raise FileNotFoundError(f"Reference file not found: {cls.reference_file}")
        
        # Sample component data for testing
        cls.test_components = [
            {
                'reference': 'R1',
                'value': '10k',
                'footprint': 'Resistor_SMD:R_0805_2012Metric',
                'description': 'Resistor 10kΩ',
                'datasheet': '~',
                'manufacturer': 'Yageo',
                'part_number': 'RC0805FR-0710KL'
            },
            {
                'reference': 'C1',
                'value': '100nF',
                'footprint': 'Capacitor_SMD:C_0805_2012Metric',
                'description': 'Capacitor 100nF',
                'datasheet': '~',
                'manufacturer': 'Murata',
                'part_number': 'GCM188R71C104KA57D'
            },
            {
                'reference': 'U1',
                'value': 'ATmega328P',
                'footprint': 'Package_DIP:DIP-28_W7.62mm',
                'description': '8-bit microcontroller',
                'datasheet': 'https://www.microchip.com/en-us/product/ATmega328P',
                'manufacturer': 'Microchip',
                'part_number': 'ATMEGA328P-PU'
            }
        ]
        
        # Generate test S-expression
        config = SchematicSettings(
            title="Test Generated Schematic",
            company="Test Company",
            revision="1.0"
        )
        
        cls.generated_content, cls.lib_table, cls.warnings = generate_kicad_schematic(
            cls.test_components, config
        )
    
    def test_reference_file_exists(self):
        """Test that reference file exists and is readable"""
        self.assertTrue(self.reference_file.exists(), "Reference file should exist")
        self.assertGreater(len(self.reference_content), 0, "Reference file should not be empty")
    
    def test_reference_file_valid(self):
        """Test that reference file is valid KiCad format"""
        is_valid, messages = validate_kicad_schematic(self.reference_content)
        
        if not is_valid:
            self.fail(f"Reference file is invalid:\n{format_validation_report(messages)}")
    
    def test_generated_file_valid(self):
        """Test that generated S-expression is valid KiCad format"""
        is_valid, messages = validate_kicad_schematic(self.generated_content)
        
        if not is_valid:
            self.fail(f"Generated file is invalid:\n{format_validation_report(messages)}")
    
    def test_file_header_format(self):
        """Test that file header matches KiCad format"""
        # Check generated file starts correctly
        self.assertTrue(
            self.generated_content.strip().startswith('(kicad_sch'),
            "Generated file should start with (kicad_sch"
        )
        
        # Check version format
        version_pattern = r'\(version (\d+)\)'
        ref_version = re.search(version_pattern, self.reference_content)
        gen_version = re.search(version_pattern, self.generated_content)
        
        self.assertIsNotNone(ref_version, "Reference should have version")
        self.assertIsNotNone(gen_version, "Generated should have version")
        self.assertEqual(
            ref_version.group(1), gen_version.group(1),
            "Version numbers should match"
        )
    
    def test_required_sections_present(self):
        """Test that all required sections are present"""
        required_sections = [
            'kicad_sch',
            'version',
            'generator', 
            'uuid',
            'paper',
            'lib_symbols',
            'title_block',
            'sheet_instances'
        ]
        
        for section in required_sections:
            with self.subTest(section=section):
                self.assertIn(
                    f'({section}', self.generated_content,
                    f"Section '{section}' should be present"
                )
    
    def test_uuid_format_and_uniqueness(self):
        """Test UUID format and uniqueness"""
        uuid_pattern = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
        
        # Find all UUIDs in generated content
        uuids = re.findall(uuid_pattern, self.generated_content, re.IGNORECASE)
        
        # Check that UUIDs exist
        self.assertGreater(len(uuids), 0, "Should have at least one UUID")
        
        # Check UUID format (should be lowercase)
        for uuid_str in uuids:
            with self.subTest(uuid=uuid_str):
                self.assertEqual(
                    uuid_str, uuid_str.lower(),
                    f"UUID should be lowercase: {uuid_str}"
                )
        
        # Check UUID uniqueness
        unique_uuids = set(uuids)
        self.assertEqual(
            len(uuids), len(unique_uuids),
            f"All UUIDs should be unique. Found {len(uuids)} total, {len(unique_uuids)} unique"
        )
    
    def test_component_format_structure(self):
        """Test that component definitions match reference structure"""
        # Extract symbol definitions
        symbol_pattern = r'\(symbol \(lib_id "[^"]+"\).*?\n  \)'
        
        ref_symbols = re.findall(symbol_pattern, self.reference_content, re.DOTALL)
        gen_symbols = re.findall(symbol_pattern, self.generated_content, re.DOTALL)
        
        self.assertGreater(len(ref_symbols), 0, "Reference should have symbols")
        self.assertGreater(len(gen_symbols), 0, "Generated should have symbols")
        
        # Check first symbol structure
        if gen_symbols:
            symbol = gen_symbols[0]
            
            # Check required symbol fields
            required_fields = [
                'lib_id',
                'at',
                'unit',
                'exclude_from_sim',
                'in_bom',
                'on_board',
                'dnp',
                'uuid',
                'property "Reference"',
                'property "Value"',
                'property "Footprint"',
                'property "Datasheet"',
                'pin',
                'instances'
            ]
            
            for field in required_fields:
                with self.subTest(field=field):
                    self.assertIn(
                        field, symbol,
                        f"Symbol should contain '{field}'"
                    )
    
    def test_property_format(self):
        """Test that property format matches reference"""
        # Extract property definitions
        prop_pattern = r'\(property "[^"]+" "[^"]*"\s*\(at [^)]+\)\s*\(effects [^)]+\)(?:\s*hide)?\s*\)'
        
        ref_props = re.findall(prop_pattern, self.reference_content)
        gen_props = re.findall(prop_pattern, self.generated_content)
        
        self.assertGreater(len(ref_props), 0, "Reference should have properties")
        self.assertGreater(len(gen_props), 0, "Generated should have properties")
        
        # Check property structure
        for prop in gen_props[:3]:  # Check first 3 properties
            with self.subTest(property=prop):
                # Should have proper at clause
                self.assertIn('(at ', prop, "Property should have position")
                # Should have effects clause
                self.assertIn('(effects ', prop, "Property should have effects")
                # Should have font specification
                self.assertIn('(font ', prop, "Property should have font")
    
    def test_coordinate_format(self):
        """Test that coordinates are properly formatted"""
        # Extract coordinate values
        coord_pattern = r'\(at ([\d.-]+) ([\d.-]+)(?:\s+([\d.-]+))?\)'
        coordinates = re.findall(coord_pattern, self.generated_content)
        
        self.assertGreater(len(coordinates), 0, "Should have coordinate definitions")
        
        for coord in coordinates:
            with self.subTest(coordinate=coord):
                # Validate X coordinate
                try:
                    x = float(coord[0])
                    self.assertGreater(x, 0, "X coordinate should be positive")
                except ValueError:
                    self.fail(f"Invalid X coordinate: {coord[0]}")
                
                # Validate Y coordinate
                try:
                    y = float(coord[1])
                    self.assertGreater(y, 0, "Y coordinate should be positive")
                except ValueError:
                    self.fail(f"Invalid Y coordinate: {coord[1]}")
                
                # Validate rotation if present
                if coord[2]:
                    try:
                        rotation = float(coord[2])
                        self.assertIn(rotation, [0, 90, 180, 270], 
                                    f"Rotation should be 0, 90, 180, or 270 degrees: {rotation}")
                    except ValueError:
                        self.fail(f"Invalid rotation: {coord[2]}")
    
    def test_library_references(self):
        """Test that library references are valid"""
        lib_pattern = r'\(lib_id "([^"]+)"\)'
        lib_refs = re.findall(lib_pattern, self.generated_content)
        
        self.assertGreater(len(lib_refs), 0, "Should have library references")
        
        for lib_ref in lib_refs:
            with self.subTest(lib_ref=lib_ref):
                # Should be in format "Library:Symbol"
                self.assertIn(':', lib_ref, f"Library reference should contain ':': {lib_ref}")
                
                parts = lib_ref.split(':')
                self.assertEqual(len(parts), 2, f"Library reference should have exactly one ':': {lib_ref}")
                
                library, symbol = parts
                self.assertGreater(len(library), 0, f"Library name should not be empty: {lib_ref}")
                self.assertGreater(len(symbol), 0, f"Symbol name should not be empty: {lib_ref}")
    
    def test_reference_designator_format(self):
        """Test that reference designators follow standard format"""
        ref_pattern = r'\(property "Reference" "([^"]+)"'
        references = re.findall(ref_pattern, self.generated_content)
        
        self.assertGreater(len(references), 0, "Should have reference designators")
        
        # Standard reference format: letters followed by numbers
        ref_format_pattern = r'^[A-Z]+\d+$'
        
        for ref in references:
            with self.subTest(reference=ref):
                self.assertRegex(
                    ref, ref_format_pattern,
                    f"Reference should match pattern [A-Z]+[0-9]+: {ref}"
                )
    
    def test_footprint_format(self):
        """Test that footprints follow KiCad naming convention"""
        fp_pattern = r'\(property "Footprint" "([^"]+)"'
        footprints = re.findall(fp_pattern, self.generated_content)
        
        self.assertGreater(len(footprints), 0, "Should have footprint definitions")
        
        for footprint in footprints:
            with self.subTest(footprint=footprint):
                if footprint and footprint != "":
                    # Should contain colon (Library:Footprint format)
                    self.assertIn(':', footprint, f"Footprint should contain ':': {footprint}")
                    
                    parts = footprint.split(':')
                    self.assertEqual(len(parts), 2, f"Footprint should have exactly one ':': {footprint}")
    
    def test_pin_definitions(self):
        """Test that pin definitions are present and valid"""
        pin_pattern = r'\(pin "([^"]+)" \(uuid "([^"]+)"\)\)'
        pins = re.findall(pin_pattern, self.generated_content)
        
        self.assertGreater(len(pins), 0, "Should have pin definitions")
        
        for pin_number, pin_uuid in pins:
            with self.subTest(pin=pin_number):
                # Pin number should not be empty
                self.assertGreater(len(pin_number), 0, "Pin number should not be empty")
                
                # Pin UUID should be valid
                uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
                self.assertRegex(
                    pin_uuid, uuid_pattern,
                    f"Pin UUID should be valid: {pin_uuid}"
                )
    
    def test_instances_section(self):
        """Test that instances section is properly formatted"""
        # Check for instances sections
        instances_pattern = r'\(instances\s+\(project "[^"]+"\s+\(path "[^"]+"\s+\(reference "[^"]+"\)\s+\(unit \d+\)\s+\)\s+\)\s+\)'
        instances = re.findall(instances_pattern, self.generated_content, re.DOTALL)
        
        self.assertGreater(len(instances), 0, "Should have instances definitions")
    
    def test_file_structure_integrity(self):
        """Test overall file structure integrity"""
        # Check parentheses balance
        open_count = self.generated_content.count('(')
        close_count = self.generated_content.count(')')
        
        self.assertEqual(
            open_count, close_count,
            f"Parentheses should be balanced: {open_count} open, {close_count} close"
        )
        
        # Check file ends properly
        self.assertTrue(
            self.generated_content.strip().endswith(')'),
            "File should end with closing parenthesis"
        )
    
    def test_compare_with_reference_structure(self):
        """Test that generated structure matches reference structure"""
        # Extract main sections from both files
        def extract_sections(content):
            sections = {}
            for section in ['version', 'generator', 'uuid', 'paper', 'lib_symbols', 
                          'title_block', 'sheet_instances']:
                pattern = f'\\({section}[^)]*\\)'
                match = re.search(pattern, content)
                if match:
                    sections[section] = match.group(0)
            return sections
        
        ref_sections = extract_sections(self.reference_content)
        gen_sections = extract_sections(self.generated_content)
        
        # Check that all reference sections are present in generated
        for section in ref_sections:
            with self.subTest(section=section):
                self.assertIn(
                    section, gen_sections,
                    f"Generated content should have '{section}' section"
                )
    
    def test_string_escaping(self):
        """Test that strings are properly escaped"""
        # Find all quoted strings
        string_pattern = r'"([^"]*)"'
        strings = re.findall(string_pattern, self.generated_content)
        
        for string_content in strings:
            with self.subTest(string=string_content):
                # Check for unescaped quotes within strings
                if '"' in string_content:
                    self.fail(f"String contains unescaped quote: {string_content}")
                
                # Check for unescaped backslashes
                unescaped_backslash = False
                i = 0
                while i < len(string_content):
                    if string_content[i] == '\\':
                        if i + 1 < len(string_content) and string_content[i + 1] in ['"', '\\']:
                            i += 2  # Skip escaped character
                        else:
                            unescaped_backslash = True
                            break
                    else:
                        i += 1
                
                if unescaped_backslash:
                    self.fail(f"String contains unescaped backslash: {string_content}")


class TestSExpressionCompatibility(unittest.TestCase):
    """Test compatibility with actual KiCad parsing"""
    
    def setUp(self):
        """Set up test with sample generated content"""
        self.components = [
            {
                'reference': 'R1',
                'value': '10k',
                'footprint': 'Resistor_SMD:R_0805_2012Metric',
                'description': 'Test resistor'
            }
        ]
        
        config = SchematicSettings(title="Compatibility Test")
        self.content, _, _ = generate_kicad_schematic(self.components, config)
    
    def test_kicad_parser_compatibility(self):
        """Test that generated content can be parsed by our validator (simulating KiCad parser)"""
        is_valid, messages = validate_kicad_schematic(self.content)
        
        if not is_valid:
            error_messages = [msg.message for msg in messages if msg.severity.value == "error"]
            self.fail(f"Generated content failed validation:\n" + "\n".join(error_messages))
    
    def test_minimal_valid_file(self):
        """Test that minimal valid file passes all checks"""
        minimal_components = [{'reference': 'R1', 'value': '1k', 'footprint': 'R_0805'}]
        content, _, _ = generate_kicad_schematic(minimal_components)
        
        # Should be valid
        is_valid, messages = validate_kicad_schematic(content)
        self.assertTrue(is_valid, f"Minimal file should be valid: {messages}")
        
        # Should have required components
        self.assertIn('R1', content)
        self.assertIn('1k', content)


def run_tests():
    """Run all S-expression format tests"""
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add test classes
    suite.addTests(loader.loadTestsFromTestCase(TestSExpressionFormat))
    suite.addTests(loader.loadTestsFromTestCase(TestSExpressionCompatibility))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == '__main__':
    # Run tests when script is executed directly
    success = run_tests()
    sys.exit(0 if success else 1)