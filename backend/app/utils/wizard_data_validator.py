"""
Wizard Data Validator - Data Structure Verification and Validation

This module provides comprehensive validation and structure verification for
BOM data before it's passed to the Connection Wizard. It includes:
- Data structure validation
- Field completeness checking
- Data quality assessment
- Compatibility verification
- Detailed reporting and suggestions
"""

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging
import json

logger = logging.getLogger(__name__)

class ValidationSeverity(str, Enum):
    """Validation issue severity levels."""
    ERROR = "error"       # Critical issues that prevent processing
    WARNING = "warning"   # Issues that may affect quality
    INFO = "info"        # Informational notices

class CompatibilityLevel(str, Enum):
    """Data compatibility levels with the wizard."""
    HIGH = "high"        # Fully compatible, no issues
    MEDIUM = "medium"    # Compatible with minor issues
    LOW = "low"          # May work but with significant issues
    INCOMPATIBLE = "incompatible"  # Cannot be processed

@dataclass
class ValidationIssue:
    """Individual validation issue."""
    severity: ValidationSeverity
    message: str
    field: Optional[str] = None
    component_index: Optional[int] = None
    component_reference: Optional[str] = None
    suggestion: Optional[str] = None
    example: Optional[str] = None

@dataclass
class DataQualityMetrics:
    """Data quality assessment metrics."""
    total_components: int
    components_with_reference: int
    components_with_value: int
    components_with_description: int
    components_with_footprint: int
    components_with_type: int
    average_field_completion: float
    empty_field_count: int
    duplicate_references: List[str]

@dataclass
class ValidationReport:
    """Comprehensive validation report."""
    compatibility_level: CompatibilityLevel
    is_valid: bool
    issues: List[ValidationIssue]
    quality_metrics: DataQualityMetrics
    suggestions: List[str]
    auto_fixable_issues: List[ValidationIssue]
    critical_issues: List[ValidationIssue]
    summary: Dict[str, Any]

