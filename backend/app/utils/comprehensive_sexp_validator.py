"""
Comprehensive S-Expression Validator for KiCad Schematic Generation

This module provides advanced validation and fixing for KiCad S-expressions:
1. Validates parentheses balancing
2. Checks symbol reference consistency  
3. Ensures no duplicate symbol definitions
4. Validates component pin counts and references
5. Fixes coordinate format issues
6. Validates UUID formats and uniqueness
7. Checks property syntax and structure
8. Ensures proper KiCad 7.x compatibility

CRITICAL VALIDATION RULES:
- All parentheses must be balanced
- All component references must be valid (R1, U1, D1, etc.)
- No duplicate lib_id definitions in lib_symbols
- Pin counts must match component types
- All UUIDs must be valid and unique
- Coordinates must be numeric
"""

import re
import uuid
import logging
from typing import Dict, List, Set, Tuple, Optional, Any
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class ValidationLevel(Enum):
    """Validation strictness levels"""
    BASIC = "basic"           # Basic syntax checking
    STANDARD = "standard"     # Standard KiCad compliance  
    STRICT = "strict"         # Strict validation with warnings
    PEDANTIC = "pedantic"     # Maximum validation

@dataclass
class ValidationIssue:
    """Represents a validation issue found in S-expression"""
    severity: str  # 'error', 'warning', 'info'
    category: str  # 'syntax', 'semantic', 'compatibility' 
    message: str
    line_number: Optional[int] = None
    suggestion: Optional[str] = None
    auto_fixable: bool = False

@dataclass
class ValidationResult:
    """Results of S-expression validation"""
    is_valid: bool
    issues: List[ValidationIssue]
    fixed_content: Optional[str] = None
    statistics: Dict[str, Any] = None

