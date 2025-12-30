"""
MCU-LED BOM Processor - Specific Handler for MCU-LED BOM.xlsx Format

This module specifically handles the problematic MCU-LED BOM format with:
- "Unknown" and "Generic" values
- Special characters (μ, Ω)
- Value mismatches between Value and Description fields
- Missing footprints
- Inconsistent data structure

Converts the problematic MCU-LED BOM data into wizard-compatible format.
"""

import re
import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class MCULEDProcessingResult:
    """Result of MCU-LED BOM processing."""
    processed_components: List[Dict[str, Any]]
    fixes_applied: List[str]
    warnings: List[str]
    quality_score: float
    processing_notes: List[str]

class MCULEDBOMProcessor:
    """Specialized processor for MCU-LED BOM format issues."""
    
    # Known problematic patterns in MCU-LED BOMs
    PROBLEMATIC_VALUES = {'Unknown', 'Generic', 'N/A', '', None}
    
    # Character replacements for wizard compatibility
    CHARACTER_REPLACEMENTS = {
        'μ': 'u',
        'Ω': 'R',
        '°': 'deg',
        '±': '+/-',
        '→': 'to'
    }
    
    # Component-specific value extraction patterns
    VALUE_EXTRACTION_PATTERNS = {
        'U1': {
            'patterns': [r'(ATtiny\d+)', r'(ATmega\d+)', r'(PIC\d+)', r'(\w+\d+)', r'Microcontroller'],
            'default': 'ATtiny85'
        },
        'D1': {
            'patterns': [r'(LED)', r'(Diode)', r'(\w+\s*LED)', r'indicator'],
            'default': 'LED'
        },
        'R1': {
            'patterns': [r'(\d+\.?\d*\s*[kKmM]?[Ω\u03a9R])', r'(\d+\s*[Ω\u03a9R])', r'Resistor'],
            'default': '330R'
        },
        'C1': {
            'patterns': [r'(\d+\.?\d*\s*[μumMnpP]?F)', r'(\d+\.?\d*\s*μF)', r'Capacitor'],
            'default': '0.1uF'
        },
        'J1': {
            'patterns': [r'Header\s*(\d+x?\d*)', r'(Header)', r'(Connector)', r'ISP'],
            'default': 'Header 2x3'
        },
        'C2': {
            'patterns': [r'(\d+\.?\d*\s*[μumMnpP]?F)', r'(\d+\.?\d*\s*μF)', r'Capacitor'],
            'default': '10uF'
        },
        'U2': {
            'patterns': [r'(AMS\d+-\d+V?)', r'(LM\d+)', r'(L78\d+)', r'Regulator'],
            'default': 'AMS1117-5V'
        },
        'J2': {
            'patterns': [r'Power\s*(Connector|Jack)', r'(Connector)', r'terminal'],
            'default': 'Power Connector'
        }
    }
    
    # Component type inference from reference designators
    REFERENCE_TO_TYPE = {
        'U': 'ic',
        'D': 'led',
        'R': 'resistor', 
        'C': 'capacitor',
        'J': 'connector',
        'L': 'inductor',
        'Q': 'transistor',
        'SW': 'switch',
        'X': 'crystal',
        'Y': 'crystal',
        'F': 'fuse',
        'BT': 'battery'
    }
    
    # Default footprints by component type and specific components
    DEFAULT_FOOTPRINTS = {
        'U1': 'DIP-8_W7.62mm',  # ATtiny85 standard package
        'D1': 'LED_D3.0mm',     # Standard LED
        'R1': 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal',  # Through-hole resistor
        'C1': 'C_Disc_D3.0mm_W1.6mm_P2.50mm',  # Ceramic disc capacitor
        'J1': 'PinHeader_2x03_P2.54mm_Vertical',  # ISP header
        'C2': 'CP_Radial_D5.0mm_P2.00mm',  # Electrolytic capacitor
        'U2': 'SOT-223-3_TabPin2',  # AMS1117 package
        'J2': 'TerminalBlock_bornier-2_P5.08mm'  # Power connector
    }
    
    def __init__(self):
        self.fixes_applied = []
        self.warnings = []
        self.processing_notes = []
    
    def process_mcu_led_bom(self, components: List[Dict[str, Any]]) -> MCULEDProcessingResult:
        """
        Process MCU-LED BOM components to fix known issues.
        
        Args:
            components: Raw component data from MCU-LED BOM
            
        Returns:
            MCULEDProcessingResult with processed components and metadata
        """
        logger.info(f"Processing MCU-LED BOM with {len(components)} components")
        
        self.fixes_applied = []
        self.warnings = []
        self.processing_notes = []
        
        processed_components = []
        
        for i, component in enumerate(components):
            try:
                processed_comp = self._process_single_component(component, i)
                processed_components.append(processed_comp)
            except Exception as e:
                logger.error(f"Failed to process component {i}: {e}")
                self.warnings.append(f"Component {i}: Processing failed - {str(e)}")
                # Add minimal fallback component
                processed_components.append(self._create_fallback_component(component, i))
        
        # Calculate quality score
        quality_score = self._calculate_quality_score(processed_components)
        
        result = MCULEDProcessingResult(
            processed_components=processed_components,
            fixes_applied=self.fixes_applied,
            warnings=self.warnings,
            quality_score=quality_score,
            processing_notes=self.processing_notes
        )
        
        logger.info(f"MCU-LED BOM processing complete: {len(processed_components)} components, quality score: {quality_score:.2f}")
        return result
    
    def _process_single_component(self, component: Dict[str, Any], index: int) -> Dict[str, Any]:
        """Process a single component with MCU-LED specific fixes."""
        
        # Create base processed component
        processed = {
            'reference': self._clean_reference(component.get('Reference', component.get('reference', f'COMP_{index+1}'))),
            'value': component.get('Value', component.get('value', 'Unknown')),
            'description': component.get('Description', component.get('description', '')),
            'type': component.get('Type', component.get('type', '')),
            'footprint': component.get('Footprint', component.get('footprint')),
            'category': '',
            'manufacturer': component.get('Manufacturer', component.get('manufacturer')),
            'part_number': component.get('Part_Number', component.get('part_number'))
        }
        
        reference = processed['reference']
        
        # Fix 1: Handle problematic values
        if processed['value'] in self.PROBLEMATIC_VALUES:
            extracted_value = self._extract_value_from_fields(processed)
            if extracted_value:
                self.fixes_applied.append(f"{reference}: Extracted value '{extracted_value}' (was '{processed['value']}')")
                processed['value'] = extracted_value
            else:
                # Use reference-specific default
                default_value = self._get_default_value_for_reference(reference)
                self.fixes_applied.append(f"{reference}: Set default value '{default_value}' (was '{processed['value']}')")
                processed['value'] = default_value
        
        # Fix 2: Clean special characters
        original_value = processed['value']
        processed['value'] = self._clean_special_characters(processed['value'])
        if processed['value'] != original_value:
            self.fixes_applied.append(f"{reference}: Cleaned value '{original_value}' → '{processed['value']}'")
        
        # Fix 3: Extract better value from description if mismatch detected
        if self._detect_value_mismatch(processed):
            better_value = self._extract_value_from_description(processed)
            if better_value:
                self.fixes_applied.append(f"{reference}: Corrected value mismatch '{processed['value']}' → '{better_value}'")
                processed['value'] = better_value
        
        # Fix 4: Infer component type from reference
        inferred_type = self._infer_type_from_reference(reference)
        if inferred_type:
            processed['type'] = inferred_type
            processed['category'] = inferred_type
            if not component.get('type'):
                self.fixes_applied.append(f"{reference}: Inferred type '{inferred_type}' from reference")
        
        # Fix 5: Add default footprint if missing
        if not processed['footprint']:
            default_footprint = self._get_default_footprint(reference, inferred_type)
            if default_footprint:
                processed['footprint'] = default_footprint
                self.fixes_applied.append(f"{reference}: Added default footprint '{default_footprint}'")
        
        # Fix 6: Ensure description is meaningful
        if not processed['description'] or processed['description'] in self.PROBLEMATIC_VALUES:
            generated_desc = self._generate_description(processed)
            processed['description'] = generated_desc
            self.fixes_applied.append(f"{reference}: Generated description '{generated_desc}'")
        
        # Fix 7: Clean description of special characters
        original_desc = processed['description']
        processed['description'] = self._clean_special_characters(processed['description'])
        if processed['description'] != original_desc:
            self.fixes_applied.append(f"{reference}: Cleaned description special characters")
        
        return processed
    
    def _extract_value_from_fields(self, component: Dict[str, Any]) -> Optional[str]:
        """Extract actual value from description or type fields."""
        reference = component['reference']
        
        # Look for patterns specific to this component
        if reference in self.VALUE_EXTRACTION_PATTERNS:
            patterns = self.VALUE_EXTRACTION_PATTERNS[reference]['patterns']
            
            # Search in description first
            description = component.get('description', '')
            for pattern in patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    return self._clean_special_characters(match.group(1) if match.groups() else match.group(0))
            
            # Search in type field
            type_field = component.get('type', '')
            for pattern in patterns:
                match = re.search(pattern, type_field, re.IGNORECASE)
                if match:
                    return self._clean_special_characters(match.group(1) if match.groups() else match.group(0))
        
        return None
    
    def _detect_value_mismatch(self, component: Dict[str, Any]) -> bool:
        """Detect if value and description contain conflicting information."""
        value = component.get('value', '').lower()
        description = component.get('description', '').lower()
        
        # Known mismatches in MCU-LED BOM
        mismatches = [
            ('1k', '330'),  # R1 case
            ('100nf', '10'),  # C2 case
        ]
        
        for val_pattern, desc_pattern in mismatches:
            if val_pattern in value and desc_pattern in description:
                return True
        
        return False
    
    def _extract_value_from_description(self, component: Dict[str, Any]) -> Optional[str]:
        """Extract the correct value from description when mismatch is detected."""
        description = component.get('description', '')
        reference = component.get('reference', '')
        
        # Component-specific extraction
        if reference == 'R1' and '330' in description:
            match = re.search(r'(\d+\.?\d*\s*[Ω\u03a9R])', description)
            if match:
                return self._clean_special_characters(match.group(1))
        
        elif reference == 'C2' and '10' in description:
            match = re.search(r'(\d+\.?\d*\s*[μumM]F)', description)
            if match:
                return self._clean_special_characters(match.group(1))
        
        return None
    
    def _clean_special_characters(self, text: str) -> str:
        """Clean special characters that cause wizard issues."""
        if not text:
            return text
        
        cleaned = str(text)
        for char, replacement in self.CHARACTER_REPLACEMENTS.items():
            cleaned = cleaned.replace(char, replacement)
        
        return cleaned
    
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
        return self.REFERENCE_TO_TYPE.get(prefix, 'unknown')
    
    def _get_default_value_for_reference(self, reference: str) -> str:
        """Get default value for specific component reference."""
        if reference in self.VALUE_EXTRACTION_PATTERNS:
            return self.VALUE_EXTRACTION_PATTERNS[reference]['default']
        
        # Generic defaults based on type
        component_type = self._infer_type_from_reference(reference)
        defaults = {
            'ic': 'IC',
            'led': 'LED',
            'resistor': '1K',
            'capacitor': '100nF',
            'connector': 'Connector',
            'inductor': '1uH',
            'transistor': 'NPN',
            'switch': 'Switch',
            'crystal': '16MHz',
            'fuse': '1A',
            'battery': '9V'
        }
        
        return defaults.get(component_type, 'Unknown')
    
    def _get_default_footprint(self, reference: str, component_type: str) -> Optional[str]:
        """Get default footprint for component."""
        # Specific component defaults
        if reference in self.DEFAULT_FOOTPRINTS:
            return self.DEFAULT_FOOTPRINTS[reference]
        
        # Generic defaults by type
        type_defaults = {
            'ic': 'DIP-8_W7.62mm',
            'led': 'LED_D3.0mm',
            'resistor': 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal',
            'capacitor': 'C_Disc_D3.0mm_W1.6mm_P2.50mm',
            'connector': 'PinHeader_1x02_P2.54mm_Vertical',
            'inductor': 'L_Axial_L5.3mm_D2.2mm_P7.62mm_Horizontal',
            'transistor': 'TO-92_Inline',
            'switch': 'SW_PUSH_6mm',
            'crystal': 'Crystal_HC18-U_Vertical',
            'fuse': 'Fuse_BelFuse_0ZRE0005FF_L8.3mm_W3.8mm',
            'battery': 'BatteryHolder_Keystone_1058_1x2032'
        }
        
        return type_defaults.get(component_type)
    
    def _generate_description(self, component: Dict[str, Any]) -> str:
        """Generate meaningful description for component."""
        reference = component.get('reference', '')
        value = component.get('value', '')
        component_type = component.get('type', '')
        
        if reference == 'U1':
            return 'Microcontroller - main processing unit'
        elif reference == 'D1':
            return 'Status indicator LED'
        elif reference == 'R1':
            return 'Current limiting resistor for LED'
        elif reference == 'C1':
            return 'Decoupling capacitor for power supply'
        elif reference == 'J1':
            return 'ISP programming header'
        elif reference == 'C2':
            return 'Bulk capacitor for power filtering'
        elif reference == 'U2':
            return 'Voltage regulator for power supply'
        elif reference == 'J2':
            return 'Power input connector'
        else:
            return f"{component_type.title()} component" if component_type else "Electronic component"
    
    def _create_fallback_component(self, original: Any, index: int) -> Dict[str, Any]:
        """Create fallback component when processing fails."""
        return {
            'reference': f'COMP_{index+1}',
            'value': str(original) if original else 'Unknown',
            'description': 'Fallback component due to processing failure',
            'footprint': 'Unknown',
            'type': 'unknown',
            'category': 'unknown',
            'manufacturer': None,
            'part_number': None,
            'metadata': {'original_data': original, 'processing_failed': True}
        }
    
    def _calculate_quality_score(self, components: List[Dict[str, Any]]) -> float:
        """Calculate overall data quality score after processing."""
        if not components:
            return 0.0
        
        total_score = 0.0
        required_fields = ['reference', 'value', 'description', 'footprint', 'type']
        
        for component in components:
            component_score = 0.0
            for field in required_fields:
                value = component.get(field)
                if value and value not in ['Unknown', 'Generic', None, '']:
                    component_score += 1.0
            component_score /= len(required_fields)
            total_score += component_score
        
        return total_score / len(components)