class WizardDataValidator:
    """Comprehensive data validator for wizard compatibility."""
    
    # Field requirements and recommendations
    REQUIRED_FIELDS = ['reference']
    RECOMMENDED_FIELDS = ['value', 'description', 'footprint', 'type']
    OPTIONAL_FIELDS = ['manufacturer', 'part_number', 'category', 'pins']
    
    # Component type validation
    VALID_COMPONENT_TYPES = [
        'resistor', 'capacitor', 'inductor', 'led', 'diode', 'transistor',
        'ic', 'microcontroller', 'crystal', 'connector', 'switch', 'battery',
        'fuse', 'unknown'
    ]
    
    def __init__(self):
        self.issues = []
        
    def validate_bom_data(self, bom_data: List[Dict[str, Any]]) -> ValidationReport:
        """
        Comprehensive validation of BOM data for wizard compatibility.
        
        Args:
            bom_data: List of component dictionaries to validate
            
        Returns:
            ValidationReport with detailed analysis and recommendations
        """
        logger.info(f"Starting validation of {len(bom_data)} components")
        
        self.issues = []
        
        # Basic structure validation
        if not isinstance(bom_data, list):
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="BOM data must be a list",
                suggestion="Ensure BOM data is provided as an array of components"
            ))
            return self._create_error_report("Invalid data structure")
        
        if len(bom_data) == 0:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="BOM data is empty",
                suggestion="Provide at least one component"
            ))
            return self._create_error_report("No components found")
        
        # Validate each component
        for i, component in enumerate(bom_data):
            self._validate_component(component, i)
        
        # Calculate quality metrics
        quality_metrics = self._calculate_quality_metrics(bom_data)
        
        # Determine compatibility level
        compatibility_level = self._determine_compatibility(quality_metrics)
        
        # Generate suggestions
        suggestions = self._generate_suggestions(quality_metrics)
        
        # Categorize issues
        critical_issues = [issue for issue in self.issues if issue.severity == ValidationSeverity.ERROR]
        auto_fixable_issues = [issue for issue in self.issues if issue.suggestion and "auto-fix" in issue.suggestion.lower()]
        
        # Create final report
        report = ValidationReport(
            compatibility_level=compatibility_level,
            is_valid=len(critical_issues) == 0,
            issues=self.issues,
            quality_metrics=quality_metrics,
            suggestions=suggestions,
            auto_fixable_issues=auto_fixable_issues,
            critical_issues=critical_issues,
            summary=self._create_summary(bom_data, quality_metrics, compatibility_level)
        )
        
        logger.info(f"Validation complete: {compatibility_level} compatibility, {len(self.issues)} issues")
        return report
    
    def _validate_component(self, component: Dict[str, Any], index: int):
        """Validate individual component."""
        if not isinstance(component, dict):
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Component {index} is not a dictionary",
                component_index=index,
                suggestion="Ensure each component is a key-value object"
            ))
            return
        
        reference = component.get('reference', f'Component_{index}')
        
        # Check required fields
        for field in self.REQUIRED_FIELDS:
            if not component.get(field):
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Missing required field '{field}'",
                    field=field,
                    component_index=index,
                    component_reference=reference,
                    suggestion=f"Add '{field}' field to component",
                    example=f"'{field}': 'R1'" if field == 'reference' else f"'{field}': 'appropriate_value'"
                ))
        
        # Check recommended fields
        for field in self.RECOMMENDED_FIELDS:
            if not component.get(field):
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Missing recommended field '{field}'",
                    field=field,
                    component_index=index,
                    component_reference=reference,
                    suggestion=f"Add '{field}' field for better wizard functionality",
                    example=self._get_field_example(field)
                ))
        
        # Validate reference format
        reference = component.get('reference')
        if reference:
            if not isinstance(reference, str):
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message="Reference must be a string",
                    field='reference',
                    component_index=index,
                    component_reference=str(reference),
                    suggestion="Convert reference to string format",
                    example="'R1', 'U1', 'C1'"
                ))
            elif len(reference.strip()) == 0:
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message="Reference cannot be empty",
                    field='reference',
                    component_index=index,
                    suggestion="Provide a valid component reference",
                    example="'R1', 'U1', 'C1'"
                ))
        
        # Validate component type if present
        component_type = component.get('type')
        if component_type and component_type not in self.VALID_COMPONENT_TYPES:
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Unknown component type '{component_type}'",
                field='type',
                component_index=index,
                component_reference=reference,
                suggestion="Use a recognized component type or 'unknown'",
                example="'resistor', 'capacitor', 'led', 'ic'"
            ))
        
        # Check for empty strings (should be null instead)
        for field, value in component.items():
            if value == "":
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    message=f"Empty string in field '{field}' should be null",
                    field=field,
                    component_index=index,
                    component_reference=reference,
                    suggestion="Use null instead of empty strings for missing data"
                ))
    
    def _calculate_quality_metrics(self, bom_data: List[Dict[str, Any]]) -> DataQualityMetrics:
        """Calculate data quality metrics."""
        total_components = len(bom_data)
        
        # Count components with each field
        components_with_reference = sum(1 for comp in bom_data if comp.get('reference'))
        components_with_value = sum(1 for comp in bom_data if comp.get('value'))
        components_with_description = sum(1 for comp in bom_data if comp.get('description'))
        components_with_footprint = sum(1 for comp in bom_data if comp.get('footprint'))
        components_with_type = sum(1 for comp in bom_data if comp.get('type'))
        
        # Calculate average field completion
        total_fields = len(self.REQUIRED_FIELDS + self.RECOMMENDED_FIELDS)
        total_field_slots = total_components * total_fields
        filled_slots = sum(
            len([f for f in self.REQUIRED_FIELDS + self.RECOMMENDED_FIELDS if comp.get(f)])
            for comp in bom_data
        )
        average_field_completion = filled_slots / total_field_slots if total_field_slots > 0 else 0
        
        # Count empty fields
        empty_field_count = sum(
            len([f for f in self.REQUIRED_FIELDS + self.RECOMMENDED_FIELDS if not comp.get(f)])
            for comp in bom_data
        )
        
        # Find duplicate references
        references = [comp.get('reference') for comp in bom_data if comp.get('reference')]
        duplicate_references = [ref for ref in set(references) if references.count(ref) > 1]
        
        return DataQualityMetrics(
            total_components=total_components,
            components_with_reference=components_with_reference,
            components_with_value=components_with_value,
            components_with_description=components_with_description,
            components_with_footprint=components_with_footprint,
            components_with_type=components_with_type,
            average_field_completion=average_field_completion,
            empty_field_count=empty_field_count,
            duplicate_references=duplicate_references
        )
    
    def _determine_compatibility(self, metrics: DataQualityMetrics) -> CompatibilityLevel:
        """Determine compatibility level based on metrics and issues."""
        critical_issues = [issue for issue in self.issues if issue.severity == ValidationSeverity.ERROR]
        warning_issues = [issue for issue in self.issues if issue.severity == ValidationSeverity.WARNING]
        
        # Critical issues make data incompatible
        if len(critical_issues) > 0:
            return CompatibilityLevel.INCOMPATIBLE
        
        # High compatibility: good field completion, few warnings
        if (metrics.average_field_completion > 0.8 and
            len(warning_issues) < metrics.total_components * 0.2):
            return CompatibilityLevel.HIGH
        
        # Medium compatibility: decent field completion, some warnings
        if (metrics.average_field_completion > 0.6 and
            len(warning_issues) < metrics.total_components * 0.5):
            return CompatibilityLevel.MEDIUM
        
        # Low compatibility: poor field completion or many warnings
        return CompatibilityLevel.LOW
    
    def _generate_suggestions(self, metrics: DataQualityMetrics) -> List[str]:
        """Generate improvement suggestions based on metrics."""
        suggestions = []
        
        if metrics.components_with_reference < metrics.total_components:
            suggestions.append(f"Add reference designators to {metrics.total_components - metrics.components_with_reference} components")
        
        if metrics.components_with_value < metrics.total_components * 0.8:
            suggestions.append("Add component values to improve circuit analysis")
        
        if metrics.components_with_description < metrics.total_components * 0.8:
            suggestions.append("Add component descriptions for better identification")
        
        if metrics.components_with_footprint < metrics.total_components * 0.6:
            suggestions.append("Add footprint information for physical design")
        
        if metrics.components_with_type < metrics.total_components * 0.8:
            suggestions.append("Add component types for better circuit pattern detection")
        
        if metrics.duplicate_references:
            suggestions.append(f"Fix duplicate references: {', '.join(metrics.duplicate_references)}")
        
        if metrics.average_field_completion < 0.7:
            suggestions.append("Improve overall data completeness by filling missing fields")
        
        return suggestions
    
    def _get_field_example(self, field: str) -> str:
        """Get example value for a field."""
        examples = {
            'reference': 'R1, U1, C1, D1',
            'value': '10K, 100nF, ATtiny85, Red LED',
            'description': 'Current limiting resistor, Decoupling capacitor',
            'footprint': 'R_0805, DIP-8, LED_3mm',
            'type': 'resistor, capacitor, led, ic',
            'manufacturer': 'Texas Instruments, Generic',
            'part_number': 'LM7805, CFR-25JB-52-220R'
        }
        return examples.get(field, 'appropriate_value')
    
    def _create_error_report(self, error_message: str) -> ValidationReport:
        """Create error report for critical failures."""
        return ValidationReport(
            compatibility_level=CompatibilityLevel.INCOMPATIBLE,
            is_valid=False,
            issues=self.issues,
            quality_metrics=DataQualityMetrics(0, 0, 0, 0, 0, 0, 0.0, 0, []),
            suggestions=[],
            auto_fixable_issues=[],
            critical_issues=self.issues,
            summary={'error': error_message}
        )
    
    def _create_summary(self, bom_data: List[Dict[str, Any]], metrics: DataQualityMetrics, 
                       compatibility: CompatibilityLevel) -> Dict[str, Any]:
        """Create validation summary."""
        return {
            'total_components': metrics.total_components,
            'compatibility_level': compatibility.value,
            'is_wizard_ready': compatibility in [CompatibilityLevel.HIGH, CompatibilityLevel.MEDIUM],
            'data_quality_score': metrics.average_field_completion,
            'critical_issues_count': len([i for i in self.issues if i.severity == ValidationSeverity.ERROR]),
            'warning_count': len([i for i in self.issues if i.severity == ValidationSeverity.WARNING]),
            'info_count': len([i for i in self.issues if i.severity == ValidationSeverity.INFO]),
            'field_completion': {
                'reference': f"{metrics.components_with_reference}/{metrics.total_components}",
                'value': f"{metrics.components_with_value}/{metrics.total_components}",
                'description': f"{metrics.components_with_description}/{metrics.total_components}",
                'footprint': f"{metrics.components_with_footprint}/{metrics.total_components}",
                'type': f"{metrics.components_with_type}/{metrics.total_components}"
            },
            'recommendations': self._get_priority_recommendations(compatibility, metrics)
        }
    
    def _get_priority_recommendations(self, compatibility: CompatibilityLevel, 
                                    metrics: DataQualityMetrics) -> List[str]:
        """Get prioritized recommendations based on compatibility level."""
        if compatibility == CompatibilityLevel.INCOMPATIBLE:
            return [
                "Fix all critical issues before attempting wizard initialization",
                "Ensure all components have reference designators",
                "Verify data structure format"
            ]
        elif compatibility == CompatibilityLevel.LOW:
            return [
                "Add missing component values and descriptions",
                "Improve data completeness to at least 70%",
                "Consider using the test endpoint first"
            ]
        elif compatibility == CompatibilityLevel.MEDIUM:
            return [
                "Add component types for better pattern detection",
                "Include footprint information where possible",
                "Review and fix any warnings"
            ]
        else:  # HIGH
            return [
                "Data is ready for wizard processing",
                "Consider adding optional fields for enhanced functionality"
            ]

