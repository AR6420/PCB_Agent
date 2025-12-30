"""
Library-Aware Component Mapper

Maps BOM components to specific KiCad symbols and footprints using the KiCad library system.
Validates compatibility, handles component variants, and ensures proper library references.
"""

import logging
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum

from app.services.kicad_library_manager import KiCadLibraryManager
from app.services.component_matcher import ComponentMatcher, ComponentMatch
from app.services.library_search import LibrarySearchEngine, SearchQuery, SearchType
from app.services.component_recommender import ComponentRecommender, RecommendationContext
from app.models.kicad_library import Symbol, Footprint, ComponentCategory, ComponentMapping

logger = logging.getLogger(__name__)


class MappingConfidence(Enum):
    EXACT = "exact"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass
class LibraryComponentMapping:
    """Complete mapping between BOM component and KiCad library components"""
    # Input component data
    bom_component: Dict[str, Any]
    
    # Matched library components
    symbol: Optional[Symbol] = None
    footprint: Optional[Footprint] = None
    
    # Mapping confidence and reasoning
    symbol_confidence: float = 0.0
    footprint_confidence: float = 0.0
    overall_confidence: float = 0.0
    confidence_level: MappingConfidence = MappingConfidence.NONE
    
    # Mapping details
    symbol_match_reasons: List[str] = None
    footprint_match_reasons: List[str] = None
    compatibility_notes: List[str] = None
    
    # Alternative options
    symbol_alternatives: List[Symbol] = None
    footprint_alternatives: List[Footprint] = None
    
    # Validation results
    is_valid: bool = True
    validation_errors: List[str] = None
    validation_warnings: List[str] = None
    
    def __post_init__(self):
        if self.symbol_match_reasons is None:
            self.symbol_match_reasons = []
        if self.footprint_match_reasons is None:
            self.footprint_match_reasons = []
        if self.compatibility_notes is None:
            self.compatibility_notes = []
        if self.symbol_alternatives is None:
            self.symbol_alternatives = []
        if self.footprint_alternatives is None:
            self.footprint_alternatives = []
        if self.validation_errors is None:
            self.validation_errors = []
        if self.validation_warnings is None:
            self.validation_warnings = []


