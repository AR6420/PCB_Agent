"""
Comprehensive S-expression validator for KiCad schematic files.
Validates syntax, structure, and content against KiCad parser rules.
"""

import re
import uuid
from typing import List, Dict, Any, Tuple, Optional, Set
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Severity levels for validation messages."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationIssue:
    """Represents a validation issue found in S-expression content."""
    severity: ValidationSeverity
    message: str
    line_number: Optional[int] = None
    column: Optional[int] = None
    context: Optional[str] = None
    suggestion: Optional[str] = None


class SExpressionTokenizer:
    """Tokenizer for S-expression content."""
    
    def __init__(self, content: str):
        self.content = content
        self.position = 0
        self.line = 1
        self.column = 1
        self.tokens = []
        self.current_token = ""
        self.in_string = False
        self.escape_next = False
    
    def tokenize(self) -> List[Dict[str, Any]]:
        """Tokenize S-expression content."""
        tokens = []
        current_token = ""
        in_string = False
        escape_next = False
        line = 1
        column = 1
        
        i = 0
        while i < len(self.content):
            char = self.content[i]
            
            if escape_next:
                current_token += char
                escape_next = False
                column += 1
                i += 1
                continue
            
            if char == '\\' and in_string:
                escape_next = True
                current_token += char
                column += 1
                i += 1
                continue
            
            if char == '"':
                current_token += char
                if in_string:
                    # End of string
                    tokens.append({
                        'type': 'string',
                        'value': current_token,
                        'line': line,
                        'column': column - len(current_token) + 1
                    })
                    current_token = ""
                    in_string = False
                else:
                    # Start of string
                    in_string = True
                column += 1
                i += 1
                continue
            
            if in_string:
                current_token += char
                if char == '\n':
                    line += 1
                    column = 1
                else:
                    column += 1
                i += 1
                continue
            
            if char in '()':
                if current_token:
                    tokens.append({
                        'type': 'atom',
                        'value': current_token,
                        'line': line,
                        'column': column - len(current_token)
                    })
                    current_token = ""
                
                tokens.append({
                    'type': 'paren',
                    'value': char,
                    'line': line,
                    'column': column
                })
                column += 1
                i += 1
                continue
            
            if char.isspace():
                if current_token:
                    tokens.append({
                        'type': 'atom',
                        'value': current_token,
                        'line': line,
                        'column': column - len(current_token)
                    })
                    current_token = ""
                
                if char == '\n':
                    line += 1
                    column = 1
                else:
                    column += 1
                i += 1
                continue
            
            current_token += char
            column += 1
            i += 1
        
        if current_token:
            tokens.append({
                'type': 'atom',
                'value': current_token,
                'line': line,
                'column': column - len(current_token)
            })
        
        return tokens