def validate_wizard_data(bom_data: List[Dict[str, Any]]) -> ValidationReport:
    """
    Convenience function to validate BOM data for wizard compatibility.
    
    Args:
        bom_data: List of component dictionaries
        
    Returns:
        ValidationReport with comprehensive analysis
    """
    validator = WizardDataValidator()
    return validator.validate_bom_data(bom_data)

def print_validation_report(report: ValidationReport, verbose: bool = False):
    """Print formatted validation report."""
    print("\n" + "="*80)
    print("WIZARD DATA VALIDATION REPORT")
    print("="*80)
    
    # Summary
    print(f"Compatibility Level: {report.compatibility_level.value.upper()}")
    print(f"Wizard Ready: {'✅ YES' if report.is_valid else '❌ NO'}")
    print(f"Total Components: {report.quality_metrics.total_components}")
    print(f"Data Quality Score: {report.quality_metrics.average_field_completion:.1%}")
    
    # Issue counts
    critical_count = len(report.critical_issues)
    warning_count = len([i for i in report.issues if i.severity == ValidationSeverity.WARNING])
    info_count = len([i for i in report.issues if i.severity == ValidationSeverity.INFO])
    
    print(f"Issues: {critical_count} Critical, {warning_count} Warnings, {info_count} Info")
    
    # Field completion
    print(f"\nField Completion:")
    metrics = report.quality_metrics
    print(f"  Reference: {metrics.components_with_reference}/{metrics.total_components}")
    print(f"  Value: {metrics.components_with_value}/{metrics.total_components}")
    print(f"  Description: {metrics.components_with_description}/{metrics.total_components}")
    print(f"  Footprint: {metrics.components_with_footprint}/{metrics.total_components}")
    print(f"  Type: {metrics.components_with_type}/{metrics.total_components}")
    
    # Critical issues
    if report.critical_issues:
        print(f"\n❌ CRITICAL ISSUES:")
        for issue in report.critical_issues[:5]:  # Show first 5
            component_info = f" (Component {issue.component_reference})" if issue.component_reference else ""
            print(f"  • {issue.message}{component_info}")
            if issue.suggestion:
                print(f"    💡 {issue.suggestion}")
    
    # Suggestions
    if report.suggestions:
        print(f"\n💡 RECOMMENDATIONS:")
        for suggestion in report.suggestions[:5]:  # Show first 5
            print(f"  • {suggestion}")
    
    # Verbose details
    if verbose and len(report.issues) > len(report.critical_issues):
        print(f"\n⚠️ WARNINGS AND INFO:")
        other_issues = [i for i in report.issues if i.severity != ValidationSeverity.ERROR]
        for issue in other_issues[:10]:  # Show first 10
            severity_icon = "⚠️" if issue.severity == ValidationSeverity.WARNING else "ℹ️"
            component_info = f" (Component {issue.component_reference})" if issue.component_reference else ""
            print(f"  {severity_icon} {issue.message}{component_info}")
    
    print("="*80)