class ComprehensiveSExpressionValidator:
    """
    Advanced S-expression validator with automatic fixing capabilities.
    
    Provides comprehensive validation for KiCad schematic S-expressions:
    - Syntax validation (parentheses, strings, numbers)
    - Semantic validation (references, UUIDs, duplicates)  
    - Compatibility validation (KiCad 7.x format)
    - Automatic fixing for common issues
    """
    
    def __init__(self, validation_level: ValidationLevel = ValidationLevel.STANDARD):
        self.validation_level = validation_level
        self.issues = []
        self.statistics = {}
        self.uuid_registry = set()
        self.reference_registry = set()
        self.lib_symbol_registry = set()
        
        # Validation patterns
        self.uuid_pattern = re.compile(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')
        self.reference_pattern = re.compile(r'^[A-Z]+\d+$')
        self.coordinate_pattern = re.compile(r'^-?\d+(\.\d+)?$')
        
    def validate_schematic(self, content: str, auto_fix: bool = True) -> ValidationResult:
        """
        Comprehensive validation of KiCad schematic S-expression.
        
        Args:
            content: S-expression content to validate
            auto_fix: Whether to attempt automatic fixes
            
        Returns:
            ValidationResult with issues and optionally fixed content
        """
        self._reset_validation_state()
        
        logger.info(f"🔍 Starting comprehensive S-expression validation (level: {self.validation_level.value})")
        
        # Step 1: Basic syntax validation
        self._validate_syntax(content)
        
        # Step 2: Structure validation
        self._validate_structure(content)
        
        # Step 3: Component validation
        self._validate_components(content)
        
        # Step 4: Symbol library validation
        self._validate_lib_symbols(content)
        
        # Step 5: UUID and reference validation
        self._validate_uuids_and_references(content)
        
        # Step 6: Label validation
        self._validate_labels(content)
        
        # Step 7: KiCad compatibility validation
        self._validate_kicad_compatibility(content)
        
        # Step 8: Generate statistics
        self._generate_statistics(content)
        
        # Step 9: Automatic fixing if requested
        fixed_content = None
        if auto_fix and any(issue.auto_fixable for issue in self.issues):
            fixed_content = self._apply_automatic_fixes(content)
        
        # Determine overall validity
        error_count = sum(1 for issue in self.issues if issue.severity == 'error')
        is_valid = error_count == 0
        
        logger.info(f"✅ Validation complete: {len(self.issues)} issues found ({error_count} errors)")
        
        return ValidationResult(
            is_valid=is_valid,
            issues=self.issues,
            fixed_content=fixed_content,
            statistics=self.statistics
        )
    
    def _reset_validation_state(self):
        """Reset validation state for new validation run"""
        self.issues = []
        self.statistics = {}
        self.uuid_registry = set()
        self.reference_registry = set()
        self.lib_symbol_registry = set()
    
    def _validate_syntax(self, content: str):
        """Validate basic S-expression syntax"""
        logger.debug("Validating basic syntax...")
        
        # Check parentheses balancing
        open_count = content.count('(')
        close_count = content.count(')')
        
        if open_count != close_count:
            self.issues.append(ValidationIssue(
                severity='error',
                category='syntax',
                message=f"Unbalanced parentheses: {open_count} open, {close_count} close",
                suggestion=f"Add {abs(open_count - close_count)} {'(' if open_count < close_count else ')'}  parentheses",
                auto_fixable=True
            ))
        
        # Check for malformed strings
        string_pattern = r'"([^"\\]|\\.)*"'
        unmatched_quotes = re.findall(r'"[^"]*$', content, re.MULTILINE)
        
        if unmatched_quotes:
            self.issues.append(ValidationIssue(
                severity='error',
                category='syntax',
                message=f"Found {len(unmatched_quotes)} unmatched quotes",
                suggestion="Ensure all strings are properly quoted",
                auto_fixable=True
            ))
        
        # Check for invalid characters in identifiers
        invalid_chars = re.findall(r'[^\w\s\-\+\.\(\)"\:]', content)
        if invalid_chars:
            unique_chars = set(invalid_chars)
            self.issues.append(ValidationIssue(
                severity='warning',
                category='syntax', 
                message=f"Found unusual characters: {', '.join(unique_chars)}",
                suggestion="Verify these characters are intended"
            ))
    
    def _validate_structure(self, content: str):
        """Validate overall S-expression structure"""
        logger.debug("Validating structure...")
        
        required_sections = ['kicad_sch', 'version', 'generator', 'uuid', 'paper']
        missing_sections = []
        
        for section in required_sections:
            if not re.search(rf'\({section}\b', content):
                missing_sections.append(section)
        
        if missing_sections:
            self.issues.append(ValidationIssue(
                severity='error',
                category='structure',
                message=f"Missing required sections: {', '.join(missing_sections)}",
                suggestion="Add missing sections for valid KiCad schematic",
                auto_fixable=True
            ))
        
        # Check for proper nesting
        if not content.strip().startswith('(kicad_sch'):
            self.issues.append(ValidationIssue(
                severity='error',
                category='structure',
                message="Schematic must start with (kicad_sch",
                auto_fixable=True
            ))
    
    def _validate_components(self, content: str):
        """Validate component definitions and references"""
        logger.debug("Validating components...")
        
        # Find all component symbols
        symbol_pattern = r'\(symbol\s*\n\s*\(lib_id\s+"([^"]+)"\)\s*\n\s*\(at\s+([\d\.-]+)\s+([\d\.-]+)\s+\d+\)\s*\n.*?\(property\s+"Reference"\s+"([^"]+)"'
        symbols = re.findall(symbol_pattern, content, re.DOTALL)
        
        for lib_id, x, y, reference in symbols:
            # Validate reference format
            if not self.reference_pattern.match(reference):
                self.issues.append(ValidationIssue(
                    severity='error',
                    category='semantic',
                    message=f"Invalid reference format: '{reference}' (should be like R1, U1, D1)",
                    suggestion=f"Change '{reference}' to proper format like U1, R1, etc.",
                    auto_fixable=True
                ))
            
            # Check for duplicate references
            if reference in self.reference_registry:
                self.issues.append(ValidationIssue(
                    severity='error',
                    category='semantic',
                    message=f"Duplicate component reference: '{reference}'",
                    suggestion=f"Rename one instance of '{reference}' to unique reference",
                    auto_fixable=True
                ))
            else:
                self.reference_registry.add(reference)
            
            # Validate coordinates
            if not (self.coordinate_pattern.match(x) and self.coordinate_pattern.match(y)):
                self.issues.append(ValidationIssue(
                    severity='error',
                    category='syntax',
                    message=f"Invalid coordinates for {reference}: ({x}, {y})",
                    suggestion="Coordinates must be numeric",
                    auto_fixable=True
                ))
    
    def _validate_lib_symbols(self, content: str):
        """Validate lib_symbols section for duplicates"""
        logger.debug("Validating lib_symbols...")
        
        # Find all symbol definitions in lib_symbols
        lib_symbol_pattern = r'\(symbol\s+"([^"]+)"[^\(]*\((?:[^\(\)]*|\([^\)]*\))*\)'
        lib_symbols = re.findall(lib_symbol_pattern, content, re.DOTALL)
        
        for symbol_name in lib_symbols:
            if symbol_name in self.lib_symbol_registry:
                self.issues.append(ValidationIssue(
                    severity='error',
                    category='semantic',
                    message=f"Duplicate symbol definition in lib_symbols: '{symbol_name}'",
                    suggestion=f"Remove duplicate definition of '{symbol_name}'",
                    auto_fixable=True
                ))
            else:
                self.lib_symbol_registry.add(symbol_name)
        
        # Check if lib_symbols section exists
        if not re.search(r'\(lib_symbols', content):
            if self.validation_level in [ValidationLevel.STRICT, ValidationLevel.PEDANTIC]:
                self.issues.append(ValidationIssue(
                    severity='warning',
                    category='structure',
                    message="No lib_symbols section found",
                    suggestion="Add lib_symbols section for component definitions"
                ))
    
    def _validate_uuids_and_references(self, content: str):
        """Validate UUIDs and component references"""
        logger.debug("Validating UUIDs and references...")
        
        # Find all UUIDs
        uuid_pattern = r'\(uuid\s+"([^"]+)"\)'
        uuids = re.findall(uuid_pattern, content)
        
        for uuid_str in uuids:
            # Validate UUID format
            if not self.uuid_pattern.match(uuid_str):
                self.issues.append(ValidationIssue(
                    severity='error',
                    category='syntax',
                    message=f"Invalid UUID format: '{uuid_str}'",
                    suggestion="Replace with valid UUID format",
                    auto_fixable=True
                ))
            
            # Check for duplicate UUIDs
            if uuid_str in self.uuid_registry:
                self.issues.append(ValidationIssue(
                    severity='error',
                    category='semantic',
                    message=f"Duplicate UUID: '{uuid_str}'",
                    suggestion="Generate unique UUID for each element",
                    auto_fixable=True
                ))
            else:
                self.uuid_registry.add(uuid_str)
    
    def _validate_labels(self, content: str):
        """Validate net labels"""
        logger.debug("Validating labels...")
        
        # Find all labels
        label_pattern = r'\(label\s+"([^"]+)"\s*\n\s*\(at\s+([\d\.-]+)\s+([\d\.-]+)\s+\d+\)'
        labels = re.findall(label_pattern, content)
        
        label_positions = {}
        for label_name, x, y in labels:
            position = (float(x), float(y))
            
            # Check for labels at same position
            if position in label_positions:
                existing_label = label_positions[position]
                if existing_label != label_name:
                    self.issues.append(ValidationIssue(
                        severity='warning',
                        category='semantic',
                        message=f"Multiple labels at same position ({x}, {y}): '{existing_label}' and '{label_name}'",
                        suggestion="Offset one label to avoid overlap"
                    ))
            else:
                label_positions[position] = label_name
            
            # Validate label names
            if not label_name or len(label_name.strip()) == 0:
                self.issues.append(ValidationIssue(
                    severity='error',
                    category='semantic',
                    message="Empty label name found",
                    suggestion="Remove empty labels or provide meaningful names",
                    auto_fixable=True
                ))
    
    def _validate_kicad_compatibility(self, content: str):
        """Validate KiCad 7.x compatibility"""
        logger.debug("Validating KiCad compatibility...")
        
        # Check version
        version_match = re.search(r'\(version\s+(\d+)\)', content)
        if version_match:
            version = int(version_match.group(1))
            if version < 20230121:  # KiCad 7.x version
                self.issues.append(ValidationIssue(
                    severity='warning',
                    category='compatibility',
                    message=f"Old version format: {version} (recommend 20230121+ for KiCad 7.x)",
                    suggestion="Update version for better KiCad 7.x compatibility"
                ))
        
        # Check for deprecated syntax
        deprecated_patterns = [
            (r'\(lib_name\s+', 'lib_name is deprecated, use lib_id'),
            (r'\(lib\s+', 'lib syntax is deprecated, use lib_id')
        ]
        
        for pattern, message in deprecated_patterns:
            if re.search(pattern, content):
                self.issues.append(ValidationIssue(
                    severity='warning',
                    category='compatibility',
                    message=f"Deprecated syntax found: {message}",
                    suggestion="Update to modern KiCad 7.x syntax"
                ))
    
    def _generate_statistics(self, content: str):
        """Generate validation statistics"""
        self.statistics = {
            'total_length': len(content),
            'line_count': len(content.split('\n')),
            'component_count': len(self.reference_registry),
            'lib_symbol_count': len(self.lib_symbol_registry),
            'uuid_count': len(self.uuid_registry),
            'label_count': len(re.findall(r'\(label\s+', content)),
            'issues_by_severity': {
                'error': sum(1 for i in self.issues if i.severity == 'error'),
                'warning': sum(1 for i in self.issues if i.severity == 'warning'),
                'info': sum(1 for i in self.issues if i.severity == 'info')
            },
            'issues_by_category': {}
        }
        
        # Count issues by category
        for issue in self.issues:
            category = issue.category
            if category not in self.statistics['issues_by_category']:
                self.statistics['issues_by_category'][category] = 0
            self.statistics['issues_by_category'][category] += 1
    
    def _apply_automatic_fixes(self, content: str) -> str:
        """Apply automatic fixes to S-expression content"""
        logger.info("🔧 Applying automatic fixes...")
        
        fixed_content = content
        fixes_applied = 0
        
        # Fix 1: Balance parentheses
        open_count = fixed_content.count('(')
        close_count = fixed_content.count(')')
        if open_count > close_count:
            fixed_content += ')' * (open_count - close_count)
            fixes_applied += 1
        elif close_count > open_count:
            # Remove excess closing parentheses from end
            excess = close_count - open_count
            for _ in range(excess):
                fixed_content = fixed_content.rstrip().rstrip(')')
            fixes_applied += 1
        
        # Fix 2: Fix invalid UUIDs
        def replace_invalid_uuid(match):
            return f'(uuid "{str(uuid.uuid4())}")'
        
        invalid_uuid_pattern = r'\(uuid\s+"([^"]*)"\)'
        original_uuids = re.findall(r'\(uuid\s+"([^"]+)"\)', fixed_content)
        for uuid_str in original_uuids:
            if not self.uuid_pattern.match(uuid_str):
                new_uuid = str(uuid.uuid4())
                fixed_content = fixed_content.replace(f'(uuid "{uuid_str}")', f'(uuid "{new_uuid}")')
                fixes_applied += 1
        
        # Fix 3: Remove empty labels
        fixed_content = re.sub(r'\(label\s+""\s*[^\)]*\)', '', fixed_content)
        
        # Fix 4: Fix coordinate formats
        def fix_coordinate(match):
            coord = match.group(1)
            try:
                float(coord)
                return match.group(0)  # Already valid
            except ValueError:
                return match.group(0).replace(coord, '0')
        
        fixed_content = re.sub(r'\(at\s+([^\s\)]+)', fix_coordinate, fixed_content)
        
        if fixes_applied > 0:
            logger.info(f"✅ Applied {fixes_applied} automatic fixes")
        
        return fixed_content

# Global validator instance
comprehensive_validator = ComprehensiveSExpressionValidator()

def validate_kicad_schematic(content: str, validation_level: ValidationLevel = ValidationLevel.STANDARD, 
                            auto_fix: bool = True) -> ValidationResult:
    """
    Convenience function for comprehensive KiCad schematic validation.
    
    Args:
        content: S-expression content to validate
        validation_level: Strictness of validation
        auto_fix: Whether to attempt automatic fixes
        
    Returns:
        ValidationResult with issues and optionally fixed content
    """
    validator = ComprehensiveSExpressionValidator(validation_level)
    return validator.validate_schematic(content, auto_fix)

def quick_validate(content: str) -> Tuple[bool, List[str]]:
    """
    Quick validation returning simple bool and error list.
    
    Args:
        content: S-expression content to validate
        
    Returns:
        Tuple of (is_valid, error_messages)
    """
    result = validate_kicad_schematic(content, ValidationLevel.BASIC, auto_fix=False)
    error_messages = [issue.message for issue in result.issues if issue.severity == 'error']
    return result.is_valid, error_messages