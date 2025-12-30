"""
BOM to Wizard Data Adapter

This module provides data transformation and adaptation between BOM parser output
and Connection Wizard input requirements. It handles:
- Field mapping and normalization
- Data type conversion
- Missing field population
- Structure adaptation
- Quality improvement suggestions
"""

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import logging
import re

logger = logging.getLogger(__name__)

@dataclass
class AdaptationResult:
    """Result of data adaptation process."""
    adapted_data: List[Dict[str, Any]]
    adaptations_made: List[str]
    warnings: List[str]
    quality_score: float
    component_count: int
    field_completion: Dict[str, int]

class BOMWizardAdapter:
    """Adapter for converting BOM parser output to wizard-compatible format."""
    
    # Field mapping from common BOM formats to wizard format
    FIELD_MAPPINGS = {
        # Reference designator variations
        'designator': 'reference',
        'ref': 'reference',
        'refdes': 'reference',
        'component': 'reference',
        'part': 'reference',
        
        # Value variations
        'val': 'value',
        'component_value': 'value',
        'part_value': 'value',
        'rating': 'value',
        
        # Description variations
        'desc': 'description',
        'name': 'description',
        'part_name': 'description',
        'component_name': 'description',
        'comment': 'description',
        
        # Footprint variations
        'package': 'footprint',
        'pkg': 'footprint',
        'footprint_name': 'footprint',
        'case': 'footprint',
        
        # Manufacturer variations
        'mfg': 'manufacturer',
        'mfr': 'manufacturer',
        'vendor': 'manufacturer',
        
        # Part number variations
        'pn': 'part_number',
        'mpn': 'part_number',
        'mfg_pn': 'part_number',
        'mfr_pn': 'part_number',
        'part_no': 'part_number',
        
        # Type variations
        'component_type': 'type',
        'part_type': 'type',
        'kind': 'type',
        'category': 'type'
    }
    
    # Component type inference from reference designators
    REFERENCE_TYPE_MAPPING = {
        'R': 'resistor',
        'C': 'capacitor',
        'L': 'inductor',
        'D': 'diode',
        'LED': 'led',
        'U': 'ic',
        'IC': 'ic',
        'Q': 'transistor',
        'T': 'transistor',
        'J': 'connector',
        'P': 'connector',
        'SW': 'switch',
        'S': 'switch',
        'X': 'crystal',
        'Y': 'crystal',
        'F': 'fuse',
        'BT': 'battery',
        'BAT': 'battery'
    }
    
    # Value-based type inference patterns
    VALUE_TYPE_PATTERNS = {
        r'^\d+(\.\d+)?[kK]?\s*[Ωω]?$': 'resistor',
        r'^\d+(\.\d+)?[muμnpf]*F$': 'capacitor',
        r'^\d+(\.\d+)?[muμnp]*H$': 'inductor',
        r'LED|led': 'led',
        r'ATtiny|ATmega|PIC|STM32': 'microcontroller',
        r'LM\d+|TL\d+|NE\d+': 'ic',
        r'MHz|KHz|crystal': 'crystal'
    }
    
    # Common footprint mappings
    FOOTPRINT_STANDARDIZATION = {
        '0603': 'R_0603_1608Metric',
        '0805': 'R_0805_2012Metric',
        '1206': 'R_1206_3216Metric',
        'DIP8': 'DIP-8_W7.62mm',
        'DIP14': 'DIP-14_W7.62mm',
        'DIP16': 'DIP-16_W7.62mm',
        'SOIC8': 'SOIC-8_3.9x4.9mm_P1.27mm',
        'SOIC14': 'SOIC-14_3.9x8.7mm_P1.27mm',
        'TO220': 'TO-220-3_Vertical',
        'TO92': 'TO-92_Inline'
    }
    
    def __init__(self):
        self.adaptations_made = []
        self.warnings = []
    
    def adapt_bom_data(self, bom_data: List[Dict[str, Any]]) -> AdaptationResult:
        """
        Adapt BOM parser output to wizard-compatible format.
        
        Args:
            bom_data: Raw BOM data from parser
            
        Returns:
            AdaptationResult with adapted data and metadata
        """
        logger.info(f"Starting BOM data adaptation for {len(bom_data)} components")
        
        self.adaptations_made = []
        self.warnings = []
        
        if not bom_data:
            logger.warning("Empty BOM data provided")
            return AdaptationResult(
                adapted_data=[],
                adaptations_made=[],
                warnings=["No components to adapt"],
                quality_score=0.0,
                component_count=0,
                field_completion={}
            )
        
        adapted_components = []
        
        for i, component in enumerate(bom_data):
            try:
                adapted_component = self._adapt_component(component, i)
                adapted_components.append(adapted_component)
            except Exception as e:
                logger.error(f"Failed to adapt component {i}: {e}")
                self.warnings.append(f"Component {i}: Adaptation failed - {str(e)}")
                # Add basic component to prevent total failure
                adapted_components.append(self._create_fallback_component(component, i))
        
        # Calculate quality metrics
        quality_score = self._calculate_quality_score(adapted_components)
        field_completion = self._calculate_field_completion(adapted_components)
        
        result = AdaptationResult(
            adapted_data=adapted_components,
            adaptations_made=self.adaptations_made,
            warnings=self.warnings,
            quality_score=quality_score,
            component_count=len(adapted_components),
            field_completion=field_completion
        )
        
        logger.info(f"Adaptation complete: {len(adapted_components)} components, quality score: {quality_score:.2f}")
        return result
    
    def _adapt_component(self, component: Dict[str, Any], index: int) -> Dict[str, Any]:
        """Adapt individual component to wizard format."""
        if not isinstance(component, dict):
            self.warnings.append(f"Component {index}: Not a dictionary, converting")
            component = {'reference': f'COMP_{index+1}', 'value': str(component)}
        
        adapted = {}
        
        # Step 1: Map known fields
        for original_field, value in component.items():
            if value is None or value == "":
                continue
                
            # Convert field name to lowercase for mapping
            field_lower = original_field.lower().strip()
            
            # Direct mapping
            if field_lower in self.FIELD_MAPPINGS:
                wizard_field = self.FIELD_MAPPINGS[field_lower]
                adapted[wizard_field] = self._clean_field_value(value)
                if original_field != wizard_field:
                    self.adaptations_made.append(f"Component {index}: Mapped '{original_field}' to '{wizard_field}'")
            elif original_field.lower() in ['reference', 'value', 'description', 'footprint', 'manufacturer', 'part_number', 'type', 'category']:
                # Already correct field name
                adapted[original_field.lower()] = self._clean_field_value(value)
            else:
                # Keep unknown fields as metadata
                if 'metadata' not in adapted:
                    adapted['metadata'] = {}
                adapted['metadata'][original_field] = value
        
        # Step 2: Ensure required reference field
        if 'reference' not in adapted or not adapted['reference']:
            adapted['reference'] = f'COMP_{index+1}'
            self.adaptations_made.append(f"Component {index}: Generated reference '{adapted['reference']}'")
        
        # Step 3: Infer missing type from reference
        if 'type' not in adapted or not adapted['type']:
            inferred_type = self._infer_type_from_reference(adapted['reference'])
            if inferred_type:
                adapted['type'] = inferred_type
                self.adaptations_made.append(f"Component {index}: Inferred type '{inferred_type}' from reference")
        
        # Step 4: Infer type from value if still missing
        if 'type' not in adapted or not adapted['type']:
            if 'value' in adapted:
                inferred_type = self._infer_type_from_value(adapted['value'])
                if inferred_type:
                    adapted['type'] = inferred_type
                    self.adaptations_made.append(f"Component {index}: Inferred type '{inferred_type}' from value")
        
        # Step 5: Set default type if still missing
        if 'type' not in adapted or not adapted['type']:
            adapted['type'] = 'unknown'
            self.adaptations_made.append(f"Component {index}: Set default type 'unknown'")
        
        # Step 6: Populate missing recommended fields with defaults
        if 'value' not in adapted or not adapted['value']:
            adapted['value'] = adapted.get('type', 'Unknown')
            self.adaptations_made.append(f"Component {index}: Set default value from type")
        
        if 'description' not in adapted or not adapted['description']:
            adapted['description'] = f"{adapted['type'].title()} component"
            self.adaptations_made.append(f"Component {index}: Generated description")
        
        if 'footprint' not in adapted or not adapted['footprint']:
            footprint = self._infer_footprint(adapted)
            if footprint:
                adapted['footprint'] = footprint
                self.adaptations_made.append(f"Component {index}: Inferred footprint '{footprint}'")
            else:
                adapted['footprint'] = 'Unknown'
                self.adaptations_made.append(f"Component {index}: Set default footprint")
        
        # Step 7: Standardize footprint if recognized
        if 'footprint' in adapted:
            standardized_footprint = self._standardize_footprint(adapted['footprint'])
            if standardized_footprint != adapted['footprint']:
                adapted['footprint'] = standardized_footprint
                self.adaptations_made.append(f"Component {index}: Standardized footprint to '{standardized_footprint}'")
        
        # Step 8: Clean and validate reference
        adapted['reference'] = self._clean_reference(adapted['reference'])
        
        # Step 9: Add category if missing
        if 'category' not in adapted:
            adapted['category'] = adapted['type']
        
        return adapted
    
    def _clean_field_value(self, value: Any) -> str:
        """Clean and normalize field value."""
        if value is None:
            return ""
        
        # Convert to string and clean
        str_value = str(value).strip()
        
        # Remove common noise
        str_value = re.sub(r'\s+', ' ', str_value)  # Multiple spaces to single
        str_value = str_value.replace('\n', ' ').replace('\r', ' ')
        
        return str_value
    
    def _clean_reference(self, reference: str) -> str:
        """Clean and validate component reference."""
        if not reference:
            return "UNKNOWN"
        
        # Remove whitespace and convert to uppercase
        cleaned = str(reference).strip().upper()
        
        # Ensure it's a valid reference format
        if not re.match(r'^[A-Z]+\d+', cleaned):
            # Try to fix common issues
            if re.match(r'^\d+', cleaned):
                cleaned = 'U' + cleaned  # Add prefix for numbers
            elif re.match(r'^[A-Z]+$', cleaned):
                cleaned = cleaned + '1'  # Add number for letters only
        
        return cleaned
    
    def _infer_type_from_reference(self, reference: str) -> Optional[str]:
        """Infer component type from reference designator."""
        if not reference:
            return None
        
        # Extract prefix letters
        match = re.match(r'^([A-Z]+)', reference.upper())
        if not match:
            return None
        
        prefix = match.group(1)
        return self.REFERENCE_TYPE_MAPPING.get(prefix)
    
    def _infer_type_from_value(self, value: str) -> Optional[str]:
        """Infer component type from value using patterns."""
        if not value:
            return None
        
        value_lower = value.lower()
        
        for pattern, component_type in self.VALUE_TYPE_PATTERNS.items():
            if re.search(pattern, value_lower):
                return component_type
        
        return None
    
    def _infer_footprint(self, component: Dict[str, Any]) -> Optional[str]:
        """Infer footprint from component data."""
        component_type = component.get('type', '')
        value = component.get('value', '')
        
        # Common footprint inference rules
        if component_type == 'resistor':
            if any(size in value for size in ['0603', '0805', '1206']):
                for size in ['0603', '0805', '1206']:
                    if size in value:
                        return f'R_{size}_Metric'
            return 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
        
        elif component_type == 'capacitor':
            if any(size in value for size in ['0603', '0805', '1206']):
                for size in ['0603', '0805', '1206']:
                    if size in value:
                        return f'C_{size}_Metric'
            return 'C_Disc_D3.0mm_W1.6mm_P2.50mm'
        
        elif component_type == 'led':
            return 'LED_D3.0mm'
        
        elif component_type == 'microcontroller':
            if 'DIP' in value.upper():
                return 'DIP-8_W7.62mm' if '8' in value else 'DIP-16_W7.62mm'
            return 'QFP-32_7x7mm_P0.8mm'
        
        return None
    
    def _standardize_footprint(self, footprint: str) -> str:
        """Standardize footprint name to KiCad format."""
        footprint_upper = footprint.upper().replace(' ', '').replace('-', '')
        
        for pattern, standard in self.FOOTPRINT_STANDARDIZATION.items():
            if pattern.upper().replace(' ', '').replace('-', '') in footprint_upper:
                return standard
        
        return footprint
    
    def _create_fallback_component(self, original: Any, index: int) -> Dict[str, Any]:
        """Create fallback component when adaptation fails."""
        return {
            'reference': f'COMP_{index+1}',
            'value': str(original) if original else 'Unknown',
            'description': 'Fallback component due to adaptation failure',
            'footprint': 'Unknown',
            'type': 'unknown',
            'category': 'unknown',
            'metadata': {'original_data': original, 'adaptation_failed': True}
        }
    
    def _calculate_quality_score(self, components: List[Dict[str, Any]]) -> float:
        """Calculate overall data quality score (0-1)."""
        if not components:
            return 0.0
        
        total_score = 0.0
        required_fields = ['reference', 'value', 'description', 'footprint', 'type']
        
        for component in components:
            component_score = 0.0
            for field in required_fields:
                if component.get(field) and component[field] != 'Unknown':
                    component_score += 1.0
            component_score /= len(required_fields)
            total_score += component_score
        
        return total_score / len(components)
    
    def _calculate_field_completion(self, components: List[Dict[str, Any]]) -> Dict[str, int]:
        """Calculate field completion statistics."""
        field_counts = {
            'reference': 0,
            'value': 0,
            'description': 0,
            'footprint': 0,
            'type': 0,
            'manufacturer': 0,
            'part_number': 0
        }
        
        for component in components:
            for field in field_counts:
                if component.get(field) and component[field] not in ['', 'Unknown']:
                    field_counts[field] += 1
        
        return field_counts

