"""
BOM Validator Service

Advanced validation service for Bill of Materials with comprehensive checks,
standard library validation, issue detection, and correction suggestions.
"""

import re
import logging
from typing import Dict, List, Optional, Tuple, Any, Set, Union
from dataclasses import dataclass, asdict
from enum import Enum
from collections import defaultdict, Counter
import json
from pathlib import Path

from app.models.bom import BOMComponent
from app.services.component_library import (
    get_component_library, 
    ComponentType, 
    ComponentTypeDetector,
    FootprintLibrary,
    SymbolLibrary
)

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Validation issue severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ValidationCategory(Enum):
    """Validation issue categories."""
    MISSING_FIELD = "missing_field"
    INVALID_FORMAT = "invalid_format"
    DUPLICATE_REFERENCE = "duplicate_reference"
    FOOTPRINT_MISMATCH = "footprint_mismatch"
    COMPONENT_TYPE_MISMATCH = "component_type_mismatch"
    VALUE_FORMAT = "value_format"
    MANUFACTURER_INFO = "manufacturer_info"
    LIBRARY_COMPLIANCE = "library_compliance"
    ELECTRICAL_SPECIFICATION = "electrical_specification"
    ASSEMBLY_COMPATIBILITY = "assembly_compatibility"


@dataclass
class ValidationIssue:
    """Individual validation issue."""
    severity: ValidationSeverity
    category: ValidationCategory
    message: str
    component_reference: Optional[str] = None
    field_name: Optional[str] = None
    current_value: Optional[str] = None
    suggested_value: Optional[str] = None
    suggested_values: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ValidationSuggestion:
    """Validation correction suggestion."""
    field_name: str
    current_value: str
    suggested_value: str
    confidence: float
    reason: str
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ComponentValidationResult:
    """Validation result for a single component."""
    component_reference: str
    is_valid: bool
    issues: List[ValidationIssue]
    suggestions: List[ValidationSuggestion]
    corrected_component: Optional[BOMComponent] = None
    validation_score: float = 0.0  # 0-100 score


@dataclass
class BOMValidationReport:
    """Complete BOM validation report."""
    total_components: int
    valid_components: int
    components_with_issues: int
    overall_score: float
    issues_by_severity: Dict[ValidationSeverity, int]
    issues_by_category: Dict[ValidationCategory, int]
    component_results: List[ComponentValidationResult]
    summary_statistics: Dict[str, Any]
    recommendations: List[str]
    
    def __post_init__(self):
        # Calculate summary statistics
        if not hasattr(self, 'summary_statistics') or not self.summary_statistics:
            self.summary_statistics = {}
        
        # Count issues by severity and category
        if not hasattr(self, 'issues_by_severity') or not self.issues_by_severity:
            self.issues_by_severity = {severity: 0 for severity in ValidationSeverity}
        
        if not hasattr(self, 'issues_by_category') or not self.issues_by_category:
            self.issues_by_category = {category: 0 for category in ValidationCategory}
        
        # Recalculate from component results
        for result in self.component_results:
            for issue in result.issues:
                self.issues_by_severity[issue.severity] += 1
                self.issues_by_category[issue.category] += 1


