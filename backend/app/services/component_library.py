"""
Component library service for symbol and footprint resolution.
Provides standardized component mapping and symbol library integration.
"""

import re
import json
from typing import Dict, List, Optional, Tuple, Set, Any
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
import logging
from difflib import SequenceMatcher
import asyncio
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)


class ComponentType(Enum):
    """Standard component types."""
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    INDUCTOR = "inductor"
    DIODE = "diode"
    TRANSISTOR = "transistor"
    IC = "ic"
    CONNECTOR = "connector"
    SWITCH = "switch"
    RELAY = "relay"
    TRANSFORMER = "transformer"
    FUSE = "fuse"
    CRYSTAL = "crystal"
    LED = "led"
    TEST_POINT = "test_point"
    JUMPER = "jumper"
    UNKNOWN = "unknown"


@dataclass
class FootprintInfo:
    """Footprint information."""
    name: str
    library: str
    package_type: str
    dimensions: str
    pitch: float
    description: str
    aliases: List[str]
    mounting_type: str  # SMD, THT, etc.


@dataclass
class SymbolInfo:
    """Symbol information."""
    name: str
    library: str
    component_type: ComponentType
    pin_count: int
    description: str
    aliases: List[str]
    properties: List[str]


@dataclass
class ComponentMapping:
    """Component mapping result."""
    reference: str
    component_type: ComponentType
    symbol: SymbolInfo
    footprint: FootprintInfo
    confidence: float
    alternatives: List[Tuple[SymbolInfo, FootprintInfo, float]]


class ComponentTypeDetector:
    """Detect component type from reference designator and value."""
    
    # Reference prefix to component type mapping
    REF_TYPE_MAP = {
        'R': ComponentType.RESISTOR,
        'C': ComponentType.CAPACITOR,
        'L': ComponentType.INDUCTOR,
        'D': ComponentType.DIODE,
        'Q': ComponentType.TRANSISTOR,
        'U': ComponentType.IC,
        'IC': ComponentType.IC,
        'J': ComponentType.CONNECTOR,
        'P': ComponentType.CONNECTOR,
        'SW': ComponentType.SWITCH,
        'S': ComponentType.SWITCH,
        'K': ComponentType.RELAY,
        'T': ComponentType.TRANSFORMER,
        'F': ComponentType.FUSE,
        'Y': ComponentType.CRYSTAL,
        'X': ComponentType.CRYSTAL,
        'LED': ComponentType.LED,
        'TP': ComponentType.TEST_POINT,
        'JP': ComponentType.JUMPER,
    }
    
    # Value keywords for refinement
    VALUE_KEYWORDS = {
        ComponentType.RESISTOR: ['ohm', 'ohms', 'Ω', 'k', 'meg', 'resistor'],
        ComponentType.CAPACITOR: ['f', 'farad', 'uf', 'nf', 'pf', 'capacitor'],
        ComponentType.INDUCTOR: ['h', 'henry', 'uh', 'nh', 'mh', 'inductor'],
        ComponentType.DIODE: ['diode', 'zener', 'schottky', 'led'],
        ComponentType.TRANSISTOR: ['transistor', 'mosfet', 'bjt', 'fet'],
        ComponentType.IC: ['ic', 'microcontroller', 'processor', 'amplifier'],
        ComponentType.CONNECTOR: ['connector', 'header', 'socket', 'jack'],
    }
    
    @classmethod
    def detect_type(cls, reference: str, value: str = "", footprint: str = "") -> ComponentType:
        """Detect component type from reference, value, and footprint."""
        # Clean reference to get prefix
        ref_prefix = re.match(r'^([A-Z]+)', reference.upper())
        if ref_prefix:
            prefix = ref_prefix.group(1)
            if prefix in cls.REF_TYPE_MAP:
                primary_type = cls.REF_TYPE_MAP[prefix]
                
                # Refine based on value keywords
                value_lower = value.lower()
                for comp_type, keywords in cls.VALUE_KEYWORDS.items():
                    if any(keyword in value_lower for keyword in keywords):
                        # If value suggests different type, use it for specific cases
                        if comp_type != primary_type and comp_type in [ComponentType.LED, ComponentType.CRYSTAL]:
                            return comp_type
                
                return primary_type
        
        # Fallback: try to detect from value
        value_lower = value.lower()
        for comp_type, keywords in cls.VALUE_KEYWORDS.items():
            if any(keyword in value_lower for keyword in keywords):
                return comp_type
        
        return ComponentType.UNKNOWN


