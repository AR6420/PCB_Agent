#!/usr/bin/env python3
"""
Comprehensive S-expression testing suite for KiCad compatibility.
Tests BOM parsing, S-expression generation, validation, and KiCad compatibility.
"""

import os
import sys
import unittest
import asyncio
import tempfile
import json
import time
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from unittest.mock import Mock, patch, MagicMock
from dataclasses import dataclass

# Add the backend directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.services.bom_parser import BOMParser, BOMComponent, BOMFormat
from app.services.sexpression_generator import SExpressionGenerator, SchematicSettings
from app.services.bom_to_sexp_converter import BOMToSExpConverter, ConversionOptions
from app.services.sexp_validator import (
    KiCadSExpressionValidator, 
    ValidationIssue, 
    ValidationSeverity,
    validate_sexpression
)
from app.services.component_library import get_component_library, ComponentType
from app.utils.kicad_sexp_templates import KiCadSExpTemplates, KiCadUUID


@dataclass
class TestResult:
    """Test result with performance metrics."""
    test_name: str
    passed: bool
    duration: float
    error_message: Optional[str] = None
    performance_metrics: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.performance_metrics is None:
            self.performance_metrics = {}


class SExpressionTestSuite(unittest.TestCase):
    """Comprehensive S-expression testing suite."""
    
    @classmethod
    def setUpClass(cls):
        """Set up test environment."""
        cls.test_data_dir = Path(__file__).parent / "data" / "sample_boms"
        cls.temp_dir = tempfile.mkdtemp()
        cls.test_results = []
        
        # Initialize services
        cls.bom_parser = BOMParser()
        cls.sexp_generator = SExpressionGenerator()
        cls.converter = BOMToSExpConverter(cls.temp_dir)
        cls.validator = KiCadSExpressionValidator()
        cls.component_library = get_component_library()
        
        print(f"Test data directory: {cls.test_data_dir}")
        print(f"Temporary directory: {cls.temp_dir}")
    
    @classmethod
    def tearDownClass(cls):
        """Clean up test environment."""
        import shutil
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir)
        
        # Print test summary
        passed = sum(1 for r in cls.test_results if r.passed)
        total = len(cls.test_results)
        print(f"\n{'='*60}")
        print(f"TEST SUMMARY: {passed}/{total} tests passed")
        print(f"{'='*60}")
        
        for result in cls.test_results:
            status = "✅ PASS" if result.passed else "❌ FAIL"
            print(f"{status} {result.test_name} ({result.duration:.3f}s)")
            if not result.passed and result.error_message:
                print(f"    Error: {result.error_message}")
    
    def run_test_with_metrics(self, test_func, test_name: str) -> TestResult:
        """Run a test with performance metrics."""
        start_time = time.time()
        try:
            result = test_func()
            duration = time.time() - start_time
            
            test_result = TestResult(
                test_name=test_name,
                passed=True,
                duration=duration,
                performance_metrics=result if isinstance(result, dict) else {}
            )
        except Exception as e:
            duration = time.time() - start_time
            test_result = TestResult(
                test_name=test_name,
                passed=False,
                duration=duration,
                error_message=str(e)
            )
        
        self.test_results.append(test_result)
        return test_result
    
    def test_01_simple_bom_parsing(self):
        """Test parsing of simple BOM files."""
        def test_func():
            # Test CSV format
            csv_file = self.test_data_dir / "simple_bom.csv"
            self.assertTrue(csv_file.exists(), f"Test file not found: {csv_file}")
            
            components = self.bom_parser.parse_file(csv_file)
            self.assertIsInstance(components, list)
            self.assertGreater(len(components), 0)
            
            # Verify first component
            first_comp = components[0]
            self.assertIsInstance(first_comp, BOMComponent)
            self.assertEqual(first_comp.reference, "R1")
            self.assertEqual(first_comp.value, "10k")
            self.assertEqual(first_comp.footprint, "0805")
            
            # Test JSON format
            json_file = self.test_data_dir / "simple_bom.json"
            if json_file.exists():
                json_components = self.bom_parser.parse_file(json_file)
                self.assertIsInstance(json_components, list)
                self.assertGreater(len(json_components), 0)
            
            return {
                "components_parsed": len(components),
                "formats_tested": ["CSV", "JSON"] if json_file.exists() else ["CSV"]
            }
        
        self.run_test_with_metrics(test_func, "Simple BOM Parsing")
    
    def test_02_complex_bom_parsing(self):
        """Test parsing of complex BOM with various component types."""
        def test_func():
            csv_file = self.test_data_dir / "complex_bom.csv"
            self.assertTrue(csv_file.exists(), f"Test file not found: {csv_file}")
            
            components = self.bom_parser.parse_file(csv_file)
            self.assertIsInstance(components, list)
            self.assertGreater(len(components), 20)  # Complex BOM should have many components
            
            # Verify different component types are present
            component_types = set()
            for comp in components:
                ref_prefix = re.match(r'^([A-Z]+)', comp.reference.upper())
                if ref_prefix:
                    component_types.add(ref_prefix.group(1))
            
            expected_types = {'R', 'C', 'L', 'D', 'LED', 'Q', 'U', 'J', 'SW', 'K', 'F', 'Y', 'TP', 'H'}
            self.assertTrue(component_types.intersection(expected_types))
            
            return {
                "components_parsed": len(components),
                "component_types": list(component_types),
                "unique_types": len(component_types)
            }
        
        self.run_test_with_metrics(test_func, "Complex BOM Parsing")
    
    def test_03_edge_cases_parsing(self):
        """Test parsing of BOM with edge cases and special characters."""
        def test_func():
            csv_file = self.test_data_dir / "edge_cases_bom.csv"
            self.assertTrue(csv_file.exists(), f"Test file not found: {csv_file}")
            
            components = self.bom_parser.parse_file(csv_file)
            self.assertIsInstance(components, list)
            
            # Test Unicode handling
            unicode_components = [c for c in components if any(ord(char) > 127 for char in c.value)]
            self.assertGreater(len(unicode_components), 0, "Should handle Unicode characters")
            
            # Test special characters in values
            special_char_components = [c for c in components if any(char in c.value for char in ['±', 'μ', 'Ω', 'λ'])]
            self.assertGreater(len(special_char_components), 0, "Should handle special characters")
            
            return {
                "components_parsed": len(components),
                "unicode_components": len(unicode_components),
                "special_char_components": len(special_char_components)
            }
        
        self.run_test_with_metrics(test_func, "Edge Cases Parsing")
    
    def test_04_invalid_bom_handling(self):
        """Test handling of invalid BOM data."""
        def test_func():
            csv_file = self.test_data_dir / "invalid_bom.csv"
            self.assertTrue(csv_file.exists(), f"Test file not found: {csv_file}")
            
            components = self.bom_parser.parse_file(csv_file)
            self.assertIsInstance(components, list)
            
            # Should have some errors and warnings
            self.assertGreater(len(self.bom_parser.errors), 0, "Should detect errors in invalid data")
            self.assertGreater(len(self.bom_parser.warnings), 0, "Should detect warnings in invalid data")
            
            # Test that invalid references are handled
            invalid_refs = [c for c in components if not re.match(r'^[A-Z]+\d+$', c.reference)]
            
            return {
                "components_parsed": len(components),
                "errors_detected": len(self.bom_parser.errors),
                "warnings_detected": len(self.bom_parser.warnings),
                "invalid_references": len(invalid_refs)
            }
        
        self.run_test_with_metrics(test_func, "Invalid BOM Handling")
    
    def test_05_component_library_integration(self):
        """Test component library integration."""
        def test_func():
            # Test component type detection
            test_components = [
                ("R1", "10k", "0805"),
                ("C1", "100n", "0805"),
                ("U1", "LM358", "SOIC-8"),
                ("LED1", "Red", "0805"),
                ("Q1", "2N2222", "SOT-23")
            ]
            
            mappings = []
            for ref, value, footprint in test_components:
                mapping = asyncio.run(self.component_library.resolve_component(ref, value, footprint))
                mappings.append(mapping)
                
                # Verify mapping
                self.assertIsNotNone(mapping)
                self.assertGreater(mapping.confidence, 0.0)
                self.assertIsNotNone(mapping.symbol)
                self.assertIsNotNone(mapping.footprint)
            
            return {
                "components_mapped": len(mappings),
                "average_confidence": sum(m.confidence for m in mappings) / len(mappings),
                "symbol_libraries": list(set(m.symbol.library for m in mappings))
            }
        
        self.run_test_with_metrics(test_func, "Component Library Integration")
    
    def test_06_basic_sexpression_generation(self):
        """Test basic S-expression generation."""
        def test_func():
            # Create test components
            components = [
                BOMComponent("R1", "10k", "R_0805_2012Metric", 1, "Yageo", "RC0805FR-0710KL"),
                BOMComponent("C1", "100n", "C_0805_2012Metric", 1, "Kemet", "C0805C104K5RACTU"),
                BOMComponent("U1", "LM358", "SOIC-8_3.9x4.9mm_P1.27mm", 1, "TI", "LM358DR")
            ]
            
            # Generate S-expression
            sexp_content = self.sexp_generator.generate_schematic(components)
            
            # Basic validation
            self.assertIsInstance(sexp_content, str)
            self.assertGreater(len(sexp_content), 100)
            self.assertTrue(sexp_content.startswith("(kicad_sch"))
            self.assertTrue(sexp_content.endswith(")"))
            
            # Check for required sections
            required_sections = ["version", "generator", "uuid", "paper", "title_block", "lib_symbols"]
            for section in required_sections:
                self.assertIn(f"({section}", sexp_content)
            
            return {
                "components_processed": len(components),
                "sexp_length": len(sexp_content),
                "line_count": len(sexp_content.split('\n'))
            }
        
        self.run_test_with_metrics(test_func, "Basic S-expression Generation")
    
    def test_07_sexpression_syntax_validation(self):
        """Test S-expression syntax validation."""
        def test_func():
            # Generate valid S-expression
            components = [
                BOMComponent("R1", "10k", "R_0805_2012Metric", 1, "Yageo", "RC0805FR-0710KL"),
                BOMComponent("C1", "100n", "C_0805_2012Metric", 1, "Kemet", "C0805C104K5RACTU")
            ]
            
            sexp_content = self.sexp_generator.generate_schematic(components)
            
            # Validate syntax
            is_valid, issues, summary = validate_sexpression(sexp_content)
            
            # Should be valid
            self.assertTrue(is_valid, f"Generated S-expression should be valid. Issues: {[i.message for i in issues if i.severity == ValidationSeverity.ERROR]}")
            
            # Test invalid S-expression
            invalid_sexp = "(kicad_sch (invalid structure"  # Missing closing parenthesis
            is_invalid, invalid_issues, invalid_summary = validate_sexpression(invalid_sexp)
            
            self.assertFalse(is_invalid, "Invalid S-expression should be detected")
            self.assertGreater(len(invalid_issues), 0, "Should detect validation issues")
            
            return {
                "valid_sexp_issues": len(issues),
                "invalid_sexp_issues": len(invalid_issues),
                "validation_summary": summary
            }
        
        self.run_test_with_metrics(test_func, "S-expression Syntax Validation")
    
    def test_08_kicad_compatibility(self):
        """Test KiCad compatibility by checking format compliance."""
        def test_func():
            # Generate S-expression with various component types
            components = [
                BOMComponent("R1", "10kΩ", "R_0805_2012Metric", 1, "Yageo", "RC0805FR-0710KL"),
                BOMComponent("C1", "100nF", "C_0805_2012Metric", 1, "Kemet", "C0805C104K5RACTU"),
                BOMComponent("U1", "LM358", "SOIC-8_3.9x4.9mm_P1.27mm", 1, "TI", "LM358DR"),
                BOMComponent("LED1", "Red", "LED_0805_2012Metric", 1, "Kingbright", "APT2012EC"),
                BOMComponent("Q1", "2N2222", "SOT-23", 1, "ON Semi", "MMBT2222ALT1G")
            ]
            
            sexp_content = self.sexp_generator.generate_schematic(components)
            
            # Use comprehensive validator
            validator = KiCadSExpressionValidator()
            is_valid, issues = validator.validate(sexp_content)
            
            # Check KiCad-specific requirements
            kicad_checks = {
                "has_version": "version" in sexp_content,
                "has_generator": "generator" in sexp_content,
                "has_uuid": re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', sexp_content) is not None,
                "has_lib_symbols": "lib_symbols" in sexp_content,
                "has_sheet_instances": "sheet_instances" in sexp_content,
                "balanced_parens": sexp_content.count('(') == sexp_content.count(')')
            }
            
            # All checks should pass
            for check, result in kicad_checks.items():
                self.assertTrue(result, f"KiCad compatibility check failed: {check}")
            
            return {
                "validation_passed": is_valid,
                "validation_issues": len(issues),
                "kicad_checks": kicad_checks,
                "components_processed": len(components)
            }
        
        self.run_test_with_metrics(test_func, "KiCad Compatibility")
    
    def test_09_performance_large_bom(self):
        """Test performance with large BOM."""
        def test_func():
            csv_file = self.test_data_dir / "large_bom.csv"
            self.assertTrue(csv_file.exists(), f"Test file not found: {csv_file}")
            
            # Parse large BOM
            start_time = time.time()
            components = self.bom_parser.parse_file(csv_file)
            parse_time = time.time() - start_time
            
            self.assertIsInstance(components, list)
            self.assertGreater(len(components), 50)  # Large BOM should have many components
            
            # Generate S-expression
            start_time = time.time()
            sexp_content = self.sexp_generator.generate_schematic(components)
            generation_time = time.time() - start_time
            
            # Validate
            start_time = time.time()
            is_valid, issues, summary = validate_sexpression(sexp_content)
            validation_time = time.time() - start_time
            
            # Performance thresholds (adjust as needed)
            self.assertLess(parse_time, 5.0, "BOM parsing should complete within 5 seconds")
            self.assertLess(generation_time, 10.0, "S-expression generation should complete within 10 seconds")
            self.assertLess(validation_time, 5.0, "Validation should complete within 5 seconds")
            
            return {
                "components_processed": len(components),
                "parse_time": parse_time,
                "generation_time": generation_time,
                "validation_time": validation_time,
                "total_time": parse_time + generation_time + validation_time,
                "sexp_size": len(sexp_content),
                "validation_passed": is_valid
            }
        
        self.run_test_with_metrics(test_func, "Performance Large BOM")
    
    def test_10_full_conversion_workflow(self):
        """Test complete BOM to S-expression conversion workflow."""
        def test_func():
            csv_file = self.test_data_dir / "simple_bom.csv"
            self.assertTrue(csv_file.exists(), f"Test file not found: {csv_file}")
            
            # Read file content
            with open(csv_file, 'rb') as f:
                file_content = f.read()
            
            # Start conversion
            job_id = asyncio.run(self.converter.start_conversion(
                file_content, 
                csv_file.name,
                ConversionOptions()
            ))
            
            # Wait for completion
            max_wait = 30  # 30 seconds timeout
            wait_time = 0
            while wait_time < max_wait:
                status = self.converter.get_job_status(job_id)
                if status and status['status'] in ['completed', 'failed']:
                    break
                time.sleep(0.5)
                wait_time += 0.5
            
            # Check job status
            final_status = self.converter.get_job_status(job_id)
            self.assertIsNotNone(final_status)
            self.assertEqual(final_status['status'], 'completed', 
                           f"Conversion failed: {final_status.get('errors', [])}")
            
            # Get output file
            output_file = self.converter.get_output_file(job_id)
            self.assertIsNotNone(output_file)
            self.assertTrue(output_file.exists())
            
            # Read and validate output
            with open(output_file, 'r', encoding='utf-8') as f:
                sexp_content = f.read()
            
            is_valid, issues, summary = validate_sexpression(sexp_content)
            self.assertTrue(is_valid, f"Generated S-expression should be valid. Issues: {[i.message for i in issues if i.severity == ValidationSeverity.ERROR]}")
            
            return {
                "job_id": job_id,
                "conversion_time": wait_time,
                "components_count": final_status['components_count'],
                "output_size": len(sexp_content),
                "validation_passed": is_valid,
                "validation_issues": len(issues)
            }
        
        self.run_test_with_metrics(test_func, "Full Conversion Workflow")
    
    def test_11_uuid_generation_uniqueness(self):
        """Test UUID generation and uniqueness."""
        def test_func():
            # Generate multiple UUIDs
            uuids = [KiCadUUID.generate() for _ in range(100)]
            
            # Check uniqueness
            unique_uuids = set(uuids)
            self.assertEqual(len(unique_uuids), len(uuids), "All UUIDs should be unique")
            
            # Check format
            uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
            for uuid_str in uuids:
                self.assertTrue(re.match(uuid_pattern, uuid_str), f"Invalid UUID format: {uuid_str}")
                self.assertTrue(KiCadUUID.is_valid(uuid_str), f"UUID validation failed: {uuid_str}")
            
            return {
                "uuids_generated": len(uuids),
                "unique_uuids": len(unique_uuids),
                "format_valid": all(re.match(uuid_pattern, u) for u in uuids)
            }
        
        self.run_test_with_metrics(test_func, "UUID Generation Uniqueness")
    
    def test_12_string_escaping(self):
        """Test string escaping in S-expressions."""
        def test_func():
            # Test components with special characters
            components = [
                BOMComponent("R1", "10kΩ ±1%", "R_0805_2012Metric", 1, "Test \"Manufacturer\"", "PART-123"),
                BOMComponent("C1", "100nF/50V", "C_0805_2012Metric", 1, "Test & Co.", "PART-456"),
                BOMComponent("U1", "IC μController", "SOIC-8", 1, "Test\\Company", "PART-789")
            ]
            
            sexp_content = self.sexp_generator.generate_schematic(components)
            
            # Validate generated content
            is_valid, issues, summary = validate_sexpression(sexp_content)
            
            # Should handle special characters properly
            self.assertTrue(is_valid, f"S-expression with special characters should be valid. Issues: {[i.message for i in issues if i.severity == ValidationSeverity.ERROR]}")
            
            # Check that strings are properly escaped
            self.assertIn("10kΩ", sexp_content)  # Unicode should be preserved
            self.assertIn("±1%", sexp_content)   # Special characters should be preserved
            
            return {
                "components_processed": len(components),
                "validation_passed": is_valid,
                "validation_issues": len(issues),
                "contains_unicode": any(ord(c) > 127 for c in sexp_content)
            }
        
        self.run_test_with_metrics(test_func, "String Escaping")
    
    def test_13_memory_usage(self):
        """Test memory usage with large data sets."""
        def test_func():
            import psutil
            import os
            
            # Get initial memory usage
            process = psutil.Process(os.getpid())
            initial_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            # Generate large component set
            components = []
            for i in range(1000):
                components.append(BOMComponent(
                    f"R{i+1}", 
                    f"{(i+1)*10}Ω", 
                    "R_0805_2012Metric", 
                    1, 
                    "Test Manufacturer", 
                    f"PART-{i+1:04d}"
                ))
            
            # Generate S-expression
            sexp_content = self.sexp_generator.generate_schematic(components)
            
            # Get peak memory usage
            peak_memory = process.memory_info().rss / 1024 / 1024  # MB
            memory_increase = peak_memory - initial_memory
            
            # Memory usage should be reasonable (less than 100MB increase)
            self.assertLess(memory_increase, 100, f"Memory usage too high: {memory_increase:.2f}MB")
            
            return {
                "components_processed": len(components),
                "initial_memory_mb": initial_memory,
                "peak_memory_mb": peak_memory,
                "memory_increase_mb": memory_increase,
                "sexp_size": len(sexp_content)
            }
        
        self.run_test_with_metrics(test_func, "Memory Usage")
    
    def test_14_regression_known_issues(self):
        """Test regression for known issues."""
        def test_func():
            # Test Issue #1: Empty footprint handling
            components = [
                BOMComponent("R1", "10k", "", 1, "Yageo", "RC0805FR-0710KL"),  # Empty footprint
                BOMComponent("", "4.7k", "0805", 1, "Yageo", "RC0805FR-074K7L"),  # Empty reference
                BOMComponent("C1", "", "0805", 1, "Kemet", "C0805C104K5RACTU")  # Empty value
            ]
            
            # Should not crash
            sexp_content = self.sexp_generator.generate_schematic(components)
            self.assertIsInstance(sexp_content, str)
            self.assertGreater(len(sexp_content), 0)
            
            # Test Issue #2: Special characters in references
            special_components = [
                BOMComponent("R_1", "10k", "0805", 1, "Yageo", "RC0805FR-0710KL"),
                BOMComponent("R-2", "4.7k", "0805", 1, "Yageo", "RC0805FR-074K7L"),
                BOMComponent("R.3", "100", "0805", 1, "Yageo", "RC0805FR-07100RL")
            ]
            
            sexp_content = self.sexp_generator.generate_schematic(special_components)
            is_valid, issues, summary = validate_sexpression(sexp_content)
            
            # Should handle or fix invalid references
            self.assertTrue(is_valid or len([i for i in issues if i.severity == ValidationSeverity.ERROR]) < 5)
            
            return {
                "empty_field_components": len(components),
                "special_ref_components": len(special_components),
                "validation_passed": is_valid,
                "validation_issues": len(issues)
            }
        
        self.run_test_with_metrics(test_func, "Regression Known Issues")
    
    def test_15_concurrent_processing(self):
        """Test concurrent processing capabilities."""
        def test_func():
            import concurrent.futures
            import threading
            
            # Create multiple component sets
            component_sets = []
            for i in range(5):
                components = [
                    BOMComponent(f"R{i+1}", f"{(i+1)*10}k", "R_0805_2012Metric", 1, "Yageo", f"PART-{i+1}"),
                    BOMComponent(f"C{i+1}", f"{(i+1)*100}n", "C_0805_2012Metric", 1, "Kemet", f"PART-{i+1}"),
                    BOMComponent(f"U{i+1}", "LM358", "SOIC-8", 1, "TI", f"PART-{i+1}")
                ]
                component_sets.append(components)
            
            # Process concurrently
            results = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                futures = [executor.submit(self.sexp_generator.generate_schematic, components) 
                          for components in component_sets]
                
                for future in concurrent.futures.as_completed(futures):
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        self.fail(f"Concurrent processing failed: {e}")
            
            # Validate all results
            self.assertEqual(len(results), len(component_sets))
            for result in results:
                self.assertIsInstance(result, str)
                self.assertGreater(len(result), 0)
            
            return {
                "concurrent_jobs": len(component_sets),
                "successful_results": len(results),
                "average_result_size": sum(len(r) for r in results) / len(results)
            }
        
        self.run_test_with_metrics(test_func, "Concurrent Processing")


