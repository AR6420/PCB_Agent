#!/usr/bin/env python3
"""
Comprehensive S-Expression Validator for KiCad Schematics
Validates and fixes critical syntax errors preventing KiCad parser from working.
"""

import re
import logging
import uuid as uuid_module
from enum import Enum
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

class ValidationLevel(Enum):
    """Validation level for different use cases"""
    MINIMAL = "minimal"
    STANDARD = "standard" 
    COMPREHENSIVE = "comprehensive"

@dataclass
class ValidationIssue:
    """Represents a validation issue found in S-expression"""
    line_number: int
    severity: str  # 'error', 'warning', 'info'
    message: str
    fix_applied: bool = False
    original_text: str = ""
    fixed_text: str = ""

@dataclass
class ValidationResult:
    """Result of S-expression validation"""
    is_valid: bool
    issues: List[ValidationIssue]
    statistics: Optional[Dict[str, Any]] = None
    fixed_content: Optional[str] = None

class ComprehensiveSExpressionValidator:
    """
    Comprehensive validator and fixer for KiCad S-expression syntax.
    Addresses critical parsing errors that prevent KiCad from loading files.
    """
    
    def __init__(self):
        self.issues = []
        self.fixes_applied = []
        
    def validate_kicad_schematic(self, 
                                content: str, 
                                validation_level: ValidationLevel = ValidationLevel.STANDARD,
                                auto_fix: bool = True) -> ValidationResult:
        """
        Validate and optionally fix KiCad schematic S-expression content.
        
        Args:
            content: S-expression content to validate
            validation_level: Level of validation detail
            auto_fix: Whether to automatically apply fixes
            
        Returns:
            ValidationResult with issues found and optional fixed content
        """
        self.issues = []
        self.fixes_applied = []
        
        logger.info(f"Starting S-expression validation (level: {validation_level.value}, auto_fix: {auto_fix})")
        
        fixed_content = content
        
        # CRITICAL FIX 1: Fix double quote errors in property values
        fixed_content = self._fix_property_double_quotes(fixed_content)
        
        # CRITICAL FIX 2: Fix coordinate syntax 
        fixed_content = self._fix_coordinate_syntax(fixed_content)
        
        # CRITICAL FIX 3: Fix parentheses balancing
        fixed_content = self._fix_parentheses_balance(fixed_content)
        
        # CRITICAL FIX 4: Fix symbol reference mismatches
        fixed_content = self._fix_symbol_references(fixed_content)
        
        # CRITICAL FIX 5: Comprehensive S-expression validation
        fixed_content = self._validate_sexp_structure(fixed_content)
        
        # Additional validation based on level
        if validation_level in [ValidationLevel.STANDARD, ValidationLevel.COMPREHENSIVE]:
            fixed_content = self._fix_uuid_format(fixed_content)
            fixed_content = self._fix_label_syntax(fixed_content)
            
        if validation_level == ValidationLevel.COMPREHENSIVE:
            fixed_content = self._fix_whitespace_and_formatting(fixed_content)
            
        # Generate statistics
        statistics = self._generate_statistics(fixed_content if auto_fix else content)
        
        # Determine if content is valid
        critical_errors = [issue for issue in self.issues if issue.severity == 'error']
        is_valid = len(critical_errors) == 0
        
        logger.info(f"Validation complete: {len(self.issues)} issues found, {len(self.fixes_applied)} fixes applied")
        
        return ValidationResult(
            is_valid=is_valid,
            issues=self.issues,
            statistics=statistics,
            fixed_content=fixed_content if auto_fix else None
        )
    
    def _fix_property_double_quotes(self, content: str) -> str:
        """CRITICAL FIX 1: Fix double quote errors in property values"""
        
        # Fix pattern: (property "Reference" ""J" -> (property "Reference" "J"
        double_quote_pattern = r'\(property\s+"([^"]+)"\s+""([^"]*)"'
        
        def fix_double_quotes(match):
            prop_name = match.group(1)
            prop_value = match.group(2)
            fixed = f'(property "{prop_name}" "{prop_value}"'
            
            self.issues.append(ValidationIssue(
                line_number=0,  # TODO: Track line numbers
                severity='error',
                message=f'Fixed double quotes in property "{prop_name}"',
                fix_applied=True,
                original_text=match.group(0),
                fixed_text=fixed
            ))
            
            return fixed
        
        fixed_content = re.sub(double_quote_pattern, fix_double_quotes, content)
        
        # Also fix any remaining double quote issues
        # Pattern: ""value" -> "value"
        simple_double_quote_pattern = r'""([^"]*)"'
        
        def fix_simple_double_quotes(match):
            value = match.group(1)
            fixed = f'"{value}"'
            
            self.issues.append(ValidationIssue(
                line_number=0,
                severity='error', 
                message=f'Fixed simple double quotes: """{value}""" -> "{value}"',
                fix_applied=True,
                original_text=match.group(0),
                fixed_text=fixed
            ))
            
            return fixed
        
        fixed_content = re.sub(simple_double_quote_pattern, fix_simple_double_quotes, fixed_content)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed property double quote errors")
            
        return fixed_content
    
    def _fix_coordinate_syntax(self, content: str) -> str:
        """CRITICAL FIX 2: Fix coordinate syntax issues"""
        
        # Fix pattern: (at 0.0 7.62 0") -> (at 0.0 7.62 0)
        quoted_coord_pattern = r'\(at\s+([0-9.-]+)\s+([0-9.-]+)\s+([0-9.-]+)"\)'
        
        def fix_quoted_coords(match):
            x, y, angle = match.group(1), match.group(2), match.group(3)
            fixed = f'(at {x} {y} {angle})'
            
            self.issues.append(ValidationIssue(
                line_number=0,
                severity='error',
                message=f'Fixed quoted coordinates: (at {x} {y} {angle}") -> (at {x} {y} {angle})',
                fix_applied=True,
                original_text=match.group(0),
                fixed_text=fixed
            ))
            
            return fixed
        
        fixed_content = re.sub(quoted_coord_pattern, fix_quoted_coords, content)
        
        # Fix decimal rotation angles: 0.0 -> 0, 90.0 -> 90, etc.
        angle_pattern = r'\(at\s+([0-9.-]+)\s+([0-9.-]+)\s+([0-9]+)\.0\)'
        
        def fix_decimal_angles(match):
            x, y, angle = match.group(1), match.group(2), match.group(3)
            fixed = f'(at {x} {y} {angle})'
            
            self.issues.append(ValidationIssue(
                line_number=0,
                severity='warning',
                message=f'Fixed decimal angle: {angle}.0 -> {angle}',
                fix_applied=True,
                original_text=match.group(0),
                fixed_text=fixed
            ))
            
            return fixed
        
        fixed_content = re.sub(angle_pattern, fix_decimal_angles, fixed_content)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed coordinate syntax errors")
            
        return fixed_content
    
    def _fix_parentheses_balance(self, content: str) -> str:
        """CRITICAL FIX 3: Fix parentheses balancing issues"""
        
        # Count total parentheses
        open_count = content.count('(')
        close_count = content.count(')')
        
        if open_count != close_count:
            if open_count > close_count:
                # Add missing closing parentheses
                missing_close = open_count - close_count
                content = content.rstrip() + ')' * missing_close + '\n'
                
                self.issues.append(ValidationIssue(
                    line_number=-1,
                    severity='error',
                    message=f'Added {missing_close} missing closing parentheses at end of file',
                    fix_applied=True
                ))
                
            else:
                # Remove extra closing parentheses
                extra_close = close_count - open_count
                content = content.rstrip()
                for _ in range(extra_close):
                    content = content.rstrip(')')
                
                self.issues.append(ValidationIssue(
                    line_number=-1,
                    severity='error',
                    message=f'Removed {extra_close} extra closing parentheses',
                    fix_applied=True
                ))
            
            self.fixes_applied.append("Fixed parentheses balance")
        
        return content
    
    def _fix_symbol_references(self, content: str) -> str:
        """CRITICAL FIX 4: Fix symbol reference mismatches"""
        
        # Find all lib_id references in symbols
        lib_id_pattern = r'\(lib_id\s+"([^"]+)"\)'
        lib_ids_in_symbols = set(re.findall(lib_id_pattern, content))
        
        # Find all symbol definitions in lib_symbols
        symbol_def_pattern = r'\(symbol\s+"([^"]+)"'
        defined_symbols = set(re.findall(symbol_def_pattern, content))
        
        # Fix mismatches
        original_content = content
        for lib_id in lib_ids_in_symbols:
            if lib_id not in defined_symbols:
                # Common mismatches
                if lib_id == "Connector_Generic:Conn_01x02_Male" and "Connector_Generic:Conn_01x02" in defined_symbols:
                    # Replace Male with standard connector
                    content = content.replace(f'(lib_id "{lib_id}")', f'(lib_id "Connector_Generic:Conn_01x02")')
                    
                    self.issues.append(ValidationIssue(
                        line_number=0,
                        severity='error',
                        message=f'Fixed symbol reference mismatch: {lib_id} -> Connector_Generic:Conn_01x02',
                        fix_applied=True
                    ))
                    
                else:
                    # Log warning for missing symbols
                    logger.warning(f"Symbol reference '{lib_id}' not found in lib_symbols")
                    
                    self.issues.append(ValidationIssue(
                        line_number=0,
                        severity='warning',
                        message=f'Symbol reference "{lib_id}" not found in lib_symbols section',
                        fix_applied=False
                    ))
        
        if content != original_content:
            self.fixes_applied.append("Fixed symbol reference mismatches")
            
        return content
    
    def _validate_sexp_structure(self, content: str) -> str:
        """CRITICAL FIX 5: Validate S-expression structure"""
        
        lines = content.split('\n')
        stack = []
        fixed_lines = []
        
        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()
            if not stripped:
                fixed_lines.append(line)
                continue
            
            # Track parentheses balance per line
            line_opens = stripped.count('(')
            line_closes = stripped.count(')')
            
            # Update stack
            for _ in range(line_opens):
                stack.append(line_num)
            for _ in range(line_closes):
                if stack:
                    stack.pop()
                else:
                    # Unmatched closing parenthesis
                    self.issues.append(ValidationIssue(
                        line_number=line_num,
                        severity='error',
                        message=f'Unmatched closing parenthesis at line {line_num}',
                        fix_applied=False
                    ))
            
            fixed_lines.append(line)
        
        # Check for unmatched opening parentheses
        if stack:
            missing_closes = len(stack)
            fixed_lines.append(')' * missing_closes)
            
            self.issues.append(ValidationIssue(
                line_number=-1,
                severity='error',
                message=f'Added {missing_closes} missing closing parentheses at end',
                fix_applied=True
            ))
        
        fixed_content = '\n'.join(fixed_lines)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed S-expression structure")
            
        return fixed_content
    
    def _fix_uuid_format(self, content: str) -> str:
        """Fix UUID format issues"""
        
        uuid_pattern = r'\(uuid\s+"([^"]+)"\)'
        
        def fix_uuid(match):
            uuid_str = match.group(1)
            
            try:
                # Validate UUID
                uuid_module.UUID(uuid_str)
                return match.group(0)  # Valid UUID
            except ValueError:
                # Generate new valid UUID
                new_uuid = str(uuid_module.uuid4())
                fixed = f'(uuid "{new_uuid}")'
                
                self.issues.append(ValidationIssue(
                    line_number=0,
                    severity='warning',
                    message=f'Fixed invalid UUID: {uuid_str} -> {new_uuid}',
                    fix_applied=True,
                    original_text=match.group(0),
                    fixed_text=fixed
                ))
                
                return fixed
        
        fixed_content = re.sub(uuid_pattern, fix_uuid, content)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed UUID format issues")
            
        return fixed_content
    
    def _fix_label_syntax(self, content: str) -> str:
        """Fix net label syntax issues"""
        
        # Simple approach - just ensure labels are properly closed
        lines = content.split('\n')
        fixed_lines = []
        
        for line in lines:
            if '(label ' in line and not line.strip().endswith(')'):
                # Check if label line needs closing
                opens = line.count('(')
                closes = line.count(')')
                if opens > closes:
                    line += ')' * (opens - closes)
                    
                    self.issues.append(ValidationIssue(
                        line_number=0,
                        severity='warning',
                        message='Fixed unclosed label definition',
                        fix_applied=True
                    ))
            
            fixed_lines.append(line)
        
        fixed_content = '\n'.join(fixed_lines)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed label syntax issues")
            
        return fixed_content
    
    def _fix_whitespace_and_formatting(self, content: str) -> str:
        """Fix whitespace and formatting issues"""
        
        # Remove excessive blank lines
        fixed_content = re.sub(r'\n\s*\n\s*\n+', '\n\n', content)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed whitespace and formatting")
            
        return fixed_content
    
    def _generate_statistics(self, content: str) -> Dict[str, Any]:
        """Generate statistics about the S-expression content"""
        
        # Count various elements
        component_count = len(re.findall(r'\(symbol\s+\(lib_id', content))
        lib_symbol_count = len(re.findall(r'\(symbol\s+"[^"]+"\s+\(', content))
        label_count = len(re.findall(r'\(label\s+"[^"]+"', content))
        property_count = len(re.findall(r'\(property\s+"[^"]+"', content))
        
        # Count parentheses
        open_parens = content.count('(')
        close_parens = content.count(')')
        
        # Count lines
        lines = len(content.split('\n'))
        
        return {
            'component_count': component_count,
            'lib_symbol_count': lib_symbol_count,  
            'label_count': label_count,
            'property_count': property_count,
            'open_parentheses': open_parens,
            'close_parentheses': close_parens,
            'parentheses_balanced': open_parens == close_parens,
            'total_lines': lines,
            'issues_found': len(self.issues),
            'fixes_applied': len(self.fixes_applied)
        }

