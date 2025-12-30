"""
Data Repair Service - Comprehensive BOM Data Recovery and Normalization

This service provides automatic data repair, normalization, and fallback mechanisms
to ensure Connection Wizard can function with any quality of input data.
"""

import re
import logging
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class RepairSeverity(Enum):
    """Severity levels for data repair operations."""
    MINOR = "minor"           # Simple cleaning, no data loss
    MODERATE = "moderate"     # Value inference, minimal assumptions
    MAJOR = "major"          # Significant data reconstruction
    CRITICAL = "critical"    # Last resort fallbacks

@dataclass
class RepairAction:
    """Individual repair action applied to data."""
    component_ref: str
    field: str
    action: str
    original_value: Any
    repaired_value: Any
    severity: RepairSeverity
    confidence: float
    suggestion: str

@dataclass
class RepairResult:
    """Result of data repair operation."""
    success: bool
    repaired_data: List[Dict[str, Any]]
    actions_applied: List[RepairAction]
    warnings: List[str]
    quality_score: float
    fallback_level: str
    diagnostic_info: Dict[str, Any]

class DataRepairService:
    """Comprehensive data repair and normalization service."""
    
    # Character cleaning mappings
    CHARACTER_REPLACEMENTS = {
        'μ': 'u', 'µ': 'u', '°': 'deg', '±': '+/-', '→': 'to', '←': 'from',
        'Ω': 'R', 'Ω': 'R', '℃': 'C', '℉': 'F', '∞': 'inf',
        '\u2126': 'R',  # Unicode Omega
        '\u00b5': 'u',  # Unicode micro
        '\u00b0': 'deg', # Unicode degree
    }
    
    # Common problematic values
    INVALID_VALUES = {
        'unknown', 'generic', 'n/a', 'na', 'null', 'none', 'undefined',
        'tbd', 'tba', 'pending', 'missing', 'empty', '', ' ', '?', '-',
        'xxx', 'yyy', 'zzz', 'temp', 'placeholder', 'dummy'
    }
    
    # Component type inference from reference designators
    REFERENCE_TYPE_MAP = {
        'R': 'resistor', 'C': 'capacitor', 'L': 'inductor', 'D': 'diode', 
        'LED': 'led', 'U': 'ic', 'IC': 'ic', 'Q': 'transistor', 'T': 'transistor',
        'J': 'connector', 'P': 'connector', 'SW': 'switch', 'S': 'switch',
        'X': 'crystal', 'Y': 'crystal', 'F': 'fuse', 'FB': 'ferrite_bead',
        'BT': 'battery', 'BAT': 'battery', 'TP': 'test_point', 'H': 'heatsink',
        'M': 'motor', 'LS': 'speaker', 'MIC': 'microphone', 'ANT': 'antenna'
    }
    
    # Default footprints by component type
    DEFAULT_FOOTPRINTS = {
        'resistor': 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal',
        'capacitor': 'C_Disc_D3.0mm_W1.6mm_P2.50mm',
        'inductor': 'L_Axial_L5.3mm_D2.2mm_P7.62mm_Horizontal',
        'diode': 'D_DO-35_SOD27_P7.62mm_Horizontal',
        'led': 'LED_D3.0mm',
        'ic': 'DIP-8_W7.62mm',
        'transistor': 'TO-92_Inline',
        'connector': 'PinHeader_1x02_P2.54mm_Vertical',
        'switch': 'SW_PUSH_6mm',
        'crystal': 'Crystal_HC18-U_Vertical',
        'fuse': 'Fuse_BelFuse_0ZRE0005FF_L8.3mm_W3.8mm',
        'ferrite_bead': 'L_Axial_L5.3mm_D2.2mm_P7.62mm_Horizontal',
        'battery': 'BatteryHolder_Keystone_1058_1x2032',
        'test_point': 'TestPoint_Pad_D2.0mm',
        'heatsink': 'Heatsink',
        'motor': 'Motor',
        'speaker': 'Speaker',
        'microphone': 'Microphone',
        'antenna': 'Antenna'
    }
    
    # Value patterns for extraction
    VALUE_PATTERNS = {
        'resistor': [
            r'(\d+(?:\.\d+)?)\s*[kKmM]?[Ω\u03a9R]?',
            r'(\d+[kKmM])\s*[Ω\u03a9R]?',
            r'(\d+(?:\.\d+)?)\s*ohm',
        ],
        'capacitor': [
            r'(\d+(?:\.\d+)?)\s*[μumMnpP]?F',
            r'(\d+(?:\.\d+)?)\s*μF',
            r'(\d+(?:\.\d+)?)\s*farad',
        ],
        'inductor': [
            r'(\d+(?:\.\d+)?)\s*[μumMnH]?H',
            r'(\d+(?:\.\d+)?)\s*henry',
        ],
        'ic': [
            r'([A-Z]\w*\d+\w*)',  # IC part numbers
            r'(AT\w+)', r'(PIC\w+)', r'(STM\w+)', r'(LM\d+)',
        ],
        'led': [
            r'(LED)', r'(\w+\s*LED)', r'(Red|Green|Blue|Yellow|White)\s*LED',
        ],
        'crystal': [
            r'(\d+(?:\.\d+)?)\s*[MkK]?Hz',
            r'(\d+(?:\.\d+)?)\s*MHz',
        ]
    }
    
    def __init__(self):
        self.repair_actions = []
        self.warnings = []
        
    def repair_bom_data(
        self, 
        raw_data: List[Dict[str, Any]], 
        target_quality: float = 0.8,
        allow_major_repairs: bool = True
    ) -> RepairResult:
        """
        Comprehensive BOM data repair with multiple fallback levels.
        
        Args:
            raw_data: Raw BOM component data
            target_quality: Target quality score (0.0-1.0)
            allow_major_repairs: Whether to allow major data reconstruction
            
        Returns:
            RepairResult with repaired data and diagnostic information
        """
        logger.info(f"Starting data repair for {len(raw_data)} components")
        
        self.repair_actions = []
        self.warnings = []
        
        if not raw_data:
            return self._create_emergency_fallback()
        
        # Progressive repair strategy
        repair_levels = [
            ("minimal", self._apply_minimal_repairs),
            ("standard", self._apply_standard_repairs),
            ("aggressive", self._apply_aggressive_repairs),
        ]
        
        if allow_major_repairs:
            repair_levels.append(("emergency", self._apply_emergency_repairs))
        
        repaired_data = raw_data.copy()
        current_quality = 0.0
        fallback_level = "none"
        
        # Try each repair level until target quality is reached
        for level_name, repair_function in repair_levels:
            try:
                repaired_data = repair_function(repaired_data)
                current_quality = self._calculate_quality_score(repaired_data)
                fallback_level = level_name
                
                logger.info(f"After {level_name} repairs: quality = {current_quality:.2f}")
                
                if current_quality >= target_quality:
                    break
                    
            except Exception as e:
                logger.warning(f"Repair level {level_name} failed: {e}")
                self.warnings.append(f"Repair level {level_name} failed: {str(e)}")
        
        # Final validation and diagnostics
        diagnostic_info = self._generate_diagnostics(raw_data, repaired_data)
        
        return RepairResult(
            success=current_quality > 0.3,  # Minimum viable quality
            repaired_data=repaired_data,
            actions_applied=self.repair_actions,
            warnings=self.warnings,
            quality_score=current_quality,
            fallback_level=fallback_level,
            diagnostic_info=diagnostic_info
        )
    
    def _apply_minimal_repairs(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply minimal repairs: character cleaning and null handling."""
        repaired = []
        
        for i, component in enumerate(data):
            try:
                repaired_comp = self._ensure_basic_structure(component, i)
                repaired_comp = self._clean_special_characters(repaired_comp)
                repaired_comp = self._handle_null_values(repaired_comp)
                repaired.append(repaired_comp)
            except Exception as e:
                logger.warning(f"Failed minimal repair for component {i}: {e}")
                repaired.append(self._create_fallback_component(component, i))
        
        return repaired
    
    def _apply_standard_repairs(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply standard repairs: value extraction and type inference."""
        repaired = []
        
        for component in data:
            try:
                repaired_comp = component.copy()
                repaired_comp = self._infer_component_type(repaired_comp)
                repaired_comp = self._extract_values_from_descriptions(repaired_comp)
                repaired_comp = self._add_default_footprints(repaired_comp)
                repaired_comp = self._normalize_field_names(repaired_comp)
                repaired.append(repaired_comp)
            except Exception as e:
                logger.warning(f"Failed standard repair for {component.get('reference', 'unknown')}: {e}")
                repaired.append(component)
        
        return repaired
    
    def _apply_aggressive_repairs(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply aggressive repairs: value inference and reconstruction."""
        repaired = []
        
        for component in data:
            try:
                repaired_comp = component.copy()
                repaired_comp = self._reconstruct_missing_values(repaired_comp)
                repaired_comp = self._infer_missing_descriptions(repaired_comp)
                repaired_comp = self._validate_and_fix_references(repaired_comp)
                repaired_comp = self._ensure_required_fields(repaired_comp)
                repaired.append(repaired_comp)
            except Exception as e:
                logger.warning(f"Failed aggressive repair for {component.get('reference', 'unknown')}: {e}")
                repaired.append(component)
        
        return repaired
    
    def _apply_emergency_repairs(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply emergency repairs: create minimal viable components."""
        repaired = []
        
        for i, component in enumerate(data):
            try:
                # Create minimal viable component
                emergency_comp = self._create_minimal_viable_component(component, i)
                repaired.append(emergency_comp)
                
                self.repair_actions.append(RepairAction(
                    component_ref=emergency_comp['reference'],
                    field="entire_component",
                    action="emergency_reconstruction",
                    original_value=component,
                    repaired_value=emergency_comp,
                    severity=RepairSeverity.CRITICAL,
                    confidence=0.3,
                    suggestion="Component was completely reconstructed due to poor data quality"
                ))
                
            except Exception as e:
                logger.error(f"Emergency repair failed for component {i}: {e}")
                # Last resort: create completely synthetic component
                fallback_comp = {
                    'reference': f'COMP_{i+1}',
                    'value': 'Unknown',
                    'description': f'Fallback component {i+1}',
                    'type': 'unknown',
                    'footprint': 'Unknown',
                    'category': 'unknown'
                }
                repaired.append(fallback_comp)
        
        return repaired
    
    def _ensure_basic_structure(self, component: Dict[str, Any], index: int) -> Dict[str, Any]:
        """Ensure component has basic required structure."""
        # Handle non-dict input
        if not isinstance(component, dict):
            component = {'raw_data': str(component)}
        
        # Ensure reference exists
        if 'reference' not in component and 'Reference' not in component:
            ref = f'COMP_{index+1}'
            component['reference'] = ref
            self._add_repair_action(ref, 'reference', 'generated_reference', None, ref, RepairSeverity.MODERATE)
        
        # Normalize reference field
        if 'Reference' in component and 'reference' not in component:
            component['reference'] = component['Reference']
        
        return component
    
    def _clean_special_characters(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Clean special characters from all string fields."""
        cleaned = {}
        
        for key, value in component.items():
            if isinstance(value, str):
                original_value = value
                cleaned_value = value
                
                # Apply character replacements
                for old_char, new_char in self.CHARACTER_REPLACEMENTS.items():
                    cleaned_value = cleaned_value.replace(old_char, new_char)
                
                cleaned[key] = cleaned_value
                
                if cleaned_value != original_value:
                    self._add_repair_action(
                        component.get('reference', 'unknown'),
                        key,
                        'character_cleaning',
                        original_value,
                        cleaned_value,
                        RepairSeverity.MINOR
                    )
            else:
                cleaned[key] = value
        
        return cleaned
    
    def _handle_null_values(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Handle null, undefined, and empty values."""
        handled = {}
        
        for key, value in component.items():
            original_value = value
            
            # Handle None values
            if value is None:
                handled[key] = ''
                self._add_repair_action(
                    component.get('reference', 'unknown'),
                    key,
                    'null_to_empty',
                    original_value,
                    '',
                    RepairSeverity.MINOR
                )
            
            # Handle invalid string values
            elif isinstance(value, str) and value.lower().strip() in self.INVALID_VALUES:
                handled[key] = ''
                self._add_repair_action(
                    component.get('reference', 'unknown'),
                    key,
                    'invalid_value_cleanup',
                    original_value,
                    '',
                    RepairSeverity.MINOR
                )
            else:
                handled[key] = value
        
        return handled
    
    def _infer_component_type(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Infer component type from reference designator."""
        reference = component.get('reference', '').upper()
        
        if not reference:
            return component
        
        # Extract prefix letters
        match = re.match(r'^([A-Z]+)', reference)
        if not match:
            return component
        
        prefix = match.group(1)
        inferred_type = self.REFERENCE_TYPE_MAP.get(prefix)
        
        if inferred_type and not component.get('type'):
            component['type'] = inferred_type
            component['category'] = inferred_type
            
            self._add_repair_action(
                reference,
                'type',
                'type_inference',
                None,
                inferred_type,
                RepairSeverity.MODERATE
            )
        
        return component
    
    def _extract_values_from_descriptions(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Extract component values from descriptions when main value is invalid."""
        current_value = component.get('value', '').strip()
        description = component.get('description', '').strip()
        type_field = component.get('type', '').strip()
        component_type = component.get('category', component.get('type', '')).strip()
        
        # Skip if value looks valid
        if current_value and current_value.lower() not in self.INVALID_VALUES:
            return component
        
        # Try to extract value based on component type
        if component_type in self.VALUE_PATTERNS:
            patterns = self.VALUE_PATTERNS[component_type]
            
            # Search in description first
            for pattern in patterns:
                for text in [description, type_field]:
                    if text:
                        match = re.search(pattern, text, re.IGNORECASE)
                        if match:
                            extracted_value = match.group(1)
                            component['value'] = extracted_value
                            
                            self._add_repair_action(
                                component.get('reference', 'unknown'),
                                'value',
                                'value_extraction',
                                current_value,
                                extracted_value,
                                RepairSeverity.MODERATE
                            )
                            return component
        
        return component
    
    def _add_default_footprints(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Add default footprints based on component type."""
        current_footprint = component.get('footprint', '').strip()
        component_type = component.get('type', '').strip()
        
        if not current_footprint and component_type in self.DEFAULT_FOOTPRINTS:
            default_footprint = self.DEFAULT_FOOTPRINTS[component_type]
            component['footprint'] = default_footprint
            
            self._add_repair_action(
                component.get('reference', 'unknown'),
                'footprint',
                'default_footprint',
                current_footprint,
                default_footprint,
                RepairSeverity.MODERATE
            )
        
        return component
    
    def _normalize_field_names(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize field names to standard format."""
        field_mapping = {
            'Reference': 'reference',
            'Value': 'value',
            'Description': 'description',
            'Type': 'type',
            'Footprint': 'footprint',
            'Manufacturer': 'manufacturer',
            'Part_Number': 'part_number',
            'part_num': 'part_number',
            'mfr': 'manufacturer',
            'desc': 'description',
            'val': 'value',
            'ref': 'reference'
        }
        
        normalized = {}
        for key, value in component.items():
            normalized_key = field_mapping.get(key, key.lower())
            normalized[normalized_key] = value
        
        return normalized
    
    def _reconstruct_missing_values(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Reconstruct missing values using intelligent inference."""
        reference = component.get('reference', '')
        component_type = component.get('type', '')
        
        # Generate missing value based on type and reference
        if not component.get('value') or component.get('value', '').strip() == '':
            if component_type == 'resistor':
                component['value'] = '1K'
            elif component_type == 'capacitor':
                if 'C1' in reference or 'decoupling' in component.get('description', '').lower():
                    component['value'] = '100nF'
                else:
                    component['value'] = '10uF'
            elif component_type == 'led':
                component['value'] = 'LED'
            elif component_type == 'ic':
                component['value'] = 'IC'
            else:
                component['value'] = component_type.title() if component_type else 'Component'
            
            self._add_repair_action(
                reference,
                'value',
                'value_reconstruction',
                '',
                component['value'],
                RepairSeverity.MAJOR
            )
        
        return component
    
    def _infer_missing_descriptions(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Generate meaningful descriptions for components."""
        if component.get('description', '').strip():
            return component
        
        reference = component.get('reference', '')
        value = component.get('value', '')
        component_type = component.get('type', '')
        
        # Generate description based on available information
        if component_type == 'resistor':
            description = f"Resistor {value}"
        elif component_type == 'capacitor':
            description = f"Capacitor {value}"
        elif component_type == 'led':
            description = f"LED indicator"
        elif component_type == 'ic':
            description = f"Integrated circuit {value}"
        elif component_type == 'connector':
            description = f"Connector {value}"
        else:
            description = f"{component_type.title()} component" if component_type else "Electronic component"
        
        component['description'] = description
        
        self._add_repair_action(
            reference,
            'description',
            'description_generation',
            '',
            description,
            RepairSeverity.MAJOR
        )
        
        return component
    
    def _validate_and_fix_references(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and fix component references."""
        reference = component.get('reference', '').strip()
        
        if not reference:
            reference = 'COMP_1'
            component['reference'] = reference
            
            self._add_repair_action(
                reference,
                'reference',
                'reference_generation',
                '',
                reference,
                RepairSeverity.MAJOR
            )
        
        # Ensure reference follows proper format
        elif not re.match(r'^[A-Z]+\d+', reference.upper()):
            # Try to fix common reference format issues
            if re.match(r'^\d+', reference):
                reference = 'U' + reference  # Add prefix for numbers
            elif re.match(r'^[A-Z]+$', reference):
                reference = reference + '1'  # Add number for letters only
            else:
                reference = 'COMP_1'  # Last resort
            
            component['reference'] = reference.upper()
            
            self._add_repair_action(
                reference,
                'reference',
                'reference_formatting',
                component.get('reference', ''),
                reference,
                RepairSeverity.MODERATE
            )
        
        return component
    
    def _ensure_required_fields(self, component: Dict[str, Any]) -> Dict[str, Any]:
        """Ensure all required fields are present."""
        required_fields = {
            'reference': 'COMP_1',
            'value': 'Unknown',
            'description': 'Electronic component',
            'type': 'unknown',
            'footprint': 'Unknown',
            'category': 'unknown'
        }
        
        for field, default_value in required_fields.items():
            if field not in component or not component[field]:
                component[field] = default_value
                
                self._add_repair_action(
                    component.get('reference', 'unknown'),
                    field,
                    'required_field_addition',
                    None,
                    default_value,
                    RepairSeverity.MAJOR
                )
        
        return component
    
    def _create_minimal_viable_component(self, original: Dict[str, Any], index: int) -> Dict[str, Any]:
        """Create minimal viable component from any input."""
        # Extract any usable information
        reference = self._extract_reference(original, index)
        value = self._extract_value(original)
        description = self._extract_description(original, reference)
        component_type = self._infer_type_from_reference(reference)
        
        return {
            'reference': reference,
            'value': value,
            'description': description,
            'type': component_type,
            'footprint': self.DEFAULT_FOOTPRINTS.get(component_type, 'Unknown'),
            'category': component_type,
            'manufacturer': '',
            'part_number': '',
            'confidence': 0.3,
            'repair_level': 'emergency'
        }
    
    def _extract_reference(self, component: Any, index: int) -> str:
        """Extract or generate component reference."""
        if isinstance(component, dict):
            for key in ['reference', 'Reference', 'ref', 'Ref']:
                if key in component and component[key]:
                    return str(component[key]).strip().upper()
        
        # Generate reference
        return f'COMP_{index+1}'
    
    def _extract_value(self, component: Any) -> str:
        """Extract component value or provide fallback."""
        if isinstance(component, dict):
            for key in ['value', 'Value', 'val', 'Val']:
                if key in component and component[key]:
                    value = str(component[key]).strip()
                    if value.lower() not in self.INVALID_VALUES:
                        return value
        
        return 'Unknown'
    
    def _extract_description(self, component: Any, reference: str) -> str:
        """Extract or generate component description."""
        if isinstance(component, dict):
            for key in ['description', 'Description', 'desc', 'Desc']:
                if key in component and component[key]:
                    desc = str(component[key]).strip()
                    if desc and desc.lower() not in self.INVALID_VALUES:
                        return desc
        
        return f"Component {reference}"
    
    def _infer_type_from_reference(self, reference: str) -> str:
        """Infer component type from reference."""
        match = re.match(r'^([A-Z]+)', reference.upper())
        if match:
            prefix = match.group(1)
            return self.REFERENCE_TYPE_MAP.get(prefix, 'unknown')
        return 'unknown'
    
    def _create_emergency_fallback(self) -> RepairResult:
        """Create emergency fallback when no data provided."""
        fallback_data = [{
            'reference': 'COMP_1',
            'value': 'Unknown',
            'description': 'Fallback component',
            'type': 'unknown',
            'footprint': 'Unknown',
            'category': 'unknown'
        }]
        
        return RepairResult(
            success=True,
            repaired_data=fallback_data,
            actions_applied=[],
            warnings=['No input data provided, created emergency fallback'],
            quality_score=0.1,
            fallback_level='emergency',
            diagnostic_info={'original_count': 0, 'repaired_count': 1}
        )
    
    def _create_fallback_component(self, original: Any, index: int) -> Dict[str, Any]:
        """Create fallback component when repair fails."""
        return {
            'reference': f'COMP_{index+1}',
            'value': str(original) if original else 'Unknown',
            'description': 'Fallback component due to repair failure',
            'type': 'unknown',
            'footprint': 'Unknown',
            'category': 'unknown',
            'repair_failed': True
        }
    
    def _calculate_quality_score(self, data: List[Dict[str, Any]]) -> float:
        """Calculate data quality score (0.0 - 1.0)."""
        if not data:
            return 0.0
        
        total_score = 0.0
        required_fields = ['reference', 'value', 'description', 'type', 'footprint']
        
        for component in data:
            component_score = 0.0
            for field in required_fields:
                value = component.get(field, '')
                if value and str(value).strip() and str(value).lower() not in self.INVALID_VALUES:
                    component_score += 1.0
            
            # Bonus for additional fields
            if component.get('manufacturer'):
                component_score += 0.1
            if component.get('part_number'):
                component_score += 0.1
            
            total_score += component_score / len(required_fields)
        
        return min(total_score / len(data), 1.0)
    
    def _generate_diagnostics(self, original: List[Dict[str, Any]], repaired: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate diagnostic information about the repair process."""
        return {
            'original_count': len(original),
            'repaired_count': len(repaired),
            'repairs_applied': len(self.repair_actions),
            'warnings_generated': len(self.warnings),
            'repair_breakdown': self._get_repair_breakdown(),
            'field_completion': self._get_field_completion(repaired),
            'component_health': self._get_component_health(repaired)
        }
    
    def _get_repair_breakdown(self) -> Dict[str, int]:
        """Get breakdown of repairs by severity."""
        breakdown = {severity.value: 0 for severity in RepairSeverity}
        for action in self.repair_actions:
            breakdown[action.severity.value] += 1
        return breakdown
    
    def _get_field_completion(self, data: List[Dict[str, Any]]) -> Dict[str, float]:
        """Get field completion statistics."""
        fields = ['reference', 'value', 'description', 'type', 'footprint']
        completion = {}
        
        for field in fields:
            valid_count = sum(1 for comp in data if comp.get(field) and str(comp[field]).strip())
            completion[field] = valid_count / len(data) if data else 0.0
        
        return completion
    
    def _get_component_health(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Get health status for each component."""
        health = []
        required_fields = ['reference', 'value', 'description', 'type', 'footprint']
        
        for component in data:
            valid_fields = sum(1 for field in required_fields if component.get(field) and str(component[field]).strip())
            health_score = valid_fields / len(required_fields)
            
            health.append({
                'reference': component.get('reference', 'unknown'),
                'health_score': health_score,
                'status': 'healthy' if health_score >= 0.8 else 'degraded' if health_score >= 0.5 else 'critical',
                'missing_fields': [field for field in required_fields if not component.get(field)]
            })
        
        return health
    
    def _add_repair_action(self, ref: str, field: str, action: str, old_val: Any, new_val: Any, severity: RepairSeverity, confidence: float = 0.8):
        """Add repair action to tracking list."""
        self.repair_actions.append(RepairAction(
            component_ref=ref,
            field=field,
            action=action,
            original_value=old_val,
            repaired_value=new_val,
            severity=severity,
            confidence=confidence,
            suggestion=f"Applied {action} to {field}"
        ))