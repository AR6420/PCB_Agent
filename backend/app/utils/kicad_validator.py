"""
KiCad S-expression Format Validator

This module validates KiCad schematic (.kicad_sch) files for syntax compliance,
required fields, symbol library references, coordinate formats, and UUID validation.
"""

import re
import uuid
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass
from enum import Enum


class ValidationLevel(Enum):
    """Validation severity levels"""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationIssue:
    """Represents a validation issue"""
    level: ValidationLevel
    message: str
    line_number: Optional[int] = None
    column: Optional[int] = None
    context: Optional[str] = None


class KiCadValidator:
    """
    Validates KiCad S-expression schematic files for format compliance
    """
    
    def __init__(self):
        self.issues: List[ValidationIssue] = []
        self.required_sections = [
            'kicad_sch',
            'uuid',
            'paper',
            'lib_symbols',
            'sheet_instances'
        ]
        
    def validate_file(self, file_path: str) -> List[ValidationIssue]:
        """
        Validate a KiCad schematic file
        
        Args:
            file_path: Path to the .kicad_sch file
            
        Returns:
            List of validation issues
        """
        self.issues = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            return self.validate_content(content)
            
        except FileNotFoundError:
            self.issues.append(ValidationIssue(
                ValidationLevel.ERROR,
                f"File not found: {file_path}"
            ))
            return self.issues
            
        except Exception as e:
            self.issues.append(ValidationIssue(
                ValidationLevel.ERROR,
                f"Error reading file: {str(e)}"
            ))
            return self.issues
    
    def validate_content(self, content: str) -> List[ValidationIssue]:
        """
        Validate KiCad schematic content
        
        Args:
            content: The schematic file content as string
            
        Returns:
            List of validation issues
        """
        self.issues = []
        
        # Basic syntax validation
        self._validate_syntax(content)
        
        # Parse S-expressions
        try:
            parsed = self._parse_sexp(content)
            
            # Structure validation
            self._validate_structure(parsed)
            
            # Symbol validation
            self._validate_symbols(parsed)
            
            # UUID validation
            self._validate_uuids(parsed)
            
            # Coordinate validation
            self._validate_coordinates(parsed)
            
            # Property validation
            self._validate_properties(parsed)
            
        except Exception as e:
            self.issues.append(ValidationIssue(
                ValidationLevel.ERROR,
                f"Failed to parse S-expression: {str(e)}"
            ))
        
        return self.issues
    
    def _validate_syntax(self, content: str) -> None:
        """Validate basic S-expression syntax"""
        
        # Check for balanced parentheses
        paren_count = 0
        line_num = 1
        
        for i, char in enumerate(content):
            if char == '(':
                paren_count += 1
            elif char == ')':
                paren_count -= 1
                if paren_count < 0:
                    self.issues.append(ValidationIssue(
                        ValidationLevel.ERROR,
                        "Unmatched closing parenthesis",
                        line_num,
                        i - content.rfind('\n', 0, i)
                    ))
            elif char == '\n':
                line_num += 1
        
        if paren_count != 0:
            self.issues.append(ValidationIssue(
                ValidationLevel.ERROR,
                f"Unbalanced parentheses: {paren_count} unclosed"
            ))
        
        # Check for invalid characters in strings
        string_pattern = r'"[^"]*"'
        for match in re.finditer(string_pattern, content):
            string_content = match.group(0)[1:-1]  # Remove quotes
            if '\n' in string_content or '\r' in string_content:
                line_num = content[:match.start()].count('\n') + 1
                self.issues.append(ValidationIssue(
                    ValidationLevel.ERROR,
                    "String contains newline characters",
                    line_num
                ))
    
    def _parse_sexp(self, content: str) -> Dict[str, Any]:
        """Simple S-expression parser"""
        # This is a simplified parser - in production, use a proper S-exp parser
        tokens = self._tokenize(content)
        return self._parse_tokens(tokens)
    
    def _tokenize(self, content: str) -> List[str]:
        """Tokenize S-expression content"""
        tokens = []
        i = 0
        
        while i < len(content):
            char = content[i]
            
            if char.isspace():
                i += 1
                continue
                
            elif char == '(':
                tokens.append('(')
                i += 1
                
            elif char == ')':
                tokens.append(')')
                i += 1
                
            elif char == '"':
                # String literal
                start = i
                i += 1
                while i < len(content) and content[i] != '"':
                    if content[i] == '\\':
                        i += 1  # Skip escaped character
                    i += 1
                i += 1  # Skip closing quote
                tokens.append(content[start:i])
                
            else:
                # Atom (symbol or number)
                start = i
                while i < len(content) and not content[i].isspace() and content[i] not in '()':
                    i += 1
                tokens.append(content[start:i])
        
        return tokens
    
    def _parse_tokens(self, tokens: List[str]) -> Dict[str, Any]:
        """Parse tokenized S-expression"""
        # Simplified parser - returns basic structure
        result = {}
        i = 0
        
        while i < len(tokens):
            if tokens[i] == '(' and i + 1 < len(tokens):
                section_name = tokens[i + 1]
                
                # Find matching closing parenthesis
                depth = 1
                j = i + 1
                while j < len(tokens) and depth > 0:
                    if tokens[j] == '(':
                        depth += 1
                    elif tokens[j] == ')':
                        depth -= 1
                    j += 1
                
                # Store the section content
                if j <= len(tokens):
                    result[section_name] = tokens[i:j]
                
                i = j
            else:
                i += 1
        
        return result
    
    def _validate_structure(self, parsed: Dict[str, Any]) -> None:
        """Validate required sections and structure"""
        
        # Check for required top-level sections
        if 'kicad_sch' not in parsed:
            self.issues.append(ValidationIssue(
                ValidationLevel.ERROR,
                "Missing required 'kicad_sch' section"
            ))
            return
        
        # Extract the main kicad_sch content
        main_content = parsed.get('kicad_sch', [])
        
        # Check for required subsections within the main content
        required_subsections = ['uuid', 'paper', 'lib_symbols', 'sheet_instances']
        found_sections = set()
        
        # Look for sections in the token stream
        for i, token in enumerate(main_content):
            if token in required_subsections:
                found_sections.add(token)
        
        missing_sections = [s for s in required_subsections if s not in found_sections]
        
        if missing_sections:
            self.issues.append(ValidationIssue(
                ValidationLevel.ERROR,
                f"Missing required sections: {', '.join(missing_sections)}"
            ))
    
    def _validate_symbols(self, parsed: Dict[str, Any]) -> None:
        """Validate symbol definitions and references"""
        
        # Check lib_symbols section
        if 'lib_symbols' in parsed:
            lib_symbols_tokens = parsed['lib_symbols']
            
            # Look for symbol definitions
            symbol_definitions = []
            i = 0
            while i < len(lib_symbols_tokens):
                if lib_symbols_tokens[i] == 'symbol':
                    if i + 1 < len(lib_symbols_tokens):
                        symbol_name = lib_symbols_tokens[i + 1].strip('"')
                        symbol_definitions.append(symbol_name)
                i += 1
            
            if not symbol_definitions:
                self.issues.append(ValidationIssue(
                    ValidationLevel.WARNING,
                    "No symbol definitions found in lib_symbols section"
                ))
            
            # Validate symbol names
            for symbol_name in symbol_definitions:
                if ':' not in symbol_name:
                    self.issues.append(ValidationIssue(
                        ValidationLevel.ERROR,
                        f"Invalid symbol name format: {symbol_name} (should be Library:Symbol)"
                    ))
        
        # Check symbol references in components
        self._validate_component_symbol_references(parsed)
    
    def _validate_component_symbol_references(self, parsed: Dict[str, Any]) -> None:
        """Validate component symbol references"""
        
        # Look for symbol instances in the parsed content
        for section_name, tokens in parsed.items():
            if section_name == 'symbol' and isinstance(tokens, list):
                # Check lib_id property
                lib_id_found = False
                for i, token in enumerate(tokens):
                    if token == 'lib_id' and i + 1 < len(tokens):
                        lib_id = tokens[i + 1].strip('"')
                        lib_id_found = True
                        
                        # Validate lib_id format
                        if ':' not in lib_id:
                            self.issues.append(ValidationIssue(
                                ValidationLevel.ERROR,
                                f"Invalid lib_id format: {lib_id} (should be Library:Symbol)"
                            ))
                        else:
                            lib_name, symbol_name = lib_id.split(':', 1)
                            if not lib_name or not symbol_name:
                                self.issues.append(ValidationIssue(
                                    ValidationLevel.ERROR,
                                    f"Invalid lib_id format: {lib_id}"
                                ))
                
                if not lib_id_found:
                    self.issues.append(ValidationIssue(
                        ValidationLevel.ERROR,
                        "Symbol instance missing lib_id property"
                    ))
    
    def _validate_uuids(self, parsed: Dict[str, Any]) -> None:
        """Validate UUID format and uniqueness"""
        
        uuids_found = []
        
        # Extract all UUIDs from the parsed content
        for section_name, tokens in parsed.items():
            if isinstance(tokens, list):
                for i, token in enumerate(tokens):
                    if token == 'uuid' and i + 1 < len(tokens):
                        uuid_str = tokens[i + 1].strip('"')
                        uuids_found.append(uuid_str)
                        
                        # Validate UUID format
                        try:
                            uuid.UUID(uuid_str)
                        except ValueError:
                            self.issues.append(ValidationIssue(
                                ValidationLevel.ERROR,
                                f"Invalid UUID format: {uuid_str}"
                            ))
        
        # Check for duplicate UUIDs
        seen_uuids = set()
        for uuid_str in uuids_found:
            if uuid_str in seen_uuids:
                self.issues.append(ValidationIssue(
                    ValidationLevel.ERROR,
                    f"Duplicate UUID found: {uuid_str}"
                ))
            seen_uuids.add(uuid_str)
    
    def _validate_coordinates(self, parsed: Dict[str, Any]) -> None:
        """Validate coordinate formats and units"""
        
        # Look for coordinate values
        coordinate_keywords = ['at', 'start', 'end', 'center', 'xy']
        
        for section_name, tokens in parsed.items():
            if isinstance(tokens, list):
                for i, token in enumerate(tokens):
                    if token in coordinate_keywords:
                        # Check following tokens for numeric values
                        j = i + 1
                        coord_count = 0
                        while j < len(tokens) and coord_count < 3:  # x, y, rotation
                            try:
                                coord_value = float(tokens[j])
                                coord_count += 1
                                
                                # Check for reasonable coordinate ranges
                                if abs(coord_value) > 10000:
                                    self.issues.append(ValidationIssue(
                                        ValidationLevel.WARNING,
                                        f"Large coordinate value: {coord_value} (may cause display issues)"
                                    ))
                                    
                            except ValueError:
                                break
                            j += 1
    
    def _validate_properties(self, parsed: Dict[str, Any]) -> None:
        """Validate component properties"""
        
        required_properties = ['Reference', 'Value', 'Footprint']
        
        for section_name, tokens in parsed.items():
            if section_name == 'symbol' and isinstance(tokens, list):
                found_properties = []
                
                # Look for property definitions
                for i, token in enumerate(tokens):
                    if token == 'property' and i + 1 < len(tokens):
                        prop_name = tokens[i + 1].strip('"')
                        found_properties.append(prop_name)
                
                # Check for required properties
                for req_prop in required_properties:
                    if req_prop not in found_properties:
                        self.issues.append(ValidationIssue(
                            ValidationLevel.WARNING,
                            f"Missing recommended property: {req_prop}"
                        ))
    
    def get_validation_summary(self) -> Dict[str, int]:
        """Get summary of validation results"""
        
        summary = {
            'total_issues': len(self.issues),
            'errors': len([i for i in self.issues if i.level == ValidationLevel.ERROR]),
            'warnings': len([i for i in self.issues if i.level == ValidationLevel.WARNING]),
            'info': len([i for i in self.issues if i.level == ValidationLevel.INFO])
        }
        
        return summary
    
    def is_valid(self) -> bool:
        """Check if the file is considered valid (no errors)"""
        return len([i for i in self.issues if i.level == ValidationLevel.ERROR]) == 0
    
    def format_issues(self) -> str:
        """Format validation issues as a readable string"""
        
        if not self.issues:
            return "No validation issues found."
        
        formatted = []
        
        for issue in self.issues:
            line_info = f" (line {issue.line_number})" if issue.line_number else ""
            formatted.append(f"[{issue.level.value.upper()}]{line_info} {issue.message}")
            
            if issue.context:
                formatted.append(f"  Context: {issue.context}")
        
        return "\n".join(formatted)