def validate_kicad_schematic(content: str, 
                           validation_level: ValidationLevel = ValidationLevel.STANDARD,
                           auto_fix: bool = True) -> ValidationResult:
    """
    Main function to validate and fix KiCad schematic S-expression content.
    
    Args:
        content: S-expression content to validate
        validation_level: Level of validation detail  
        auto_fix: Whether to automatically apply fixes
        
    Returns:
        ValidationResult with issues found and optional fixed content
    """
    validator = ComprehensiveSExpressionValidator()
    return validator.validate_kicad_schematic(content, validation_level, auto_fix)

if __name__ == "__main__":
    # Test the validator
    import sys
    
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
        output_file = sys.argv[2] if len(sys.argv) > 2 else input_file.replace('.kicad_sch', '_validated.kicad_sch')
        
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                content = f.read()
                
            result = validate_kicad_schematic(content, ValidationLevel.COMPREHENSIVE, auto_fix=True)
            
            if result.fixed_content:
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(result.fixed_content)
                    
                print(f"✅ Validated schematic saved to: {output_file}")
                print(f"📊 Statistics: {result.statistics}")
                print(f"🔧 Issues: {len(result.issues)}")
                
                for issue in result.issues:
                    print(f"   {issue.severity.upper()}: {issue.message}")
                    
            else:
                print(f"❌ Validation failed or no fixes needed")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            sys.exit(1)
    else:
        print("Usage: python comprehensive_sexp_validator.py <input.kicad_sch> [output.kicad_sch]")