class KiCadSExpressionValidator:
    """Comprehensive validator for KiCad S-expression schematic files."""
    
    # KiCad version patterns
    KICAD_VERSION_PATTERN = r'^\d{8}$'
    
    # UUID pattern
    UUID_PATTERN = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
    
    # Component reference patterns
    COMPONENT_REF_PATTERN = r'^[A-Z]+\d+$'
    
    # Coordinate range limits (in mm)
    MIN_COORDINATE = -1000000.0
    MAX_COORDINATE = 1000000.0
    
    # Required sections for a valid KiCad schematic
    REQUIRED_SECTIONS = [
        'version',
        'generator',
        'uuid',
        'paper',
        'title_block',
        'lib_symbols',
        'sheet_instances'
    ]
    
    # Valid paper sizes
    VALID_PAPER_SIZES = {
        'A0', 'A1', 'A2', 'A3', 'A4', 'A5',
        'B0', 'B1', 'B2', 'B3', 'B4', 'B5',
        'C0', 'C1', 'C2', 'C3', 'C4', 'C5',
        'User'
    }
    
    # Valid font sizes (in mm)
    MIN_FONT_SIZE = 0.1
    MAX_FONT_SIZE = 100.0
    
    def __init__(self):
        self.issues: List[ValidationIssue] = []
        self.found_sections: Set[str] = set()
        self.found_uuids: Set[str] = set()
        self.component_references: Set[str] = set()
        self.tokens: List[Dict[str, Any]] = []
        self.current_token_index = 0
    
    def validate(self, content: str) -> Tuple[bool, List[ValidationIssue]]:
        """
        Validate S-expression content comprehensively.
        
        Args:
            content: S-expression content to validate
            
        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        self.issues = []
        self.found_sections = set()
        self.found_uuids = set()
        self.component_references = set()
        
        logger.info("Starting comprehensive S-expression validation")
        
        try:
            # Step 1: Basic syntax validation
            self._validate_basic_syntax(content)
            
            # Step 2: Tokenize content
            tokenizer = SExpressionTokenizer(content)
            self.tokens = tokenizer.tokenize()
            
            # Step 3: Parse and validate structure
            self._validate_structure()
            
            # Step 4: Validate specific sections
            self._validate_sections()
            
            # Step 5: Validate UUIDs
            self._validate_uuids()
            
            # Step 6: Validate component references
            self._validate_component_references()
            
            # Step 7: Validate coordinates and units
            self._validate_coordinates_and_units()
            
            # Step 8: Check for required sections
            self._validate_required_sections()
            
            # Step 9: Validate cross-references
            self._validate_cross_references()
            
        except Exception as e:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Validation failed with exception: {str(e)}"
            ))
        
        # Determine if validation passed
        has_errors = any(issue.severity == ValidationSeverity.ERROR for issue in self.issues)
        is_valid = not has_errors
        
        logger.info(f"Validation completed: {'PASSED' if is_valid else 'FAILED'} with {len(self.issues)} issues")
        
        return is_valid, self.issues
    
    def _validate_basic_syntax(self, content: str) -> None:
        """Validate basic S-expression syntax."""
        if not content.strip():
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Empty or whitespace-only content"
            ))
            return
        
        # Check for balanced parentheses
        open_count = content.count('(')
        close_count = content.count(')')
        
        if open_count != close_count:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Unbalanced parentheses: {open_count} open, {close_count} close",
                suggestion="Ensure each opening parenthesis has a corresponding closing parenthesis"
            ))
        
        # Check for proper file structure
        if not content.strip().startswith('(kicad_sch'):
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="File must start with '(kicad_sch'",
                suggestion="Ensure the file begins with the proper KiCad schematic header"
            ))
        
        if not content.strip().endswith(')'):
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="File must end with closing parenthesis",
                suggestion="Ensure the file ends with a closing parenthesis"
            ))
        
        # Check for invalid characters in non-string contexts
        lines = content.split('\n')
        for line_num, line in enumerate(lines, 1):
            # Skip string content for this check
            in_string = False
            for i, char in enumerate(line):
                if char == '"' and (i == 0 or line[i-1] != '\\'):
                    in_string = not in_string
                elif not in_string and ord(char) < 32 and char not in '\t\n\r':
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Invalid control character (ASCII {ord(char)}) found",
                        line_number=line_num,
                        column=i + 1
                    ))
    
    def _validate_structure(self) -> None:
        """Validate the overall structure of the S-expression."""
        if not self.tokens:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="No tokens found in content"
            ))
            return
        
        # Check for proper nesting
        paren_stack = []
        for token in self.tokens:
            if token['type'] == 'paren':
                if token['value'] == '(':
                    paren_stack.append(token)
                elif token['value'] == ')':
                    if not paren_stack:
                        self.issues.append(ValidationIssue(
                            severity=ValidationSeverity.ERROR,
                            message="Unexpected closing parenthesis",
                            line_number=token['line'],
                            column=token['column']
                        ))
                    else:
                        paren_stack.pop()
        
        if paren_stack:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Unclosed parentheses: {len(paren_stack)} remaining",
                line_number=paren_stack[-1]['line'],
                column=paren_stack[-1]['column']
            ))
    
    def _validate_sections(self) -> None:
        """Validate specific sections of the S-expression."""
        i = 0
        while i < len(self.tokens):
            token = self.tokens[i]
            
            if token['type'] == 'paren' and token['value'] == '(':
                # Check if next token is a section name
                if i + 1 < len(self.tokens) and self.tokens[i + 1]['type'] == 'atom':
                    section_name = self.tokens[i + 1]['value']
                    self.found_sections.add(section_name)
                    
                    # Validate specific sections
                    if section_name == 'kicad_sch':
                        self._validate_kicad_sch_section(i)
                    elif section_name == 'version':
                        self._validate_version_section(i)
                    elif section_name == 'generator':
                        self._validate_generator_section(i)
                    elif section_name == 'uuid':
                        self._validate_uuid_section(i)
                    elif section_name == 'paper':
                        self._validate_paper_section(i)
                    elif section_name == 'title_block':
                        self._validate_title_block_section(i)
                    elif section_name == 'lib_symbols':
                        self._validate_lib_symbols_section(i)
                    elif section_name == 'symbol':
                        self._validate_symbol_section(i)
                    elif section_name == 'property':
                        self._validate_property_section(i)
                    elif section_name == 'instances':
                        self._validate_instances_section(i)
                    elif section_name == 'sheet_instances':
                        self._validate_sheet_instances_section(i)
            
            i += 1
    
    def _validate_kicad_sch_section(self, start_index: int) -> None:
        """Validate the main kicad_sch section."""
        # Should be the first section
        if start_index != 0:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="kicad_sch section must be the first section",
                line_number=self.tokens[start_index]['line']
            ))
    
    def _validate_version_section(self, start_index: int) -> None:
        """Validate the version section."""
        if start_index + 2 < len(self.tokens):
            version_token = self.tokens[start_index + 2]
            if version_token['type'] == 'atom':
                version = version_token['value']
                if not re.match(self.KICAD_VERSION_PATTERN, version):
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        message=f"Invalid KiCad version format: {version}",
                        line_number=version_token['line'],
                        suggestion="Version should be in YYYYMMDD format"
                    ))
    
    def _validate_generator_section(self, start_index: int) -> None:
        """Validate the generator section."""
        if start_index + 2 < len(self.tokens):
            generator_token = self.tokens[start_index + 2]
            if generator_token['type'] == 'string':
                generator = generator_token['value']
                if len(generator) < 3:  # Including quotes
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message="Generator string is very short",
                        line_number=generator_token['line']
                    ))
    
    def _validate_uuid_section(self, start_index: int) -> None:
        """Validate UUID sections."""
        if start_index + 2 < len(self.tokens):
            uuid_token = self.tokens[start_index + 2]
            if uuid_token['type'] == 'atom':
                uuid_value = uuid_token['value']
                
                # Validate UUID format
                if not re.match(self.UUID_PATTERN, uuid_value):
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        message=f"Invalid UUID format: {uuid_value}",
                        line_number=uuid_token['line'],
                        suggestion="UUID should be in format: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                    ))
                
                # Check for duplicate UUIDs
                if uuid_value in self.found_uuids:
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        message=f"Duplicate UUID found: {uuid_value}",
                        line_number=uuid_token['line'],
                        suggestion="Each UUID must be unique within the file"
                    ))
                else:
                    self.found_uuids.add(uuid_value)
    
    def _validate_paper_section(self, start_index: int) -> None:
        """Validate the paper section."""
        if start_index + 2 < len(self.tokens):
            paper_token = self.tokens[start_index + 2]
            if paper_token['type'] == 'string':
                paper_size = paper_token['value'].strip('"')
                if paper_size not in self.VALID_PAPER_SIZES:
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Unknown paper size: {paper_size}",
                        line_number=paper_token['line'],
                        suggestion=f"Valid paper sizes: {', '.join(sorted(self.VALID_PAPER_SIZES))}"
                    ))
    
    def _validate_title_block_section(self, start_index: int) -> None:
        """Validate the title_block section."""
        # Title block should contain valid properties
        valid_properties = {'title', 'date', 'rev', 'company', 'comment'}
        
        # Find all properties in this title block
        i = start_index + 2
        depth = 1
        while i < len(self.tokens) and depth > 0:
            token = self.tokens[i]
            if token['type'] == 'paren':
                if token['value'] == '(':
                    depth += 1
                elif token['value'] == ')':
                    depth -= 1
            elif token['type'] == 'atom' and depth == 2:
                prop_name = token['value']
                if prop_name not in valid_properties:
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Unknown title block property: {prop_name}",
                        line_number=token['line'],
                        suggestion=f"Valid properties: {', '.join(sorted(valid_properties))}"
                    ))
            i += 1
    
    def _validate_lib_symbols_section(self, start_index: int) -> None:
        """Validate the lib_symbols section."""
        # Should contain symbol definitions
        pass  # Additional validation can be added here
    
    def _validate_symbol_section(self, start_index: int) -> None:
        """Validate symbol sections."""
        if start_index + 2 < len(self.tokens):
            symbol_token = self.tokens[start_index + 2]
            if symbol_token['type'] == 'string':
                symbol_name = symbol_token['value'].strip('"')
                # Validate symbol name format
                if ':' not in symbol_name:
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Symbol name should include library: {symbol_name}",
                        line_number=symbol_token['line'],
                        suggestion="Use format: LibraryName:SymbolName"
                    ))
    
    def _validate_property_section(self, start_index: int) -> None:
        """Validate property sections."""
        if start_index + 2 < len(self.tokens):
            prop_name_token = self.tokens[start_index + 2]
            if prop_name_token['type'] == 'string':
                prop_name = prop_name_token['value'].strip('"')
                
                # Validate required properties
                if prop_name == 'Reference':
                    if start_index + 3 < len(self.tokens):
                        ref_token = self.tokens[start_index + 3]
                        if ref_token['type'] == 'string':
                            ref_value = ref_token['value'].strip('"')
                            if not re.match(self.COMPONENT_REF_PATTERN, ref_value):
                                self.issues.append(ValidationIssue(
                                    severity=ValidationSeverity.WARNING,
                                    message=f"Invalid component reference format: {ref_value}",
                                    line_number=ref_token['line'],
                                    suggestion="Reference should be like R1, C2, U3, etc."
                                ))
                            else:
                                self.component_references.add(ref_value)
    
    def _validate_instances_section(self, start_index: int) -> None:
        """Validate instances sections."""
        # Should contain valid project paths
        pass  # Additional validation can be added here
    
    def _validate_sheet_instances_section(self, start_index: int) -> None:
        """Validate sheet_instances section."""
        # Should contain valid sheet paths
        pass  # Additional validation can be added here
    
    def _validate_uuids(self) -> None:
        """Validate UUID uniqueness and format."""
        if len(self.found_uuids) == 0:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="No UUIDs found in schematic",
                suggestion="Each schematic should have at least one UUID"
            ))
    
    def _validate_component_references(self) -> None:
        """Validate component references."""
        if len(self.component_references) == 0:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message="No component references found",
                suggestion="Schematic should contain component references"
            ))
        
        # Check for duplicate references
        ref_list = list(self.component_references)
        if len(ref_list) != len(set(ref_list)):
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Duplicate component references found",
                suggestion="Each component reference must be unique"
            ))
    
    def _validate_coordinates_and_units(self) -> None:
        """Validate coordinate values and units."""
        coordinate_pattern = r'(-?\d+(?:\.\d+)?)'
        
        for i, token in enumerate(self.tokens):
            if token['type'] == 'atom':
                # Check if token looks like a coordinate
                if re.match(coordinate_pattern, token['value']):
                    try:
                        coord_value = float(token['value'])
                        
                        # Check coordinate range
                        if coord_value < self.MIN_COORDINATE or coord_value > self.MAX_COORDINATE:
                            self.issues.append(ValidationIssue(
                                severity=ValidationSeverity.WARNING,
                                message=f"Coordinate value out of reasonable range: {coord_value}",
                                line_number=token['line'],
                                suggestion=f"Coordinates should be between {self.MIN_COORDINATE} and {self.MAX_COORDINATE}"
                            ))
                    
                    except ValueError:
                        pass  # Not a valid number, skip
    
    def _validate_required_sections(self) -> None:
        """Validate that all required sections are present."""
        missing_sections = set(self.REQUIRED_SECTIONS) - self.found_sections
        
        for section in missing_sections:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Missing required section: {section}",
                suggestion=f"Add the '{section}' section to the schematic"
            ))
    
    def _validate_cross_references(self) -> None:
        """Validate cross-references between sections."""
        # This could validate that symbol instances reference valid lib_symbols, etc.
        pass  # Additional validation can be added here
    
    def get_validation_summary(self) -> Dict[str, Any]:
        """Get a summary of validation results."""
        error_count = sum(1 for issue in self.issues if issue.severity == ValidationSeverity.ERROR)
        warning_count = sum(1 for issue in self.issues if issue.severity == ValidationSeverity.WARNING)
        info_count = sum(1 for issue in self.issues if issue.severity == ValidationSeverity.INFO)
        
        return {
            'total_issues': len(self.issues),
            'errors': error_count,
            'warnings': warning_count,
            'info': info_count,
            'is_valid': error_count == 0,
            'found_sections': sorted(list(self.found_sections)),
            'found_uuids': len(self.found_uuids),
            'component_references': len(self.component_references)
        }
    
    def format_issues(self) -> str:
        """Format validation issues for display."""
        if not self.issues:
            return "✅ No validation issues found"
        
        output = []
        for issue in self.issues:
            severity_symbol = {
                ValidationSeverity.ERROR: "❌",
                ValidationSeverity.WARNING: "⚠️",
                ValidationSeverity.INFO: "ℹ️"
            }[issue.severity]
            
            line_info = f" (Line {issue.line_number}" + (f", Col {issue.column}" if issue.column else "") + ")" if issue.line_number else ""
            
            output.append(f"{severity_symbol} {issue.severity.value.upper()}{line_info}: {issue.message}")
            
            if issue.suggestion:
                output.append(f"   💡 Suggestion: {issue.suggestion}")
            
            if issue.context:
                output.append(f"   📄 Context: {issue.context}")
        
        return "\n".join(output)


def validate_sexpression(content: str) -> Tuple[bool, List[ValidationIssue], Dict[str, Any]]:
    """
    Convenience function to validate S-expression content.
    
    Args:
        content: S-expression content to validate
        
    Returns:
        Tuple of (is_valid, issues, summary)
    """
    validator = KiCadSExpressionValidator()
    is_valid, issues = validator.validate(content)
    summary = validator.get_validation_summary()
    
    return is_valid, issues, summary