class RequiredFieldsValidator:
    """Validates required fields in BOM components."""
    
    REQUIRED_FIELDS = {
        "reference": "Component reference designator (e.g., R1, C2, U3)",
        "value": "Component value (e.g., 10K, 100nF, ATmega328P)",
        "footprint": "PCB footprint name"
    }
    
    RECOMMENDED_FIELDS = {
        "manufacturer": "Component manufacturer",
        "part_number": "Manufacturer part number",
        "description": "Component description"
    }
    
    @classmethod
    def validate_required_fields(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate required fields are present and non-empty."""
        issues = []
        
        for field_name, description in cls.REQUIRED_FIELDS.items():
            value = getattr(component, field_name, None)
            if not value or (isinstance(value, str) and not value.strip()):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.MISSING_FIELD,
                    message=f"Missing required field: {description}",
                    component_reference=component.reference,
                    field_name=field_name,
                    current_value=str(value) if value else None
                ))
        
        # Check recommended fields
        for field_name, description in cls.RECOMMENDED_FIELDS.items():
            value = getattr(component, field_name, None)
            if not value or (isinstance(value, str) and not value.strip()):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.MISSING_FIELD,
                    message=f"Missing recommended field: {description}",
                    component_reference=component.reference,
                    field_name=field_name,
                    current_value=str(value) if value else None
                ))
        
        return issues


class ReferenceValidator:
    """Validates component reference designators."""
    
    # Standard reference prefixes
    REFERENCE_PATTERNS = {
        r'^R\d+$': ComponentType.RESISTOR,
        r'^C\d+$': ComponentType.CAPACITOR,
        r'^L\d+$': ComponentType.INDUCTOR,
        r'^D\d+$': ComponentType.DIODE,
        r'^Q\d+$': ComponentType.TRANSISTOR,
        r'^U\d+$': ComponentType.IC,
        r'^IC\d+$': ComponentType.IC,
        r'^J\d+$': ComponentType.CONNECTOR,
        r'^P\d+$': ComponentType.CONNECTOR,
        r'^SW\d+$': ComponentType.SWITCH,
        r'^K\d+$': ComponentType.RELAY,
        r'^T\d+$': ComponentType.TRANSFORMER,
        r'^F\d+$': ComponentType.FUSE,
        r'^Y\d+$': ComponentType.CRYSTAL,
        r'^LED\d+$': ComponentType.LED,
        r'^TP\d+$': ComponentType.TEST_POINT,
    }
    
    @classmethod
    def validate_reference_format(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate reference designator format."""
        issues = []
        
        if not component.reference:
            return issues
        
        reference = component.reference.strip().upper()
        
        # Check if reference matches any known pattern
        matched_pattern = False
        inferred_type = None
        
        for pattern, comp_type in cls.REFERENCE_PATTERNS.items():
            if re.match(pattern, reference):
                matched_pattern = True
                inferred_type = comp_type
                break
        
        if not matched_pattern:
            # Try to extract prefix and suggest correction
            prefix_match = re.match(r'^([A-Z]+)', reference)
            if prefix_match:
                prefix = prefix_match.group(1)
                # Look for similar prefixes
                suggestions = []
                for pattern in cls.REFERENCE_PATTERNS.keys():
                    pattern_prefix = re.match(r'^\^([A-Z]+)', pattern)
                    if pattern_prefix and pattern_prefix.group(1).startswith(prefix[0]):
                        suggestions.append(pattern_prefix.group(1))
                
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.INVALID_FORMAT,
                    message=f"Non-standard reference format: {reference}",
                    component_reference=component.reference,
                    field_name="reference",
                    current_value=reference,
                    suggested_values=suggestions[:3] if suggestions else None,
                    metadata={"expected_format": "Standard format: [PREFIX][NUMBER] (e.g., R1, C2, U3)"}
                ))
        
        # Check component type consistency
        if inferred_type and hasattr(component, 'component_type') and component.component_type:
            detected_type = ComponentTypeDetector.detect_type(
                component.reference, 
                component.value or "",
                component.footprint or ""
            )
            
            if detected_type != inferred_type:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.COMPONENT_TYPE_MISMATCH,
                    message=f"Reference suggests {inferred_type.value} but detected type is {detected_type.value}",
                    component_reference=component.reference,
                    field_name="component_type",
                    current_value=component.component_type,
                    suggested_value=inferred_type.value
                ))
        
        return issues
    
    @classmethod
    def check_duplicate_references(cls, components: List[BOMComponent]) -> List[ValidationIssue]:
        """Check for duplicate reference designators."""
        issues = []
        reference_counts = Counter(comp.reference for comp in components if comp.reference)
        
        for reference, count in reference_counts.items():
            if count > 1:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.DUPLICATE_REFERENCE,
                    message=f"Duplicate reference designator: {reference} (appears {count} times)",
                    component_reference=reference,
                    field_name="reference",
                    current_value=reference,
                    metadata={"occurrence_count": count}
                ))
        
        return issues


