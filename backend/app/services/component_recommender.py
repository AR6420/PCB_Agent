import re
import logging
from typing import Dict, List, Optional, Tuple, Set, Union
from dataclasses import dataclass
from collections import defaultdict, Counter
from enum import Enum
import json

from app.models.kicad_library import (
    Symbol, Footprint, ComponentCategory, ComponentMapping
)
from app.services.kicad_library_manager import KiCadLibraryManager
from app.services.library_search import LibrarySearchEngine, SearchQuery, SearchType

logger = logging.getLogger(__name__)


class RecommendationType(Enum):
    SYMBOL = "symbol"
    FOOTPRINT = "footprint"
    ALTERNATIVE = "alternative"
    UPGRADE = "upgrade"
    REPLACEMENT = "replacement"


@dataclass
class ComponentRecommendation:
    """Component recommendation with reasoning"""
    item: Union[Symbol, Footprint]
    recommendation_type: RecommendationType
    confidence: float
    reasons: List[str]
    compatibility_notes: Optional[str] = None
    popularity_score: float = 0.0
    
    def __post_init__(self):
        if not self.reasons:
            self.reasons = []


@dataclass
class RecommendationContext:
    """Context for making recommendations"""
    reference_designator: Optional[str] = None
    component_value: Optional[str] = None
    package_preference: Optional[str] = None
    voltage_rating: Optional[str] = None
    power_rating: Optional[str] = None
    temperature_range: Optional[str] = None
    application_notes: Optional[str] = None
    existing_components: List[str] = None
    
    def __post_init__(self):
        if self.existing_components is None:
            self.existing_components = []


