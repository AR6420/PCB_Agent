"""
Intelligent Component Type Detector for PCB BOM Processing.

This module analyzes component references (R1, C1, D1, U1), values (1K, 100nF, Red LED),
and footprints to determine component type and assign appropriate circuit symbols.
"""

import re
import logging
from typing import Dict, List, Tuple, Optional, Set
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class ComponentType(Enum):
    """Enumeration of supported component types with detailed variants."""
    # Passive components
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    CAPACITOR_POLARIZED = "capacitor_polarized"
    INDUCTOR = "inductor"
    
    # Semiconductors
    DIODE = "diode"
    ZENER_DIODE = "zener_diode"
    SCHOTTKY_DIODE = "schottky_diode"
    LED = "led"
    LED_RGB = "led_rgb"
    
    # Transistors
    TRANSISTOR_NPN = "transistor_npn"
    TRANSISTOR_PNP = "transistor_pnp"
    MOSFET_N = "mosfet_n"
    MOSFET_P = "mosfet_p"
    
    # Integrated Circuits
    IC_GENERIC = "ic"
    MICROCONTROLLER = "microcontroller"
    MICROPROCESSOR = "microprocessor"
    OPAMP = "opamp"
    COMPARATOR = "comparator"
    REGULATOR_LINEAR = "regulator_linear"
    REGULATOR_SWITCHING = "regulator_switching"
    MEMORY = "memory"
    LOGIC = "logic"
    ADC = "adc"
    DAC = "dac"
    TIMER = "timer"
    
    # Electromechanical
    SWITCH = "switch"
    RELAY = "relay"
    CONNECTOR = "connector"
    TRANSFORMER = "transformer"
    MOTOR = "motor"
    
    # Frequency components
    CRYSTAL = "crystal"
    OSCILLATOR = "oscillator"
    RESONATOR = "resonator"
    
    # Protection
    FUSE = "fuse"
    VARISTOR = "varistor"
    TVS_DIODE = "tvs_diode"
    
    # Power
    BATTERY = "battery"
    
    # Sensors
    SENSOR = "sensor"
    
    # Unknown
    GENERIC = "generic"

@dataclass
class ComponentAnalysis:
    """Results of component type analysis."""
    detected_type: ComponentType
    confidence: float  # 0.0 to 1.0
    reasoning: List[str]  # Explanation of detection logic
    alternative_types: List[ComponentType]  # Other possible types
    warnings: List[str]  # Potential issues or ambiguities

