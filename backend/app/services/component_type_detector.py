"""
Component Type Detection Service

Simple component type detection service to support Connection Wizard functionality.
This provides basic component analysis based on reference designators, values, and descriptions.
"""

import logging
import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class ComponentAnalysis:
    """Result of component type analysis"""
    component_type: str
    confidence: float
    reasoning: str
    pin_count: Optional[int] = None
    electrical_properties: Dict[str, Any] = None
    subtype: Optional[str] = None

    def __post_init__(self):
        if self.electrical_properties is None:
            self.electrical_properties = {}


class ComponentTypeDetector:
    """
    Detects component types based on reference designators, values, and descriptions.
    
    This is a simplified implementation to support Connection Wizard functionality.
    """
    
    def __init__(self):
        """Initialize component type detection patterns."""
        # Component type mapping based on reference designators
        self.ref_patterns = {
            'microcontroller': [r'^U\d+$', r'^IC\d+$'],
            'resistor': [r'^R\d+$'],
            'capacitor': [r'^C\d+$'],
            'inductor': [r'^L\d+$'],
            'diode': [r'^D\d+$'],
            'led': [r'^LED\d+$', r'^D\d+$'],
            'transistor': [r'^Q\d+$', r'^T\d+$'],
            'ic': [r'^U\d+$', r'^IC\d+$'],
            'crystal': [r'^Y\d+$', r'^X\d+$'],
            'connector': [r'^J\d+$', r'^P\d+$'],
            'switch': [r'^SW\d+$', r'^S\d+$'],
            'fuse': [r'^F\d+$'],
            'battery': [r'^BT\d+$', r'^BAT\d+$']
        }
        
        # Value-based patterns
        self.value_patterns = {
            'resistor': [r'\d+[kKmM]?[Ωω]?$', r'\d+\.\d+[kKmM]?[Ωω]?$'],
            'capacitor': [r'\d+[pnumµM]?F$', r'\d+\.\d+[pnumµM]?F$'],
            'inductor': [r'\d+[nmumH]?H$', r'\d+\.\d+[nmumH]?H$'],
            'led': [r'.*LED.*', r'.*led.*', r'Red|Green|Blue|Yellow|White'],
            'microcontroller': [r'ATtiny\d+', r'ATmega\d+', r'PIC\d+', r'STM32', r'ESP32'],
            'crystal': [r'\d+MHz', r'\d+\.\d+MHz', r'\d+kHz']
        }
        
        # Description-based keywords
        self.description_keywords = {
            'microcontroller': ['microcontroller', 'mcu', 'processor', 'cpu'],
            'resistor': ['resistor', 'ohm', 'resistance'],
            'capacitor': ['capacitor', 'cap', 'farad'],
            'inductor': ['inductor', 'coil', 'choke'],
            'diode': ['diode', 'rectifier'],
            'led': ['led', 'light emitting diode', 'indicator'],
            'transistor': ['transistor', 'fet', 'mosfet', 'bjt', 'npn', 'pnp'],
            'ic': ['integrated circuit', 'chip', 'ic'],
            'crystal': ['crystal', 'oscillator', 'xtal'],
            'connector': ['connector', 'header', 'socket'],
            'switch': ['switch', 'button', 'pushbutton'],
            'fuse': ['fuse', 'protection'],
            'battery': ['battery', 'cell', 'power source']
        }
        
        # Default pin counts for common components
        self.default_pin_counts = {
            'resistor': 2,
            'capacitor': 2,
            'inductor': 2,
            'diode': 2,
            'led': 2,
            'crystal': 2,
            'fuse': 2,
            'switch': 2,
            'microcontroller': 8,  # Common packages: 8, 14, 20, 28, 32, 40
            'ic': 8,
            'transistor': 3,
            'connector': 4,  # Variable
            'battery': 2
        }

    def analyze_component(self, component: Dict[str, Any]) -> ComponentAnalysis:
        """
        Analyze a component to determine its type.
        
        Args:
            component: Component data with reference, value, description, etc.
            
        Returns:
            ComponentAnalysis with detected type, confidence, and reasoning
        """
        reference = (component.get('reference') or '').upper()
        value = component.get('value') or ''
        description = (component.get('description') or '')
        component_type = (component.get('type') or '')

        # Safely handle case conversion for potentially None values
        description = description.lower() if description else ''
        component_type = component_type.lower() if component_type else ''
        
        # If type is already specified and valid, use it with high confidence
        if component_type and component_type in self.ref_patterns:
            subtype = self._detect_component_subtype(component_type, description) if description else None
            return ComponentAnalysis(
                component_type=component_type,
                confidence=0.95,
                reasoning=f"Type explicitly specified as '{component_type}'",
                pin_count=self.default_pin_counts.get(component_type),
                electrical_properties=self._get_electrical_properties(component_type, value),
                subtype=subtype
            )

        # Try reference designator first (most reliable)
        ref_type, ref_confidence = self._analyze_reference(reference)
        if ref_confidence > 0.8:
            subtype = self._detect_component_subtype(ref_type, description) if description else None
            return ComponentAnalysis(
                component_type=ref_type,
                confidence=ref_confidence,
                reasoning=f"Reference designator '{reference}' indicates {ref_type}",
                pin_count=self.default_pin_counts.get(ref_type),
                electrical_properties=self._get_electrical_properties(ref_type, value),
                subtype=subtype
            )

        # Try value pattern matching
        value_type, value_confidence = self._analyze_value(value)
        if value_confidence > 0.7:
            subtype = self._detect_component_subtype(value_type, description) if description else None
            return ComponentAnalysis(
                component_type=value_type,
                confidence=value_confidence,
                reasoning=f"Value '{value}' pattern indicates {value_type}",
                pin_count=self.default_pin_counts.get(value_type),
                electrical_properties=self._get_electrical_properties(value_type, value),
                subtype=subtype
            )
        
        # Try description keyword matching
        desc_type, desc_confidence = self._analyze_description(description)
        if desc_confidence > 0.6:
            # Detect subtype from description
            subtype = self._detect_component_subtype(desc_type, description)

            return ComponentAnalysis(
                component_type=desc_type,
                confidence=desc_confidence,
                reasoning=f"Description '{description}' indicates {desc_type}",
                pin_count=self.default_pin_counts.get(desc_type),
                electrical_properties=self._get_electrical_properties(desc_type, value),
                subtype=subtype
            )
        
        # Combine results if we have partial matches
        combined_type, combined_confidence = self._combine_analysis(
            (ref_type, ref_confidence),
            (value_type, value_confidence),
            (desc_type, desc_confidence)
        )

        # Detect subtype for combined analysis (use description if available)
        subtype = self._detect_component_subtype(combined_type, description) if description else None

        return ComponentAnalysis(
            component_type=combined_type,
            confidence=combined_confidence,
            reasoning=f"Combined analysis from reference, value, and description",
            pin_count=self.default_pin_counts.get(combined_type),
            electrical_properties=self._get_electrical_properties(combined_type, value),
            subtype=subtype
        )

    def _analyze_reference(self, reference: str) -> tuple[str, float]:
        """Analyze reference designator."""
        for comp_type, patterns in self.ref_patterns.items():
            for pattern in patterns:
                if re.match(pattern, reference):
                    confidence = 0.9 if len(patterns) == 1 else 0.85
                    return comp_type, confidence
        return 'unknown', 0.0

    def _analyze_value(self, value: str) -> tuple[str, float]:
        """Analyze component value."""
        for comp_type, patterns in self.value_patterns.items():
            for pattern in patterns:
                if re.search(pattern, value, re.IGNORECASE):
                    return comp_type, 0.8
        return 'unknown', 0.0

    def _analyze_description(self, description: str) -> tuple[str, float]:
        """Analyze component description."""
        for comp_type, keywords in self.description_keywords.items():
            for keyword in keywords:
                if keyword in description:
                    return comp_type, 0.7
        return 'unknown', 0.0

    def _detect_component_subtype(self, component_type: str, description: str) -> Optional[str]:
        """
        Detect functional component subtype from description.

        Uses pattern matching to identify component subtypes based on functional roles
        described in the component description field. This enables better semantic
        understanding for LLM prompts and connection analysis.

        Args:
            component_type: Base component type (e.g., 'capacitor', 'resistor')
            description: Component description string from BOM

        Returns:
            Subtype string (e.g., 'decoupling', 'pull_up') or None if no match

        Examples:
            >>> _detect_component_subtype('capacitor', 'Decoupling Capacitor')
            'decoupling'
            >>> _detect_component_subtype('resistor', 'Pull-up resistor for I2C')
            'pull_up'
        """
        if not description:
            return None

        desc_lower = description.lower()

        # Subtype detection patterns (best-effort matching)
        subtype_patterns = {
            'capacitor': {
                'decoupling': ['decoupling', 'bypass', 'between vcc and gnd', 'vcc to gnd', 'decoupler'],
                'bulk': ['bulk', 'reservoir', 'near vcc', 'power supply', 'bulk capacitor'],
                'filter': ['filter', 'noise', 'smoothing', 'emc', 'filtering']
            },
            'resistor': {
                'pull_up': ['pull-up', 'pull up', 'pullup'],
                'pull_down': ['pull-down', 'pull down', 'pulldown'],
                'current_limiting': ['current limiting', 'for led', 'led series', 'current limit']
            }
        }

        # Check if we have patterns for this component type
        if component_type not in subtype_patterns:
            return None

        # Match against subtype keywords (case-insensitive)
        for subtype, keywords in subtype_patterns[component_type].items():
            for keyword in keywords:
                if keyword in desc_lower:
                    logger.debug(f"Detected subtype '{subtype}' for {component_type} (keyword: '{keyword}')")
                    return subtype

        # No subtype detected (graceful fallback)
        return None

    def _combine_analysis(self, ref_result: tuple, value_result: tuple, desc_result: tuple) -> tuple[str, float]:
        """Combine multiple analysis results."""
        results = [ref_result, value_result, desc_result]
        
        # Find the result with highest confidence
        best_result = max(results, key=lambda x: x[1])
        
        # If we have multiple agreeing results, increase confidence
        types = [r[0] for r in results if r[1] > 0.5]
        if len(set(types)) == 1 and types[0] != 'unknown':
            return types[0], min(0.95, best_result[1] + 0.1)
        
        return best_result

    def _get_electrical_properties(self, component_type: str, value: str) -> Dict[str, Any]:
        """Extract electrical properties based on component type and value."""
        properties = {}
        
        if component_type == 'resistor':
            # Extract resistance value
            match = re.search(r'(\d+(?:\.\d+)?)\s*([kKmM]?)(?:[Ωω]|ohm)?', value, re.IGNORECASE)
            if match:
                base_value = float(match.group(1))
                multiplier = {'k': 1000, 'K': 1000, 'm': 1000000, 'M': 1000000}.get(match.group(2), 1)
                properties['resistance_ohms'] = base_value * multiplier
        
        elif component_type == 'capacitor':
            # Extract capacitance value
            match = re.search(r'(\d+(?:\.\d+)?)\s*([pnumµM]?)F', value, re.IGNORECASE)
            if match:
                base_value = float(match.group(1))
                multiplier = {
                    'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'µ': 1e-6, 'm': 1e-3, 'M': 1e-3
                }.get(match.group(2), 1)
                properties['capacitance_farads'] = base_value * multiplier
        
        elif component_type == 'inductor':
            # Extract inductance value
            match = re.search(r'(\d+(?:\.\d+)?)\s*([numM]?)H', value, re.IGNORECASE)
            if match:
                base_value = float(match.group(1))
                multiplier = {'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'M': 1e-3}.get(match.group(2), 1)
                properties['inductance_henries'] = base_value * multiplier
        
        return properties


# Create a default instance for easy import
component_type_detector = ComponentTypeDetector()


def analyze_component(component: Dict[str, Any]) -> ComponentAnalysis:
    """Convenience function for component analysis."""
    return component_type_detector.analyze_component(component)