class LibraryComponentMapper:
    """Maps BOM components to KiCad library symbols and footprints"""
    
    def __init__(self, library_manager: KiCadLibraryManager):
        self.library_manager = library_manager
        self.component_matcher = ComponentMatcher(library_manager)
        self.search_engine = LibrarySearchEngine(library_manager)
        self.recommender = ComponentRecommender(library_manager, self.search_engine)
        
        # Confidence thresholds
        self.confidence_thresholds = {
            MappingConfidence.EXACT: 0.95,
            MappingConfidence.HIGH: 0.8,
            MappingConfidence.MEDIUM: 0.6,
            MappingConfidence.LOW: 0.3,
            MappingConfidence.NONE: 0.0
        }
        
        # Component compatibility rules
        self.compatibility_rules = {
            'pin_count_tolerance': 0,  # Exact pin count match required
            'package_size_tolerance': 0.1,  # 10% tolerance for package dimensions
            'voltage_rating_factor': 1.5,  # Component voltage rating should be 1.5x higher
            'power_rating_factor': 1.2,  # Component power rating should be 1.2x higher
        }
    
    def map_component(self, bom_component: Dict[str, Any]) -> LibraryComponentMapping:
        """Map a single BOM component to library symbols and footprints"""
        
        try:
            # Extract component information
            component_name = bom_component.get('name', '')
            reference = bom_component.get('reference', '')
            value = bom_component.get('value', '')
            description = bom_component.get('description', '')
            footprint = bom_component.get('footprint', '')
            manufacturer = bom_component.get('manufacturer', '')
            part_number = bom_component.get('part_number', '')
            
            # Use component matcher to find matches
            match = self.component_matcher.match_component(
                component_name=component_name or value,
                reference=reference,
                value=value,
                description=description,
                package=footprint
            )
            
            # Create mapping object
            mapping = LibraryComponentMapping(
                bom_component=bom_component,
                symbol=match.symbol,
                footprint=match.footprint,
                symbol_confidence=match.confidence if match.symbol else 0.0,
                footprint_confidence=match.confidence if match.footprint else 0.0,
                symbol_match_reasons=match.match_reasons if match.symbol else [],
                footprint_match_reasons=match.match_reasons if match.footprint else []
            )
            
            # Calculate overall confidence
            mapping.overall_confidence = self._calculate_overall_confidence(mapping)
            mapping.confidence_level = self._determine_confidence_level(mapping.overall_confidence)
            
            # Find alternatives if confidence is low
            if mapping.overall_confidence < 0.8:
                mapping.symbol_alternatives = self._find_symbol_alternatives(bom_component)
                mapping.footprint_alternatives = self._find_footprint_alternatives(bom_component)
            
            # Validate the mapping
            mapping = self._validate_mapping(mapping)
            
            # Add compatibility notes
            mapping.compatibility_notes = self._generate_compatibility_notes(mapping)
            
            return mapping
            
        except Exception as e:
            logger.error(f"Error mapping component {bom_component.get('name', 'unknown')}: {e}")
            return LibraryComponentMapping(
                bom_component=bom_component,
                is_valid=False,
                validation_errors=[f"Mapping error: {str(e)}"]
            )
    
    def map_components_batch(self, bom_components: List[Dict[str, Any]]) -> List[LibraryComponentMapping]:
        """Map multiple BOM components in batch"""
        
        mappings = []
        for component in bom_components:
            mapping = self.map_component(component)
            mappings.append(mapping)
        
        # Post-process for consistency
        mappings = self._post_process_mappings(mappings)
        
        return mappings
    
    def _calculate_overall_confidence(self, mapping: LibraryComponentMapping) -> float:
        """Calculate overall confidence score for the mapping"""
        
        # Base confidence from symbol and footprint matches
        symbol_weight = 0.6
        footprint_weight = 0.4
        
        confidence = (mapping.symbol_confidence * symbol_weight + 
                     mapping.footprint_confidence * footprint_weight)
        
        # Bonus for having both symbol and footprint
        if mapping.symbol and mapping.footprint:
            confidence += 0.1
        
        # Penalty for missing components
        if not mapping.symbol:
            confidence *= 0.5
        if not mapping.footprint:
            confidence *= 0.8
        
        return min(1.0, confidence)
    
    def _determine_confidence_level(self, confidence: float) -> MappingConfidence:
        """Determine confidence level from numeric confidence"""
        
        if confidence >= self.confidence_thresholds[MappingConfidence.EXACT]:
            return MappingConfidence.EXACT
        elif confidence >= self.confidence_thresholds[MappingConfidence.HIGH]:
            return MappingConfidence.HIGH
        elif confidence >= self.confidence_thresholds[MappingConfidence.MEDIUM]:
            return MappingConfidence.MEDIUM
        elif confidence >= self.confidence_thresholds[MappingConfidence.LOW]:
            return MappingConfidence.LOW
        else:
            return MappingConfidence.NONE
    
    def _find_symbol_alternatives(self, bom_component: Dict[str, Any]) -> List[Symbol]:
        """Find alternative symbols for a component"""
        
        alternatives = []
        
        # Get recommendations
        context = RecommendationContext(
            reference_designator=bom_component.get('reference'),
            component_value=bom_component.get('value'),
            package_preference=bom_component.get('footprint')
        )
        
        recommendations = self.recommender.recommend_symbol(context)
        
        # Extract symbols from recommendations
        for rec in recommendations[:5]:  # Top 5 alternatives
            if hasattr(rec.item, 'pins'):  # It's a symbol
                alternatives.append(rec.item)
        
        return alternatives
    
    def _find_footprint_alternatives(self, bom_component: Dict[str, Any]) -> List[Footprint]:
        """Find alternative footprints for a component"""
        
        alternatives = []
        
        # Get recommendations
        context = RecommendationContext(
            reference_designator=bom_component.get('reference'),
            component_value=bom_component.get('value'),
            package_preference=bom_component.get('footprint')
        )
        
        recommendations = self.recommender.recommend_footprint(context)
        
        # Extract footprints from recommendations
        for rec in recommendations[:5]:  # Top 5 alternatives
            if hasattr(rec.item, 'pads'):  # It's a footprint
                alternatives.append(rec.item)
        
        return alternatives
    
    def _validate_mapping(self, mapping: LibraryComponentMapping) -> LibraryComponentMapping:
        """Validate the component mapping"""
        
        # Check if we have essential components
        if not mapping.symbol:
            mapping.validation_warnings.append("No matching symbol found")
        
        if not mapping.footprint:
            mapping.validation_warnings.append("No matching footprint found")
        
        # Validate symbol-footprint compatibility
        if mapping.symbol and mapping.footprint:
            compatibility_result = self._check_symbol_footprint_compatibility(
                mapping.symbol, mapping.footprint
            )
            
            if not compatibility_result['compatible']:
                mapping.validation_errors.extend(compatibility_result['errors'])
                mapping.is_valid = False
            
            mapping.validation_warnings.extend(compatibility_result['warnings'])
        
        # Validate against BOM requirements
        bom_validation = self._validate_against_bom(mapping)
        mapping.validation_errors.extend(bom_validation['errors'])
        mapping.validation_warnings.extend(bom_validation['warnings'])
        
        if bom_validation['errors']:
            mapping.is_valid = False
        
        return mapping
    
    def _check_symbol_footprint_compatibility(self, symbol: Symbol, footprint: Footprint) -> Dict[str, Any]:
        """Check if symbol and footprint are compatible"""
        
        result = {
            'compatible': True,
            'errors': [],
            'warnings': []
        }
        
        # Check pin count compatibility
        symbol_pins = len(symbol.pins)
        footprint_pads = len(footprint.pads)
        
        if symbol_pins != footprint_pads:
            if abs(symbol_pins - footprint_pads) > self.compatibility_rules['pin_count_tolerance']:
                result['errors'].append(
                    f"Pin count mismatch: symbol has {symbol_pins} pins, footprint has {footprint_pads} pads"
                )
                result['compatible'] = False
            else:
                result['warnings'].append(
                    f"Minor pin count difference: symbol has {symbol_pins} pins, footprint has {footprint_pads} pads"
                )
        
        # Check category compatibility
        if symbol.category != footprint.category:
            result['warnings'].append(
                f"Category mismatch: symbol is {symbol.category.value}, footprint is {footprint.category.value}"
            )
        
        # Check footprint reference if symbol has one
        if symbol.footprint and footprint.name:
            if symbol.footprint.lower() not in footprint.name.lower():
                result['warnings'].append(
                    f"Footprint reference mismatch: symbol expects {symbol.footprint}, got {footprint.name}"
                )
        
        return result
    
    def _validate_against_bom(self, mapping: LibraryComponentMapping) -> Dict[str, Any]:
        """Validate mapping against BOM requirements"""
        
        result = {
            'errors': [],
            'warnings': []
        }
        
        bom_component = mapping.bom_component
        
        # Check reference designator compatibility
        if mapping.symbol and mapping.symbol.reference:
            bom_ref = bom_component.get('reference', '')
            if bom_ref and bom_ref[0].upper() != mapping.symbol.reference[0].upper():
                result['warnings'].append(
                    f"Reference designator type mismatch: BOM uses {bom_ref[0]}, symbol uses {mapping.symbol.reference[0]}"
                )
        
        # Check value compatibility
        bom_value = bom_component.get('value', '')
        if mapping.symbol and mapping.symbol.value and bom_value:
            if bom_value.lower() != mapping.symbol.value.lower():
                result['warnings'].append(
                    f"Value mismatch: BOM specifies {bom_value}, symbol has {mapping.symbol.value}"
                )
        
        # Check package compatibility
        bom_package = bom_component.get('footprint', '')
        if mapping.footprint and bom_package:
            if bom_package.lower() not in mapping.footprint.name.lower():
                result['warnings'].append(
                    f"Package mismatch: BOM specifies {bom_package}, footprint is {mapping.footprint.name}"
                )
        
        return result
    
    def _generate_compatibility_notes(self, mapping: LibraryComponentMapping) -> List[str]:
        """Generate compatibility notes for the mapping"""
        
        notes = []
        
        # Confidence-based notes
        if mapping.confidence_level == MappingConfidence.EXACT:
            notes.append("Exact match found - high confidence")
        elif mapping.confidence_level == MappingConfidence.HIGH:
            notes.append("Good match found - recommended")
        elif mapping.confidence_level == MappingConfidence.MEDIUM:
            notes.append("Reasonable match - verify before use")
        elif mapping.confidence_level == MappingConfidence.LOW:
            notes.append("Low confidence match - manual verification required")
        else:
            notes.append("No reliable match found - manual selection needed")
        
        # Symbol-specific notes
        if mapping.symbol:
            if mapping.symbol.category == ComponentCategory.IC:
                notes.append("IC component - verify pin assignments")
            elif mapping.symbol.category == ComponentCategory.CONNECTOR:
                notes.append("Connector - verify pin count and arrangement")
            elif mapping.symbol.category in [ComponentCategory.TRANSISTOR, ComponentCategory.DIODE]:
                notes.append("Semiconductor - verify electrical characteristics")
        
        # Footprint-specific notes
        if mapping.footprint:
            if len(mapping.footprint.pads) > 20:
                notes.append("Complex footprint - verify pad assignments")
            
            # Check for common package types
            fp_name = mapping.footprint.name.lower()
            if 'bga' in fp_name:
                notes.append("BGA package - requires advanced PCB design")
            elif 'qfn' in fp_name or 'dfn' in fp_name:
                notes.append("QFN/DFN package - verify thermal pad connection")
            elif 'sot' in fp_name:
                notes.append("SOT package - verify pin orientation")
        
        return notes
    
    def _post_process_mappings(self, mappings: List[LibraryComponentMapping]) -> List[LibraryComponentMapping]:
        """Post-process mappings for consistency and optimization"""
        
        # Check for duplicate reference designators
        ref_counts = {}
        for mapping in mappings:
            ref = mapping.bom_component.get('reference', '')
            if ref:
                ref_counts[ref] = ref_counts.get(ref, 0) + 1
        
        # Flag duplicates
        for mapping in mappings:
            ref = mapping.bom_component.get('reference', '')
            if ref and ref_counts.get(ref, 0) > 1:
                mapping.validation_warnings.append(f"Duplicate reference designator: {ref}")
        
        # Optimize library usage - prefer commonly used libraries
        library_usage = {}
        for mapping in mappings:
            if mapping.symbol:
                lib = mapping.symbol.library_name
                library_usage[lib] = library_usage.get(lib, 0) + 1
        
        # Add optimization notes
        for mapping in mappings:
            if mapping.symbol:
                lib = mapping.symbol.library_name
                usage = library_usage.get(lib, 0)
                if usage == 1:
                    mapping.compatibility_notes.append(f"Library {lib} used only once - consider alternatives")
        
        return mappings
    
    def get_mapping_summary(self, mappings: List[LibraryComponentMapping]) -> Dict[str, Any]:
        """Generate summary statistics for mappings"""
        
        if not mappings:
            return {}
        
        total_components = len(mappings)
        
        # Count by confidence level
        confidence_counts = {level: 0 for level in MappingConfidence}
        for mapping in mappings:
            confidence_counts[mapping.confidence_level] += 1
        
        # Count validation results
        valid_mappings = sum(1 for m in mappings if m.is_valid)
        with_errors = sum(1 for m in mappings if m.validation_errors)
        with_warnings = sum(1 for m in mappings if m.validation_warnings)
        
        # Count matches
        with_symbols = sum(1 for m in mappings if m.symbol)
        with_footprints = sum(1 for m in mappings if m.footprint)
        complete_mappings = sum(1 for m in mappings if m.symbol and m.footprint)
        
        # Calculate average confidence
        avg_confidence = sum(m.overall_confidence for m in mappings) / total_components
        
        # Library usage
        symbol_libraries = {}
        footprint_libraries = {}
        
        for mapping in mappings:
            if mapping.symbol:
                lib = mapping.symbol.library_name
                symbol_libraries[lib] = symbol_libraries.get(lib, 0) + 1
            
            if mapping.footprint:
                lib = mapping.footprint.library_name
                footprint_libraries[lib] = footprint_libraries.get(lib, 0) + 1
        
        return {
            'total_components': total_components,
            'confidence_distribution': {level.value: count for level, count in confidence_counts.items()},
            'validation_summary': {
                'valid_mappings': valid_mappings,
                'with_errors': with_errors,
                'with_warnings': with_warnings,
                'error_rate': with_errors / total_components,
                'warning_rate': with_warnings / total_components
            },
            'match_summary': {
                'with_symbols': with_symbols,
                'with_footprints': with_footprints,
                'complete_mappings': complete_mappings,
                'symbol_match_rate': with_symbols / total_components,
                'footprint_match_rate': with_footprints / total_components,
                'complete_match_rate': complete_mappings / total_components
            },
            'average_confidence': avg_confidence,
            'library_usage': {
                'symbol_libraries': symbol_libraries,
                'footprint_libraries': footprint_libraries,
                'total_symbol_libraries': len(symbol_libraries),
                'total_footprint_libraries': len(footprint_libraries)
            }
        }
    
    def optimize_library_usage(self, mappings: List[LibraryComponentMapping]) -> List[LibraryComponentMapping]:
        """Optimize library usage to minimize the number of required libraries"""
        
        # This could implement logic to prefer symbols/footprints from commonly used libraries
        # For now, just return the mappings as-is
        return mappings
    
    def export_mapping_report(self, mappings: List[LibraryComponentMapping]) -> str:
        """Export a detailed mapping report"""
        
        report = "# Library Component Mapping Report\n\n"
        
        # Summary
        summary = self.get_mapping_summary(mappings)
        report += f"## Summary\n"
        report += f"- Total Components: {summary['total_components']}\n"
        report += f"- Complete Mappings: {summary['match_summary']['complete_mappings']}\n"
        report += f"- Average Confidence: {summary['average_confidence']:.2f}\n\n"
        
        # Detailed mappings
        report += "## Detailed Mappings\n\n"
        
        for i, mapping in enumerate(mappings, 1):
            bom = mapping.bom_component
            report += f"### {i}. {bom.get('reference', 'Unknown')}\n"
            report += f"- **Value**: {bom.get('value', 'N/A')}\n"
            report += f"- **Confidence**: {mapping.confidence_level.value} ({mapping.overall_confidence:.2f})\n"
            
            if mapping.symbol:
                report += f"- **Symbol**: {mapping.symbol.library_name}:{mapping.symbol.name}\n"
            
            if mapping.footprint:
                report += f"- **Footprint**: {mapping.footprint.library_name}:{mapping.footprint.name}\n"
            
            if mapping.validation_errors:
                report += f"- **Errors**: {', '.join(mapping.validation_errors)}\n"
            
            if mapping.validation_warnings:
                report += f"- **Warnings**: {', '.join(mapping.validation_warnings)}\n"
            
            report += "\n"
        
        return report