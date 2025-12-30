#!/usr/bin/env python3
"""
S-Expression Syntax Validator for KiCad schematics.
Validates parentheses balancing and proper S-expression structure.
"""

import re
import logging
from typing import List, Tuple, Dict, Any, Optional

logger = logging.getLogger(__name__)

class SExpSyntaxValidator:
    """Comprehensive S-expression syntax validator for KiCad files."""
    
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.debug_info = []

    def validate_file(self, file_path: str) -> Dict[str, Any]:
        """
        Validate an entire S-expression file.
        
        Args:
            file_path: Path to the .kicad_sch file
            
        Returns:
            Validation results dictionary
        """
        logger.info(f"🔍 Validating S-expression file: {file_path}")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            return self.validate_content(content, file_path)
            
        except Exception as e:
            logger.error(f"❌ Error reading file {file_path}: {e}")
            return {
                "valid": False,
                "errors": [f"File read error: {e}"],
                "warnings": [],
                "debug_info": [],
                "line_errors": {}
            }

    def validate_content(self, content: str, source_name: str = "content") -> Dict[str, Any]:
        """
        Validate S-expression content string.
        
        Args:
            content: S-expression content to validate
            source_name: Name for error reporting
            
        Returns:
            Validation results dictionary
        """
        self.errors = []
        self.warnings = []
        self.debug_info = []
        
        lines = content.split('\n')
        
        # 1. Check overall parentheses balance
        overall_balance = self._check_overall_balance(content)
        
        # 2. Check line-by-line issues
        line_errors = self._check_line_by_line(lines)
        
        # 3. Check specific S-expression structures
        structure_issues = self._check_sexp_structures(content, lines)
        
        # 4. Check for common KiCad-specific patterns
        kicad_issues = self._check_kicad_patterns(content, lines)
        
        is_valid = (len(self.errors) == 0 and 
                   overall_balance["balanced"] and 
                   len(line_errors) == 0)
        
        logger.info(f"✅ Validation complete: {'VALID' if is_valid else 'INVALID'}")
        if not is_valid:
            logger.error(f"❌ Found {len(self.errors)} errors")
        
        return {
            "valid": is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "debug_info": self.debug_info,
            "line_errors": line_errors,
            "balance_info": overall_balance,
            "structure_issues": structure_issues,
            "kicad_issues": kicad_issues,
            "source": source_name
        }

    def _check_overall_balance(self, content: str) -> Dict[str, Any]:
        """Check overall parentheses balance in the content."""
        open_count = content.count('(')
        close_count = content.count(')')
        balance = open_count - close_count
        
        balance_info = {
            "balanced": balance == 0,
            "open_count": open_count,
            "close_count": close_count,
            "balance": balance
        }
        
        if balance != 0:
            error_msg = f"Parentheses imbalance: {open_count} open, {close_count} close (difference: {balance})"
            self.errors.append(error_msg)
            logger.error(f"❌ {error_msg}")
        else:
            logger.info(f"✅ Parentheses balanced: {open_count} pairs")
            
        return balance_info

    def _check_line_by_line(self, lines: List[str]) -> Dict[int, List[str]]:
        """Check each line for syntax issues."""
        line_errors = {}
        stack_depth = 0
        
        for line_num, line in enumerate(lines, 1):
            line_issues = []
            
            # Track parentheses depth
            for char in line:
                if char == '(':
                    stack_depth += 1
                elif char == ')':
                    stack_depth -= 1
                    if stack_depth < 0:
                        line_issues.append(f"Unmatched closing ')' at line {line_num}")
                        stack_depth = 0  # Reset to prevent cascading errors
            
            # Check for malformed strings
            if self._has_malformed_strings(line):
                line_issues.append(f"Malformed string literal at line {line_num}")
            
            # Check for invalid characters in atoms
            if self._has_invalid_atoms(line):
                line_issues.append(f"Invalid atom characters at line {line_num}")
                
            # Check for incomplete expressions
            if self._has_incomplete_expressions(line):
                line_issues.append(f"Potentially incomplete expression at line {line_num}")
            
            if line_issues:
                line_errors[line_num] = line_issues
                self.errors.extend(line_issues)
                
        # Check if we end with unmatched opens
        if stack_depth > 0:
            error_msg = f"File ends with {stack_depth} unmatched opening parentheses"
            self.errors.append(error_msg)
            line_errors[-1] = line_errors.get(-1, []) + [error_msg]
            
        return line_errors

    def _check_sexp_structures(self, content: str, lines: List[str]) -> List[str]:
        """Check for proper S-expression structure patterns."""
        structure_issues = []
        
        # Check for properly formed property blocks
        property_pattern = r'\(property\s+"[^"]*"[^)]*\)'
        properties = re.findall(property_pattern, content, re.DOTALL)
        
        for prop in properties:
            if not self._validate_property_structure(prop):
                structure_issues.append(f"Malformed property block: {prop[:50]}...")
        
        # Check symbol definitions
        symbol_pattern = r'\(symbol\s+[^)]*\)'
        symbols = re.findall(symbol_pattern, content, re.DOTALL)
        
        for symbol in symbols:
            if not self._validate_symbol_structure(symbol):
                structure_issues.append(f"Malformed symbol definition: {symbol[:50]}...")
        
        self.warnings.extend(structure_issues)
        return structure_issues

    def _check_kicad_patterns(self, content: str, lines: List[str]) -> List[str]:
        """Check for KiCad-specific syntax requirements."""
        kicad_issues = []
        
        # Check for required top-level elements
        required_elements = ["kicad_sch", "version", "generator"]
        for element in required_elements:
            if f"({element}" not in content:
                kicad_issues.append(f"Missing required element: {element}")
        
        # Check lib_symbols structure if present
        if "(lib_symbols" in content:
            lib_symbols_match = re.search(r'\(lib_symbols(.*?)\)\s*\(', content, re.DOTALL)
            if lib_symbols_match:
                lib_content = lib_symbols_match.group(1)
                if not self._validate_lib_symbols(lib_content):
                    kicad_issues.append("Malformed lib_symbols section")
        
        self.warnings.extend(kicad_issues)
        return kicad_issues

    def _has_malformed_strings(self, line: str) -> bool:
        """Check for malformed string literals."""
        # Find all quoted strings
        string_pattern = r'"[^"]*"'
        strings = re.findall(string_pattern, line)
        
        # Count quotes to ensure they're paired
        quote_count = line.count('"')
        return quote_count % 2 != 0

    def _has_invalid_atoms(self, line: str) -> bool:
        """Check for invalid characters in atoms."""
        # Remove strings and check remaining atoms
        without_strings = re.sub(r'"[^"]*"', '', line)
        without_parens = re.sub(r'[()]', '', without_strings)
        
        # Check for invalid characters (simplified check)
        invalid_chars = ['[', ']', '{', '}']
        return any(char in without_parens for char in invalid_chars)

    def _has_incomplete_expressions(self, line: str) -> bool:
        """Check for potentially incomplete expressions."""
        stripped = line.strip()
        if not stripped:
            return False
            
        # Look for lines that start with ( but don't have matching content
        if stripped.startswith('(') and len(stripped) < 3:
            return True
            
        return False

    def _validate_property_structure(self, prop_text: str) -> bool:
        """Validate a property block structure."""
        # Basic check: should have property keyword, name, and value
        pattern = r'\(property\s+"[^"]*"\s+[^)]+\)'
        return bool(re.match(pattern, prop_text, re.DOTALL))

    def _validate_symbol_structure(self, symbol_text: str) -> bool:
        """Validate a symbol definition structure."""
        # Basic validation for symbol structure
        return "(symbol" in symbol_text and symbol_text.count('(') > 1

    def _validate_lib_symbols(self, lib_content: str) -> bool:
        """Validate lib_symbols section structure."""
        # Should contain symbol definitions
        return "(symbol" in lib_content

    def fix_common_issues(self, content: str) -> str:
        """
        Attempt to fix common S-expression syntax issues.
        
        Args:
            content: Original S-expression content
            
        Returns:
            Fixed content (or original if no fixes applied)
        """
        logger.info("🔧 Attempting to fix common S-expression issues...")
        
        fixed_content = content
        fixes_applied = []
        
        # Fix 1: Remove trailing commas (not valid in S-expressions)
        if ',' in fixed_content:
            fixed_content = re.sub(r',\s*\)', ')', fixed_content)
            fixes_applied.append("Removed trailing commas")
        
        # Fix 2: Fix common spacing issues around parentheses
        fixed_content = re.sub(r'\(\s+', '(', fixed_content)
        fixed_content = re.sub(r'\s+\)', ')', fixed_content)
        
        # Fix 3: Ensure proper line endings
        fixed_content = fixed_content.replace('\r\n', '\n').replace('\r', '\n')
        
        if fixes_applied:
            logger.info(f"✅ Applied fixes: {', '.join(fixes_applied)}")
        else:
            logger.info("ℹ️ No automatic fixes applied")
            
        return fixed_content

    def get_error_summary(self, validation_result: Dict[str, Any]) -> str:
        """Generate a human-readable error summary."""
        if validation_result["valid"]:
            return "✅ S-expression syntax is valid"
        
        summary = ["❌ S-expression syntax errors found:"]
        
        if validation_result["errors"]:
            summary.append(f"\n🚨 Errors ({len(validation_result['errors'])}):")
            for error in validation_result["errors"]:
                summary.append(f"  • {error}")
        
        if validation_result["warnings"]:
            summary.append(f"\n⚠️ Warnings ({len(validation_result['warnings'])}):")
            for warning in validation_result["warnings"]:
                summary.append(f"  • {warning}")
        
        balance_info = validation_result.get("balance_info", {})
        if not balance_info.get("balanced", True):
            summary.append(f"\n🔢 Parentheses: {balance_info['open_count']} open, {balance_info['close_count']} close")
        
        return "\n".join(summary)