class ValueValidator:
    """Validates component values and formats."""
    
    # Value patterns for different component types
    VALUE_PATTERNS = {
        ComponentType.RESISTOR: [
            r'^\d+(\.\d+)?[kKmM]?[Ω]?$',  # 10K, 4.7K, 1M, 100
            r'^\d+(\.\d+)?[rR]\d*$',       # 4R7, 10R
        ],
        ComponentType.CAPACITOR: [
            r'^\d+(\.\d+)?[pnmuμµ]?[Ff]$',  # 100nF, 10uF, 22pF
            r'^\d+(\.\d+)?[pnmu]$',         # 100n, 10u, 22p
        ],
        ComponentType.INDUCTOR: [
            r'^\d+(\.\d+)?[nmuμµ]?[Hh]$',   # 10uH, 1mH, 100nH
            r'^\d+(\.\d+)?[nmu]$',          # 10u, 1m, 100n
        ],
        ComponentType.DIODE: [
            r'^1N\d+.*$',                   # 1N4148, 1N4007
            r'^BAT\d+.*$',                  # BAT54
            r'^[A-Z].*diode.*$',            # Schottky diode, Zener diode
        ],
        ComponentType.TRANSISTOR: [
            r'^2N\d+.*$',                   # 2N2222, 2N7002
            r'^BC\d+.*$',                   # BC547, BC337
            r'^BSS\d+.*$',                  # BSS138
            r'^[A-Z].*FET.*$',              # N-Channel FET
        ]
    }
    
    @classmethod
    def validate_value_format(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate component value format."""
        issues = []
        
        if not component.value:
            return issues
        
        # Detect component type
        comp_type = ComponentTypeDetector.detect_type(
            component.reference or "",
            component.value,
            component.footprint or ""
        )
        
        if comp_type in cls.VALUE_PATTERNS:
            value = component.value.strip()
            patterns = cls.VALUE_PATTERNS[comp_type]
            
            # Check if value matches expected patterns
            pattern_matched = any(re.match(pattern, value, re.IGNORECASE) for pattern in patterns)
            
            if not pattern_matched:
                # Suggest corrections based on common formats
                suggestions = cls._suggest_value_corrections(value, comp_type)
                
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.VALUE_FORMAT,
                    message=f"Non-standard value format for {comp_type.value}: {value}",
                    component_reference=component.reference,
                    field_name="value",
                    current_value=value,
                    suggested_values=suggestions,
                    metadata={"component_type": comp_type.value}
                ))
        
        return issues
    
    @classmethod
    def _suggest_value_corrections(cls, value: str, comp_type: ComponentType) -> List[str]:
        """Suggest value format corrections."""
        suggestions = []
        value_lower = value.lower()
        
        if comp_type == ComponentType.RESISTOR:
            # Common resistor value corrections
            if 'ohm' in value_lower:
                clean_value = re.sub(r'[^\d\.]', '', value)
                if clean_value:
                    if float(clean_value) >= 1000:
                        suggestions.append(f"{float(clean_value)/1000}K")
                    else:
                        suggestions.append(clean_value)
            elif 'k' not in value_lower and 'm' not in value_lower:
                # Suggest adding units
                clean_value = re.sub(r'[^\d\.]', '', value)
                if clean_value and float(clean_value) > 100:
                    suggestions.append(f"{clean_value}Ω")
        
        elif comp_type == ComponentType.CAPACITOR:
            # Common capacitor value corrections
            if 'farad' in value_lower:
                clean_value = re.sub(r'[^\d\.]', '', value)
                if clean_value:
                    if 'micro' in value_lower or 'μ' in value:
                        suggestions.append(f"{clean_value}μF")
                    elif 'nano' in value_lower:
                        suggestions.append(f"{clean_value}nF")
                    elif 'pico' in value_lower:
                        suggestions.append(f"{clean_value}pF")
            elif not any(unit in value_lower for unit in ['nf', 'uf', 'pf', 'μf']):
                clean_value = re.sub(r'[^\d\.]', '', value)
                if clean_value:
                    val = float(clean_value)
                    if val < 1000:
                        suggestions.append(f"{clean_value}pF")
                    elif val < 1000000:
                        suggestions.append(f"{clean_value}nF")
                    else:
                        suggestions.append(f"{val/1000000}μF")
        
        return suggestions[:3]  # Limit to 3 suggestions


class FootprintValidator:
    """Validates footprint assignments and library compliance."""
    
    def __init__(self):
        self.footprint_lib = FootprintLibrary()
        self.component_lib = get_component_library()
    
    def validate_footprint_existence(self, component: BOMComponent) -> List[ValidationIssue]:
        """Validate footprint exists in standard libraries."""
        issues = []
        
        if not component.footprint:
            return issues
        
        footprint = component.footprint.strip()
        
        # Try to normalize footprint name
        normalized = self.footprint_lib.normalize_footprint_name(footprint)
        
        if not normalized:
            # Footprint not found, suggest alternatives
            alternatives = self._find_similar_footprints(footprint)
            
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category=ValidationCategory.FOOTPRINT_MISMATCH,
                message=f"Footprint not found in standard libraries: {footprint}",
                component_reference=component.reference,
                field_name="footprint",
                current_value=footprint,
                suggested_values=alternatives,
                metadata={"search_performed": True}
            ))
        elif normalized != footprint:
            # Footprint found but name differs
            issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                category=ValidationCategory.FOOTPRINT_MISMATCH,
                message=f"Footprint name can be standardized",
                component_reference=component.reference,
                field_name="footprint",
                current_value=footprint,
                suggested_value=normalized
            ))
        
        return issues
    
    def validate_footprint_compatibility(self, component: BOMComponent) -> List[ValidationIssue]:
        """Validate footprint is compatible with component type."""
        issues = []
        
        if not component.footprint:
            return issues
        
        # Detect component type
        comp_type = ComponentTypeDetector.detect_type(
            component.reference or "",
            component.value or "",
            component.footprint
        )
        
        # Get appropriate footprints for this component type
        suitable_footprints = self.footprint_lib.get_footprints_by_type(comp_type)
        
        if suitable_footprints:
            # Check if current footprint is in the suitable list
            footprint_names = [fp.name for fp in suitable_footprints]
            normalized = self.footprint_lib.normalize_footprint_name(component.footprint)
            
            if normalized not in footprint_names:
                # Suggest better footprints
                suggestions = [fp.name for fp in suitable_footprints[:3]]
                
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.FOOTPRINT_MISMATCH,
                    message=f"Footprint may not be optimal for {comp_type.value}",
                    component_reference=component.reference,
                    field_name="footprint",
                    current_value=component.footprint,
                    suggested_values=suggestions,
                    metadata={"component_type": comp_type.value}
                ))
        
        return issues
    
    def _find_similar_footprints(self, footprint: str, limit: int = 3) -> List[str]:
        """Find similar footprints using fuzzy matching."""
        search_results = self.component_lib.search_footprints(footprint, limit=limit)
        return [fp.name for fp in search_results]


class ManufacturerValidator:
    """Validates manufacturer information and part numbers."""
    
    # Known manufacturer name variations
    MANUFACTURER_ALIASES = {
        "ti": "Texas Instruments",
        "texas instruments": "Texas Instruments",
        "microchip": "Microchip Technology",
        "atmel": "Microchip Technology",  # Atmel was acquired by Microchip
        "st": "STMicroelectronics",
        "stm": "STMicroelectronics",
        "nxp": "NXP Semiconductors",
        "philips": "NXP Semiconductors",  # Legacy
        "analog devices": "Analog Devices",
        "adi": "Analog Devices",
        "infineon": "Infineon Technologies",
        "vishay": "Vishay Intertechnology",
        "yageo": "Yageo Corporation",
        "murata": "Murata Manufacturing",
        "tdk": "TDK Corporation",
        "samsung": "Samsung Electro-Mechanics",
        "kemet": "KEMET Corporation",
        "avx": "AVX Corporation",
    }
    
    @classmethod
    def validate_manufacturer_info(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate manufacturer name and part number."""
        issues = []
        
        if component.manufacturer:
            manufacturer = component.manufacturer.strip().lower()
            
            # Check for known aliases and suggest standardization
            if manufacturer in cls.MANUFACTURER_ALIASES:
                standard_name = cls.MANUFACTURER_ALIASES[manufacturer]
                if component.manufacturer != standard_name:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.INFO,
                        category=ValidationCategory.MANUFACTURER_INFO,
                        message=f"Manufacturer name can be standardized",
                        component_reference=component.reference,
                        field_name="manufacturer",
                        current_value=component.manufacturer,
                        suggested_value=standard_name
                    ))
        
        # Validate part number format if present
        if component.part_number:
            part_number = component.part_number.strip()
            
            # Check for suspicious part numbers
            if len(part_number) < 3:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.MANUFACTURER_INFO,
                    message=f"Part number seems too short: {part_number}",
                    component_reference=component.reference,
                    field_name="part_number",
                    current_value=part_number
                ))
            
            # Check for placeholder values
            placeholder_patterns = [
                r'^part\d*$',
                r'^tbd$',
                r'^unknown$',
                r'^n/?a$',
                r'^xxx+$'
            ]
            
            for pattern in placeholder_patterns:
                if re.match(pattern, part_number.lower()):
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category=ValidationCategory.MANUFACTURER_INFO,
                        message=f"Part number appears to be a placeholder: {part_number}",
                        component_reference=component.reference,
                        field_name="part_number",
                        current_value=part_number
                    ))
                    break
        
        return issues


