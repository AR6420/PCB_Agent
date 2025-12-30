import re
import logging
from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import Enum
import math

from app.models.kicad_library import (
    Symbol, Footprint, ComponentCategory, BOMComponentMatch
)
from app.services.kicad_library_manager import KiCadLibraryManager

logger = logging.getLogger(__name__)


class MatchConfidence(Enum):
    EXACT = 1.0
    HIGH = 0.8
    MEDIUM = 0.6
    LOW = 0.4
    VERY_LOW = 0.2


@dataclass
class ComponentMatch:
    """Represents a match between a BOM component and library component"""
    symbol: Optional[Symbol] = None
    footprint: Optional[Footprint] = None
    confidence: float = 0.0
    match_type: str = "unknown"
    match_reasons: List[str] = None
    alternatives: List[Dict] = None
    
    def __post_init__(self):
        if self.match_reasons is None:
            self.match_reasons = []
        if self.alternatives is None:
            self.alternatives = []


class ComponentMatcher:
    """Intelligent component matcher for BOM to KiCad library matching"""
    
    def __init__(self, library_manager: KiCadLibraryManager):
        self.library_manager = library_manager
        
        # Reference designator patterns for component categories
        self.ref_patterns = {
            ComponentCategory.RESISTOR: [r'^R\d+', r'^RN\d+', r'^RP\d+'],
            ComponentCategory.CAPACITOR: [r'^C\d+', r'^CN\d+', r'^CP\d+'],
            ComponentCategory.INDUCTOR: [r'^L\d+', r'^LN\d+', r'^FB\d+'],
            ComponentCategory.DIODE: [r'^D\d+', r'^LED\d+', r'^Z\d+'],
            ComponentCategory.TRANSISTOR: [r'^Q\d+', r'^T\d+', r'^M\d+'],
            ComponentCategory.IC: [r'^U\d+', r'^IC\d+', r'^A\d+'],
            ComponentCategory.CONNECTOR: [r'^J\d+', r'^P\d+', r'^X\d+'],
            ComponentCategory.SWITCH: [r'^SW\d+', r'^S\d+', r'^BTN\d+'],
            ComponentCategory.RELAY: [r'^K\d+', r'^RY\d+', r'^RL\d+'],
            ComponentCategory.TRANSFORMER: [r'^T\d+', r'^TR\d+', r'^TF\d+'],
            ComponentCategory.CRYSTAL: [r'^Y\d+', r'^X\d+', r'^OSC\d+'],
            ComponentCategory.FUSE: [r'^F\d+', r'^FU\d+'],
            ComponentCategory.SENSOR: [r'^S\d+', r'^SENS\d+', r'^TH\d+'],
            ComponentCategory.POWER: [r'^PS\d+', r'^PWR\d+', r'^REG\d+'],
            ComponentCategory.MECHANICAL: [r'^MH\d+', r'^MP\d+', r'^H\d+'],
        }
        
        # Common component name variations
        self.name_variations = {
            # Resistors
            'resistor': ['res', 'r', 'resistance'],
            'res': ['resistor', 'r', 'resistance'],
            
            # Capacitors
            'capacitor': ['cap', 'c', 'capacitance'],
            'cap': ['capacitor', 'c', 'capacitance'],
            
            # Inductors
            'inductor': ['ind', 'l', 'inductance', 'coil'],
            'ind': ['inductor', 'l', 'inductance', 'coil'],
            
            # Diodes
            'diode': ['d', 'rectifier'],
            'led': ['light_emitting_diode', 'diode_led'],
            
            # Transistors
            'transistor': ['trans', 'q', 'bjt', 'fet'],
            'mosfet': ['mos', 'fet', 'transistor'],
            'bjt': ['transistor', 'bipolar'],
            
            # ICs
            'ic': ['integrated_circuit', 'chip', 'microcontroller'],
            'microcontroller': ['mcu', 'micro', 'controller', 'ic'],
            'amplifier': ['amp', 'opamp', 'operational_amplifier'],
            
            # Connectors
            'connector': ['conn', 'header', 'socket'],
            'header': ['conn', 'connector', 'pin_header'],
            
            # Switches
            'switch': ['sw', 'button', 'btn'],
            'button': ['btn', 'switch', 'sw'],
            
            # Crystals
            'crystal': ['xtal', 'oscillator', 'osc'],
            'oscillator': ['osc', 'crystal', 'xtal'],
        }
        
        # Package/footprint mappings
        self.package_mappings = {
            # SMD packages
            '0402': ['0402', '01005', '0201'],
            '0603': ['0603', '0402', '0805'],
            '0805': ['0805', '0603', '1206'],
            '1206': ['1206', '0805', '1210'],
            '1210': ['1210', '1206', '2010'],
            '2010': ['2010', '1210', '2512'],
            '2512': ['2512', '2010', '1812'],
            
            # Through-hole packages
            'dip': ['dip', 'pdip', 'cdip'],
            'soic': ['soic', 'so', 'sop'],
            'qfp': ['qfp', 'tqfp', 'lqfp'],
            'bga': ['bga', 'fbga', 'pbga'],
            'sot': ['sot', 'sot23', 'sot89'],
            'to': ['to', 'to92', 'to220', 'to247'],
            
            # Connectors
            'header': ['header', 'pin_header', 'connector'],
            'socket': ['socket', 'connector', 'receptacle'],
        }
        
        # Value parsing patterns
        self.value_patterns = {
            'resistance': r'(\d+(?:\.\d+)?)\s*([kmgKMG]?)[oΩ]?',
            'capacitance': r'(\d+(?:\.\d+)?)\s*([pnumkKMG]?)[fF]?',
            'inductance': r'(\d+(?:\.\d+)?)\s*([numkKMG]?)[hH]?',
            'voltage': r'(\d+(?:\.\d+)?)\s*[vV]',
            'current': r'(\d+(?:\.\d+)?)\s*[aA]',
            'power': r'(\d+(?:\.\d+)?)\s*[wW]',
            'frequency': r'(\d+(?:\.\d+)?)\s*([kmgKMG]?)[hH]z',
        }
        
        # Unit multipliers
        self.unit_multipliers = {
            'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3,
            'k': 1e3, 'K': 1e3, 'M': 1e6, 'G': 1e9
        }
    
    def match_component(self, component_name: str, 
                       reference: Optional[str] = None,
                       value: Optional[str] = None,
                       description: Optional[str] = None,
                       package: Optional[str] = None) -> ComponentMatch:
        """Match a BOM component to library symbols and footprints"""
        
        try:
            # Determine component category
            category = self._determine_category(component_name, reference, description)
            
            # Find matching symbols
            symbols = self._find_matching_symbols(
                component_name, category, reference, value, description
            )
            
            # Find matching footprints
            footprints = self._find_matching_footprints(
                component_name, category, package, value
            )
            
            # Calculate best match
            best_match = self._calculate_best_match(
                component_name, symbols, footprints, category, 
                reference, value, description, package
            )
            
            return best_match
            
        except Exception as e:
            logger.error(f"Error matching component {component_name}: {e}")
            return ComponentMatch(
                confidence=0.0,
                match_type="error",
                match_reasons=[f"Error during matching: {str(e)}"]
            )
    
    def _determine_category(self, component_name: str, 
                          reference: Optional[str] = None,
                          description: Optional[str] = None) -> ComponentCategory:
        """Determine component category from name, reference, and description"""
        
        # Check reference designator patterns
        if reference:
            for category, patterns in self.ref_patterns.items():
                for pattern in patterns:
                    if re.match(pattern, reference.upper()):
                        return category
        
        # Check component name
        name_lower = component_name.lower()
        for category in ComponentCategory:
            if category.value in name_lower:
                return category
        
        # Check name variations
        for key, variations in self.name_variations.items():
            if key in name_lower:
                for category in ComponentCategory:
                    if category.value in variations:
                        return category
        
        # Check description
        if description:
            desc_lower = description.lower()
            for category in ComponentCategory:
                if category.value in desc_lower:
                    return category
        
        return ComponentCategory.OTHER
    
    def _find_matching_symbols(self, component_name: str, 
                             category: ComponentCategory,
                             reference: Optional[str] = None,
                             value: Optional[str] = None,
                             description: Optional[str] = None) -> List[Symbol]:
        """Find matching symbols for a component"""
        
        # Search by category first
        symbols = self.library_manager.search_symbols("", category=category, max_results=100)
        
        # Filter by name similarity
        name_matches = []
        for symbol in symbols:
            similarity = self._calculate_name_similarity(component_name, symbol.name)
            if similarity > 0.3:  # Threshold for considering a match
                name_matches.append((symbol, similarity))
        
        # Sort by similarity
        name_matches.sort(key=lambda x: x[1], reverse=True)
        
        # Return top matches
        return [match[0] for match in name_matches[:20]]
    
    def _find_matching_footprints(self, component_name: str,
                                category: ComponentCategory,
                                package: Optional[str] = None,
                                value: Optional[str] = None) -> List[Footprint]:
        """Find matching footprints for a component"""
        
        # Search by category
        footprints = self.library_manager.search_footprints("", category=category, max_results=100)
        
        # If package is specified, filter by package
        if package:
            package_matches = []
            package_lower = package.lower()
            
            for footprint in footprints:
                footprint_name_lower = footprint.name.lower()
                
                # Direct package match
                if package_lower in footprint_name_lower:
                    package_matches.append((footprint, 0.9))
                    continue
                
                # Check package variations
                for pkg, variations in self.package_mappings.items():
                    if pkg in package_lower:
                        for variation in variations:
                            if variation in footprint_name_lower:
                                confidence = 0.8 if variation == pkg else 0.6
                                package_matches.append((footprint, confidence))
                                break
                        break
            
            # Sort by confidence
            package_matches.sort(key=lambda x: x[1], reverse=True)
            return [match[0] for match in package_matches[:10]]
        
        # Default: return top footprints for category
        return footprints[:10]
    
    def _calculate_name_similarity(self, name1: str, name2: str) -> float:
        """Calculate similarity between two component names"""
        
        # Normalize names
        name1_clean = self._normalize_name(name1)
        name2_clean = self._normalize_name(name2)
        
        # Exact match
        if name1_clean == name2_clean:
            return 1.0
        
        # Sequence matcher
        seq_similarity = SequenceMatcher(None, name1_clean, name2_clean).ratio()
        
        # Check for contained words
        words1 = set(name1_clean.split())
        words2 = set(name2_clean.split())
        
        if words1 and words2:
            word_similarity = len(words1 & words2) / len(words1 | words2)
        else:
            word_similarity = 0.0
        
        # Check name variations
        variation_bonus = 0.0
        for key, variations in self.name_variations.items():
            if key in name1_clean:
                for variation in variations:
                    if variation in name2_clean:
                        variation_bonus = 0.3
                        break
        
        # Combined similarity
        return min(1.0, seq_similarity * 0.6 + word_similarity * 0.4 + variation_bonus)
    
    def _normalize_name(self, name: str) -> str:
        """Normalize component name for comparison"""
        # Convert to lowercase
        name = name.lower()
        
        # Remove common prefixes/suffixes
        name = re.sub(r'^(smd|th|tht|smt)[-_]?', '', name)
        name = re.sub(r'[-_]?(smd|th|tht|smt)$', '', name)
        
        # Replace separators with spaces
        name = re.sub(r'[-_]+', ' ', name)
        
        # Remove extra spaces
        name = re.sub(r'\s+', ' ', name).strip()
        
        return name
    
    def _calculate_best_match(self, component_name: str,
                            symbols: List[Symbol],
                            footprints: List[Footprint],
                            category: ComponentCategory,
                            reference: Optional[str] = None,
                            value: Optional[str] = None,
                            description: Optional[str] = None,
                            package: Optional[str] = None) -> ComponentMatch:
        """Calculate the best overall match"""
        
        best_symbol = symbols[0] if symbols else None
        best_footprint = footprints[0] if footprints else None
        
        # Calculate confidence
        confidence = 0.0
        match_reasons = []
        match_type = "fuzzy"
        
        # Symbol matching confidence
        if best_symbol:
            symbol_similarity = self._calculate_name_similarity(component_name, best_symbol.name)
            confidence += symbol_similarity * 0.5
            
            if symbol_similarity > 0.8:
                match_reasons.append(f"High symbol name similarity ({symbol_similarity:.2f})")
                match_type = "high_similarity"
            elif symbol_similarity > 0.6:
                match_reasons.append(f"Good symbol name similarity ({symbol_similarity:.2f})")
            
            # Category match bonus
            if best_symbol.category == category:
                confidence += 0.2
                match_reasons.append("Symbol category matches")
            
            # Reference designator match
            if reference and best_symbol.reference:
                if reference[0].upper() == best_symbol.reference[0].upper():
                    confidence += 0.1
                    match_reasons.append("Reference designator prefix matches")
        
        # Footprint matching confidence
        if best_footprint:
            footprint_confidence = 0.3  # Base confidence for having a footprint
            
            # Package match bonus
            if package:
                package_lower = package.lower()
                footprint_name_lower = best_footprint.name.lower()
                
                if package_lower in footprint_name_lower:
                    footprint_confidence += 0.4
                    match_reasons.append("Package specification matches footprint")
                    match_type = "package_match"
            
            confidence += footprint_confidence
            
            # Category match bonus
            if best_footprint.category == category:
                confidence += 0.1
                match_reasons.append("Footprint category matches")
        
        # Value matching (for passive components)
        if value and best_symbol:
            value_match = self._match_component_value(value, best_symbol.value, category)
            if value_match > 0.5:
                confidence += 0.2
                match_reasons.append(f"Component value matches ({value_match:.2f})")
        
        # Penalty for missing components
        if not best_symbol:
            confidence *= 0.5
            match_reasons.append("No matching symbol found")
        
        if not best_footprint:
            confidence *= 0.8
            match_reasons.append("No matching footprint found")
        
        # Cap confidence
        confidence = min(1.0, confidence)
        
        # Prepare alternatives
        alternatives = []
        for symbol in symbols[1:5]:  # Top 4 alternatives
            alternatives.append({
                'type': 'symbol',
                'name': symbol.name,
                'library': symbol.library_name,
                'category': symbol.category.value,
                'similarity': self._calculate_name_similarity(component_name, symbol.name)
            })
        
        for footprint in footprints[1:5]:  # Top 4 alternatives
            alternatives.append({
                'type': 'footprint',
                'name': footprint.name,
                'library': footprint.library_name,
                'category': footprint.category.value,
                'pad_count': len(footprint.pads)
            })
        
        return ComponentMatch(
            symbol=best_symbol,
            footprint=best_footprint,
            confidence=confidence,
            match_type=match_type,
            match_reasons=match_reasons,
            alternatives=alternatives
        )
    
    def _match_component_value(self, bom_value: str, symbol_value: str, 
                             category: ComponentCategory) -> float:
        """Match component values for passive components"""
        
        if not bom_value or not symbol_value:
            return 0.0
        
        # Normalize values
        bom_value_clean = bom_value.lower().strip()
        symbol_value_clean = symbol_value.lower().strip()
        
        # Exact match
        if bom_value_clean == symbol_value_clean:
            return 1.0
        
        # For passive components, try to parse numeric values
        if category in [ComponentCategory.RESISTOR, ComponentCategory.CAPACITOR, ComponentCategory.INDUCTOR]:
            bom_numeric = self._parse_component_value(bom_value_clean, category)
            symbol_numeric = self._parse_component_value(symbol_value_clean, category)
            
            if bom_numeric and symbol_numeric:
                # Check if values are close (within 10% tolerance)
                if abs(bom_numeric - symbol_numeric) / max(bom_numeric, symbol_numeric) < 0.1:
                    return 0.9
                # Check if values are somewhat close (within 50% tolerance)
                elif abs(bom_numeric - symbol_numeric) / max(bom_numeric, symbol_numeric) < 0.5:
                    return 0.5
        
        # Fuzzy string matching
        return SequenceMatcher(None, bom_value_clean, symbol_value_clean).ratio()
    
    def _parse_component_value(self, value: str, category: ComponentCategory) -> Optional[float]:
        """Parse component value to numeric form"""
        
        try:
            if category == ComponentCategory.RESISTOR:
                pattern = self.value_patterns['resistance']
            elif category == ComponentCategory.CAPACITOR:
                pattern = self.value_patterns['capacitance']
            elif category == ComponentCategory.INDUCTOR:
                pattern = self.value_patterns['inductance']
            else:
                return None
            
            match = re.search(pattern, value)
            if match:
                numeric_value = float(match.group(1))
                multiplier_str = match.group(2) if len(match.groups()) > 1 else ''
                
                multiplier = self.unit_multipliers.get(multiplier_str, 1.0)
                return numeric_value * multiplier
            
            return None
            
        except Exception:
            return None
    
    def batch_match_components(self, components: List[Dict]) -> List[ComponentMatch]:
        """Match multiple components in batch"""
        
        matches = []
        for component in components:
            try:
                match = self.match_component(
                    component_name=component.get('name', ''),
                    reference=component.get('reference'),
                    value=component.get('value'),
                    description=component.get('description'),
                    package=component.get('package')
                )
                matches.append(match)
            except Exception as e:
                logger.error(f"Error matching component {component.get('name', 'unknown')}: {e}")
                matches.append(ComponentMatch(
                    confidence=0.0,
                    match_type="error",
                    match_reasons=[f"Error: {str(e)}"]
                ))
        
        return matches
    
    def get_match_statistics(self, matches: List[ComponentMatch]) -> Dict:
        """Get statistics for a batch of matches"""
        
        if not matches:
            return {}
        
        total_matches = len(matches)
        high_confidence = sum(1 for m in matches if m.confidence > 0.8)
        medium_confidence = sum(1 for m in matches if 0.5 <= m.confidence <= 0.8)
        low_confidence = sum(1 for m in matches if m.confidence < 0.5)
        
        symbols_matched = sum(1 for m in matches if m.symbol)
        footprints_matched = sum(1 for m in matches if m.footprint)
        
        return {
            'total_components': total_matches,
            'high_confidence_matches': high_confidence,
            'medium_confidence_matches': medium_confidence,
            'low_confidence_matches': low_confidence,
            'symbols_matched': symbols_matched,
            'footprints_matched': footprints_matched,
            'symbol_match_rate': symbols_matched / total_matches if total_matches > 0 else 0,
            'footprint_match_rate': footprints_matched / total_matches if total_matches > 0 else 0,
            'average_confidence': sum(m.confidence for m in matches) / total_matches if total_matches > 0 else 0
        }