class FootprintLibrary:
    """Standard footprint library with normalization."""
    
    def __init__(self):
        self.footprints: Dict[str, FootprintInfo] = {}
        self.aliases: Dict[str, str] = {}  # alias -> canonical name
        self._load_standard_footprints()
    
    def _load_standard_footprints(self):
        """Load standard KiCad footprints."""
        # Resistor footprints
        resistor_footprints = [
            FootprintInfo("R_0402_1005Metric", "Resistor_SMD", "0402", "1.0×0.5mm", 0.5, "0402 SMD Resistor", ["0402", "R0402"], "SMD"),
            FootprintInfo("R_0603_1608Metric", "Resistor_SMD", "0603", "1.6×0.8mm", 0.8, "0603 SMD Resistor", ["0603", "R0603"], "SMD"),
            FootprintInfo("R_0805_2012Metric", "Resistor_SMD", "0805", "2.0×1.25mm", 1.25, "0805 SMD Resistor", ["0805", "R0805"], "SMD"),
            FootprintInfo("R_1206_3216Metric", "Resistor_SMD", "1206", "3.2×1.6mm", 1.6, "1206 SMD Resistor", ["1206", "R1206"], "SMD"),
            FootprintInfo("R_1210_3225Metric", "Resistor_SMD", "1210", "3.2×2.5mm", 2.5, "1210 SMD Resistor", ["1210", "R1210"], "SMD"),
            FootprintInfo("R_2010_5025Metric", "Resistor_SMD", "2010", "5.0×2.5mm", 2.5, "2010 SMD Resistor", ["2010", "R2010"], "SMD"),
            FootprintInfo("R_2512_6332Metric", "Resistor_SMD", "2512", "6.3×3.2mm", 3.2, "2512 SMD Resistor", ["2512", "R2512"], "SMD"),
        ]
        
        # Capacitor footprints
        capacitor_footprints = [
            FootprintInfo("C_0402_1005Metric", "Capacitor_SMD", "0402", "1.0×0.5mm", 0.5, "0402 SMD Capacitor", ["0402", "C0402"], "SMD"),
            FootprintInfo("C_0603_1608Metric", "Capacitor_SMD", "0603", "1.6×0.8mm", 0.8, "0603 SMD Capacitor", ["0603", "C0603"], "SMD"),
            FootprintInfo("C_0805_2012Metric", "Capacitor_SMD", "0805", "2.0×1.25mm", 1.25, "0805 SMD Capacitor", ["0805", "C0805"], "SMD"),
            FootprintInfo("C_1206_3216Metric", "Capacitor_SMD", "1206", "3.2×1.6mm", 1.6, "1206 SMD Capacitor", ["1206", "C1206"], "SMD"),
            FootprintInfo("C_1210_3225Metric", "Capacitor_SMD", "1210", "3.2×2.5mm", 2.5, "1210 SMD Capacitor", ["1210", "C1210"], "SMD"),
            FootprintInfo("C_1812_4532Metric", "Capacitor_SMD", "1812", "4.5×3.2mm", 3.2, "1812 SMD Capacitor", ["1812", "C1812"], "SMD"),
        ]
        
        # IC footprints
        ic_footprints = [
            FootprintInfo("SOIC-8_3.9x4.9mm_P1.27mm", "Package_SO", "SOIC-8", "3.9×4.9mm", 1.27, "8-pin SOIC", ["SOIC8", "SO8"], "SMD"),
            FootprintInfo("SOIC-14_3.9x8.7mm_P1.27mm", "Package_SO", "SOIC-14", "3.9×8.7mm", 1.27, "14-pin SOIC", ["SOIC14", "SO14"], "SMD"),
            FootprintInfo("SOIC-16_3.9x9.9mm_P1.27mm", "Package_SO", "SOIC-16", "3.9×9.9mm", 1.27, "16-pin SOIC", ["SOIC16", "SO16"], "SMD"),
            FootprintInfo("LQFP-32_7x7mm_P0.8mm", "Package_QFP", "LQFP-32", "7×7mm", 0.8, "32-pin LQFP", ["LQFP32", "QFP32"], "SMD"),
            FootprintInfo("LQFP-48_7x7mm_P0.5mm", "Package_QFP", "LQFP-48", "7×7mm", 0.5, "48-pin LQFP", ["LQFP48", "QFP48"], "SMD"),
            FootprintInfo("LQFP-64_10x10mm_P0.5mm", "Package_QFP", "LQFP-64", "10×10mm", 0.5, "64-pin LQFP", ["LQFP64", "QFP64"], "SMD"),
            FootprintInfo("LQFP-100_14x14mm_P0.5mm", "Package_QFP", "LQFP-100", "14×14mm", 0.5, "100-pin LQFP", ["LQFP100", "QFP100"], "SMD"),
            FootprintInfo("DIP-8_W7.62mm", "Package_DIP", "DIP-8", "7.62mm width", 2.54, "8-pin DIP", ["DIP8", "PDIP8"], "THT"),
            FootprintInfo("DIP-14_W7.62mm", "Package_DIP", "DIP-14", "7.62mm width", 2.54, "14-pin DIP", ["DIP14", "PDIP14"], "THT"),
            FootprintInfo("DIP-16_W7.62mm", "Package_DIP", "DIP-16", "7.62mm width", 2.54, "16-pin DIP", ["DIP16", "PDIP16"], "THT"),
            FootprintInfo("DIP-20_W7.62mm", "Package_DIP", "DIP-20", "7.62mm width", 2.54, "20-pin DIP", ["DIP20", "PDIP20"], "THT"),
            FootprintInfo("DIP-28_W15.24mm", "Package_DIP", "DIP-28", "15.24mm width", 2.54, "28-pin DIP", ["DIP28", "PDIP28"], "THT"),
        ]
        
        # Connector footprints
        connector_footprints = [
            FootprintInfo("PinHeader_1x02_P2.54mm_Vertical", "Connector_PinHeader", "Header 1x2", "2.54mm pitch", 2.54, "2-pin header", ["HDR1X2", "CONN_02X01"], "THT"),
            FootprintInfo("PinHeader_1x03_P2.54mm_Vertical", "Connector_PinHeader", "Header 1x3", "2.54mm pitch", 2.54, "3-pin header", ["HDR1X3", "CONN_03X01"], "THT"),
            FootprintInfo("PinHeader_1x04_P2.54mm_Vertical", "Connector_PinHeader", "Header 1x4", "2.54mm pitch", 2.54, "4-pin header", ["HDR1X4", "CONN_04X01"], "THT"),
            FootprintInfo("PinHeader_2x03_P2.54mm_Vertical", "Connector_PinHeader", "Header 2x3", "2.54mm pitch", 2.54, "6-pin header", ["HDR2X3", "CONN_03X02"], "THT"),
            FootprintInfo("PinHeader_2x04_P2.54mm_Vertical", "Connector_PinHeader", "Header 2x4", "2.54mm pitch", 2.54, "8-pin header", ["HDR2X4", "CONN_04X02"], "THT"),
            FootprintInfo("PinHeader_2x05_P2.54mm_Vertical", "Connector_PinHeader", "Header 2x5", "2.54mm pitch", 2.54, "10-pin header", ["HDR2X5", "CONN_05X02"], "THT"),
        ]
        
        # Diode footprints
        diode_footprints = [
            FootprintInfo("D_SOD-123", "Diode_SMD", "SOD-123", "2.7×1.6mm", 1.6, "SOD-123 SMD Diode", ["SOD123"], "SMD"),
            FootprintInfo("D_SOD-323", "Diode_SMD", "SOD-323", "1.7×1.25mm", 1.25, "SOD-323 SMD Diode", ["SOD323"], "SMD"),
            FootprintInfo("D_SMA", "Diode_SMD", "SMA", "4.3×2.5mm", 2.5, "SMA SMD Diode", ["SMA"], "SMD"),
            FootprintInfo("D_DO-35_SOD27_P7.62mm_Horizontal", "Diode_THT", "DO-35", "7.62mm pitch", 7.62, "DO-35 THT Diode", ["DO35"], "THT"),
        ]
        
        # LED footprints
        led_footprints = [
            FootprintInfo("LED_0603_1608Metric", "LED_SMD", "0603", "1.6×0.8mm", 0.8, "0603 SMD LED", ["LED0603"], "SMD"),
            FootprintInfo("LED_0805_2012Metric", "LED_SMD", "0805", "2.0×1.25mm", 1.25, "0805 SMD LED", ["LED0805"], "SMD"),
            FootprintInfo("LED_1206_3216Metric", "LED_SMD", "1206", "3.2×1.6mm", 1.6, "1206 SMD LED", ["LED1206"], "SMD"),
            FootprintInfo("LED_D3.0mm", "LED_THT", "3mm", "3mm diameter", 3.0, "3mm THT LED", ["LED3MM"], "THT"),
            FootprintInfo("LED_D5.0mm", "LED_THT", "5mm", "5mm diameter", 5.0, "5mm THT LED", ["LED5MM"], "THT"),
        ]
        
        # Add all footprints to library
        all_footprints = (resistor_footprints + capacitor_footprints + ic_footprints + 
                         connector_footprints + diode_footprints + led_footprints)
        
        for footprint in all_footprints:
            self.footprints[footprint.name] = footprint
            
            # Add aliases
            for alias in footprint.aliases:
                self.aliases[alias.lower()] = footprint.name
    
    def normalize_footprint_name(self, footprint_name: str) -> Optional[str]:
        """Normalize footprint name to standard KiCad format."""
        if not footprint_name:
            return None
        
        # Direct match
        if footprint_name in self.footprints:
            return footprint_name
        
        # Check aliases
        alias_key = footprint_name.lower()
        if alias_key in self.aliases:
            return self.aliases[alias_key]
        
        # Try fuzzy matching
        best_match = self._fuzzy_match_footprint(footprint_name)
        if best_match:
            return best_match
        
        return None
    
    def _fuzzy_match_footprint(self, footprint_name: str, threshold: float = 0.6) -> Optional[str]:
        """Find best fuzzy match for footprint name."""
        best_score = 0
        best_match = None
        
        search_name = footprint_name.lower()
        
        for fp_name in self.footprints.keys():
            # Direct substring match gets high score
            if search_name in fp_name.lower() or fp_name.lower() in search_name:
                score = 0.9
            else:
                # Use sequence matcher for similarity
                score = SequenceMatcher(None, search_name, fp_name.lower()).ratio()
            
            if score > best_score and score >= threshold:
                best_score = score
                best_match = fp_name
        
        return best_match
    
    def get_footprints_by_type(self, component_type: ComponentType, 
                              mounting_type: str = None) -> List[FootprintInfo]:
        """Get footprints for component type."""
        type_footprints = []
        
        for footprint in self.footprints.values():
            # Match by component type based on library name
            if self._matches_component_type(footprint, component_type):
                if mounting_type is None or footprint.mounting_type == mounting_type:
                    type_footprints.append(footprint)
        
        return sorted(type_footprints, key=lambda x: x.pitch)
    
    def _matches_component_type(self, footprint: FootprintInfo, 
                               component_type: ComponentType) -> bool:
        """Check if footprint matches component type."""
        library_map = {
            ComponentType.RESISTOR: ['Resistor_SMD', 'Resistor_THT'],
            ComponentType.CAPACITOR: ['Capacitor_SMD', 'Capacitor_THT'],
            ComponentType.INDUCTOR: ['Inductor_SMD', 'Inductor_THT'],
            ComponentType.DIODE: ['Diode_SMD', 'Diode_THT'],
            ComponentType.LED: ['LED_SMD', 'LED_THT'],
            ComponentType.IC: ['Package_SO', 'Package_QFP', 'Package_DIP', 'Package_BGA'],
            ComponentType.CONNECTOR: ['Connector_PinHeader', 'Connector_Generic'],
            ComponentType.TRANSISTOR: ['Package_TO_SOT_SMD', 'Package_TO_SOT_THT'],
        }
        
        allowed_libraries = library_map.get(component_type, [])
        return footprint.library in allowed_libraries