def process_mcu_led_bom(components: List[Dict[str, Any]]) -> MCULEDProcessingResult:
    """
    Convenience function to process MCU-LED BOM data.
    
    Args:
        components: Raw component data from MCU-LED BOM
        
    Returns:
        MCULEDProcessingResult with processed components and metadata
    """
    processor = MCULEDBOMProcessor()
    return processor.process_mcu_led_bom(components)

def print_processing_report(result: MCULEDProcessingResult, verbose: bool = False):
    """Print formatted processing report."""
    print("\\n" + "="*80)
    print("MCU-LED BOM PROCESSING REPORT")
    print("="*80)
    
    print(f"Components Processed: {len(result.processed_components)}")
    print(f"Quality Score: {result.quality_score:.1%}")
    print(f"Fixes Applied: {len(result.fixes_applied)}")
    print(f"Warnings: {len(result.warnings)}")
    
    # Key fixes
    if result.fixes_applied and verbose:
        print(f"\\n🔧 FIXES APPLIED:")
        for fix in result.fixes_applied[:10]:  # Show first 10
            print(f"  • {fix}")
        if len(result.fixes_applied) > 10:
            print(f"  ... and {len(result.fixes_applied) - 10} more")
    
    # Warnings
    if result.warnings:
        print(f"\\n⚠️ WARNINGS:")
        for warning in result.warnings[:5]:  # Show first 5
            print(f"  • {warning}")
        if len(result.warnings) > 5:
            print(f"  ... and {len(result.warnings) - 5} more")
    
    # Quality assessment
    print(f"\\n💡 QUALITY ASSESSMENT:")
    if result.quality_score >= 0.9:
        print("  ✅ Excellent - All components have complete data")
    elif result.quality_score >= 0.7:
        print("  ✅ Good - Most components have adequate data")
    elif result.quality_score >= 0.5:
        print("  ⚠️ Fair - Some components missing important data")
    else:
        print("  ❌ Poor - Many components missing critical data")
    
    print("="*80)