def validate_schematic_file(file_path: str) -> Dict[str, Any]:
    """
    Convenience function to validate a schematic file.
    
    Args:
        file_path: Path to .kicad_sch file
        
    Returns:
        Validation results
    """
    validator = SExpSyntaxValidator()
    return validator.validate_file(file_path)


def main():
    """Test the validator with recent schematic files."""
    import sys
    
    logging.basicConfig(level=logging.INFO)
    
    test_files = [
        "/Users/aswnthraja/PCB_Agent.v2/backend/test_outputs/symbol_fixes_test.kicad_sch",
        "/Users/aswnthraja/PCB_Agent.v2/backend/test_outputs/integration_test.kicad_sch"
    ]
    
    validator = SExpSyntaxValidator()
    
    for file_path in test_files:
        print(f"\n{'='*60}")
        print(f"Validating: {file_path}")
        print('='*60)
        
        try:
            result = validator.validate_file(file_path)
            print(validator.get_error_summary(result))
            
            if not result["valid"]:
                print(f"\n📍 Line-specific errors:")
                for line_num, errors in result["line_errors"].items():
                    print(f"  Line {line_num}: {'; '.join(errors)}")
                    
        except FileNotFoundError:
            print(f"❌ File not found: {file_path}")
        except Exception as e:
            print(f"❌ Validation error: {e}")


if __name__ == "__main__":
    main()