class ComponentTypeDetector:
    """
    Intelligent component type detector that analyzes multiple attributes
    to determine the most likely component type.
    """
    
    def __init__(self):
        self.reference_patterns = self._build_reference_patterns()
        self.value_patterns = self._build_value_patterns()
        self.description_keywords = self._build_description_keywords()
        self.footprint_patterns = self._build_footprint_patterns()
        self.manufacturer_hints = self._build_manufacturer_hints()
    
    def _build_reference_patterns(self) -> Dict[str, ComponentType]:
        """Build reference designator patterns."""
        return {
            # Standard reference designators
            r'^R\d+': ComponentType.RESISTOR,
            r'^RV\d+': ComponentType.RESISTOR,  # Variable resistor
            r'^RT\d+': ComponentType.RESISTOR,  # Thermistor
            r'^C\d+': ComponentType.CAPACITOR,
            r'^L\d+': ComponentType.INDUCTOR,
            r'^D\d+': ComponentType.DIODE,
            r'^LED\d+': ComponentType.LED,
            r'^Q\d+': ComponentType.TRANSISTOR_NPN,
            r'^T\d+': ComponentType.TRANSISTOR_NPN,  # Alternative transistor ref
            r'^U\d+': ComponentType.IC_GENERIC,
            r'^IC\d+': ComponentType.IC_GENERIC,
            r'^SW\d+': ComponentType.SWITCH,
            r'^S\d+': ComponentType.SWITCH,
            r'^J\d+': ComponentType.CONNECTOR,
            r'^P\d+': ComponentType.CONNECTOR,
            r'^CON\d+': ComponentType.CONNECTOR,
            r'^X\d+': ComponentType.CRYSTAL,
            r'^Y\d+': ComponentType.CRYSTAL,
            r'^OSC\d+': ComponentType.OSCILLATOR,
            r'^F\d+': ComponentType.FUSE,
            r'^FB\d+': ComponentType.INDUCTOR,  # Ferrite bead
            r'^K\d+': ComponentType.RELAY,
            r'^RL\d+': ComponentType.RELAY,
            r'^TR\d+': ComponentType.TRANSFORMER,
            r'^T\d+$': ComponentType.TRANSFORMER,  # Sometimes transformers use T
            r'^BT\d+': ComponentType.BATTERY,
            r'^BAT\d+': ComponentType.BATTERY,
            r'^M\d+': ComponentType.MOTOR,
            r'^VR\d+': ComponentType.VARISTOR,
            r'^Z\d+': ComponentType.ZENER_DIODE
        }
    
    def _build_value_patterns(self) -> Dict[str, Tuple[ComponentType, float]]:
        """Build value pattern recognition with confidence scores."""
        return {
            # Resistor values
            r'\d+(\.\d+)?\s*[kKmMgG]?[ΩΩrR]': (ComponentType.RESISTOR, 0.9),
            r'\d+(\.\d+)?\s*[kKmMgG]?\s*OHM': (ComponentType.RESISTOR, 0.9),
            r'\d+[kKmMgG]\d*[rR]?$': (ComponentType.RESISTOR, 0.8),
            r'^\d+[rR]\d*$': (ComponentType.RESISTOR, 0.8),
            
            # Capacitor values (more specific patterns to avoid false matches)
            r'\d+(\.\d+)?\s*[μµuUnNpP]?[fF]\b': (ComponentType.CAPACITOR, 0.9),
            r'\d+(\.\d+)?\s*[μµuUnNpP]?\s*FARAD': (ComponentType.CAPACITOR, 0.9),
            r'^\d+[nNuUpP][fF]$': (ComponentType.CAPACITOR, 0.8),  # More specific: nF, uF, pF only
            
            # Inductor values
            r'\d+(\.\d+)?\s*[μµuUnNmM]?[hH]': (ComponentType.INDUCTOR, 0.9),
            r'\d+(\.\d+)?\s*[μµuUnNmM]?\s*HENRY': (ComponentType.INDUCTOR, 0.9),
            
            # Voltage values (for regulators, Zeners)
            r'\d+(\.\d+)?\s*[vV]': (ComponentType.ZENER_DIODE, 0.5),
            r'\d+(\.\d+)?\s*VOLT': (ComponentType.ZENER_DIODE, 0.5),
            
            # Frequency values (for crystals)
            r'\d+(\.\d+)?\s*[mMkKgG]?[hH][zZ]': (ComponentType.CRYSTAL, 0.8),
            r'\d+(\.\d+)?\s*MHZ': (ComponentType.CRYSTAL, 0.8),
            
            # Current values (for fuses)
            r'\d+(\.\d+)?\s*[mM]?[aA]': (ComponentType.FUSE, 0.6),
            r'\d+(\.\d+)?\s*AMP': (ComponentType.FUSE, 0.7),
            
            # LED colors
            r'RED|GREEN|BLUE|YELLOW|WHITE|AMBER': (ComponentType.LED, 0.8),
            r'RGB': (ComponentType.LED_RGB, 0.9),
            
            # Microcontroller part numbers
            r'ATMEGA\d+[A-Z]*': (ComponentType.MICROCONTROLLER, 0.9),
            r'ATTINY\d+[A-Z]*': (ComponentType.MICROCONTROLLER, 0.9),
            r'STM32[A-Z]\d+[A-Z]*': (ComponentType.MICROCONTROLLER, 0.9),
            r'PIC\d+[A-Z]\d+[A-Z]*': (ComponentType.MICROCONTROLLER, 0.9),
            r'ESP32|ESP8266': (ComponentType.MICROCONTROLLER, 0.9)
        }
    
    def _build_description_keywords(self) -> Dict[str, Tuple[ComponentType, float]]:
        """Build description keyword recognition."""
        return {
            # Resistors
            'RESISTOR': (ComponentType.RESISTOR, 0.9),
            'RESISTANCE': (ComponentType.RESISTOR, 0.8),
            'THERMISTOR': (ComponentType.RESISTOR, 0.8),
            'VARISTOR': (ComponentType.VARISTOR, 0.9),
            'POTENTIOMETER': (ComponentType.RESISTOR, 0.8),
            
            # Capacitors
            'CAPACITOR': (ComponentType.CAPACITOR, 0.9),
            'DECOUPLING': (ComponentType.CAPACITOR, 0.9),  # Decoupling capacitors
            'BYPASS': (ComponentType.CAPACITOR, 0.9),      # Bypass capacitors
            'COUPLING': (ComponentType.CAPACITOR, 0.8),    # Coupling capacitors
            'ELECTROLYTIC': (ComponentType.CAPACITOR_POLARIZED, 0.9),
            'TANTALUM': (ComponentType.CAPACITOR_POLARIZED, 0.9),
            'CERAMIC': (ComponentType.CAPACITOR, 0.8),
            
            # Inductors
            'INDUCTOR': (ComponentType.INDUCTOR, 0.9),
            'CHOKE': (ComponentType.INDUCTOR, 0.8),
            'COIL': (ComponentType.INDUCTOR, 0.7),
            'FERRITE BEAD': (ComponentType.INDUCTOR, 0.8),
            
            # Semiconductors
            'DIODE': (ComponentType.DIODE, 0.9),
            'RECTIFIER': (ComponentType.DIODE, 0.8),
            'ZENER': (ComponentType.ZENER_DIODE, 0.9),
            'SCHOTTKY': (ComponentType.SCHOTTKY_DIODE, 0.9),
            'TVS': (ComponentType.TVS_DIODE, 0.9),
            'LED': (ComponentType.LED, 0.9),
            'LIGHT EMITTING': (ComponentType.LED, 0.8),
            
            # Transistors
            'TRANSISTOR': (ComponentType.TRANSISTOR_NPN, 0.8),
            'NPN': (ComponentType.TRANSISTOR_NPN, 0.9),
            'PNP': (ComponentType.TRANSISTOR_PNP, 0.9),
            'MOSFET': (ComponentType.MOSFET_N, 0.8),
            'N-CHANNEL': (ComponentType.MOSFET_N, 0.9),
            'P-CHANNEL': (ComponentType.MOSFET_P, 0.9),
            'FET': (ComponentType.MOSFET_N, 0.7),
            'BJT': (ComponentType.TRANSISTOR_NPN, 0.8),
            
            # ICs
            'MICROCONTROLLER': (ComponentType.MICROCONTROLLER, 0.9),
            'MCU': (ComponentType.MICROCONTROLLER, 0.9),
            'MICROPROCESSOR': (ComponentType.MICROPROCESSOR, 0.9),
            'CPU': (ComponentType.MICROPROCESSOR, 0.8),
            'OPAMP': (ComponentType.OPAMP, 0.9),
            'OP-AMP': (ComponentType.OPAMP, 0.9),
            'OPERATIONAL AMPLIFIER': (ComponentType.OPAMP, 0.9),
            'COMPARATOR': (ComponentType.COMPARATOR, 0.9),
            'REGULATOR': (ComponentType.REGULATOR_LINEAR, 0.8),
            'LDO': (ComponentType.REGULATOR_LINEAR, 0.9),
            'SWITCHING REGULATOR': (ComponentType.REGULATOR_SWITCHING, 0.9),
            'BUCK': (ComponentType.REGULATOR_SWITCHING, 0.8),
            'BOOST': (ComponentType.REGULATOR_SWITCHING, 0.8),
            'MEMORY': (ComponentType.MEMORY, 0.8),
            'EEPROM': (ComponentType.MEMORY, 0.9),
            'FLASH': (ComponentType.MEMORY, 0.8),
            'RAM': (ComponentType.MEMORY, 0.9),
            'ADC': (ComponentType.ADC, 0.9),
            'DAC': (ComponentType.DAC, 0.9),
            'TIMER': (ComponentType.TIMER, 0.8),
            'LOGIC': (ComponentType.LOGIC, 0.7),
            'GATE': (ComponentType.LOGIC, 0.6),
            
            # Electromechanical
            'SWITCH': (ComponentType.SWITCH, 0.9),
            'BUTTON': (ComponentType.SWITCH, 0.8),
            'PUSHBUTTON': (ComponentType.SWITCH, 0.8),
            'RELAY': (ComponentType.RELAY, 0.9),
            'CONNECTOR': (ComponentType.CONNECTOR, 0.9),
            'HEADER': (ComponentType.CONNECTOR, 0.8),
            'SOCKET': (ComponentType.CONNECTOR, 0.8),
            'PLUG': (ComponentType.CONNECTOR, 0.7),
            'TRANSFORMER': (ComponentType.TRANSFORMER, 0.9),
            'MOTOR': (ComponentType.MOTOR, 0.9),
            
            # Frequency
            'CRYSTAL': (ComponentType.CRYSTAL, 0.9),
            'OSCILLATOR': (ComponentType.OSCILLATOR, 0.9),
            'RESONATOR': (ComponentType.RESONATOR, 0.9),
            'XTAL': (ComponentType.CRYSTAL, 0.8),
            
            # Protection
            'FUSE': (ComponentType.FUSE, 0.9),
            'PROTECTION': (ComponentType.FUSE, 0.6),
            
            # Power
            'BATTERY': (ComponentType.BATTERY, 0.9),
            
            # Sensors
            'SENSOR': (ComponentType.SENSOR, 0.8),
            'TEMPERATURE': (ComponentType.SENSOR, 0.7),
            'PRESSURE': (ComponentType.SENSOR, 0.7),
            'ACCELEROMETER': (ComponentType.SENSOR, 0.9),
            'GYROSCOPE': (ComponentType.SENSOR, 0.9)
        }
    
    def _build_footprint_patterns(self) -> Dict[str, Tuple[ComponentType, float]]:
        """Build footprint pattern recognition."""
        return {
            # Resistor footprints
            r'.*[Rr]_\d+_\d+.*': (ComponentType.RESISTOR, 0.8),
            r'.*[Rr]esistor.*': (ComponentType.RESISTOR, 0.9),
            
            # Capacitor footprints
            r'.*[Cc]_\d+_\d+.*': (ComponentType.CAPACITOR, 0.8),
            r'.*[Cc]apacitor.*': (ComponentType.CAPACITOR, 0.9),
            r'.*[Cc][Pp]_.*': (ComponentType.CAPACITOR_POLARIZED, 0.9),
            
            # IC footprints
            r'.*SOIC.*': (ComponentType.IC_GENERIC, 0.8),
            r'.*QFP.*': (ComponentType.IC_GENERIC, 0.8),
            r'.*BGA.*': (ComponentType.IC_GENERIC, 0.9),
            r'.*TSSOP.*': (ComponentType.IC_GENERIC, 0.8),
            r'.*DIP.*': (ComponentType.IC_GENERIC, 0.7),
            
            # Transistor footprints
            r'.*SOT.*': (ComponentType.TRANSISTOR_NPN, 0.7),
            r'.*TO-\d+.*': (ComponentType.TRANSISTOR_NPN, 0.7),
            
            # Diode footprints
            r'.*[Dd]iode.*': (ComponentType.DIODE, 0.8),
            r'.*SOD.*': (ComponentType.DIODE, 0.8),
            r'.*[Ll][Ee][Dd].*': (ComponentType.LED, 0.9),
            
            # Connector footprints
            r'.*[Cc]onnector.*': (ComponentType.CONNECTOR, 0.9),
            r'.*[Hh]eader.*': (ComponentType.CONNECTOR, 0.8),
            r'.*[Pp]in[Hh]eader.*': (ComponentType.CONNECTOR, 0.9),
            
            # Crystal footprints
            r'.*[Cc]rystal.*': (ComponentType.CRYSTAL, 0.9),
            r'.*HC.*': (ComponentType.CRYSTAL, 0.7),
            
            # Switch footprints
            r'.*[Ss]witch.*': (ComponentType.SWITCH, 0.9),
            r'.*SW_.*': (ComponentType.SWITCH, 0.8)
        }
    
    def _build_manufacturer_hints(self) -> Dict[str, Set[ComponentType]]:
        """Build manufacturer specialization hints."""
        return {
            # IC manufacturers
            'MICROCHIP': {ComponentType.MICROCONTROLLER, ComponentType.IC_GENERIC},
            'ATMEL': {ComponentType.MICROCONTROLLER, ComponentType.MEMORY},
            'STM': {ComponentType.MICROCONTROLLER, ComponentType.IC_GENERIC},
            'TEXAS INSTRUMENTS': {ComponentType.IC_GENERIC, ComponentType.OPAMP, ComponentType.REGULATOR_LINEAR},
            'TI': {ComponentType.IC_GENERIC, ComponentType.OPAMP, ComponentType.REGULATOR_LINEAR},
            'ANALOG DEVICES': {ComponentType.OPAMP, ComponentType.ADC, ComponentType.DAC},
            'MAXIM': {ComponentType.IC_GENERIC, ComponentType.REGULATOR_LINEAR},
            'LINEAR TECHNOLOGY': {ComponentType.REGULATOR_LINEAR, ComponentType.OPAMP},
            'INFINEON': {ComponentType.MOSFET_N, ComponentType.REGULATOR_SWITCHING},
            'FAIRCHILD': {ComponentType.TRANSISTOR_NPN, ComponentType.MOSFET_N},
            
            # Passive component manufacturers
            'YAGEO': {ComponentType.RESISTOR, ComponentType.CAPACITOR},
            'MURATA': {ComponentType.CAPACITOR, ComponentType.INDUCTOR, ComponentType.CRYSTAL},
            'TDK': {ComponentType.CAPACITOR, ComponentType.INDUCTOR},
            'VISHAY': {ComponentType.RESISTOR, ComponentType.DIODE, ComponentType.MOSFET_N},
            'KEMET': {ComponentType.CAPACITOR},
            'NICHICON': {ComponentType.CAPACITOR_POLARIZED},
            
            # LED manufacturers
            'CREE': {ComponentType.LED},
            'OSRAM': {ComponentType.LED},
            'LUMILEDS': {ComponentType.LED}
        }
    
    def analyze_component(self, reference: str, value: str = "", description: str = "", 
                         footprint: str = "", manufacturer: str = "", 
                         part_number: str = "") -> ComponentAnalysis:
        """
        Analyze component and determine most likely type.
        
        Args:
            reference: Component reference (e.g., "R1", "C5", "U3")
            value: Component value (e.g., "10K", "100nF", "Red")
            description: Component description
            footprint: Footprint name
            manufacturer: Manufacturer name
            part_number: Manufacturer part number
        
        Returns:
            ComponentAnalysis with detected type and confidence
        """
        reasoning = []
        scores = {}
        alternatives = []
        warnings = []
        
        # Clean inputs
        reference = reference.upper().strip() if reference else ""
        value = value.upper().strip() if value else ""
        description = description.upper().strip() if description else ""
        footprint = footprint.strip() if footprint else ""
        manufacturer = manufacturer.upper().strip() if manufacturer else ""
        part_number = part_number.upper().strip() if part_number else ""
        
        # 1. Analyze reference designator (moderate weight to allow overrides)
        ref_type, ref_confidence = self._analyze_reference(reference)
        if ref_type:
            scores[ref_type] = scores.get(ref_type, 0) + ref_confidence * 0.25  # Reduced from 0.4
            reasoning.append(f"Reference '{reference}' suggests {ref_type.value} (confidence: {ref_confidence:.2f})")
        
        # 2. Analyze value patterns (higher weight for specific indicators)
        val_type, val_confidence = self._analyze_value(value)
        if val_type:
            scores[val_type] = scores.get(val_type, 0) + val_confidence * 0.35  # Increased from 0.25
            reasoning.append(f"Value '{value}' suggests {val_type.value} (confidence: {val_confidence:.2f})")
        
        # 3. Analyze description keywords (high weight for explicit descriptions)
        desc_types = self._analyze_description(description)
        for desc_type, desc_confidence in desc_types:
            # Give high weight to explicit descriptions (LED, MICROCONTROLLER, etc.)
            weight = 0.4 if desc_confidence >= 0.8 else 0.3  # Increased weights
            scores[desc_type] = scores.get(desc_type, 0) + desc_confidence * weight
            reasoning.append(f"Description contains '{desc_type.value}' indicator (confidence: {desc_confidence:.2f}, weight: {weight:.1f})")
        
        # 4. Analyze footprint
        fp_type, fp_confidence = self._analyze_footprint(footprint)
        if fp_type:
            scores[fp_type] = scores.get(fp_type, 0) + fp_confidence * 0.1
            reasoning.append(f"Footprint '{footprint}' suggests {fp_type.value} (confidence: {fp_confidence:.2f})")
        
        # 5. Manufacturer hints
        mfg_types = self._analyze_manufacturer(manufacturer)
        for mfg_type in mfg_types:
            scores[mfg_type] = scores.get(mfg_type, 0) + 0.05
            reasoning.append(f"Manufacturer '{manufacturer}' often makes {mfg_type.value}")
        
        # 6. Cross-validation checks
        self._cross_validate(scores, reference, value, description, warnings)
        
        # Determine best match
        if scores:
            # Sort by score
            sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            detected_type = sorted_scores[0][0]
            confidence = min(sorted_scores[0][1], 1.0)  # Cap at 1.0
            
            # Get alternatives (other high-scoring types)
            alternatives = [t for t, s in sorted_scores[1:4] if s > 0.3]
        else:
            # No matches found
            detected_type = ComponentType.GENERIC
            confidence = 0.1
            reasoning.append("No clear indicators found, defaulting to generic")
            warnings.append("Component type could not be determined with confidence")
        
        return ComponentAnalysis(
            detected_type=detected_type,
            confidence=confidence,
            reasoning=reasoning,
            alternative_types=alternatives,
            warnings=warnings
        )
    
    def _analyze_reference(self, reference: str) -> Tuple[Optional[ComponentType], float]:
        """Analyze reference designator."""
        if not reference:
            return None, 0.0
        
        for pattern, comp_type in self.reference_patterns.items():
            if re.match(pattern, reference):
                return comp_type, 0.9
        
        return None, 0.0
    
    def _analyze_value(self, value: str) -> Tuple[Optional[ComponentType], float]:
        """Analyze component value."""
        if not value:
            return None, 0.0
        
        for pattern, (comp_type, confidence) in self.value_patterns.items():
            if re.search(pattern, value, re.IGNORECASE):
                return comp_type, confidence
        
        return None, 0.0
    
    def _analyze_description(self, description: str) -> List[Tuple[ComponentType, float]]:
        """Analyze description keywords."""
        if not description:
            return []
        
        matches = []
        for keyword, (comp_type, confidence) in self.description_keywords.items():
            if keyword in description:
                matches.append((comp_type, confidence))
        
        return matches
    
    def _analyze_footprint(self, footprint: str) -> Tuple[Optional[ComponentType], float]:
        """Analyze footprint pattern."""
        if not footprint:
            return None, 0.0
        
        for pattern, (comp_type, confidence) in self.footprint_patterns.items():
            if re.search(pattern, footprint, re.IGNORECASE):
                return comp_type, confidence
        
        return None, 0.0
    
    def _analyze_manufacturer(self, manufacturer: str) -> Set[ComponentType]:
        """Get component types commonly made by manufacturer."""
        if not manufacturer:
            return set()
        
        for mfg_name, comp_types in self.manufacturer_hints.items():
            if mfg_name in manufacturer:
                return comp_types
        
        return set()
    
    def _is_consistent_with_reference(self, desc_type: ComponentType, reference: str) -> bool:
        """Check if description type is consistent with reference designator."""
        if not reference:
            return False
            
        ref_upper = reference.upper()
        
        # Define reference-to-type mappings
        consistency_map = {
            'C': {ComponentType.CAPACITOR, ComponentType.CAPACITOR_POLARIZED},
            'R': {ComponentType.RESISTOR},
            'L': {ComponentType.INDUCTOR},
            'D': {ComponentType.DIODE, ComponentType.LED, ComponentType.ZENER_DIODE, ComponentType.SCHOTTKY_DIODE, ComponentType.TVS_DIODE},
            'U': {ComponentType.IC_GENERIC, ComponentType.MICROCONTROLLER, ComponentType.OPAMP, ComponentType.REGULATOR_LINEAR},
            'Q': {ComponentType.TRANSISTOR_NPN, ComponentType.TRANSISTOR_PNP, ComponentType.MOSFET_N, ComponentType.MOSFET_P},
            'LED': {ComponentType.LED},
            'SW': {ComponentType.SWITCH},
            'J': {ComponentType.CONNECTOR},
            'X': {ComponentType.CRYSTAL, ComponentType.OSCILLATOR},
            'F': {ComponentType.FUSE}
        }
        
        # Check if the description type is consistent with reference
        for ref_prefix, allowed_types in consistency_map.items():
            if ref_upper.startswith(ref_prefix) and desc_type in allowed_types:
                return True
                
        return False
    
    def _cross_validate(self, scores: Dict[ComponentType, float], reference: str, 
                       value: str, description: str, warnings: List[str]):
        """Cross-validate results and add warnings for inconsistencies."""
        
        # If reference strongly indicates a type, boost its score
        ref_type, ref_confidence = self._analyze_reference(reference)
        if ref_type and ref_confidence > 0.8:
            # Strong reference match - boost this type significantly
            if ref_type in scores:
                scores[ref_type] += 0.2  # Additional boost for strong reference match
                
        # Check for conflicting indicators between major component families
        major_families = {
            'passive': {ComponentType.RESISTOR, ComponentType.CAPACITOR, ComponentType.CAPACITOR_POLARIZED, ComponentType.INDUCTOR},
            'semiconductor': {ComponentType.DIODE, ComponentType.LED, ComponentType.ZENER_DIODE, ComponentType.TRANSISTOR_NPN, ComponentType.TRANSISTOR_PNP},
            'ic': {ComponentType.IC_GENERIC, ComponentType.MICROCONTROLLER, ComponentType.OPAMP}
        }
        
        # Find which families have high scores
        family_scores = {}
        for family_name, family_types in major_families.items():
            max_score = max([scores.get(t, 0) for t in family_types])
            if max_score > 0.4:
                family_scores[family_name] = max_score
                
        # Warn if multiple families have high scores
        if len(family_scores) > 1:
            warnings.append(f"Multiple component families detected: {list(family_scores.keys())}")
        
        # Specific checks for common conflicts
        if ComponentType.RESISTOR in scores and ComponentType.CAPACITOR in scores:
            if scores[ComponentType.RESISTOR] > 0.5 and scores[ComponentType.CAPACITOR] > 0.5:
                # If reference is clear, prioritize that
                if reference.upper().startswith('C'):
                    scores[ComponentType.CAPACITOR] += 0.3
                    warnings.append("Reference 'C' strongly indicates capacitor despite mixed signals")
                elif reference.upper().startswith('R'):
                    scores[ComponentType.RESISTOR] += 0.3
                    warnings.append("Reference 'R' strongly indicates resistor despite mixed signals")
                else:
                    warnings.append("Conflicting indicators between resistor and capacitor")
        
        # Check LED vs regular diode
        if 'LED' in reference and ComponentType.DIODE in scores:
            # Boost LED score if reference suggests LED
            scores[ComponentType.LED] = scores.get(ComponentType.LED, 0) + 0.3
            warnings.append("Reference suggests LED but other indicators suggest diode")
        
        # Check polarized vs non-polarized capacitors
        if ComponentType.CAPACITOR in scores and ComponentType.CAPACITOR_POLARIZED in scores:
            # If electrolytic or tantalum mentioned, favor polarized strongly
            if 'ELECTROLYTIC' in description or 'TANTALUM' in description:
                scores[ComponentType.CAPACITOR_POLARIZED] += 0.4  # Stronger boost for polarized types
                scores[ComponentType.CAPACITOR] = max(0, scores[ComponentType.CAPACITOR] - 0.2)  # Reduce non-polarized score
        
        # IC subtype validation
        ic_types = {ComponentType.IC_GENERIC, ComponentType.MICROCONTROLLER, 
                   ComponentType.OPAMP, ComponentType.REGULATOR_LINEAR}
        ic_matches = [t for t in ic_types if t in scores]
        if len(ic_matches) > 1:
            warnings.append(f"Multiple IC types detected: {[t.value for t in ic_matches]}")