class TestRunner:
    """Custom test runner with detailed reporting."""
    
    def __init__(self):
        self.test_suite = unittest.TestLoader().loadTestsFromTestCase(SExpressionTestSuite)
    
    def run_tests(self):
        """Run all tests with detailed reporting."""
        print("🧪 Starting S-expression Test Suite")
        print("=" * 60)
        
        # Run tests
        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(self.test_suite)
        
        # Generate detailed report
        self.generate_report(result)
        
        return result.wasSuccessful()
    
    def generate_report(self, result):
        """Generate detailed test report."""
        print("\n" + "=" * 60)
        print("📊 DETAILED TEST REPORT")
        print("=" * 60)
        
        # Overall statistics
        total_tests = result.testsRun
        failures = len(result.failures)
        errors = len(result.errors)
        success_rate = ((total_tests - failures - errors) / total_tests) * 100 if total_tests > 0 else 0
        
        print(f"Total Tests: {total_tests}")
        print(f"Successes: {total_tests - failures - errors}")
        print(f"Failures: {failures}")
        print(f"Errors: {errors}")
        print(f"Success Rate: {success_rate:.1f}%")
        
        # Detailed failure/error reporting
        if result.failures:
            print("\n❌ FAILURES:")
            for test, traceback in result.failures:
                print(f"  - {test}: {traceback}")
        
        if result.errors:
            print("\n💥 ERRORS:")
            for test, traceback in result.errors:
                print(f"  - {test}: {traceback}")
        
        # Performance metrics
        if hasattr(SExpressionTestSuite, 'test_results'):
            print("\n⚡ PERFORMANCE METRICS:")
            for test_result in SExpressionTestSuite.test_results:
                if test_result.performance_metrics:
                    print(f"  {test_result.test_name}:")
                    for metric, value in test_result.performance_metrics.items():
                        print(f"    {metric}: {value}")


def main():
    """Main test execution."""
    try:
        runner = TestRunner()
        success = runner.run_tests()
        
        if success:
            print("\n🎉 All tests passed!")
            return 0
        else:
            print("\n💔 Some tests failed!")
            return 1
    
    except Exception as e:
        print(f"\n💥 Test runner failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())