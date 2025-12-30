"""
Component Reference Fixer for KiCad S-Expression Generation

This module fixes critical issues in schematic generation:
1. Standardizes component references to proper KiCad designators (R1, U1, D1, etc.)
2. Maps component types to correct symbol library IDs
3. Ensures proper pin counts for each component type
4. Fixes symbol type mismatches

CRITICAL FIXES:
- "ATtiny85 Microcontroller" → "U1"
- "Resistor (330Ω)" → "R1" 
- "LED" → "D1"
- "Decoupling Capacitor" → "C1"
- "Header Pins (2x3 ISP)" → "J1"
- "Voltage Regulator (AMS1117-5V)" → "U2"
- "Power Connector" → "J2"
"""

import re
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class KiCadSymbolType(Enum):
    """Standard KiCad symbol library types with proper lib_id references"""
    RESISTOR = "Device:R"
    CAPACITOR = "Device:C"
    CAPACITOR_POLARIZED = "Device:CP"
    INDUCTOR = "Device:L"
    DIODE = "Device:D"
    LED = "Device:LED"
    ZENER_DIODE = "Device:D_Zener"
    SCHOTTKY_DIODE = "Device:D_Schottky"
    TRANSISTOR_NPN = "Device:Q_NPN_BCE"
    TRANSISTOR_PNP = "Device:Q_PNP_BCE"
    MOSFET_N = "Device:Q_NMOS_GSD"
    MOSFET_P = "Device:Q_PMOS_GSD"
    IC_GENERIC = "Device:IC"
    MICROCONTROLLER_ATTINY85 = "MCU_Microchip_ATtiny:ATtiny85-20PU"
    MICROCONTROLLER_ATMEGA328 = "MCU_Microchip_ATmega:ATmega328P-PU"
    OPAMP = "Amplifier_Operational:LM358"
    REGULATOR_LINEAR = "Regulator_Linear:AMS1117-3.3"
    CRYSTAL = "Device:Crystal"
    OSCILLATOR = "Oscillator:XO32"
    SWITCH = "Switch:SW_Push"
    CONNECTOR_01x02 = "Connector_Generic:Conn_01x02_Male"
    CONNECTOR_02x03 = "Connector_Generic:Conn_02x03_Odd_Even"
    FUSE = "Device:Fuse"
    BATTERY = "Device:Battery_Cell"
    GENERIC = "Device:R_Generic"

@dataclass
class ComponentFix:
    """Component fix result with standardized properties"""
    original_reference: str
    fixed_reference: str
    component_type: str
    symbol_lib_id: str
    pin_count: int
    value: str
    footprint: str
    description: str
    fixes_applied: List[str]
    warnings: List[str]