# Utility functions
def validate_kicad_file(file_path: str) -> Tuple[bool, List[ValidationIssue]]:
    """
    Validate a KiCad schematic file
    
    Args:
        file_path: Path to the .kicad_sch file
        
    Returns:
        Tuple of (is_valid, issues_list)
    """
    validator = KiCadValidator()
    issues = validator.validate_file(file_path)
    is_valid = validator.is_valid()
    
    return is_valid, issues


def validate_kicad_content(content: str) -> Tuple[bool, List[ValidationIssue]]:
    """
    Validate KiCad schematic content
    
    Args:
        content: The schematic file content as string
        
    Returns:
        Tuple of (is_valid, issues_list)
    """
    validator = KiCadValidator()
    issues = validator.validate_content(content)
    is_valid = validator.is_valid()
    
    return is_valid, issues


def get_validation_report(file_path: str) -> str:
    """
    Get a formatted validation report for a KiCad file
    
    Args:
        file_path: Path to the .kicad_sch file
        
    Returns:
        Formatted validation report as string
    """
    validator = KiCadValidator()
    issues = validator.validate_file(file_path)
    summary = validator.get_validation_summary()
    
    report = [
        f"KiCad Validation Report for: {file_path}",
        "=" * 50,
        f"Total Issues: {summary['total_issues']}",
        f"Errors: {summary['errors']}",
        f"Warnings: {summary['warnings']}",
        f"Info: {summary['info']}",
        "",
        "Issues:",
        "-------",
        validator.format_issues()
    ]
    
    return "\n".join(report)


# Example usage and testing
if __name__ == "__main__":
    # Test with a sample KiCad content
    sample_content = '''(kicad_sch (version 20230121) (generator "PCB Agent")
  (uuid "12345678-1234-1234-1234-123456789abc")
  (paper "A4")
  (lib_symbols
    (symbol "Device:R" (pin_numbers hide) (pin_names (offset 0))
      (property "Reference" "R" (at 0 0 0) (effects (font (size 1.27 1.27))))
      (property "Value" "R" (at 0 0 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    )
  )
  (sheet_instances
    (path "/" (page "1"))
  )
)'''
    
    print("Testing KiCad validator...")
    
    is_valid, issues = validate_kicad_content(sample_content)
    
    print(f"Valid: {is_valid}")
    print(f"Issues found: {len(issues)}")
    
    if issues:
        validator = KiCadValidator()
        validator.issues = issues
        print("\nValidation Report:")
        print(validator.format_issues())
    else:
        print("No issues found!")