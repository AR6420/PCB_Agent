"""
Parametric Component Search Service

Provides advanced search capabilities based on electrical parameters,
package types, and component specifications for KiCad components.
"""

import logging
import json
from typing import Dict, List, Optional, Any, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re
from pathlib import Path

logger = logging.getLogger(__name__)


class ParameterType(Enum):
    """Types of component parameters"""
    RESISTANCE = "resistance"
    CAPACITANCE = "capacitance"
    INDUCTANCE = "inductance"
    VOLTAGE = "voltage"
    CURRENT = "current"
    POWER = "power"
    FREQUENCY = "frequency"
    TEMPERATURE = "temperature"
    TOLERANCE = "tolerance"
    PACKAGE = "package"
    MOUNTING = "mounting"
    MATERIAL = "material"
    MANUFACTURER = "manufacturer"


@dataclass
class ParametricFilter:
    """Filter for parametric search"""
    parameter: str
    operator: str  # eq, gt, lt, gte, lte, range, in, contains
    value: Union[float, str, List[Any]]
    unit: Optional[str] = None
    tolerance: Optional[float] = None


@dataclass
class ComponentParameter:
    """Component parameter with value and metadata"""
    name: str
    value: Union[float, str]
    unit: Optional[str] = None
    tolerance: Optional[float] = None
    confidence: float = 1.0
    source: str = "extracted"


@dataclass
class ParametricSearchResult:
    """Result of parametric search"""
    symbol: Optional[Dict[str, Any]] = None
    footprint: Optional[Dict[str, Any]] = None
    parameters: List[ComponentParameter] = field(default_factory=list)
    match_score: float = 0.0
    match_reasons: List[str] = field(default_factory=list)


