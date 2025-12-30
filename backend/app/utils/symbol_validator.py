"""
Symbol Validator

Validates generated symbols against KiCad library standards, checks pin definitions 
and connections, verifies footprint compatibility, and ensures proper symbol 
properties and graphics.
"""

import re
import logging
from typing import Dict, List, Optional, Tuple, Set, Any
from dataclasses import dataclass
from enum import Enum

from app.models.kicad_library import Symbol, Footprint, Pin, Property, GraphicsElement, PinType, PinShape

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationResult:
    """Result of symbol validation"""
    is_valid: bool = True
    errors: List[str] = None
    warnings: List[str] = None
    info: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []
        if self.info is None:
            self.info = []


@dataclass
class ValidationIssue:
    """Individual validation issue"""
    severity: ValidationSeverity
    message: str
    component: str  # symbol, pin, property, etc.
    rule: str  # validation rule that failed
    suggestion: Optional[str] = None


class SymbolValidator:
    """Validates KiCad symbols against library standards"""
    
    def __init__(self):
        # KiCad symbol naming conventions
        self.symbol_name_patterns = {
            'resistor': r'^R(_\w+)?$',
            'capacitor': r'^C(_\w+)?$',
            'inductor': r'^L(_\w+)?$',
            'diode': r'^D(_\w+)?$',
            'led': r'^LED(_\w+)?$',
            'transistor': r'^Q_[A-Z]+(_\w+)?$',
            'ic': r'^[A-Z][A-Z0-9_]+$',
            'connector': r'^Conn_\d+x\d+(_\w+)?$',
            'switch': r'^SW_\w+$',
            'relay': r'^Relay_\w+$',
            'crystal': r'^Crystal(_\w+)?$',
            'fuse': r'^Fuse(_\w+)?$',
        }
        
        # Pin validation rules
        self.pin_rules = {
            'min_length': 2.54,  # mm
            'max_length': 10.16,  # mm
            'standard_lengths': [2.54, 5.08, 7.62, 10.16],
            'valid_angles': [0, 90, 180, 270],
            'min_spacing': 2.54,  # mm between pins
        }
        
        # Property validation rules
        self.property_rules = {
            'required_properties': ['Reference', 'Value', 'Footprint', 'Datasheet'],
            'reference_patterns': {
                'resistor': r'^R\d*$',
                'capacitor': r'^C\d*$',
                'inductor': r'^L\d*$',
                'diode': r'^D\d*$',
                'transistor': r'^Q\d*$',
                'ic': r'^U\d*$',
                'connector': r'^J\d*$',
                'switch': r'^SW\d*$',
                'relay': r'^K\d*$',
                'crystal': r'^Y\d*$',
                'fuse': r'^F\d*$',
            },
            'max_property_length': 100,
            'forbidden_chars': ['"', '\n', '\r', '\t'],
        }
        
        # Graphics validation rules
        self.graphics_rules = {
            'min_line_width': 0.1,  # mm
            'max_line_width': 2.0,  # mm
            'standard_widths': [0.1, 0.15, 0.2, 0.254, 0.3, 0.5],
            'min_element_size': 0.5,  # mm
        }
        
        # Symbol size limits
        self.symbol_limits = {
            'min_width': 2.54,  # mm
            'min_height': 2.54,  # mm
            'max_width': 50.8,  # mm
            'max_height': 50.8,  # mm
        }
    
    def validate_symbol(self, symbol: Symbol) -> ValidationResult:
        """Validate a complete symbol"""
        
        result = ValidationResult()
        
        # Validate symbol name
        name_issues = self._validate_symbol_name(symbol)
        self._add_issues_to_result(result, name_issues)
        
        # Validate symbol properties
        property_issues = self._validate_properties(symbol)
        self._add_issues_to_result(result, property_issues)
        
        # Validate pins
        pin_issues = self._validate_pins(symbol)
        self._add_issues_to_result(result, pin_issues)
        
        # Validate graphics
        graphics_issues = self._validate_graphics(symbol)
        self._add_issues_to_result(result, graphics_issues)
        
        # Validate symbol dimensions
        dimension_issues = self._validate_dimensions(symbol)
        self._add_issues_to_result(result, dimension_issues)
        
        # Validate symbol consistency
        consistency_issues = self._validate_consistency(symbol)
        self._add_issues_to_result(result, consistency_issues)
        
        # Determine overall validity
        result.is_valid = len(result.errors) == 0
        
        return result
    
    def validate_symbol_footprint_compatibility(self, symbol: Symbol, footprint: Footprint) -> ValidationResult:
        """Validate compatibility between symbol and footprint"""
        
        result = ValidationResult()
        
        # Check pin count
        if len(symbol.pins) != len(footprint.pads):
            result.errors.append(
                f"Pin count mismatch: symbol has {len(symbol.pins)} pins, "
                f"footprint has {len(footprint.pads)} pads"
            )
        
        # Check pin numbers
        symbol_pins = {pin.number for pin in symbol.pins}
        footprint_pads = {pad.number for pad in footprint.pads}
        
        missing_in_footprint = symbol_pins - footprint_pads
        extra_in_footprint = footprint_pads - symbol_pins
        
        if missing_in_footprint:
            result.errors.append(
                f"Symbol pins missing in footprint: {', '.join(sorted(missing_in_footprint))}"
            )
        
        if extra_in_footprint:
            result.warnings.append(
                f"Footprint pads not in symbol: {', '.join(sorted(extra_in_footprint))}"
            )
        
        # Check footprint reference
        if symbol.footprint and footprint.name:
            if symbol.footprint.lower() not in footprint.name.lower():
                result.warnings.append(
                    f"Footprint reference mismatch: symbol expects '{symbol.footprint}', "
                    f"got '{footprint.name}'"
                )
        
        # Check category compatibility
        if symbol.category != footprint.category:
            result.warnings.append(
                f"Category mismatch: symbol is {symbol.category.value}, "
                f"footprint is {footprint.category.value}"
            )
        
        result.is_valid = len(result.errors) == 0
        
        return result
    
    def _validate_symbol_name(self, symbol: Symbol) -> List[ValidationIssue]:
        """Validate symbol name against KiCad standards"""
        
        issues = []
        
        # Check if name is empty
        if not symbol.name:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Symbol name cannot be empty",
                component="symbol",
                rule="name_required"
            ))
            return issues
        
        # Check name length
        if len(symbol.name) > 50:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Symbol name is very long ({len(symbol.name)} characters)",
                component="symbol",
                rule="name_length",
                suggestion="Consider using a shorter, more descriptive name"
            ))
        
        # Check for invalid characters
        if re.search(r'[^\w\-_]', symbol.name):
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Symbol name contains invalid characters",
                component="symbol",
                rule="name_characters",
                suggestion="Use only letters, numbers, hyphens, and underscores"
            ))
        
        # Check naming conventions
        name_lower = symbol.name.lower()
        follows_convention = False
        
        for category, pattern in self.symbol_name_patterns.items():
            if re.match(pattern, symbol.name):
                follows_convention = True
                break
        
        if not follows_convention:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                message="Symbol name doesn't follow standard KiCad naming conventions",
                component="symbol",
                rule="name_convention",
                suggestion="Consider using standard KiCad naming patterns"
            ))
        
        return issues
    
    def _validate_properties(self, symbol: Symbol) -> List[ValidationIssue]:
        """Validate symbol properties"""
        
        issues = []
        
        # Check required properties
        property_names = {prop.name for prop in symbol.properties}
        missing_required = set(self.property_rules['required_properties']) - property_names
        
        for missing in missing_required:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Missing required property: {missing}",
                component="property",
                rule="required_property"
            ))
        
        # Validate individual properties
        for prop in symbol.properties:
            prop_issues = self._validate_property(prop)
            issues.extend(prop_issues)
        
        # Check reference property specifically
        if symbol.reference:
            ref_issues = self._validate_reference_property(symbol.reference)
            issues.extend(ref_issues)
        
        return issues
    
    def _validate_property(self, prop: Property) -> List[ValidationIssue]:
        """Validate individual property"""
        
        issues = []
        
        # Check property name
        if not prop.name:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Property name cannot be empty",
                component="property",
                rule="property_name_required"
            ))
        
        # Check property value length
        if len(prop.value) > self.property_rules['max_property_length']:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Property '{prop.name}' value is very long ({len(prop.value)} characters)",
                component="property",
                rule="property_value_length"
            ))
        
        # Check for forbidden characters
        for char in self.property_rules['forbidden_chars']:
            if char in prop.value:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Property '{prop.name}' contains forbidden character: {repr(char)}",
                    component="property",
                    rule="property_forbidden_chars"
                ))
        
        # Check font size
        if prop.size < 0.5 or prop.size > 5.0:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Property '{prop.name}' has unusual font size: {prop.size}mm",
                component="property",
                rule="property_font_size",
                suggestion="Standard font sizes are 1.0-2.0mm"
            ))
        
        return issues
    
    def _validate_reference_property(self, reference: str) -> List[ValidationIssue]:
        """Validate reference designator"""
        
        issues = []
        
        # Check reference format
        if not re.match(r'^[A-Z]+\d*$', reference):
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Reference '{reference}' doesn't follow standard format",
                component="property",
                rule="reference_format",
                suggestion="Use format like R1, C2, U3, etc."
            ))
        
        return issues
    
    def _validate_pins(self, symbol: Symbol) -> List[ValidationIssue]:
        """Validate symbol pins"""
        
        issues = []
        
        # Check if symbol has pins
        if not symbol.pins:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Symbol must have at least one pin",
                component="pins",
                rule="pins_required"
            ))
            return issues
        
        # Check for duplicate pin numbers
        pin_numbers = [pin.number for pin in symbol.pins]
        duplicates = set([num for num in pin_numbers if pin_numbers.count(num) > 1])
        
        for duplicate in duplicates:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Duplicate pin number: {duplicate}",
                component="pins",
                rule="pin_numbers_unique"
            ))
        
        # Validate individual pins
        for pin in symbol.pins:
            pin_issues = self._validate_pin(pin)
            issues.extend(pin_issues)
        
        # Check pin spacing
        spacing_issues = self._validate_pin_spacing(symbol.pins)
        issues.extend(spacing_issues)
        
        return issues
    
    def _validate_pin(self, pin: Pin) -> List[ValidationIssue]:
        """Validate individual pin"""
        
        issues = []
        
        # Check pin number
        if not pin.number:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Pin number cannot be empty",
                component="pin",
                rule="pin_number_required"
            ))
        
        # Check pin name
        if not pin.name and not pin.hide:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Pin {pin.number} has no name",
                component="pin",
                rule="pin_name_recommended"
            ))
        
        # Check pin length
        if pin.length < self.pin_rules['min_length']:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Pin {pin.number} is very short ({pin.length}mm)",
                component="pin",
                rule="pin_length_min",
                suggestion=f"Minimum recommended length is {self.pin_rules['min_length']}mm"
            ))
        
        if pin.length > self.pin_rules['max_length']:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Pin {pin.number} is very long ({pin.length}mm)",
                component="pin",
                rule="pin_length_max",
                suggestion=f"Maximum recommended length is {self.pin_rules['max_length']}mm"
            ))
        
        # Check pin angle
        if pin.angle not in self.pin_rules['valid_angles']:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Pin {pin.number} has non-standard angle ({pin.angle}°)",
                component="pin",
                rule="pin_angle_standard",
                suggestion="Use standard angles: 0°, 90°, 180°, 270°"
            ))
        
        # Check pin type
        if pin.type == PinType.UNSPECIFIED:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                message=f"Pin {pin.number} has unspecified electrical type",
                component="pin",
                rule="pin_type_specified",
                suggestion="Specify pin electrical type for better ERC"
            ))
        
        return issues
    
    def _validate_pin_spacing(self, pins: List[Pin]) -> List[ValidationIssue]:
        """Validate pin spacing"""
        
        issues = []
        
        # Check minimum spacing between pins
        for i, pin1 in enumerate(pins):
            for pin2 in pins[i+1:]:
                distance = ((pin1.position.x - pin2.position.x)**2 + 
                           (pin1.position.y - pin2.position.y)**2)**0.5
                
                if distance < self.pin_rules['min_spacing']:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Pins {pin1.number} and {pin2.number} are too close ({distance:.2f}mm)",
                        component="pin",
                        rule="pin_spacing_min",
                        suggestion=f"Minimum spacing should be {self.pin_rules['min_spacing']}mm"
                    ))
        
        return issues
    
    def _validate_graphics(self, symbol: Symbol) -> List[ValidationIssue]:
        """Validate symbol graphics"""
        
        issues = []
        
        # Check if symbol has graphics
        if not symbol.graphics:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message="Symbol has no graphics elements",
                component="graphics",
                rule="graphics_recommended",
                suggestion="Add at least a basic outline for the symbol"
            ))
            return issues
        
        # Validate individual graphics elements
        for graphic in symbol.graphics:
            graphic_issues = self._validate_graphic_element(graphic)
            issues.extend(graphic_issues)
        
        return issues
    
    def _validate_graphic_element(self, graphic: GraphicsElement) -> List[ValidationIssue]:
        """Validate individual graphics element"""
        
        issues = []
        
        # Check line width
        if graphic.width < self.graphics_rules['min_line_width']:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Graphics element has very thin line ({graphic.width}mm)",
                component="graphics",
                rule="graphics_line_width_min"
            ))
        
        if graphic.width > self.graphics_rules['max_line_width']:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Graphics element has very thick line ({graphic.width}mm)",
                component="graphics",
                rule="graphics_line_width_max"
            ))
        
        # Check if width is a standard value
        if graphic.width not in self.graphics_rules['standard_widths']:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                message=f"Graphics element uses non-standard line width ({graphic.width}mm)",
                component="graphics",
                rule="graphics_line_width_standard",
                suggestion="Consider using standard widths: 0.1, 0.15, 0.2, 0.254, 0.3, 0.5mm"
            ))
        
        # Check points
        if not graphic.points:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Graphics element has no points",
                component="graphics",
                rule="graphics_points_required"
            ))
        
        return issues
    
    def _validate_dimensions(self, symbol: Symbol) -> List[ValidationIssue]:
        """Validate symbol dimensions"""
        
        issues = []
        
        # Calculate symbol bounding box
        if symbol.bounding_box:
            width = abs(symbol.bounding_box['max'].x - symbol.bounding_box['min'].x)
            height = abs(symbol.bounding_box['max'].y - symbol.bounding_box['min'].y)
            
            # Check minimum size
            if width < self.symbol_limits['min_width']:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Symbol is very narrow ({width:.2f}mm)",
                    component="dimensions",
                    rule="symbol_min_width"
                ))
            
            if height < self.symbol_limits['min_height']:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Symbol is very short ({height:.2f}mm)",
                    component="dimensions",
                    rule="symbol_min_height"
                ))
            
            # Check maximum size
            if width > self.symbol_limits['max_width']:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Symbol is very wide ({width:.2f}mm)",
                    component="dimensions",
                    rule="symbol_max_width"
                ))
            
            if height > self.symbol_limits['max_height']:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Symbol is very tall ({height:.2f}mm)",
                    component="dimensions",
                    rule="symbol_max_height"
                ))
        
        return issues
    
    def _validate_consistency(self, symbol: Symbol) -> List[ValidationIssue]:
        """Validate symbol internal consistency"""
        
        issues = []
        
        # Check reference consistency
        if symbol.reference and symbol.properties:
            ref_props = [p for p in symbol.properties if p.name == "Reference"]
            if ref_props and ref_props[0].value != symbol.reference:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message="Symbol reference doesn't match Reference property",
                    component="consistency",
                    rule="reference_consistency"
                ))
        
        # Check value consistency
        if symbol.value and symbol.properties:
            val_props = [p for p in symbol.properties if p.name == "Value"]
            if val_props and val_props[0].value != symbol.value:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message="Symbol value doesn't match Value property",
                    component="consistency",
                    rule="value_consistency"
                ))
        
        # Check footprint consistency
        if symbol.footprint and symbol.properties:
            fp_props = [p for p in symbol.properties if p.name == "Footprint"]
            if fp_props and fp_props[0].value != symbol.footprint:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message="Symbol footprint doesn't match Footprint property",
                    component="consistency",
                    rule="footprint_consistency"
                ))
        
        return issues
    
    def _add_issues_to_result(self, result: ValidationResult, issues: List[ValidationIssue]):
        """Add validation issues to result"""
        
        for issue in issues:
            if issue.severity == ValidationSeverity.ERROR:
                result.errors.append(issue.message)
            elif issue.severity == ValidationSeverity.WARNING:
                result.warnings.append(issue.message)
            else:
                result.info.append(issue.message)
    
    def generate_validation_report(self, symbol: Symbol, result: ValidationResult) -> str:
        """Generate a detailed validation report"""
        
        report = f"# Symbol Validation Report: {symbol.name}\n\n"
        
        # Overall result
        status = "✅ VALID" if result.is_valid else "❌ INVALID"
        report += f"**Status**: {status}\n\n"
        
        # Summary
        report += f"## Summary\n"
        report += f"- Errors: {len(result.errors)}\n"
        report += f"- Warnings: {len(result.warnings)}\n"
        report += f"- Info: {len(result.info)}\n\n"
        
        # Errors
        if result.errors:
            report += f"## ❌ Errors\n"
            for error in result.errors:
                report += f"- {error}\n"
            report += "\n"
        
        # Warnings
        if result.warnings:
            report += f"## ⚠️ Warnings\n"
            for warning in result.warnings:
                report += f"- {warning}\n"
            report += "\n"
        
        # Info
        if result.info:
            report += f"## ℹ️ Information\n"
            for info in result.info:
                report += f"- {info}\n"
            report += "\n"
        
        # Symbol details
        report += f"## Symbol Details\n"
        report += f"- **Name**: {symbol.name}\n"
        report += f"- **Reference**: {symbol.reference}\n"
        report += f"- **Value**: {symbol.value}\n"
        report += f"- **Category**: {symbol.category.value}\n"
        report += f"- **Pins**: {len(symbol.pins)}\n"
        report += f"- **Properties**: {len(symbol.properties)}\n"
        report += f"- **Graphics**: {len(symbol.graphics)}\n"
        
        return report
    
    def validate_schematic_symbols(self, symbols: List[Symbol]) -> Dict[str, ValidationResult]:
        """Validate multiple symbols and return results"""
        
        results = {}
        
        for symbol in symbols:
            result = self.validate_symbol(symbol)
            results[symbol.name] = result
        
        return results
    
    def get_validation_summary(self, results: Dict[str, ValidationResult]) -> Dict[str, Any]:
        """Get summary of validation results"""
        
        total_symbols = len(results)
        valid_symbols = sum(1 for r in results.values() if r.is_valid)
        invalid_symbols = total_symbols - valid_symbols
        
        total_errors = sum(len(r.errors) for r in results.values())
        total_warnings = sum(len(r.warnings) for r in results.values())
        total_info = sum(len(r.info) for r in results.values())
        
        return {
            'total_symbols': total_symbols,
            'valid_symbols': valid_symbols,
            'invalid_symbols': invalid_symbols,
            'validity_rate': valid_symbols / total_symbols if total_symbols > 0 else 0,
            'total_errors': total_errors,
            'total_warnings': total_warnings,
            'total_info': total_info,
            'average_errors_per_symbol': total_errors / total_symbols if total_symbols > 0 else 0,
            'average_warnings_per_symbol': total_warnings / total_symbols if total_symbols > 0 else 0
        }