class ElectricalSpecValidator:
    """Validates electrical specifications and tolerances."""
    
    @classmethod
    def validate_electrical_specs(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate electrical specifications."""
        issues = []
        
        # Detect component type for spec validation
        comp_type = ComponentTypeDetector.detect_type(
            component.reference or "",
            component.value or "",
            component.footprint or ""
        )
        
        # Validate based on component type
        if comp_type == ComponentType.RESISTOR:
            issues.extend(cls._validate_resistor_specs(component))
        elif comp_type == ComponentType.CAPACITOR:
            issues.extend(cls._validate_capacitor_specs(component))
        elif comp_type == ComponentType.IC:
            issues.extend(cls._validate_ic_specs(component))
        
        return issues
    
    @classmethod
    def _validate_resistor_specs(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate resistor-specific specifications."""
        issues = []
        
        if not component.value:
            return issues
        
        # Check for standard resistor values
        standard_values = [
            "1.0", "1.1", "1.2", "1.3", "1.5", "1.6", "1.8", "2.0", "2.2", "2.4", "2.7", "3.0",
            "3.3", "3.6", "3.9", "4.3", "4.7", "5.1", "5.6", "6.2", "6.8", "7.5", "8.2", "9.1"
        ]
        
        # Extract numeric value
        value_match = re.search(r'(\d+\.?\d*)', component.value)
        if value_match:
            value_str = value_match.group(1)
            try:
                value_num = float(value_str)
                
                # Check if it's a standard E12/E24 value
                if value_num not in [float(v) for v in standard_values]:
                    # Find closest standard value
                    closest = min(standard_values, key=lambda x: abs(float(x) - value_num))
                    
                    if abs(float(closest) - value_num) > 0.1:  # Significant difference
                        issues.append(ValidationIssue(
                            severity=ValidationSeverity.INFO,
                            category=ValidationCategory.ELECTRICAL_SPECIFICATION,
                            message=f"Non-standard resistor value: {component.value}",
                            component_reference=component.reference,
                            field_name="value",
                            current_value=component.value,
                            suggested_value=f"{closest}K" if "K" in component.value.upper() else closest,
                            metadata={"standard_series": "E12/E24", "closest_standard": closest}
                        ))
            except ValueError:
                pass
        
        return issues
    
    @classmethod
    def _validate_capacitor_specs(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate capacitor-specific specifications."""
        issues = []
        
        # Check for voltage rating in description or additional fields
        if hasattr(component, 'description') and component.description:
            voltage_match = re.search(r'(\d+)\s*[Vv]', component.description)
            if not voltage_match:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    category=ValidationCategory.ELECTRICAL_SPECIFICATION,
                    message="Consider adding voltage rating to description",
                    component_reference=component.reference,
                    field_name="description",
                    current_value=component.description,
                    metadata={"recommendation": "Include voltage rating (e.g., '50V', '25V')"}
                ))
        
        return issues
    
    @classmethod
    def _validate_ic_specs(cls, component: BOMComponent) -> List[ValidationIssue]:
        """Validate IC-specific specifications."""
        issues = []
        
        # Check for package information in footprint
        if component.footprint:
            package_indicators = ["DIP", "SOIC", "QFP", "BGA", "LGA", "TQFP", "LQFP"]
            has_package_info = any(pkg in component.footprint.upper() for pkg in package_indicators)
            
            if not has_package_info:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.ELECTRICAL_SPECIFICATION,
                    message="IC footprint should specify package type",
                    component_reference=component.reference,
                    field_name="footprint",
                    current_value=component.footprint,
                    metadata={"expected_packages": package_indicators}
                ))
        
        return issues


class BOMValidator:
    """Main BOM validation service."""
    
    def __init__(self):
        self.footprint_validator = FootprintValidator()
        self.component_lib = get_component_library()
    
    async def validate_bom(self, components: List[BOMComponent], 
                          strict_mode: bool = False) -> BOMValidationReport:
        """Perform comprehensive BOM validation."""
        component_results = []
        all_issues = []
        
        # Global validations (cross-component checks)
        global_issues = self._perform_global_validations(components)
        all_issues.extend(global_issues)
        
        # Validate each component
        for component in components:
            result = await self._validate_single_component(component, strict_mode)
            component_results.append(result)
            all_issues.extend(result.issues)
        
        # Calculate statistics
        valid_components = sum(1 for r in component_results if r.is_valid)
        components_with_issues = sum(1 for r in component_results if r.issues)
        
        # Calculate overall score
        total_possible_score = len(components) * 100
        actual_score = sum(r.validation_score for r in component_results)
        overall_score = (actual_score / total_possible_score * 100) if total_possible_score > 0 else 0
        
        # Count issues by severity and category
        issues_by_severity = {severity: 0 for severity in ValidationSeverity}
        issues_by_category = {category: 0 for category in ValidationCategory}
        
        for issue in all_issues:
            issues_by_severity[issue.severity] += 1
            issues_by_category[issue.category] += 1
        
        # Generate recommendations
        recommendations = self._generate_recommendations(component_results, all_issues)
        
        # Calculate summary statistics
        summary_stats = self._calculate_summary_statistics(components, component_results)
        
        return BOMValidationReport(
            total_components=len(components),
            valid_components=valid_components,
            components_with_issues=components_with_issues,
            overall_score=round(overall_score, 2),
            issues_by_severity=issues_by_severity,
            issues_by_category=issues_by_category,
            component_results=component_results,
            summary_statistics=summary_stats,
            recommendations=recommendations
        )
    
    async def _validate_single_component(self, component: BOMComponent, 
                                       strict_mode: bool = False) -> ComponentValidationResult:
        """Validate a single component."""
        issues = []
        suggestions = []
        
        # Required fields validation
        issues.extend(RequiredFieldsValidator.validate_required_fields(component))
        
        # Reference validation
        issues.extend(ReferenceValidator.validate_reference_format(component))
        
        # Value validation
        issues.extend(ValueValidator.validate_value_format(component))
        
        # Footprint validation
        issues.extend(self.footprint_validator.validate_footprint_existence(component))
        issues.extend(self.footprint_validator.validate_footprint_compatibility(component))
        
        # Manufacturer validation
        issues.extend(ManufacturerValidator.validate_manufacturer_info(component))
        
        # Electrical specifications validation
        issues.extend(ElectricalSpecValidator.validate_electrical_specs(component))
        
        # Generate suggestions for corrections
        suggestions = self._generate_suggestions(component, issues)
        
        # Calculate validation score
        score = self._calculate_component_score(component, issues, strict_mode)
        
        # Determine if component is valid
        critical_errors = [i for i in issues if i.severity == ValidationSeverity.CRITICAL]
        errors = [i for i in issues if i.severity == ValidationSeverity.ERROR]
        
        is_valid = len(critical_errors) == 0 and (not strict_mode or len(errors) == 0)
        
        # Generate corrected component if suggestions exist
        corrected_component = self._apply_suggestions(component, suggestions)
        
        return ComponentValidationResult(
            component_reference=component.reference or "Unknown",
            is_valid=is_valid,
            issues=issues,
            suggestions=suggestions,
            corrected_component=corrected_component,
            validation_score=score
        )
    
    def _perform_global_validations(self, components: List[BOMComponent]) -> List[ValidationIssue]:
        """Perform validations that require multiple components."""
        issues = []
        
        # Check for duplicate references
        issues.extend(ReferenceValidator.check_duplicate_references(components))
        
        # Check for missing reference sequences
        issues.extend(self._check_reference_sequences(components))
        
        # Check for component type consistency
        issues.extend(self._check_component_type_consistency(components))
        
        return issues
    
    def _check_reference_sequences(self, components: List[BOMComponent]) -> List[ValidationIssue]:
        """Check for gaps in reference sequences."""
        issues = []
        
        # Group by reference prefix
        ref_groups = defaultdict(list)
        for comp in components:
            if comp.reference:
                prefix_match = re.match(r'^([A-Z]+)', comp.reference.upper())
                if prefix_match:
                    prefix = prefix_match.group(1)
                    number_match = re.search(r'(\d+)$', comp.reference)
                    if number_match:
                        number = int(number_match.group(1))
                        ref_groups[prefix].append(number)
        
        # Check for gaps in sequences
        for prefix, numbers in ref_groups.items():
            if len(numbers) > 1:
                numbers.sort()
                expected = list(range(min(numbers), max(numbers) + 1))
                missing = set(expected) - set(numbers)
                
                if missing and len(missing) < len(numbers) * 0.5:  # Only report if < 50% missing
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.INFO,
                        category=ValidationCategory.INVALID_FORMAT,
                        message=f"Missing reference designators in sequence: {prefix}{sorted(missing)}",
                        metadata={"prefix": prefix, "missing_numbers": sorted(missing)}
                    ))
        
        return issues
    
    def _check_component_type_consistency(self, components: List[BOMComponent]) -> List[ValidationIssue]:
        """Check for component type consistency across similar references."""
        issues = []
        
        # Group components by reference prefix
        prefix_groups = defaultdict(list)
        for comp in components:
            if comp.reference:
                prefix_match = re.match(r'^([A-Z]+)', comp.reference.upper())
                if prefix_match:
                    prefix = prefix_match.group(1)
                    prefix_groups[prefix].append(comp)
        
        # Check consistency within each group
        for prefix, group_components in prefix_groups.items():
            if len(group_components) > 1:
                # Get detected types for all components in group
                detected_types = []
                for comp in group_components:
                    comp_type = ComponentTypeDetector.detect_type(
                        comp.reference or "",
                        comp.value or "",
                        comp.footprint or ""
                    )
                    detected_types.append((comp, comp_type))
                
                # Check if all components have the same type
                types = [t for _, t in detected_types]
                if len(set(types)) > 1:
                    type_counts = Counter(types)
                    most_common_type = type_counts.most_common(1)[0][0]
                    
                    for comp, comp_type in detected_types:
                        if comp_type != most_common_type:
                            issues.append(ValidationIssue(
                                severity=ValidationSeverity.WARNING,
                                category=ValidationCategory.COMPONENT_TYPE_MISMATCH,
                                message=f"Component type inconsistent with other {prefix} components",
                                component_reference=comp.reference,
                                current_value=comp_type.value,
                                suggested_value=most_common_type.value,
                                metadata={"prefix_group": prefix}
                            ))
        
        return issues
    
    def _generate_suggestions(self, component: BOMComponent, 
                            issues: List[ValidationIssue]) -> List[ValidationSuggestion]:
        """Generate correction suggestions based on validation issues."""
        suggestions = []
        
        for issue in issues:
            if issue.suggested_value:
                suggestions.append(ValidationSuggestion(
                    field_name=issue.field_name,
                    current_value=issue.current_value or "",
                    suggested_value=issue.suggested_value,
                    confidence=0.8,
                    reason=issue.message
                ))
            elif issue.suggested_values:
                # Use the first suggestion with lower confidence
                suggestions.append(ValidationSuggestion(
                    field_name=issue.field_name,
                    current_value=issue.current_value or "",
                    suggested_value=issue.suggested_values[0],
                    confidence=0.6,
                    reason=issue.message,
                    metadata={"alternatives": issue.suggested_values[1:]}
                ))
        
        return suggestions
    
    def _apply_suggestions(self, component: BOMComponent, 
                         suggestions: List[ValidationSuggestion]) -> Optional[BOMComponent]:
        """Apply suggestions to create a corrected component."""
        if not suggestions:
            return None
        
        # Create a copy of the component
        corrected_data = asdict(component)
        
        # Apply high-confidence suggestions
        for suggestion in suggestions:
            if suggestion.confidence >= 0.7 and suggestion.field_name in corrected_data:
                corrected_data[suggestion.field_name] = suggestion.suggested_value
        
        try:
            return BOMComponent(**corrected_data)
        except Exception as e:
            logger.warning(f"Failed to create corrected component: {e}")
            return None
    
    def _calculate_component_score(self, component: BOMComponent, 
                                 issues: List[ValidationIssue], 
                                 strict_mode: bool = False) -> float:
        """Calculate validation score for a component (0-100)."""
        base_score = 100.0
        
        # Deduct points based on issue severity
        for issue in issues:
            if issue.severity == ValidationSeverity.CRITICAL:
                base_score -= 25
            elif issue.severity == ValidationSeverity.ERROR:
                base_score -= 15
            elif issue.severity == ValidationSeverity.WARNING:
                base_score -= 5
            elif issue.severity == ValidationSeverity.INFO:
                base_score -= 1
        
        # Bonus points for having recommended fields
        if component.manufacturer:
            base_score += 2
        if component.part_number:
            base_score += 2
        if component.description:
            base_score += 1
        if hasattr(component, 'datasheet') and component.datasheet:
            base_score += 1
        
        return max(0.0, min(100.0, base_score))
    
    def _generate_recommendations(self, component_results: List[ComponentValidationResult],
                                all_issues: List[ValidationIssue]) -> List[str]:
        """Generate overall recommendations for BOM improvement."""
        recommendations = []
        
        # Count issues by category
        category_counts = Counter(issue.category for issue in all_issues)
        
        # Generate recommendations based on most common issues
        if category_counts[ValidationCategory.MISSING_FIELD] > 0:
            recommendations.append(
                "Consider adding missing manufacturer and part number information for better component sourcing."
            )
        
        if category_counts[ValidationCategory.FOOTPRINT_MISMATCH] > 0:
            recommendations.append(
                "Review footprint assignments to ensure compatibility with component types and standard libraries."
            )
        
        if category_counts[ValidationCategory.DUPLICATE_REFERENCE] > 0:
            recommendations.append(
                "Resolve duplicate reference designators to avoid assembly conflicts."
            )
        
        if category_counts[ValidationCategory.VALUE_FORMAT] > 0:
            recommendations.append(
                "Standardize component value formats for consistency and manufacturing clarity."
            )
        
        # Check for low overall scores
        low_score_components = [r for r in component_results if r.validation_score < 70]
        if len(low_score_components) > len(component_results) * 0.2:  # More than 20% low scores
            recommendations.append(
                "Consider reviewing components with low validation scores for critical issues."
            )
        
        return recommendations[:5]  # Limit to top 5 recommendations
    
    def _calculate_summary_statistics(self, components: List[BOMComponent],
                                    results: List[ComponentValidationResult]) -> Dict[str, Any]:
        """Calculate summary statistics for the BOM."""
        stats = {
            "component_types": {},
            "footprint_families": {},
            "manufacturers": {},
            "missing_fields_count": {
                "manufacturer": 0,
                "part_number": 0,
                "description": 0,
                "datasheet": 0
            },
            "average_score": 0.0,
            "score_distribution": {
                "excellent": 0,  # 90-100
                "good": 0,       # 70-89
                "fair": 0,       # 50-69
                "poor": 0        # 0-49
            }
        }
        
        # Count component types
        for comp in components:
            comp_type = ComponentTypeDetector.detect_type(
                comp.reference or "", comp.value or "", comp.footprint or ""
            )
            stats["component_types"][comp_type.value] = (
                stats["component_types"].get(comp_type.value, 0) + 1
            )
        
        # Count footprint families
        for comp in components:
            if comp.footprint:
                family = comp.footprint.split('_')[0] if '_' in comp.footprint else comp.footprint
                stats["footprint_families"][family] = (
                    stats["footprint_families"].get(family, 0) + 1
                )
        
        # Count manufacturers
        for comp in components:
            if comp.manufacturer:
                stats["manufacturers"][comp.manufacturer] = (
                    stats["manufacturers"].get(comp.manufacturer, 0) + 1
                )
        
        # Count missing fields
        for comp in components:
            if not comp.manufacturer:
                stats["missing_fields_count"]["manufacturer"] += 1
            if not comp.part_number:
                stats["missing_fields_count"]["part_number"] += 1
            if not comp.description:
                stats["missing_fields_count"]["description"] += 1
            if not hasattr(comp, 'datasheet') or not comp.datasheet:
                stats["missing_fields_count"]["datasheet"] += 1
        
        # Calculate score statistics
        scores = [r.validation_score for r in results]
        if scores:
            stats["average_score"] = round(sum(scores) / len(scores), 2)
            
            for score in scores:
                if score >= 90:
                    stats["score_distribution"]["excellent"] += 1
                elif score >= 70:
                    stats["score_distribution"]["good"] += 1
                elif score >= 50:
                    stats["score_distribution"]["fair"] += 1
                else:
                    stats["score_distribution"]["poor"] += 1
        
        return stats


# Global validator instance
_bom_validator: Optional[BOMValidator] = None


def get_bom_validator() -> BOMValidator:
    """Get the global BOM validator instance."""
    global _bom_validator
    if _bom_validator is None:
        _bom_validator = BOMValidator()
    return _bom_validator