class SymbolLibrary:
    """Standard symbol library."""
    
    def __init__(self):
        self.symbols: Dict[str, SymbolInfo] = {}
        self._load_standard_symbols()
    
    def _load_standard_symbols(self):
        """Load standard KiCad symbols."""
        symbols = [
            SymbolInfo("R", "Device", ComponentType.RESISTOR, 2, "Resistor", ["RES"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("C", "Device", ComponentType.CAPACITOR, 2, "Capacitor", ["CAP"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("L", "Device", ComponentType.INDUCTOR, 2, "Inductor", ["IND"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("D", "Device", ComponentType.DIODE, 2, "Diode", ["DIODE"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("LED", "Device", ComponentType.LED, 2, "Light Emitting Diode", ["LED"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("Q_NPN_BCE", "Device", ComponentType.TRANSISTOR, 3, "NPN Transistor", ["NPN"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("Q_PNP_BCE", "Device", ComponentType.TRANSISTOR, 3, "PNP Transistor", ["PNP"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("Crystal", "Device", ComponentType.CRYSTAL, 2, "Crystal Oscillator", ["XTAL"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("Fuse", "Device", ComponentType.FUSE, 2, "Fuse", ["FUSE"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("Conn_01x02_Pin", "Connector_Generic", ComponentType.CONNECTOR, 2, "2-pin connector", ["CONN2"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("Conn_01x03_Pin", "Connector_Generic", ComponentType.CONNECTOR, 3, "3-pin connector", ["CONN3"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("Conn_01x04_Pin", "Connector_Generic", ComponentType.CONNECTOR, 4, "4-pin connector", ["CONN4"], ["Reference", "Value", "Footprint", "Datasheet"]),
            SymbolInfo("SW_Push", "Switch", ComponentType.SWITCH, 2, "Push Button", ["BUTTON"], ["Reference", "Value", "Footprint", "Datasheet"]),
        ]
        
        for symbol in symbols:
            self.symbols[f"{symbol.library}:{symbol.name}"] = symbol
    
    def get_symbol_for_type(self, component_type: ComponentType, 
                           pin_count: int = None) -> Optional[SymbolInfo]:
        """Get appropriate symbol for component type."""
        candidates = []
        
        for symbol in self.symbols.values():
            if symbol.component_type == component_type:
                if pin_count is None or symbol.pin_count == pin_count:
                    candidates.append(symbol)
        
        if candidates:
            # Prefer exact pin count match, otherwise return first candidate
            if pin_count:
                exact_matches = [s for s in candidates if s.pin_count == pin_count]
                if exact_matches:
                    return exact_matches[0]
            
            return candidates[0]
        
        return None


class FuzzyMatcher:
    """Fuzzy matching utilities for component names."""
    
    @staticmethod
    def similarity_score(str1: str, str2: str) -> float:
        """Calculate similarity score between two strings."""
        return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()
    
    @staticmethod
    def find_best_matches(target: str, candidates: List[str], 
                         threshold: float = 0.6, limit: int = 5) -> List[Tuple[str, float]]:
        """Find best matching candidates with scores."""
        matches = []
        
        for candidate in candidates:
            score = FuzzyMatcher.similarity_score(target, candidate)
            if score >= threshold:
                matches.append((candidate, score))
        
        # Sort by score (descending) and limit results
        matches.sort(key=lambda x: x[1], reverse=True)
        return matches[:limit]


class ComponentLibrary:
    """Main component library service."""
    
    def __init__(self):
        self.footprint_lib = FootprintLibrary()
        self.symbol_lib = SymbolLibrary()
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def resolve_component(self, reference: str, value: str = "", 
                              footprint: str = "", manufacturer: str = "",
                              part_number: str = "") -> ComponentMapping:
        """Resolve component to symbol and footprint mapping."""
        # Detect component type
        component_type = ComponentTypeDetector.detect_type(reference, value, footprint)
        
        # Find symbol
        symbol = self._find_symbol(component_type, reference, value)
        if not symbol:
            # Fallback to generic symbol
            symbol = SymbolInfo(
                name="Generic",
                library="Device",
                component_type=component_type,
                pin_count=2,
                description="Generic component",
                aliases=[],
                properties=["Reference", "Value", "Footprint", "Datasheet"]
            )
        
        # Find footprint
        footprint_info, confidence = self._find_footprint(
            component_type, footprint, value, part_number
        )
        
        if not footprint_info:
            # Create generic footprint info
            footprint_info = FootprintInfo(
                name=footprint or "Unknown",
                library="Unknown",
                package_type="Unknown",
                dimensions="Unknown",
                pitch=0.0,
                description="Unknown footprint",
                aliases=[],
                mounting_type="Unknown"
            )
            confidence = 0.1
        
        # Find alternatives
        alternatives = await self._find_alternatives(component_type, reference, value, footprint)
        
        return ComponentMapping(
            reference=reference,
            component_type=component_type,
            symbol=symbol,
            footprint=footprint_info,
            confidence=confidence,
            alternatives=alternatives
        )
    
    def _find_symbol(self, component_type: ComponentType, reference: str, 
                    value: str) -> Optional[SymbolInfo]:
        """Find appropriate symbol for component."""
        # Special cases for specific component types
        if component_type == ComponentType.IC:
            # Try to determine pin count from value or reference
            pin_count = self._extract_pin_count(value)
            if pin_count:
                # Create IC-specific symbol
                return SymbolInfo(
                    name=f"Generic_IC_{pin_count}pin",
                    library="Device",
                    component_type=ComponentType.IC,
                    pin_count=pin_count,
                    description=f"{pin_count}-pin IC",
                    aliases=[],
                    properties=["Reference", "Value", "Footprint", "Datasheet", "Manufacturer", "MPN"]
                )
        
        # Use standard symbol library
        return self.symbol_lib.get_symbol_for_type(component_type)
    
    def _find_footprint(self, component_type: ComponentType, footprint: str,
                       value: str, part_number: str) -> Tuple[Optional[FootprintInfo], float]:
        """Find appropriate footprint for component."""
        if footprint:
            # Try to normalize provided footprint
            normalized = self.footprint_lib.normalize_footprint_name(footprint)
            if normalized and normalized in self.footprint_lib.footprints:
                return self.footprint_lib.footprints[normalized], 1.0
        
        # Try to infer from value or part number
        inferred_footprint = self._infer_footprint_from_value(component_type, value, part_number)
        if inferred_footprint:
            if inferred_footprint in self.footprint_lib.footprints:
                return self.footprint_lib.footprints[inferred_footprint], 0.8
        
        # Get default footprint for component type
        type_footprints = self.footprint_lib.get_footprints_by_type(component_type)
        if type_footprints:
            # Prefer SMD over THT for modern designs
            smd_footprints = [fp for fp in type_footprints if fp.mounting_type == "SMD"]
            if smd_footprints:
                return smd_footprints[0], 0.6
            else:
                return type_footprints[0], 0.6
        
        return None, 0.0
    
    def _infer_footprint_from_value(self, component_type: ComponentType, 
                                   value: str, part_number: str) -> Optional[str]:
        """Infer footprint from component value or part number."""
        search_text = f"{value} {part_number}".lower()
        
        # Common package indicators
        package_patterns = {
            '0402': ['0402', 'R_0402_1005Metric', 'C_0402_1005Metric'],
            '0603': ['0603', 'R_0603_1608Metric', 'C_0603_1608Metric'],
            '0805': ['0805', 'R_0805_2012Metric', 'C_0805_2012Metric'],
            '1206': ['1206', 'R_1206_3216Metric', 'C_1206_3216Metric'],
            'soic-8': ['soic8', 'so8', 'SOIC-8_3.9x4.9mm_P1.27mm'],
            'soic-14': ['soic14', 'so14', 'SOIC-14_3.9x8.7mm_P1.27mm'],
            'soic-16': ['soic16', 'so16', 'SOIC-16_3.9x9.9mm_P1.27mm'],
            'lqfp-32': ['lqfp32', 'qfp32', 'LQFP-32_7x7mm_P0.8mm'],
            'lqfp-48': ['lqfp48', 'qfp48', 'LQFP-48_7x7mm_P0.5mm'],
            'lqfp-64': ['lqfp64', 'qfp64', 'LQFP-64_10x10mm_P0.5mm'],
            'dip-8': ['dip8', 'pdip8', 'DIP-8_W7.62mm'],
            'dip-14': ['dip14', 'pdip14', 'DIP-14_W7.62mm'],
            'dip-16': ['dip16', 'pdip16', 'DIP-16_W7.62mm'],
        }
        
        for package, patterns in package_patterns.items():
            if any(pattern in search_text for pattern in patterns):
                # Find matching footprint
                for fp_name, fp_info in self.footprint_lib.footprints.items():
                    if package.replace('-', '').replace('_', '') in fp_name.lower().replace('-', '').replace('_', ''):
                        # Check component type compatibility
                        if self.footprint_lib._matches_component_type(fp_info, component_type):
                            return fp_name
        
        return None
    
    def _extract_pin_count(self, value: str) -> Optional[int]:
        """Extract pin count from component value."""
        # Look for pin count indicators
        pin_patterns = [
            r'(\d+)[-\s]*pin',
            r'(\d+)p(?:in)?',
            r'dip[-\s]*(\d+)',
            r'soic[-\s]*(\d+)',
            r'lqfp[-\s]*(\d+)',
            r'qfp[-\s]*(\d+)',
        ]
        
        value_lower = value.lower()
        for pattern in pin_patterns:
            match = re.search(pattern, value_lower)
            if match:
                try:
                    return int(match.group(1))
                except ValueError:
                    continue
        
        return None
    
    async def _find_alternatives(self, component_type: ComponentType, 
                               reference: str, value: str, 
                               footprint: str) -> List[Tuple[SymbolInfo, FootprintInfo, float]]:
        """Find alternative symbol/footprint combinations."""
        alternatives = []
        
        # Get all footprints for component type
        type_footprints = self.footprint_lib.get_footprints_by_type(component_type)
        symbol = self.symbol_lib.get_symbol_for_type(component_type)
        
        if symbol:
            for fp in type_footprints[:5]:  # Limit to top 5 alternatives
                confidence = 0.7 if fp.mounting_type == "SMD" else 0.5
                alternatives.append((symbol, fp, confidence))
        
        return alternatives
    
    def get_component_statistics(self) -> Dict[str, Any]:
        """Get library statistics."""
        return {
            'total_footprints': len(self.footprint_lib.footprints),
            'total_symbols': len(self.symbol_lib.symbols),
            'footprint_libraries': list(set(fp.library for fp in self.footprint_lib.footprints.values())),
            'symbol_libraries': list(set(sym.library for sym in self.symbol_lib.symbols.values())),
            'supported_component_types': [ct.value for ct in ComponentType],
        }
    
    async def batch_resolve_components(self, components: List[Dict[str, str]]) -> List[ComponentMapping]:
        """Resolve multiple components in batch."""
        tasks = []
        
        for comp in components:
            task = asyncio.create_task(
                self.resolve_component(
                    reference=comp.get('reference', ''),
                    value=comp.get('value', ''),
                    footprint=comp.get('footprint', ''),
                    manufacturer=comp.get('manufacturer', ''),
                    part_number=comp.get('part_number', '')
                )
            )
            tasks.append(task)
        
        return await asyncio.gather(*tasks)
    
    def search_footprints(self, query: str, limit: int = 10) -> List[FootprintInfo]:
        """Search footprints by name or description."""
        matches = []
        query_lower = query.lower()
        
        for footprint in self.footprint_lib.footprints.values():
            score = 0
            
            # Name match
            if query_lower in footprint.name.lower():
                score += 2
            
            # Description match
            if query_lower in footprint.description.lower():
                score += 1
            
            # Alias match
            if any(query_lower in alias.lower() for alias in footprint.aliases):
                score += 1.5
            
            # Package type match
            if query_lower in footprint.package_type.lower():
                score += 1
            
            if score > 0:
                matches.append((footprint, score))
        
        # Sort by score and return top results
        matches.sort(key=lambda x: x[1], reverse=True)
        return [match[0] for match in matches[:limit]]


# Global library instance
_component_library: Optional[ComponentLibrary] = None


def get_component_library() -> ComponentLibrary:
    """Get the global component library instance."""
    global _component_library
    if _component_library is None:
        _component_library = ComponentLibrary()
    return _component_library