# Global detector instance
component_detector = ComponentTypeDetector()

def detect_component_type(reference: str, value: str = "", description: str = "", 
                         footprint: str = "", manufacturer: str = "", 
                         part_number: str = "") -> ComponentAnalysis:
    """
    Convenience function to detect component type.
    
    Args:
        reference: Component reference (e.g., "R1", "C5", "U3")
        value: Component value (e.g., "10K", "100nF", "Red")
        description: Component description
        footprint: Footprint name
        manufacturer: Manufacturer name
        part_number: Manufacturer part number
    
    Returns:
        ComponentAnalysis with detected type and confidence
    """
    return component_detector.analyze_component(
        reference, value, description, footprint, manufacturer, part_number
    )

def get_component_graphics_type(component_type: ComponentType) -> str:
    """
    Map ComponentType enum to graphics type string.
    
    Args:
        component_type: Detected component type
    
    Returns:
        Graphics type string for symbol generation
    """
    # Direct mapping for most types
    return component_type.value

def enhance_component_with_detection(component_data: Dict[str, any]) -> Dict[str, any]:
    """
    Enhance component data with intelligent type detection.
    
    Args:
        component_data: Component dictionary
    
    Returns:
        Enhanced component data with detected type and confidence
    """
    try:
        analysis = detect_component_type(
            reference=component_data.get('reference', ''),
            value=component_data.get('value', ''),
            description=component_data.get('description', ''),
            footprint=component_data.get('footprint', ''),
            manufacturer=component_data.get('manufacturer', ''),
            part_number=component_data.get('part_number', '')
        )
        
        # Update component data
        enhanced_data = component_data.copy()
        enhanced_data.update({
            'component_type': analysis.detected_type.value,
            'graphics_type': get_component_graphics_type(analysis.detected_type),
            'detection_confidence': analysis.confidence,
            'detection_reasoning': analysis.reasoning,
            'alternative_types': [t.value for t in analysis.alternative_types],
            'detection_warnings': analysis.warnings
        })
        
        return enhanced_data
        
    except Exception as e:
        logger.error(f"Error in component type detection: {e}")
        # Return original data with generic type
        enhanced_data = component_data.copy()
        enhanced_data.update({
            'component_type': 'generic',
            'graphics_type': 'generic',
            'detection_confidence': 0.1,
            'detection_reasoning': [f"Detection failed: {str(e)}"],
            'alternative_types': [],
            'detection_warnings': ['Component type detection failed']
        })
        return enhanced_data