class ParametricSearchEngine:
    """Advanced parametric search engine for components"""
    
    def __init__(self, library_manager=None):
        self.library_manager = library_manager
        
        # Parameter extraction patterns
        self.resistance_patterns = [
            r'(\d+(?:\.\d+)?)\s*([kKmM]?)(?:ohm|Ω|R)',
            r'(\d+(?:\.\d+)?)([kKmM]?)(?:\s|$)',
            r'R(\d+(?:\.\d+)?)([kKmM]?)',
        ]
        
        self.capacitance_patterns = [
            r'(\d+(?:\.\d+)?)\s*([pnuμm]?)F',
            r'(\d+(?:\.\d+)?)\s*([pnuμm]?)(?:farad)',
            r'C(\d+(?:\.\d+)?)([pnuμm]?)F?',
        ]
        
        self.voltage_patterns = [
            r'(\d+(?:\.\d+)?)\s*([kmM]?)V',
            r'(\d+(?:\.\d+)?)\s*(?:volt)',
            r'V(\d+(?:\.\d+)?)([kmM]?)',
        ]
        
        self.current_patterns = [
            r'(\d+(?:\.\d+)?)\s*([pnuμm]?)A',
            r'(\d+(?:\.\d+)?)\s*(?:amp|ampere)',
            r'I(\d+(?:\.\d+)?)([pnuμm]?)',
        ]
        
        self.power_patterns = [
            r'(\d+(?:\.\d+)?)\s*([pnuμm]?)W',
            r'(\d+(?:\.\d+)?)\s*(?:watt)',
            r'P(\d+(?:\.\d+)?)([pnuμm]?)',
        ]
        
        self.tolerance_patterns = [
            r'(\d+(?:\.\d+)?)\s*%',
            r'±\s*(\d+(?:\.\d+)?)\s*%',
            r'tol\s*(\d+(?:\.\d+)?)\s*%',
        ]
        
        # Package type patterns
        self.package_patterns = {
            'smd': r'(?:smd|smt|surface)',
            'through_hole': r'(?:th|through.?hole|dip|axial)',
            'bga': r'(?:bga|ball.?grid)',
            'qfp': r'(?:qfp|quad.?flat)',
            'soic': r'(?:soic|small.?outline)',
            'ssop': r'(?:ssop|shrink.?sop)',
            'tqfp': r'(?:tqfp|thin.?quad)',
            'lga': r'(?:lga|land.?grid)',
            'plcc': r'(?:plcc|plastic.?leaded)',
        }
        
        # Unit conversion factors to base units
        self.unit_multipliers = {
            'resistance': {  # to ohms
                'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'μ': 1e-6, 'm': 1e-3,
                '': 1.0, 'k': 1e3, 'K': 1e3, 'M': 1e6, 'G': 1e9
            },
            'capacitance': {  # to farads
                'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'μ': 1e-6, 'm': 1e-3,
                '': 1.0, 'k': 1e3, 'K': 1e3, 'M': 1e6
            },
            'inductance': {  # to henries
                'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'μ': 1e-6, 'm': 1e-3,
                '': 1.0, 'k': 1e3, 'K': 1e3, 'M': 1e6
            },
            'voltage': {  # to volts
                'm': 1e-3, '': 1.0, 'k': 1e3, 'K': 1e3, 'M': 1e6
            },
            'current': {  # to amperes
                'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'μ': 1e-6, 'm': 1e-3,
                '': 1.0, 'k': 1e3, 'K': 1e3, 'M': 1e6
            },
            'power': {  # to watts
                'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'μ': 1e-6, 'm': 1e-3,
                '': 1.0, 'k': 1e3, 'K': 1e3, 'M': 1e6
            }
        }
        
        # Component type classifications
        self.component_types = {
            'resistor': ['R', 'RV', 'RT', 'RN'],
            'capacitor': ['C', 'CP', 'CV'],
            'inductor': ['L', 'LF', 'LC'],
            'diode': ['D', 'LED', 'Z'],
            'transistor': ['Q', 'T'],
            'ic': ['U', 'IC'],
            'connector': ['J', 'P', 'CON'],
            'switch': ['S', 'SW'],
            'crystal': ['Y', 'X', 'XTAL'],
            'fuse': ['F', 'FU'],
            'relay': ['K', 'RY', 'RL'],
            'transformer': ['T', 'TR']
        }
    
    async def search_by_parameters(
        self,
        filters: List[ParametricFilter],
        component_type: Optional[str] = None,
        max_results: int = 50
    ) -> List[ParametricSearchResult]:
        """Search components by parametric filters"""
        try:
            results = []
            
            # Get all components from library
            if self.library_manager:
                symbols = await self.library_manager.get_all_symbols()
                footprints = await self.library_manager.get_all_footprints()
            else:
                symbols, footprints = [], []
            
            # Process symbols
            for symbol in symbols:
                if component_type and not self._matches_component_type(symbol, component_type):
                    continue
                
                parameters = self.extract_parameters_from_symbol(symbol)
                match_score, reasons = self._evaluate_filters(parameters, filters)
                
                if match_score > 0:
                    result = ParametricSearchResult(
                        symbol=symbol,
                        parameters=parameters,
                        match_score=match_score,
                        match_reasons=reasons
                    )
                    results.append(result)
            
            # Process footprints
            for footprint in footprints:
                parameters = self.extract_parameters_from_footprint(footprint)
                match_score, reasons = self._evaluate_filters(parameters, filters)
                
                if match_score > 0:
                    result = ParametricSearchResult(
                        footprint=footprint,
                        parameters=parameters,
                        match_score=match_score,
                        match_reasons=reasons
                    )
                    results.append(result)
            
            # Sort by match score and limit results
            results.sort(key=lambda x: x.match_score, reverse=True)
            return results[:max_results]
            
        except Exception as e:
            logger.error(f"Parametric search failed: {e}")
            return []
    
    def extract_parameters_from_symbol(self, symbol: Dict[str, Any]) -> List[ComponentParameter]:
        """Extract parameters from symbol data"""
        parameters = []
        
        try:
            # Extract from symbol name
            name = symbol.get('name', '')
            parameters.extend(self._extract_from_text(name))
            
            # Extract from symbol value
            value = symbol.get('value', '')
            if value:
                parameters.extend(self._extract_from_text(value))
            
            # Extract from description
            description = symbol.get('description', '')
            if description:
                parameters.extend(self._extract_from_text(description))
            
            # Extract from keywords
            keywords = symbol.get('keywords', [])
            if keywords:
                for keyword in keywords:
                    parameters.extend(self._extract_from_text(keyword))
            
            # Extract from properties
            properties = symbol.get('properties', [])
            for prop in properties:
                prop_name = prop.get('name', '')
                prop_value = prop.get('value', '')
                
                # Known property mappings
                if prop_name.lower() in ['value', 'resistance', 'capacitance', 'inductance']:
                    param_type = prop_name.lower()
                    extracted = self._extract_parameter_value(prop_value, param_type)
                    if extracted:
                        parameters.append(ComponentParameter(
                            name=param_type,
                            value=extracted['value'],
                            unit=extracted['unit'],
                            confidence=0.9,
                            source=f"property_{prop_name}"
                        ))
            
            # Extract package information from footprint reference
            footprint = symbol.get('footprint', '')
            if footprint:
                package_info = self._extract_package_info(footprint)
                if package_info:
                    parameters.append(ComponentParameter(
                        name='package',
                        value=package_info,
                        confidence=0.8,
                        source='footprint_reference'
                    ))
            
            return parameters
            
        except Exception as e:
            logger.error(f"Failed to extract parameters from symbol: {e}")
            return []
    
    def extract_parameters_from_footprint(self, footprint: Dict[str, Any]) -> List[ComponentParameter]:
        """Extract parameters from footprint data"""
        parameters = []
        
        try:
            # Extract package type from name
            name = footprint.get('name', '')
            package_info = self._extract_package_info(name)
            if package_info:
                parameters.append(ComponentParameter(
                    name='package',
                    value=package_info,
                    confidence=0.9,
                    source='footprint_name'
                ))
            
            # Extract mounting type
            mounting_type = self._determine_mounting_type(footprint)
            if mounting_type:
                parameters.append(ComponentParameter(
                    name='mounting',
                    value=mounting_type,
                    confidence=0.8,
                    source='footprint_analysis'
                ))
            
            # Extract dimensions
            dimensions = footprint.get('dimensions', {})
            if dimensions:
                if 'width' in dimensions and 'height' in dimensions:
                    parameters.append(ComponentParameter(
                        name='package_size',
                        value=f"{dimensions['width']}x{dimensions['height']}",
                        unit='mm',
                        confidence=0.9,
                        source='footprint_dimensions'
                    ))
            
            # Extract from description
            description = footprint.get('description', '')
            if description:
                parameters.extend(self._extract_from_text(description))
            
            return parameters
            
        except Exception as e:
            logger.error(f"Failed to extract parameters from footprint: {e}")
            return []
    
    def _extract_from_text(self, text: str) -> List[ComponentParameter]:
        """Extract parameters from text using regex patterns"""
        parameters = []
        
        if not text:
            return parameters
        
        try:
            # Extract resistance
            for pattern in self.resistance_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    value, unit = match.groups()
                    if value:
                        base_value = self._convert_to_base_unit(float(value), unit or '', 'resistance')
                        parameters.append(ComponentParameter(
                            name='resistance',
                            value=base_value,
                            unit='ohm',
                            confidence=0.7,
                            source='text_extraction'
                        ))
            
            # Extract capacitance
            for pattern in self.capacitance_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    value, unit = match.groups()
                    if value:
                        base_value = self._convert_to_base_unit(float(value), unit or '', 'capacitance')
                        parameters.append(ComponentParameter(
                            name='capacitance',
                            value=base_value,
                            unit='F',
                            confidence=0.7,
                            source='text_extraction'
                        ))
            
            # Extract voltage
            for pattern in self.voltage_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    value, unit = match.groups()
                    if value:
                        base_value = self._convert_to_base_unit(float(value), unit or '', 'voltage')
                        parameters.append(ComponentParameter(
                            name='voltage',
                            value=base_value,
                            unit='V',
                            confidence=0.7,
                            source='text_extraction'
                        ))
            
            # Extract current
            for pattern in self.current_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    value, unit = match.groups()
                    if value:
                        base_value = self._convert_to_base_unit(float(value), unit or '', 'current')
                        parameters.append(ComponentParameter(
                            name='current',
                            value=base_value,
                            unit='A',
                            confidence=0.7,
                            source='text_extraction'
                        ))
            
            # Extract power
            for pattern in self.power_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    value, unit = match.groups()
                    if value:
                        base_value = self._convert_to_base_unit(float(value), unit or '', 'power')
                        parameters.append(ComponentParameter(
                            name='power',
                            value=base_value,
                            unit='W',
                            confidence=0.7,
                            source='text_extraction'
                        ))
            
            # Extract tolerance
            for pattern in self.tolerance_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    value = match.group(1)
                    if value:
                        parameters.append(ComponentParameter(
                            name='tolerance',
                            value=float(value),
                            unit='%',
                            confidence=0.6,
                            source='text_extraction'
                        ))
            
            return parameters
            
        except Exception as e:
            logger.error(f"Failed to extract parameters from text: {e}")
            return []
    
    def _extract_parameter_value(self, value_str: str, param_type: str) -> Optional[Dict[str, Any]]:
        """Extract parameter value with unit"""
        try:
            # Map parameter types to extraction patterns
            patterns = {
                'resistance': self.resistance_patterns,
                'capacitance': self.capacitance_patterns,
                'voltage': self.voltage_patterns,
                'current': self.current_patterns,
                'power': self.power_patterns
            }
            
            if param_type not in patterns:
                return None
            
            for pattern in patterns[param_type]:
                match = re.search(pattern, value_str, re.IGNORECASE)
                if match:
                    value, unit = match.groups()
                    if value:
                        base_value = self._convert_to_base_unit(float(value), unit or '', param_type)
                        return {
                            'value': base_value,
                            'unit': self._get_base_unit(param_type)
                        }
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to extract parameter value: {e}")
            return None
    
    def _extract_package_info(self, text: str) -> Optional[str]:
        """Extract package information from text"""
        try:
            text_lower = text.lower()
            
            for package_type, pattern in self.package_patterns.items():
                if re.search(pattern, text_lower):
                    return package_type
            
            # Extract specific package names
            package_matches = re.findall(r'\b([A-Z]{2,6}\d*-?\d*)\b', text)
            if package_matches:
                return package_matches[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to extract package info: {e}")
            return None
    
    def _determine_mounting_type(self, footprint: Dict[str, Any]) -> Optional[str]:
        """Determine mounting type from footprint data"""
        try:
            # Check pads for mounting type indicators
            pads = footprint.get('pads', [])
            
            has_smd_pads = any(
                pad.get('type', '').lower() in ['smd', 'surface'] 
                for pad in pads
            )
            
            has_th_pads = any(
                pad.get('type', '').lower() in ['th', 'through_hole', 'thru_hole']
                for pad in pads
            )
            
            if has_smd_pads and not has_th_pads:
                return 'smd'
            elif has_th_pads and not has_smd_pads:
                return 'through_hole'
            elif has_smd_pads and has_th_pads:
                return 'mixed'
            
            # Check footprint name for clues
            name = footprint.get('name', '').lower()
            if 'smd' in name or 'smt' in name:
                return 'smd'
            elif 'th' in name or 'dip' in name or 'axial' in name:
                return 'through_hole'
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to determine mounting type: {e}")
            return None
    
    def _convert_to_base_unit(self, value: float, unit_prefix: str, param_type: str) -> float:
        """Convert value to base unit"""
        try:
            if param_type in self.unit_multipliers:
                multiplier = self.unit_multipliers[param_type].get(unit_prefix, 1.0)
                return value * multiplier
            return value
            
        except Exception as e:
            logger.error(f"Failed to convert unit: {e}")
            return value
    
    def _get_base_unit(self, param_type: str) -> str:
        """Get base unit for parameter type"""
        base_units = {
            'resistance': 'ohm',
            'capacitance': 'F',
            'inductance': 'H',
            'voltage': 'V',
            'current': 'A',
            'power': 'W',
            'frequency': 'Hz',
            'temperature': 'C'
        }
        return base_units.get(param_type, '')
    
    def _matches_component_type(self, symbol: Dict[str, Any], component_type: str) -> bool:
        """Check if symbol matches component type"""
        try:
            reference = symbol.get('reference', '')
            
            if component_type in self.component_types:
                ref_prefixes = self.component_types[component_type]
                return any(reference.startswith(prefix) for prefix in ref_prefixes)
            
            # Check in name or category
            name = symbol.get('name', '').lower()
            category = symbol.get('category', '').lower()
            
            return (component_type.lower() in name or 
                    component_type.lower() in category)
            
        except Exception as e:
            logger.error(f"Failed to match component type: {e}")
            return False
    
    def _evaluate_filters(
        self, 
        parameters: List[ComponentParameter], 
        filters: List[ParametricFilter]
    ) -> Tuple[float, List[str]]:
        """Evaluate parametric filters against component parameters"""
        try:
            if not filters:
                return 1.0, []
            
            total_score = 0.0
            max_score = len(filters)
            match_reasons = []
            
            for filter_item in filters:
                param_name = filter_item.parameter
                operator = filter_item.operator
                filter_value = filter_item.value
                
                # Find matching parameters
                matching_params = [
                    p for p in parameters 
                    if p.name.lower() == param_name.lower()
                ]
                
                if not matching_params:
                    continue
                
                # Evaluate each matching parameter
                param_matched = False
                for param in matching_params:
                    if self._evaluate_single_filter(param, operator, filter_value, filter_item.unit):
                        param_matched = True
                        match_reasons.append(f"{param_name}: {param.value} {operator} {filter_value}")
                        break
                
                if param_matched:
                    total_score += 1.0
            
            final_score = total_score / max_score if max_score > 0 else 0.0
            return final_score, match_reasons
            
        except Exception as e:
            logger.error(f"Failed to evaluate filters: {e}")
            return 0.0, []
    
    def _evaluate_single_filter(
        self, 
        parameter: ComponentParameter, 
        operator: str, 
        filter_value: Any,
        filter_unit: Optional[str] = None
    ) -> bool:
        """Evaluate single filter against parameter"""
        try:
            param_value = parameter.value
            
            # Handle string parameters
            if isinstance(param_value, str):
                if operator == 'eq':
                    return param_value.lower() == str(filter_value).lower()
                elif operator == 'contains':
                    return str(filter_value).lower() in param_value.lower()
                elif operator == 'in':
                    return param_value.lower() in [str(v).lower() for v in filter_value]
                return False
            
            # Handle numeric parameters
            if isinstance(param_value, (int, float)):
                # Convert filter value to same unit if needed
                if filter_unit and parameter.unit != filter_unit:
                    # Would need unit conversion logic here
                    pass
                
                if operator == 'eq':
                    tolerance = parameter.tolerance or 0.1  # 10% default tolerance
                    return abs(param_value - float(filter_value)) <= (param_value * tolerance / 100)
                elif operator == 'gt':
                    return param_value > float(filter_value)
                elif operator == 'lt':
                    return param_value < float(filter_value)
                elif operator == 'gte':
                    return param_value >= float(filter_value)
                elif operator == 'lte':
                    return param_value <= float(filter_value)
                elif operator == 'range':
                    if isinstance(filter_value, list) and len(filter_value) == 2:
                        return filter_value[0] <= param_value <= filter_value[1]
                elif operator == 'in':
                    return param_value in filter_value
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to evaluate single filter: {e}")
            return False
    
    async def get_parameter_suggestions(self, component_type: Optional[str] = None) -> Dict[str, List[Any]]:
        """Get parameter value suggestions for filters"""
        try:
            suggestions = {
                'resistance': ['1', '10', '100', '1K', '10K', '100K', '1M'],
                'capacitance': ['1pF', '10pF', '100pF', '1nF', '10nF', '100nF', '1uF', '10uF'],
                'voltage': ['3.3V', '5V', '12V', '24V', '48V'],
                'current': ['1mA', '10mA', '100mA', '1A', '10A'],
                'power': ['0.125W', '0.25W', '0.5W', '1W', '2W', '5W'],
                'tolerance': ['1%', '5%', '10%', '20%'],
                'package': ['0402', '0603', '0805', '1206', 'SOT-23', 'SOIC-8', 'QFP-44'],
                'mounting': ['smd', 'through_hole']
            }
            
            # Add component-specific suggestions
            if component_type:
                if component_type == 'resistor':
                    suggestions['resistance'].extend(['470', '2.2K', '4.7K', '22K', '47K'])
                elif component_type == 'capacitor':
                    suggestions['capacitance'].extend(['22pF', '47pF', '220nF', '470nF'])
            
            return suggestions
            
        except Exception as e:
            logger.error(f"Failed to get parameter suggestions: {e}")
            return {}
    
    def get_supported_parameters(self) -> List[str]:
        """Get list of supported parameters for search"""
        return [
            'resistance', 'capacitance', 'inductance', 'voltage', 'current', 
            'power', 'frequency', 'tolerance', 'package', 'mounting', 
            'manufacturer', 'temperature'
        ]
    
    def get_supported_operators(self) -> List[str]:
        """Get list of supported filter operators"""
        return ['eq', 'gt', 'lt', 'gte', 'lte', 'range', 'in', 'contains']