class ComponentRecommender:
    """Intelligent component recommender system"""
    
    def __init__(self, library_manager: KiCadLibraryManager, search_engine: LibrarySearchEngine):
        self.library_manager = library_manager
        self.search_engine = search_engine
        
        # Reference designator patterns and their typical symbols
        self.ref_symbol_patterns = {
            'R': ['R', 'R_Small', 'R_Pack', 'R_Network', 'R_Shunt', 'R_Variable'],
            'C': ['C', 'C_Small', 'C_Polarized', 'C_Variable', 'C_Trimmer'],
            'L': ['L', 'L_Small', 'L_Core_Ferrite', 'L_Coupled', 'FB'],
            'D': ['D', 'D_Schottky', 'D_Zener', 'D_TVS', 'D_Bridge'],
            'LED': ['LED', 'LED_Small', 'LED_Dual', 'LED_RGB', 'LED_RGBA'],
            'Q': ['Q_NPN', 'Q_PNP', 'Q_NMOS', 'Q_PMOS', 'Q_Dual_NPN'],
            'U': ['Amplifier', 'Microcontroller', 'Regulator', 'Comparator'],
            'J': ['Conn_01x02', 'Conn_01x04', 'Conn_02x05', 'USB_B', 'RJ45'],
            'SW': ['SW_Push', 'SW_DIP', 'SW_Rotary', 'SW_Toggle'],
            'Y': ['Crystal', 'Crystal_GND2', 'Crystal_GND24', 'Resonator'],
            'F': ['Fuse', 'Polyfuse', 'Fuse_Small'],
        }
        
        # Common footprint families and their alternatives
        self.footprint_families = {
            # SMD resistors/capacitors
            '0402': ['0402', '0603', '0805', '1206'],
            '0603': ['0603', '0402', '0805', '1206'],
            '0805': ['0805', '0603', '1206', '1210'],
            '1206': ['1206', '0805', '1210', '2010'],
            
            # SMD packages
            'SOT-23': ['SOT-23', 'SOT-23-5', 'SOT-23-6', 'SOT-323'],
            'SOIC-8': ['SOIC-8', 'MSOP-8', 'TSSOP-8', 'SO-8'],
            'QFP-32': ['QFP-32', 'TQFP-32', 'LQFP-32', 'QFN-32'],
            'BGA-144': ['BGA-144', 'FBGA-144', 'PBGA-144', 'LFBGA-144'],
            
            # Through-hole
            'DIP-8': ['DIP-8', 'PDIP-8', 'CDIP-8', 'SOIC-8'],
            'TO-220': ['TO-220', 'TO-220AB', 'TO-220AC', 'TO-263'],
            'TO-92': ['TO-92', 'TO-226', 'SOT-54'],
            
            # Connectors
            'Pin_Header_Straight': ['Pin_Header_Straight', 'Pin_Header_Angled', 'Socket_Strip'],
            'USB_B': ['USB_B', 'USB_A', 'USB_Mini', 'USB_Micro'],
        }
        
        # Common component values and their alternatives
        self.standard_values = {
            'resistor': {
                'e12': [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2],
                'e24': [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1],
                'common': [10, 22, 47, 100, 220, 470, 1000, 2200, 4700, 10000, 22000, 47000, 100000]
            },
            'capacitor': {
                'common': [1e-12, 10e-12, 100e-12, 1e-9, 10e-9, 100e-9, 1e-6, 10e-6, 100e-6, 1e-3, 10e-3]
            }
        }
        
        # Obsolete parts and their replacements
        self.obsolete_replacements = {
            # Example obsolete parts - this would be expanded from a real database
            'LM741': ['LM358', 'TL071', 'MCP6001'],
            '7805': ['AMS1117-5.0', 'AP2210N-5.0', 'MCP1700-5002E'],
            '555': ['TLC555', 'LMC555', 'ICM7555'],
            '2N2222': ['BC547', 'BC337', 'MMBT2222'],
            '1N4148': ['1N4148W', 'BAV99', 'BAS16'],
        }
        
        # Load popularity data (would be from usage analytics)
        self.popularity_data = self._load_popularity_data()
    
    def recommend_symbol(self, context: RecommendationContext) -> List[ComponentRecommendation]:
        """Recommend symbols based on reference designator and context"""
        
        recommendations = []
        
        try:
            # Get reference prefix
            ref_prefix = self._extract_ref_prefix(context.reference_designator)
            
            # Get symbol candidates based on reference
            symbol_candidates = self._get_symbol_candidates(ref_prefix, context)
            
            # Score and rank candidates
            for symbol in symbol_candidates:
                confidence = self._calculate_symbol_confidence(symbol, context)
                reasons = self._get_symbol_reasons(symbol, context)
                popularity = self._get_popularity_score(symbol.name)
                
                recommendations.append(ComponentRecommendation(
                    item=symbol,
                    recommendation_type=RecommendationType.SYMBOL,
                    confidence=confidence,
                    reasons=reasons,
                    popularity_score=popularity
                ))
            
            # Sort by confidence and popularity
            recommendations.sort(key=lambda x: (x.confidence, x.popularity_score), reverse=True)
            
            return recommendations[:10]  # Top 10 recommendations
            
        except Exception as e:
            logger.error(f"Error recommending symbols: {e}")
            return []
    
    def recommend_footprint(self, context: RecommendationContext, 
                          symbol: Optional[Symbol] = None) -> List[ComponentRecommendation]:
        """Recommend footprints based on component value and context"""
        
        recommendations = []
        
        try:
            # Get footprint candidates
            footprint_candidates = self._get_footprint_candidates(context, symbol)
            
            # Score and rank candidates
            for footprint in footprint_candidates:
                confidence = self._calculate_footprint_confidence(footprint, context, symbol)
                reasons = self._get_footprint_reasons(footprint, context, symbol)
                popularity = self._get_popularity_score(footprint.name)
                
                recommendations.append(ComponentRecommendation(
                    item=footprint,
                    recommendation_type=RecommendationType.FOOTPRINT,
                    confidence=confidence,
                    reasons=reasons,
                    popularity_score=popularity
                ))
            
            # Sort by confidence and popularity
            recommendations.sort(key=lambda x: (x.confidence, x.popularity_score), reverse=True)
            
            return recommendations[:10]  # Top 10 recommendations
            
        except Exception as e:
            logger.error(f"Error recommending footprints: {e}")
            return []
    
    def recommend_alternatives(self, component_name: str, 
                             category: Optional[ComponentCategory] = None) -> List[ComponentRecommendation]:
        """Recommend alternative components"""
        
        recommendations = []
        
        try:
            # Search for similar components
            query = SearchQuery(
                query=component_name,
                search_type=SearchType.SYMBOLS,
                categories=[category] if category else [],
                max_results=20
            )
            
            search_results = self.search_engine.search(query)
            
            for symbol in search_results.symbols:
                # Skip exact match
                if symbol.name.lower() == component_name.lower():
                    continue
                
                confidence = self._calculate_alternative_confidence(symbol, component_name)
                reasons = self._get_alternative_reasons(symbol, component_name)
                
                recommendations.append(ComponentRecommendation(
                    item=symbol,
                    recommendation_type=RecommendationType.ALTERNATIVE,
                    confidence=confidence,
                    reasons=reasons,
                    popularity_score=self._get_popularity_score(symbol.name)
                ))
            
            # Sort by confidence
            recommendations.sort(key=lambda x: x.confidence, reverse=True)
            
            return recommendations[:5]  # Top 5 alternatives
            
        except Exception as e:
            logger.error(f"Error recommending alternatives: {e}")
            return []
    
    def recommend_replacements(self, obsolete_part: str) -> List[ComponentRecommendation]:
        """Recommend replacements for obsolete parts"""
        
        recommendations = []
        
        try:
            # Check if part is in obsolete database
            if obsolete_part in self.obsolete_replacements:
                replacement_names = self.obsolete_replacements[obsolete_part]
                
                for replacement_name in replacement_names:
                    # Search for the replacement
                    query = SearchQuery(
                        query=replacement_name,
                        search_type=SearchType.SYMBOLS,
                        max_results=5
                    )
                    
                    search_results = self.search_engine.search(query)
                    
                    for symbol in search_results.symbols:
                        recommendations.append(ComponentRecommendation(
                            item=symbol,
                            recommendation_type=RecommendationType.REPLACEMENT,
                            confidence=0.9,  # High confidence for known replacements
                            reasons=[f"Recommended replacement for obsolete {obsolete_part}"],
                            compatibility_notes=f"Pin-compatible replacement for {obsolete_part}",
                            popularity_score=self._get_popularity_score(symbol.name)
                        ))
            
            # If no specific replacement found, search for similar components
            if not recommendations:
                alternatives = self.recommend_alternatives(obsolete_part)
                for alt in alternatives:
                    alt.recommendation_type = RecommendationType.REPLACEMENT
                    alt.compatibility_notes = "Alternative component - verify compatibility"
                    recommendations.append(alt)
            
            return recommendations[:5]
            
        except Exception as e:
            logger.error(f"Error recommending replacements: {e}")
            return []
    
    def recommend_upgrades(self, current_component: str, 
                         improvement_criteria: List[str]) -> List[ComponentRecommendation]:
        """Recommend component upgrades based on criteria"""
        
        recommendations = []
        
        try:
            # Get current component info
            query = SearchQuery(
                query=current_component,
                search_type=SearchType.SYMBOLS,
                max_results=10
            )
            
            search_results = self.search_engine.search(query)
            
            if not search_results.symbols:
                return recommendations
            
            current_symbol = search_results.symbols[0]
            
            # Find potential upgrades in the same category
            category_query = SearchQuery(
                query="",
                search_type=SearchType.SYMBOLS,
                categories=[current_symbol.category],
                max_results=50
            )
            
            category_results = self.search_engine.search(category_query)
            
            for symbol in category_results.symbols:
                # Skip the current component
                if symbol.name == current_symbol.name:
                    continue
                
                confidence = self._calculate_upgrade_confidence(
                    symbol, current_symbol, improvement_criteria
                )
                
                if confidence > 0.3:  # Only recommend if reasonably confident
                    reasons = self._get_upgrade_reasons(
                        symbol, current_symbol, improvement_criteria
                    )
                    
                    recommendations.append(ComponentRecommendation(
                        item=symbol,
                        recommendation_type=RecommendationType.UPGRADE,
                        confidence=confidence,
                        reasons=reasons,
                        compatibility_notes=self._get_compatibility_notes(symbol, current_symbol),
                        popularity_score=self._get_popularity_score(symbol.name)
                    ))
            
            # Sort by confidence
            recommendations.sort(key=lambda x: x.confidence, reverse=True)
            
            return recommendations[:5]
            
        except Exception as e:
            logger.error(f"Error recommending upgrades: {e}")
            return []
    
    def _extract_ref_prefix(self, reference: Optional[str]) -> str:
        """Extract reference designator prefix"""
        if not reference:
            return ""
        
        # Extract alphabetic prefix
        match = re.match(r'^([A-Z]+)', reference.upper())
        return match.group(1) if match else ""
    
    def _get_symbol_candidates(self, ref_prefix: str, context: RecommendationContext) -> List[Symbol]:
        """Get symbol candidates based on reference prefix"""
        
        candidates = []
        
        # Get symbols based on reference prefix
        if ref_prefix in self.ref_symbol_patterns:
            for pattern in self.ref_symbol_patterns[ref_prefix]:
                query = SearchQuery(
                    query=pattern,
                    search_type=SearchType.SYMBOLS,
                    max_results=10
                )
                
                results = self.search_engine.search(query)
                candidates.extend(results.symbols)
        
        # Remove duplicates
        seen = set()
        unique_candidates = []
        for candidate in candidates:
            if candidate.name not in seen:
                seen.add(candidate.name)
                unique_candidates.append(candidate)
        
        return unique_candidates
    
    def _get_footprint_candidates(self, context: RecommendationContext, 
                                symbol: Optional[Symbol] = None) -> List[Footprint]:
        """Get footprint candidates based on context"""
        
        candidates = []
        
        # If symbol has footprint reference, use it
        if symbol and symbol.footprint:
            query = SearchQuery(
                query=symbol.footprint,
                search_type=SearchType.FOOTPRINTS,
                max_results=10
            )
            results = self.search_engine.search(query)
            candidates.extend(results.footprints)
        
        # If package preference is specified
        if context.package_preference:
            query = SearchQuery(
                query=context.package_preference,
                search_type=SearchType.FOOTPRINTS,
                max_results=20
            )
            results = self.search_engine.search(query)
            candidates.extend(results.footprints)
        
        # Get category-based candidates
        if symbol:
            category_query = SearchQuery(
                query="",
                search_type=SearchType.FOOTPRINTS,
                categories=[symbol.category],
                max_results=30
            )
            results = self.search_engine.search(category_query)
            candidates.extend(results.footprints)
        
        # Remove duplicates
        seen = set()
        unique_candidates = []
        for candidate in candidates:
            if candidate.name not in seen:
                seen.add(candidate.name)
                unique_candidates.append(candidate)
        
        return unique_candidates
    
    def _calculate_symbol_confidence(self, symbol: Symbol, context: RecommendationContext) -> float:
        """Calculate confidence score for symbol recommendation"""
        
        confidence = 0.0
        
        # Reference designator match
        if context.reference_designator:
            ref_prefix = self._extract_ref_prefix(context.reference_designator)
            if ref_prefix and symbol.reference and symbol.reference.startswith(ref_prefix):
                confidence += 0.4
        
        # Value match
        if context.component_value and symbol.value:
            if context.component_value.lower() in symbol.value.lower():
                confidence += 0.3
        
        # Category relevance
        if symbol.category != ComponentCategory.OTHER:
            confidence += 0.2
        
        # Popularity bonus
        popularity = self._get_popularity_score(symbol.name)
        confidence += popularity * 0.1
        
        return min(1.0, confidence)
    
    def _calculate_footprint_confidence(self, footprint: Footprint, 
                                     context: RecommendationContext,
                                     symbol: Optional[Symbol] = None) -> float:
        """Calculate confidence score for footprint recommendation"""
        
        confidence = 0.0
        
        # Symbol footprint reference match
        if symbol and symbol.footprint:
            if symbol.footprint.lower() in footprint.name.lower():
                confidence += 0.5
        
        # Package preference match
        if context.package_preference:
            if context.package_preference.lower() in footprint.name.lower():
                confidence += 0.4
        
        # Category match
        if symbol and footprint.category == symbol.category:
            confidence += 0.2
        
        # Popularity bonus
        popularity = self._get_popularity_score(footprint.name)
        confidence += popularity * 0.1
        
        return min(1.0, confidence)
    
    def _calculate_alternative_confidence(self, symbol: Symbol, original_name: str) -> float:
        """Calculate confidence for alternative component"""
        
        # Basic similarity
        from difflib import SequenceMatcher
        similarity = SequenceMatcher(None, symbol.name.lower(), original_name.lower()).ratio()
        
        # Boost for same category
        confidence = similarity * 0.7
        
        # Popularity bonus
        popularity = self._get_popularity_score(symbol.name)
        confidence += popularity * 0.3
        
        return min(1.0, confidence)
    
    def _calculate_upgrade_confidence(self, symbol: Symbol, current_symbol: Symbol,
                                    improvement_criteria: List[str]) -> float:
        """Calculate confidence for component upgrade"""
        
        confidence = 0.0
        
        # Same category
        if symbol.category == current_symbol.category:
            confidence += 0.3
        
        # More pins (for ICs) could indicate more features
        if symbol.category == ComponentCategory.IC:
            if len(symbol.pins) > len(current_symbol.pins):
                confidence += 0.2
        
        # Check improvement criteria
        for criterion in improvement_criteria:
            if criterion.lower() in symbol.name.lower() or \
               (symbol.description and criterion.lower() in symbol.description.lower()):
                confidence += 0.2
        
        # Popularity bonus
        popularity = self._get_popularity_score(symbol.name)
        confidence += popularity * 0.1
        
        return min(1.0, confidence)
    
    def _get_symbol_reasons(self, symbol: Symbol, context: RecommendationContext) -> List[str]:
        """Get reasons for symbol recommendation"""
        
        reasons = []
        
        if context.reference_designator:
            ref_prefix = self._extract_ref_prefix(context.reference_designator)
            if ref_prefix and symbol.reference and symbol.reference.startswith(ref_prefix):
                reasons.append(f"Matches reference designator pattern ({ref_prefix})")
        
        if context.component_value and symbol.value:
            if context.component_value.lower() in symbol.value.lower():
                reasons.append("Component value matches")
        
        if symbol.category != ComponentCategory.OTHER:
            reasons.append(f"Appropriate for {symbol.category.value} applications")
        
        popularity = self._get_popularity_score(symbol.name)
        if popularity > 0.5:
            reasons.append("Popular/commonly used component")
        
        return reasons
    
    def _get_footprint_reasons(self, footprint: Footprint, 
                             context: RecommendationContext,
                             symbol: Optional[Symbol] = None) -> List[str]:
        """Get reasons for footprint recommendation"""
        
        reasons = []
        
        if symbol and symbol.footprint:
            if symbol.footprint.lower() in footprint.name.lower():
                reasons.append("Matches symbol footprint reference")
        
        if context.package_preference:
            if context.package_preference.lower() in footprint.name.lower():
                reasons.append("Matches package preference")
        
        if symbol and footprint.category == symbol.category:
            reasons.append(f"Appropriate for {footprint.category.value} components")
        
        if len(footprint.pads) > 0:
            reasons.append(f"Has {len(footprint.pads)} pads")
        
        return reasons
    
    def _get_alternative_reasons(self, symbol: Symbol, original_name: str) -> List[str]:
        """Get reasons for alternative recommendation"""
        
        reasons = []
        
        # Basic similarity
        from difflib import SequenceMatcher
        similarity = SequenceMatcher(None, symbol.name.lower(), original_name.lower()).ratio()
        
        if similarity > 0.7:
            reasons.append("Similar component name")
        
        if symbol.category != ComponentCategory.OTHER:
            reasons.append(f"Same category ({symbol.category.value})")
        
        return reasons
    
    def _get_upgrade_reasons(self, symbol: Symbol, current_symbol: Symbol,
                           improvement_criteria: List[str]) -> List[str]:
        """Get reasons for upgrade recommendation"""
        
        reasons = []
        
        if symbol.category == current_symbol.category:
            reasons.append("Same component category")
        
        if symbol.category == ComponentCategory.IC:
            if len(symbol.pins) > len(current_symbol.pins):
                reasons.append("More pins/features available")
        
        for criterion in improvement_criteria:
            if criterion.lower() in symbol.name.lower():
                reasons.append(f"Meets '{criterion}' requirement")
        
        return reasons
    
    def _get_compatibility_notes(self, symbol: Symbol, current_symbol: Symbol) -> str:
        """Get compatibility notes for component upgrade"""
        
        notes = []
        
        if symbol.category == current_symbol.category:
            notes.append("Same component category")
        
        if len(symbol.pins) != len(current_symbol.pins):
            notes.append(f"Pin count differs: {len(symbol.pins)} vs {len(current_symbol.pins)}")
        
        if symbol.reference != current_symbol.reference:
            notes.append("Different reference designator")
        
        return "; ".join(notes) if notes else "Verify pin compatibility"
    
    def _get_popularity_score(self, component_name: str) -> float:
        """Get popularity score for component"""
        
        # This would be based on actual usage data
        # For now, use simple heuristics
        
        common_components = [
            'r', 'c', 'led', 'gnd', 'vcc', '555', 'lm358', 'bc547',
            'arduino', 'esp32', 'stm32', 'atmega', 'pic', 'lm7805'
        ]
        
        name_lower = component_name.lower()
        
        for common in common_components:
            if common in name_lower:
                return 0.8
        
        # Default popularity based on name patterns
        if len(component_name) < 10:  # Shorter names are often more standard
            return 0.6
        
        return 0.3
    
    def _load_popularity_data(self) -> Dict[str, float]:
        """Load component popularity data"""
        
        # This would load from a real database or analytics service
        # For now, return empty dict
        return {}
    
    def batch_recommend(self, components: List[RecommendationContext]) -> List[List[ComponentRecommendation]]:
        """Recommend components for multiple contexts in batch"""
        
        recommendations = []
        
        for context in components:
            symbol_recs = self.recommend_symbol(context)
            footprint_recs = self.recommend_footprint(context)
            
            # Combine recommendations
            combined_recs = symbol_recs + footprint_recs
            recommendations.append(combined_recs)
        
        return recommendations
    
    def get_recommendation_summary(self, recommendations: List[ComponentRecommendation]) -> Dict:
        """Get summary statistics for recommendations"""
        
        if not recommendations:
            return {}
        
        total_recs = len(recommendations)
        high_confidence = sum(1 for r in recommendations if r.confidence > 0.8)
        medium_confidence = sum(1 for r in recommendations if 0.5 <= r.confidence <= 0.8)
        low_confidence = sum(1 for r in recommendations if r.confidence < 0.5)
        
        by_type = defaultdict(int)
        for rec in recommendations:
            by_type[rec.recommendation_type.value] += 1
        
        return {
            'total_recommendations': total_recs,
            'high_confidence_count': high_confidence,
            'medium_confidence_count': medium_confidence,
            'low_confidence_count': low_confidence,
            'average_confidence': sum(r.confidence for r in recommendations) / total_recs,
            'by_type': dict(by_type)
        }