class ComponentReferenceFixer:
    """
    Fixes component references and symbol mappings for proper KiCad generation.
    
    Solves critical issues:
    - Invalid component references (descriptive names → proper designators)
    - Incorrect symbol type mappings
    - Wrong pin counts for components
    - Duplicate symbol definitions
    """
    
    def __init__(self):
        self.reference_counters = self._init_reference_counters()
        self.symbol_mappings = self._build_symbol_mappings()
        self.pin_count_map = self._build_pin_count_map()
        self.component_patterns = self._build_component_patterns()
    
    def _init_reference_counters(self) -> Dict[str, int]:
        """Initialize reference counters for each component type"""
        return {
            'R': 0,    # Resistors
            'C': 0,    # Capacitors
            'L': 0,    # Inductors
            'D': 0,    # Diodes, LEDs
            'U': 0,    # ICs, Microcontrollers
            'Q': 0,    # Transistors
            'J': 0,    # Connectors
            'SW': 0,   # Switches
            'Y': 0,    # Crystals
            'F': 0,    # Fuses
            'BT': 0,   # Batteries
            'X': 0     # Generic/Unknown
        }
    
    def _build_symbol_mappings(self) -> Dict[str, KiCadSymbolType]:
        """Build component type to KiCad symbol mappings"""
        return {
            'resistor': KiCadSymbolType.RESISTOR,
            'capacitor': KiCadSymbolType.CAPACITOR,
            'capacitor_polarized': KiCadSymbolType.CAPACITOR_POLARIZED,
            'inductor': KiCadSymbolType.INDUCTOR,
            'diode': KiCadSymbolType.DIODE,
            'led': KiCadSymbolType.LED,
            'zener_diode': KiCadSymbolType.ZENER_DIODE,
            'schottky_diode': KiCadSymbolType.SCHOTTKY_DIODE,
            'transistor_npn': KiCadSymbolType.TRANSISTOR_NPN,
            'transistor_pnp': KiCadSymbolType.TRANSISTOR_PNP,
            'mosfet_n': KiCadSymbolType.MOSFET_N,
            'mosfet_p': KiCadSymbolType.MOSFET_P,
            'ic': KiCadSymbolType.IC_GENERIC,
            'microcontroller': KiCadSymbolType.MICROCONTROLLER_ATTINY85,
            'opamp': KiCadSymbolType.OPAMP,
            'regulator_linear': KiCadSymbolType.REGULATOR_LINEAR,
            'crystal': KiCadSymbolType.CRYSTAL,
            'oscillator': KiCadSymbolType.OSCILLATOR,  
            'switch': KiCadSymbolType.SWITCH,
            'connector': KiCadSymbolType.CONNECTOR_01x02,
            'fuse': KiCadSymbolType.FUSE,
            'battery': KiCadSymbolType.BATTERY,
            'generic': KiCadSymbolType.GENERIC,
            'unknown': KiCadSymbolType.GENERIC
        }
    
    def _build_pin_count_map(self) -> Dict[KiCadSymbolType, int]:
        """Build symbol type to pin count mappings"""
        return {
            KiCadSymbolType.RESISTOR: 2,
            KiCadSymbolType.CAPACITOR: 2,
            KiCadSymbolType.CAPACITOR_POLARIZED: 2,
            KiCadSymbolType.INDUCTOR: 2,
            KiCadSymbolType.DIODE: 2,
            KiCadSymbolType.LED: 2,
            KiCadSymbolType.ZENER_DIODE: 2,
            KiCadSymbolType.SCHOTTKY_DIODE: 2,
            KiCadSymbolType.TRANSISTOR_NPN: 3,
            KiCadSymbolType.TRANSISTOR_PNP: 3,
            KiCadSymbolType.MOSFET_N: 3,
            KiCadSymbolType.MOSFET_P: 3,
            KiCadSymbolType.IC_GENERIC: 8,
            KiCadSymbolType.MICROCONTROLLER_ATTINY85: 8,
            KiCadSymbolType.MICROCONTROLLER_ATMEGA328: 28,
            KiCadSymbolType.OPAMP: 8,
            KiCadSymbolType.REGULATOR_LINEAR: 3,
            KiCadSymbolType.CRYSTAL: 2,
            KiCadSymbolType.OSCILLATOR: 4,
            KiCadSymbolType.SWITCH: 2,
            KiCadSymbolType.CONNECTOR_01x02: 2,
            KiCadSymbolType.CONNECTOR_02x03: 6,
            KiCadSymbolType.FUSE: 2,
            KiCadSymbolType.BATTERY: 2,
            KiCadSymbolType.GENERIC: 2
        }
    
    def _build_component_patterns(self) -> Dict[str, Tuple[str, str]]:
        """Build patterns to detect component types from references/descriptions"""
        return {
            # Microcontrollers - CRITICAL FIX
            r'(?i)attiny.*microcontroller': ('microcontroller', 'ATtiny85'),
            r'(?i)atmega.*microcontroller': ('microcontroller', 'ATmega328P'),
            r'(?i)microcontroller': ('microcontroller', 'MCU'),
            r'(?i)mcu': ('microcontroller', 'MCU'),
            
            # LEDs - CRITICAL FIX
            r'(?i)^led$': ('led', 'LED'),
            r'(?i)light.*emitting': ('led', 'LED'),
            r'(?i)red.*led': ('led', 'RED_LED'),
            r'(?i)green.*led': ('led', 'GREEN_LED'),
            r'(?i)blue.*led': ('led', 'BLUE_LED'),
            
            # Resistors - CRITICAL FIX
            r'(?i)resistor.*\(.*ω.*\)': ('resistor', '330Ω'),
            r'(?i)resistor.*\(.*ohm.*\)': ('resistor', '330Ω'),
            r'(?i)^resistor$': ('resistor', 'R'),
            r'(?i)\d+[kKmM]?[ΩΩrR]': ('resistor', '10K'),
            
            # Capacitors - CRITICAL FIX
            r'(?i)decoupling.*capacitor': ('capacitor', '100nF'),
            r'(?i)bypass.*capacitor': ('capacitor', '100nF'),
            r'(?i)^capacitor$': ('capacitor', 'C'),
            r'(?i)electrolytic': ('capacitor_polarized', '100uF'),
            r'(?i)tantalum': ('capacitor_polarized', '10uF'),
            
            # Connectors - CRITICAL FIX
            r'(?i)header.*pins.*2x3.*isp': ('connector', 'ISP_Header'),
            r'(?i)power.*connector': ('connector', 'PWR_CONN'),
            r'(?i)^connector$': ('connector', 'CONN'),
            r'(?i)header.*pins': ('connector', 'HEADER'),
            
            # Voltage Regulators - CRITICAL FIX
            r'(?i)voltage.*regulator.*ams1117': ('regulator_linear', 'AMS1117-5V'),
            r'(?i)voltage.*regulator': ('regulator_linear', 'REG'),
            r'(?i)regulator': ('regulator_linear', 'REG'),
            r'(?i)ldo': ('regulator_linear', 'LDO'),
            
            # Other components
            r'(?i)^diode$': ('diode', 'D'),
            r'(?i)^switch$': ('switch', 'SW'),
            r'(?i)pushbutton': ('switch', 'SW'),
            r'(?i)^crystal$': ('crystal', 'XTAL'),
            r'(?i)oscillator': ('oscillator', 'OSC'),
            r'(?i)^fuse$': ('fuse', 'F'),
            r'(?i)^battery$': ('battery', 'BAT')
        }
    
    def fix_component_reference(self, component: Dict[str, any]) -> ComponentFix:
        """
        Fix component reference and symbol mapping.
        
        Args:
            component: Component dictionary with reference, value, description, etc.
            
        Returns:
            ComponentFix with standardized reference and symbol information
        """
        fixes_applied = []
        warnings = []
        
        original_reference = component.get('reference', '')
        value = component.get('value', '')
        description = component.get('description', '')
        footprint = component.get('footprint', 'Package_DIP:DIP-8_W7.62mm')
        component_type = component.get('component_type', 'unknown')
        
        # Step 1: Detect component type if not already determined
        if component_type in ['unknown', 'generic', '', None]:
            component_type = self._detect_component_type(original_reference, value, description)
            if component_type != 'unknown':
                fixes_applied.append(f"Detected component type: {component_type}")
        
        # Step 2: Generate proper reference designator
        fixed_reference = self._generate_proper_reference(component_type, original_reference)
        if fixed_reference != original_reference:
            fixes_applied.append(f"Fixed reference: '{original_reference}' → '{fixed_reference}'")
        
        # Step 3: Get correct symbol lib_id
        symbol_type = self.symbol_mappings.get(component_type, KiCadSymbolType.GENERIC)
        symbol_lib_id = symbol_type.value
        
        # Step 4: Get correct pin count
        pin_count = self.pin_count_map.get(symbol_type, 2)
        
        # Step 5: Clean up value and description
        cleaned_value = self._clean_component_value(value, component_type)
        if cleaned_value != value:
            fixes_applied.append(f"Cleaned value: '{value}' → '{cleaned_value}'")
        
        # Step 6: Validate symbol mapping
        validation_warnings = self._validate_symbol_mapping(component_type, symbol_type, pin_count)
        warnings.extend(validation_warnings)
        
        return ComponentFix(
            original_reference=original_reference,
            fixed_reference=fixed_reference,
            component_type=component_type,
            symbol_lib_id=symbol_lib_id,
            pin_count=pin_count,
            value=cleaned_value,
            footprint=footprint,
            description=description,
            fixes_applied=fixes_applied,
            warnings=warnings
        )
    
    def _detect_component_type(self, reference: str, value: str, description: str) -> str:
        """Detect component type from reference, value, and description"""
        
        # First try description patterns (most reliable for descriptive references)
        full_text = f"{reference} {value} {description}".upper()
        
        for pattern, (comp_type, _) in self.component_patterns.items():
            if re.search(pattern, full_text):
                return comp_type
        
        # Fall back to reference designator analysis
        if reference:
            ref_upper = reference.upper().strip()
            
            # Standard reference patterns
            if re.match(r'^R\d+', ref_upper):
                return 'resistor'
            elif re.match(r'^C\d+', ref_upper):
                return 'capacitor'
            elif re.match(r'^L\d+', ref_upper):
                return 'inductor'
            elif re.match(r'^D\d+', ref_upper):
                return 'led' if 'LED' in description.upper() else 'diode'
            elif re.match(r'^U\d+', ref_upper):
                if 'MICROCONTROLLER' in description.upper() or 'MCU' in description.upper():
                    return 'microcontroller'
                elif 'REGULATOR' in description.upper():
                    return 'regulator_linear'
                else:
                    return 'ic'
            elif re.match(r'^Q\d+', ref_upper):
                return 'transistor_npn'
            elif re.match(r'^J\d+', ref_upper):
                return 'connector'
            elif re.match(r'^SW\d+', ref_upper):
                return 'switch'
            elif re.match(r'^Y\d+', ref_upper):
                return 'crystal'
            elif re.match(r'^F\d+', ref_upper):
                return 'fuse'
            elif re.match(r'^BT\d+', ref_upper):
                return 'battery'
        
        return 'generic'
    
    def _generate_proper_reference(self, component_type: str, original_reference: str) -> str:
        """Generate proper KiCad reference designator"""
        
        # If already a proper reference, return as-is
        if re.match(r'^[A-Z]+\d+$', original_reference.upper()):
            return original_reference.upper()
        
        # Map component type to reference prefix
        prefix_map = {
            'resistor': 'R',
            'capacitor': 'C',
            'capacitor_polarized': 'C',
            'inductor': 'L',
            'diode': 'D',
            'led': 'D',
            'zener_diode': 'D',
            'schottky_diode': 'D',
            'transistor_npn': 'Q',
            'transistor_pnp': 'Q',
            'mosfet_n': 'Q',
            'mosfet_p': 'Q',
            'ic': 'U',
            'microcontroller': 'U',
            'opamp': 'U',
            'regulator_linear': 'U',
            'crystal': 'Y',
            'oscillator': 'Y',
            'switch': 'SW',
            'connector': 'J',
            'fuse': 'F',
            'battery': 'BT',
            'generic': 'U',
            'unknown': 'U'
        }
        
        prefix = prefix_map.get(component_type, 'U')
        
        # Increment counter and generate reference
        self.reference_counters[prefix] += 1
        return f"{prefix}{self.reference_counters[prefix]}"
    
    def _clean_component_value(self, value: str, component_type: str) -> str:
        """Clean component value for better display"""
        if not value:
            return "Unknown"
        
        # Remove redundant parentheses and descriptions
        cleaned = re.sub(r'\s*\([^)]*\)\s*', '', value)
        cleaned = cleaned.strip()
        
        # Component-specific cleaning
        if component_type == 'resistor':
            # Standardize resistance values
            cleaned = re.sub(r'[ΩΩ]', 'Ω', cleaned)
            cleaned = re.sub(r'\s*OHM\s*', 'Ω', cleaned, flags=re.IGNORECASE)
        elif component_type == 'capacitor':
            # Standardize capacitance values
            cleaned = re.sub(r'[μµ]F', 'µF', cleaned)
            cleaned = re.sub(r'\s*FARAD\s*', 'F', cleaned, flags=re.IGNORECASE)
        elif component_type == 'led':
            # Standardize LED descriptions
            cleaned = re.sub(r'\s*LED\s*$', '', cleaned, flags=re.IGNORECASE)
            if not cleaned:
                cleaned = 'LED'
        
        return cleaned if cleaned else value
    
    def _validate_symbol_mapping(self, component_type: str, symbol_type: KiCadSymbolType, pin_count: int) -> List[str]:
        """Validate symbol mapping and return warnings"""
        warnings = []
        
        # Check for common mapping issues
        if component_type == 'microcontroller' and pin_count != 8 and pin_count != 28:
            warnings.append(f"Microcontroller pin count {pin_count} may be incorrect")
        
        if component_type == 'led' and symbol_type != KiCadSymbolType.LED:
            warnings.append("LED component not mapped to LED symbol")
        
        if component_type == 'connector' and pin_count < 2:
            warnings.append(f"Connector pin count {pin_count} seems too low")
        
        return warnings
    
    def fix_components_batch(self, components: List[Dict[str, any]]) -> List[ComponentFix]:
        """
        Fix multiple components in batch, ensuring unique references.
        
        Args:
            components: List of component dictionaries
            
        Returns:
            List of ComponentFix objects with all fixes applied
        """
        # Reset counters for batch processing
        self.reference_counters = self._init_reference_counters()
        
        fixed_components = []
        for component in components:
            fixed_component = self.fix_component_reference(component)
            fixed_components.append(fixed_component)
        
        return fixed_components
    
    def get_unique_symbol_types(self, fixed_components: List[ComponentFix]) -> List[KiCadSymbolType]:
        """
        Get unique symbol types used in components (for lib_symbols generation).
        
        Args:
            fixed_components: List of fixed components
            
        Returns:
            List of unique KiCad symbol types needed
        """
        symbol_types = set()
        for component in fixed_components:
            # Find symbol type by lib_id
            for symbol_type in KiCadSymbolType:
                if symbol_type.value == component.symbol_lib_id:
                    symbol_types.add(symbol_type)
                    break
        
        return sorted(list(symbol_types), key=lambda x: x.value)

# Global fixer instance
component_reference_fixer = ComponentReferenceFixer()

def fix_component_references(components: List[Dict[str, any]]) -> Tuple[List[ComponentFix], List[str]]:
    """
    Convenience function to fix component references in batch.
    
    Args:
        components: List of component dictionaries
        
    Returns:
        Tuple of (fixed_components, overall_warnings)
    """
    try:
        fixed_components = component_reference_fixer.fix_components_batch(components)
        
        # Collect overall statistics
        total_fixes = sum(len(comp.fixes_applied) for comp in fixed_components)
        total_warnings = sum(len(comp.warnings) for comp in fixed_components)
        
        overall_warnings = []
        if total_fixes > 0:
            overall_warnings.append(f"Applied {total_fixes} component reference fixes")
        if total_warnings > 0:
            overall_warnings.append(f"Generated {total_warnings} validation warnings")
        
        logger.info(f"✅ Fixed {len(fixed_components)} components with {total_fixes} total fixes")
        
        return fixed_components, overall_warnings
        
    except Exception as e:
        error_msg = f"Component reference fixing failed: {str(e)}"
        logger.error(error_msg)
        return [], [error_msg]