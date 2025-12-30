"""
S-expression Syntax Validator

This module provides comprehensive validation for KiCad S-expression files.
Validates syntax, parentheses matching, field names, data types, string escaping,
and KiCad-specific format requirements.
"""

import re
import logging
from typing import List, Tuple, Dict, Optional, Any, Set
from enum import Enum
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Validation message severity levels"""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationMessage:
    """Validation message with context"""
    severity: ValidationSeverity
    message: str
    line_number: Optional[int] = None
    column: Optional[int] = None
    context: Optional[str] = None


class SExpressionValidator:
    """Comprehensive S-expression syntax validator for KiCad files"""
    
    # KiCad-specific field names and their expected types
    KICAD_FIELDS = {
        'kicad_sch': ['version', 'generator'],
        'version': int,
        'generator': str,
        'uuid': str,
        'paper': str,
        'lib_symbols': list,
        'title_block': ['title', 'date', 'rev', 'company'],
        'sheet_instances': ['path'],
        'symbol': ['lib_id', 'at', 'unit'],
        'property': [str, str, 'at'],  # name, value, position
        'pin': [str, 'uuid'],  # number, uuid
        'instances': ['project'],
        'project': [str, 'path'],  # project name, path
        'path': [str, 'reference', 'unit'],
        'reference': str,
        'at': [float, float],  # x, y coordinates, optional rotation
        'effects': ['font'],
        'font': ['size'],
        'size': [float, float],  # width, height
        'lib_id': str,
        'exclude_from_sim': ['yes', 'no'],
        'in_bom': ['yes', 'no'],
        'on_board': ['yes', 'no'],
        'dnp': ['yes', 'no'],
        'fields_autoplaced': bool,
        'unit': int
    }
    
    # Required sections for a valid KiCad schematic
    REQUIRED_SECTIONS = [
        'kicad_sch',
        'version', 
        'generator',
        'uuid',
        'paper',
        'lib_symbols',
        'sheet_instances'
    ]
    
    # Valid KiCad version numbers
    VALID_VERSIONS = [
        20230121,  # KiCad 7.0.x
        20230819,  # KiCad 7.0.x (newer)
        20211014,  # KiCad 6.0.x
        20191222   # KiCad 5.1.x
    ]
    
    def __init__(self):
        self.messages: List[ValidationMessage] = []
        self.current_line = 0
        self.current_column = 0
    
    def validate(self, content: str) -> Tuple[bool, List[ValidationMessage]]:
        """
        Validate S-expression content
        
        Returns:
            Tuple of (is_valid, validation_messages)
        """
        self.messages = []
        self.current_line = 0
        self.current_column = 0
        
        # Basic syntax validation
        self._validate_syntax(content)
        
        # KiCad-specific validation
        if self._has_errors():
            return False, self.messages
        
        self._validate_kicad_format(content)
        self._validate_uuids(content)
        self._validate_references(content)
        self._validate_coordinates(content)
        self._validate_library_references(content)
        
        # Determine if validation passed
        has_errors = any(msg.severity == ValidationSeverity.ERROR for msg in self.messages)
        return not has_errors, self.messages
    
    def _has_errors(self) -> bool:
        """Check if any error messages have been recorded"""
        return any(msg.severity == ValidationSeverity.ERROR for msg in self.messages)
    
    def _add_message(self, severity: ValidationSeverity, message: str, 
                    line: Optional[int] = None, column: Optional[int] = None, 
                    context: Optional[str] = None):
        """Add a validation message"""
        self.messages.append(ValidationMessage(
            severity=severity,
            message=message,
            line_number=line or self.current_line,
            column=column or self.current_column,
            context=context
        ))
    
    def _validate_syntax(self, content: str):
        """Validate basic S-expression syntax"""
        
        # Check for empty content
        if not content.strip():
            self._add_message(ValidationSeverity.ERROR, "Empty content")
            return
        
        # Validate parentheses balance
        self._validate_parentheses(content)
        
        # Validate string literals
        self._validate_strings(content)
        
        # Check for invalid characters
        self._validate_characters(content)
    
    def _validate_parentheses(self, content: str):
        """Validate parentheses matching"""
        open_count = 0
        line_num = 1
        col_num = 1
        
        in_string = False
        escaped = False
        
        for i, char in enumerate(content):
            if char == '\n':
                line_num += 1
                col_num = 1
                continue
            
            if escaped:
                escaped = False
                col_num += 1
                continue
            
            if char == '\\':
                escaped = True
                col_num += 1
                continue
            
            if char == '"' and not escaped:
                in_string = not in_string
                col_num += 1
                continue
            
            if not in_string:
                if char == '(':
                    open_count += 1
                elif char == ')':
                    open_count -= 1
                    if open_count < 0:
                        self._add_message(
                            ValidationSeverity.ERROR,
                            "Unmatched closing parenthesis",
                            line_num, col_num
                        )
                        return
            
            col_num += 1
        
        if open_count > 0:
            self._add_message(
                ValidationSeverity.ERROR,
                f"Unmatched opening parentheses: {open_count} remaining"
            )
        elif in_string:
            self._add_message(
                ValidationSeverity.ERROR,
                "Unclosed string literal"
            )
    
    def _validate_strings(self, content: str):
        """Validate string literals and escaping"""
        lines = content.split('\n')
        
        for line_num, line in enumerate(lines, 1):
            in_string = False
            escaped = False
            string_start = 0
            
            for col_num, char in enumerate(line):
                if escaped:
                    escaped = False
                    continue
                
                if char == '\\':
                    escaped = True
                    continue
                
                if char == '"':
                    if not in_string:
                        in_string = True
                        string_start = col_num
                    else:
                        in_string = False
                        # Validate the string content
                        string_content = line[string_start+1:col_num]
                        self._validate_string_content(string_content, line_num, string_start)
                
                elif in_string and char in ['\t', '\r']:
                    self._add_message(
                        ValidationSeverity.WARNING,
                        f"Control character in string: {repr(char)}",
                        line_num, col_num
                    )
    
    def _validate_string_content(self, content: str, line_num: int, col_start: int):
        """Validate content within string literals"""
        # Check for unescaped quotes
        unescaped_quotes = []
        escaped = False
        
        for i, char in enumerate(content):
            if escaped:
                escaped = False
                continue
            
            if char == '\\':
                escaped = True
            elif char == '"':
                unescaped_quotes.append(i)
        
        if unescaped_quotes:
            self._add_message(
                ValidationSeverity.ERROR,
                f"Unescaped quote in string at positions: {unescaped_quotes}",
                line_num, col_start
            )
    
    def _validate_characters(self, content: str):
        """Validate character usage"""
        # Check for non-ASCII characters that might cause issues
        for line_num, line in enumerate(content.split('\n'), 1):
            for col_num, char in enumerate(line):
                if ord(char) > 127:
                    self._add_message(
                        ValidationSeverity.WARNING,
                        f"Non-ASCII character: {repr(char)} (U+{ord(char):04X})",
                        line_num, col_num
                    )
    
    def _validate_kicad_format(self, content: str):
        """Validate KiCad-specific format requirements"""
        
        # Check for required sections
        for section in self.REQUIRED_SECTIONS:
            if f'({section}' not in content:
                self._add_message(
                    ValidationSeverity.ERROR,
                    f"Missing required section: {section}"
                )
        
        # Validate version number
        version_match = re.search(r'\(version (\d+)\)', content)
        if version_match:
            version = int(version_match.group(1))
            if version not in self.VALID_VERSIONS:
                self._add_message(
                    ValidationSeverity.WARNING,
                    f"Unexpected version number: {version}. "
                    f"Known versions: {self.VALID_VERSIONS}"
                )
        
        # Validate file header structure
        if not content.strip().startswith('(kicad_sch'):
            self._add_message(
                ValidationSeverity.ERROR,
                "File must start with (kicad_sch"
            )
        
        if not content.strip().endswith(')'):
            self._add_message(
                ValidationSeverity.ERROR,
                "File must end with closing parenthesis"
            )
    
    def _validate_uuids(self, content: str):
        """Validate UUID format and uniqueness"""
        uuid_pattern = r'\(uuid "([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"\)'
        uuids = re.findall(uuid_pattern, content, re.IGNORECASE)
        
        # Check UUID format (should be lowercase in KiCad)
        for uuid_str in uuids:
            if uuid_str != uuid_str.lower():
                self._add_message(
                    ValidationSeverity.WARNING,
                    f"UUID should be lowercase: {uuid_str}"
                )
        
        # Check for duplicate UUIDs
        unique_uuids = set(uuids)
        if len(unique_uuids) != len(uuids):
            duplicates = [uuid for uuid in unique_uuids if uuids.count(uuid) > 1]
            self._add_message(
                ValidationSeverity.ERROR,
                f"Duplicate UUIDs found: {duplicates}"
            )
        
        # Check for valid UUID format
        valid_uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        for uuid_str in unique_uuids:
            if not re.match(valid_uuid_pattern, uuid_str, re.IGNORECASE):
                self._add_message(
                    ValidationSeverity.ERROR,
                    f"Invalid UUID format: {uuid_str}"
                )
    
    def _validate_references(self, content: str):
        """Validate component references"""
        ref_pattern = r'\(reference "([^"]+)"\)'
        references = re.findall(ref_pattern, content)
        
        # Check for duplicate references
        unique_refs = set(references)
        if len(unique_refs) != len(references):
            duplicates = [ref for ref in unique_refs if references.count(ref) > 1]
            self._add_message(
                ValidationSeverity.ERROR,
                f"Duplicate component references: {duplicates}"
            )
        
        # Validate reference format (should match standard patterns)
        valid_ref_pattern = r'^[A-Z]+\d+$'
        for ref in unique_refs:
            if not re.match(valid_ref_pattern, ref):
                self._add_message(
                    ValidationSeverity.WARNING,
                    f"Non-standard reference format: {ref}. "
                    f"Expected format: letter(s) followed by number(s)"
                )
    
    def _validate_coordinates(self, content: str):
        """Validate coordinate values"""
        # Match coordinate patterns like (at 25.4 50.8) or (at 25.4 50.8 90)
        coord_pattern = r'\(at ([+-]?\d*\.?\d+) ([+-]?\d*\.?\d+)(?:\s+([+-]?\d*\.?\d+))?\)'
        coordinates = re.findall(coord_pattern, content)
        
        for coord_match in coordinates:
            x, y, rotation = coord_match
            
            try:
                x_val = float(x)
                y_val = float(y)
                
                # Check for reasonable coordinate ranges (KiCad uses mm)
                if abs(x_val) > 1000:  # More than 1 meter
                    self._add_message(
                        ValidationSeverity.WARNING,
                        f"Large X coordinate: {x_val}mm"
                    )
                
                if abs(y_val) > 1000:  # More than 1 meter
                    self._add_message(
                        ValidationSeverity.WARNING,
                        f"Large Y coordinate: {y_val}mm"
                    )
                
                # Validate rotation if present
                if rotation:
                    rot_val = float(rotation)
                    if rot_val % 90 != 0:
                        self._add_message(
                            ValidationSeverity.WARNING,
                            f"Non-90-degree rotation: {rot_val}. "
                            f"May cause alignment issues"
                        )
                
            except ValueError:
                self._add_message(
                    ValidationSeverity.ERROR,
                    f"Invalid coordinate values: {coord_match}"
                )
    
    def _validate_library_references(self, content: str):
        """Validate library and symbol references"""
        lib_id_pattern = r'\(lib_id "([^"]+)"\)'
        lib_ids = re.findall(lib_id_pattern, content)
        
        for lib_id in lib_ids:
            # Check lib_id format (should be "Library:Symbol")
            if ':' not in lib_id:
                self._add_message(
                    ValidationSeverity.ERROR,
                    f"Invalid lib_id format: {lib_id}. "
                    f"Expected 'Library:Symbol'"
                )
            else:
                library, symbol = lib_id.split(':', 1)
                
                # Check for empty library or symbol names
                if not library.strip():
                    self._add_message(
                        ValidationSeverity.ERROR,
                        f"Empty library name in lib_id: {lib_id}"
                    )
                
                if not symbol.strip():
                    self._add_message(
                        ValidationSeverity.ERROR,
                        f"Empty symbol name in lib_id: {lib_id}"
                    )
                
                # Check for standard KiCad libraries
                standard_libs = {
                    'Device', 'Connector', 'Connector_Generic', 'Logic_74xx',
                    'MCU_Module', 'Amplifier_Operational', 'Regulator_Linear',
                    'Interface_USB', 'Timer', 'Memory_RAM', 'Power_Protection'
                }
                
                if library not in standard_libs:
                    self._add_message(
                        ValidationSeverity.INFO,
                        f"Non-standard library used: {library}"
                    )
    
    def validate_property_values(self, content: str):
        """Validate property values for correctness"""
        # Extract all properties
        prop_pattern = r'\(property "([^"]+)" "([^"]*)"\s*\(at [^)]+\)\s*\(effects [^)]+\)\s*\)'
        properties = re.findall(prop_pattern, content)
        
        for prop_name, prop_value in properties:
            if prop_name == "Reference":
                # Validate reference format
                if not re.match(r'^[A-Z]+\d+$', prop_value):
                    self._add_message(
                        ValidationSeverity.WARNING,
                        f"Non-standard reference: {prop_value}"
                    )
            
            elif prop_name == "Footprint":
                # Validate footprint format
                if ':' not in prop_value and prop_value:
                    self._add_message(
                        ValidationSeverity.WARNING,
                        f"Footprint may need library prefix: {prop_value}"
                    )
            
            elif prop_name == "Datasheet":
                # Check if datasheet looks like a URL
                if prop_value and not (prop_value.startswith('http') or prop_value.startswith('~')):
                    self._add_message(
                        ValidationSeverity.INFO,
                        f"Datasheet may not be a valid URL: {prop_value}"
                    )


def validate_kicad_schematic(content: str) -> Tuple[bool, List[ValidationMessage]]:
    """
    Convenience function to validate a KiCad schematic file
    
    Args:
        content: The schematic file content as a string
        
    Returns:
        Tuple of (is_valid, validation_messages)
    """
    validator = SExpressionValidator()
    return validator.validate(content)


def format_validation_report(messages: List[ValidationMessage], 
                           include_info: bool = True) -> str:
    """
    Format validation messages into a readable report
    
    Args:
        messages: List of validation messages
        include_info: Whether to include info-level messages
        
    Returns:
        Formatted report string
    """
    if not messages:
        return "✓ No validation issues found"
    
    lines = []
    error_count = 0
    warning_count = 0
    info_count = 0
    
    for msg in messages:
        if not include_info and msg.severity == ValidationSeverity.INFO:
            continue
        
        # Count message types
        if msg.severity == ValidationSeverity.ERROR:
            error_count += 1
            icon = "✗"
        elif msg.severity == ValidationSeverity.WARNING:
            warning_count += 1
            icon = "⚠"
        else:
            info_count += 1
            icon = "ℹ"
        
        # Format location info
        location = ""
        if msg.line_number:
            location = f" (line {msg.line_number}"
            if msg.column:
                location += f", col {msg.column}"
            location += ")"
        
        # Format the message
        line = f"{icon} {msg.severity.value.upper()}: {msg.message}{location}"
        if msg.context:
            line += f"\n    Context: {msg.context}"
        
        lines.append(line)
    
    # Add summary
    summary_parts = []
    if error_count > 0:
        summary_parts.append(f"{error_count} error(s)")
    if warning_count > 0:
        summary_parts.append(f"{warning_count} warning(s)")
    if info_count > 0 and include_info:
        summary_parts.append(f"{info_count} info message(s)")
    
    summary = "Summary: " + ", ".join(summary_parts) if summary_parts else "No issues found"
    
    return "\n".join(lines) + "\n\n" + summary


# Example usage and testing
if __name__ == "__main__":
    # Test with sample KiCad content
    sample_content = '''(kicad_sch (version 20230121) (generator "PCB Agent")

  (uuid "12345678-1234-5678-9abc-123456789012")

  (paper "A4")

  (lib_symbols
  )

  (title_block
    (title "Test Schematic")
    (date "2024-01-15")
    (rev "1")
    (company "Test Company")
  )

  (sheet_instances
    (path "/" (page "1"))
  )

  (symbol (lib_id "Device:R") (at 25.4 50.8 0) (unit 1)
    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "87654321-4321-8765-cba9-876543210987")
    (property "Reference" "R1"
      (at 23.81 50.8 0)
      (effects (font (size 1.27 1.27)))
    )
    (property "Value" "10k"
      (at 27.94 50.8 0)
      (effects (font (size 1.27 1.27)))
    )
    (property "Footprint" "Resistor_SMD:R_0805_2012Metric"
      (at 25.4 50.8 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (pin "1" (uuid "11111111-1111-1111-1111-111111111111"))
    (pin "2" (uuid "22222222-2222-2222-2222-222222222222"))
    (instances
      (project "test_project"
        (path "/abcdef01-2345-6789-abcd-ef0123456789"
          (reference "R1") (unit 1)
        )
      )
    )
  )

)'''
    
    print("Testing S-expression validator...")
    
    # Validate the sample content
    is_valid, messages = validate_kicad_schematic(sample_content)
    
    print(f"Validation result: {'PASSED' if is_valid else 'FAILED'}")
    print("\nValidation report:")
    print(format_validation_report(messages))
    
    # Test with invalid content
    print("\n" + "="*50)
    print("Testing with invalid content...")
    
    invalid_content = '''(kicad_sch (version 20230121) (generator "Test"
  (uuid "invalid-uuid")
  (property "Test" "unclosed string
  (unmatched_opening_paren
)'''
    
    is_valid, messages = validate_kicad_schematic(invalid_content)
    print(f"Validation result: {'PASSED' if is_valid else 'FAILED'}")
    print("\nValidation report:")
    print(format_validation_report(messages))