def adapt_bom_for_wizard(bom_data: List[Dict[str, Any]]) -> AdaptationResult:
    """
    Convenience function to adapt BOM data for wizard compatibility.
    
    Args:
        bom_data: Raw BOM data from parser
        
    Returns:
        AdaptationResult with adapted data and metadata
    """
    adapter = BOMWizardAdapter()
    return adapter.adapt_bom_data(bom_data)

def print_adaptation_report(result: AdaptationResult, verbose: bool = False):
    """Print formatted adaptation report."""
    print("\n" + "="*80)
    print("BOM TO WIZARD ADAPTATION REPORT")
    print("="*80)
    
    print(f"Components Processed: {result.component_count}")
    print(f"Quality Score: {result.quality_score:.1%}")
    print(f"Adaptations Made: {len(result.adaptations_made)}")
    print(f"Warnings: {len(result.warnings)}")
    
    # Field completion
    print(f"\nField Completion:")
    for field, count in result.field_completion.items():
        percentage = (count / result.component_count * 100) if result.component_count > 0 else 0
        print(f"  {field.title()}: {count}/{result.component_count} ({percentage:.0f}%)")
    
    # Key adaptations
    if result.adaptations_made and verbose:
        print(f"\n🔧 KEY ADAPTATIONS:")
        for adaptation in result.adaptations_made[:10]:  # Show first 10
            print(f"  • {adaptation}")
        if len(result.adaptations_made) > 10:
            print(f"  ... and {len(result.adaptations_made) - 10} more")
    
    # Warnings
    if result.warnings:
        print(f"\n⚠️ WARNINGS:")
        for warning in result.warnings[:5]:  # Show first 5
            print(f"  • {warning}")
        if len(result.warnings) > 5:
            print(f"  ... and {len(result.warnings) - 5} more")
    
    # Recommendations
    print(f"\n💡 RECOMMENDATIONS:")
    if result.quality_score >= 0.8:
        print("  ✅ Data is well-adapted and ready for wizard processing")
    elif result.quality_score >= 0.6:
        print("  • Data is adequately adapted, minor improvements possible")
        print("  • Consider adding manufacturer and part number information")
    else:
        print("  • Data quality could be improved with better source data")
        print("  • Review and validate adapted component information")
        print("  • Consider manual verification of component types and values")
    
    print("="*80)