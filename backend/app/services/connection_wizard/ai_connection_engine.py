"""
AI Connection Engine for Connection Wizard

This module provides comprehensive AI-powered connection suggestions with circuit
pattern recognition, electrical safety validation, and intelligent optimization.
Integrates with existing PCB Agent services while maintaining isolation within
the connection wizard module.
"""

import asyncio
import json
import logging
from typing import Dict, List, Optional, Any, Tuple, Set
from datetime import datetime
from dataclasses import dataclass
from enum import Enum

from .connection_models import (
    Connection,
    ConnectionSuggestion,
    PinReference,
    ConnectionType,
    ConnectionCategory,
    PinType,
    ValidationResult,
    ValidationIssue,
    ValidationStatus,
)

logger = logging.getLogger(__name__)


class PatternConfidence(Enum):
    """Confidence levels for pattern matching"""
    VERY_HIGH = 0.95
    HIGH = 0.85
    MEDIUM = 0.70
    LOW = 0.50
    VERY_LOW = 0.30


@dataclass
class CircuitPattern:
    """Circuit pattern definition"""
    name: str
    components: List[str]
    connections: List[Dict[str, Any]]
    description: str
    confidence: float
    requirements: List[str]
    warnings: List[str]
    best_practices: List[str]


@dataclass
class ElectricalRule:
    """Electrical design rule"""
    rule_id: str
    description: str
    check_function: str
    severity: ValidationStatus
    parameters: Dict[str, Any]


class AIConnectionEngine:
    """
    Advanced AI-powered connection engine for intelligent circuit design.
    
    This engine analyzes BOM components, recognizes circuit patterns, ensures
    electrical safety, and generates optimized connection suggestions. It
    integrates with existing PCB Agent services while providing fallback
    capabilities for offline operation.
    """
    
    def __init__(self):
        """Initialize the AI connection engine."""
        self._setup_circuit_patterns()
        self._setup_electrical_rules()
        self._setup_ai_integration()
        self._setup_component_knowledge()
        logger.info("AI Connection Engine initialized")
    
    def _setup_circuit_patterns(self):
        """Setup comprehensive circuit pattern library."""
        
        self.circuit_patterns = {
            'led_driver': CircuitPattern(
                name='led_driver',
                components=['led', 'resistor'],
                connections=[
                    {'from_type': 'resistor', 'from_pin': '2', 'to_type': 'led', 'to_pin': '1', 'net': 'LED_DRIVE'},
                    {'from_type': 'led', 'from_pin': '2', 'to_type': 'ground', 'to_pin': 'GND', 'net': 'GND'}
                ],
                description='LED with current limiting resistor',
                confidence=PatternConfidence.VERY_HIGH.value,
                requirements=['One LED and one resistor required'],
                warnings=['Verify current rating matches LED specifications'],
                best_practices=['Place resistor before LED anode', 'Use 220Ω for 3.3V, 470Ω for 5V']
            ),
            
            'power_distribution': CircuitPattern(
                name='power_distribution',
                components=['microcontroller', 'ic', 'capacitor'],
                connections=[
                    {'from_type': 'power', 'from_pin': 'VCC', 'to_type': 'ic', 'to_pin': 'VCC', 'net': 'VCC'},
                    {'from_type': 'capacitor', 'from_pin': '1', 'to_type': 'ic', 'to_pin': 'VCC', 'net': 'VCC'},
                    {'from_type': 'capacitor', 'from_pin': '2', 'to_type': 'ground', 'to_pin': 'GND', 'net': 'GND'}
                ],
                description='Power distribution with decoupling capacitors',
                confidence=PatternConfidence.HIGH.value,
                requirements=['Active components require power connections'],
                warnings=['Add decoupling capacitors near each IC'],
                best_practices=['Use 100nF ceramic capacitors for decoupling', 'Place capacitors close to IC pins']
            ),
            
            'i2c_bus': CircuitPattern(
                name='i2c_bus',
                components=['microcontroller', 'ic'],
                connections=[
                    {'from_type': 'microcontroller', 'from_pin': 'SDA', 'to_type': 'ic', 'to_pin': 'SDA', 'net': 'I2C_SDA'},
                    {'from_type': 'microcontroller', 'from_pin': 'SCL', 'to_type': 'ic', 'to_pin': 'SCL', 'net': 'I2C_SCL'}
                ],
                description='I2C communication bus',
                confidence=PatternConfidence.HIGH.value,
                requirements=['Components with I2C capability'],
                warnings=['Add pull-up resistors to SDA and SCL'],
                best_practices=['Use 4.7kΩ pull-up resistors', 'Connect to same voltage rail']
            ),
            
            'spi_bus': CircuitPattern(
                name='spi_bus',
                components=['microcontroller', 'ic'],
                connections=[
                    {'from_type': 'microcontroller', 'from_pin': 'MOSI', 'to_type': 'ic', 'to_pin': 'MOSI', 'net': 'SPI_MOSI'},
                    {'from_type': 'microcontroller', 'from_pin': 'MISO', 'to_type': 'ic', 'to_pin': 'MISO', 'net': 'SPI_MISO'},
                    {'from_type': 'microcontroller', 'from_pin': 'SCLK', 'to_type': 'ic', 'to_pin': 'SCLK', 'net': 'SPI_SCLK'},
                    {'from_type': 'microcontroller', 'from_pin': 'CS', 'to_type': 'ic', 'to_pin': 'CS', 'net': 'SPI_CS'}
                ],
                description='SPI communication bus',
                confidence=PatternConfidence.HIGH.value,
                requirements=['Components with SPI capability'],
                warnings=['Each slave needs unique CS signal'],
                best_practices=['Keep SPI traces short', 'Use appropriate clock frequency']
            ),
            
            'crystal_oscillator': CircuitPattern(
                name='crystal_oscillator',
                components=['crystal', 'microcontroller', 'capacitor'],
                connections=[
                    {'from_type': 'crystal', 'from_pin': '1', 'to_type': 'microcontroller', 'to_pin': 'XTAL1', 'net': 'XTAL1'},
                    {'from_type': 'crystal', 'from_pin': '2', 'to_type': 'microcontroller', 'to_pin': 'XTAL2', 'net': 'XTAL2'}
                ],
                description='Crystal oscillator circuit',
                confidence=PatternConfidence.MEDIUM.value,
                requirements=['Crystal and microcontroller with XTAL pins'],
                warnings=['Add load capacitors if required'],
                best_practices=['Check datasheet for load capacitance', 'Keep traces short and matched']
            ),
            
            'pull_up_resistor': CircuitPattern(
                name='pull_up_resistor',
                components=['resistor', 'microcontroller'],
                connections=[
                    {'from_type': 'resistor', 'from_pin': '1', 'to_type': 'power', 'to_pin': 'VCC', 'net': 'VCC'},
                    {'from_type': 'resistor', 'from_pin': '2', 'to_type': 'microcontroller', 'to_pin': 'INPUT', 'net': 'SIGNAL'}
                ],
                description='Pull-up resistor for digital input',
                confidence=PatternConfidence.MEDIUM.value,
                requirements=['Digital input pin requiring pull-up'],
                warnings=['Verify input pin supports pull-up'],
                best_practices=['Use 10kΩ for general purpose', 'Use 4.7kΩ for I2C']
            ),
            
            'voltage_divider': CircuitPattern(
                name='voltage_divider',
                components=['resistor', 'resistor'],
                connections=[
                    {'from_type': 'resistor', 'from_pin': '1', 'to_type': 'power', 'to_pin': 'VCC', 'net': 'VCC'},
                    {'from_type': 'resistor', 'from_pin': '2', 'to_type': 'resistor', 'to_pin': '1', 'net': 'VOUT'},
                    {'from_type': 'resistor', 'from_pin': '2', 'to_type': 'ground', 'to_pin': 'GND', 'net': 'GND'}
                ],
                description='Voltage divider circuit',
                confidence=PatternConfidence.LOW.value,
                requirements=['Two resistors for voltage division'],
                warnings=['Consider loading effects'],
                best_practices=['Use high impedance input', 'Calculate based on required voltage']
            )
        }
    
    def _setup_electrical_rules(self):
        """Setup electrical design rules for validation."""
        
        self.electrical_rules = [
            ElectricalRule(
                rule_id='power_to_ground_short',
                description='Prevent direct power to ground connections',
                check_function='check_power_ground_short',
                severity=ValidationStatus.ERROR,
                parameters={}
            ),
            ElectricalRule(
                rule_id='voltage_compatibility',
                description='Ensure voltage level compatibility',
                check_function='check_voltage_compatibility',
                severity=ValidationStatus.WARNING,
                parameters={'tolerance': 0.1}
            ),
            ElectricalRule(
                rule_id='current_limits',
                description='Verify current ratings are not exceeded',
                check_function='check_current_limits',
                severity=ValidationStatus.WARNING,
                parameters={'safety_factor': 0.8}
            ),
            ElectricalRule(
                rule_id='floating_inputs',
                description='Detect floating digital inputs',
                check_function='check_floating_inputs',
                severity=ValidationStatus.WARNING,
                parameters={}
            ),
            ElectricalRule(
                rule_id='multiple_drivers',
                description='Prevent multiple outputs driving same net',
                check_function='check_multiple_drivers',
                severity=ValidationStatus.ERROR,
                parameters={}
            )
        ]
    
    def _setup_ai_integration(self):
        """Setup AI service integration with existing PCB Agent services."""
        self.ai_available = False
        self.services_available = {}
        
        try:
            # Import singleton Ollama service
            from app.services.ollama_service import get_ollama_service
            self.ollama_service = get_ollama_service()
            self.services_available['ollama'] = True
            logger.info("✓ Ollama service singleton integrated")
        except Exception as e:
            logger.warning(f"Ollama service not available: {str(e)}")
            self.ollama_service = None
            self.services_available['ollama'] = False
        
        try:
            # Import existing circuit pattern detector
            from app.services.circuit_pattern_detector import PatternMatcher, ComponentInfo
            from app.models.net_labels import Position
            self.pattern_matcher = PatternMatcher()
            self.ComponentInfo = ComponentInfo  # Store class for later use
            self.Position = Position  # Store Position class
            self.services_available['pattern_detector'] = True
            logger.info("✓ Circuit pattern detector integrated")
        except Exception as e:
            logger.warning(f"Pattern detector not available: {str(e)}")
            self.pattern_matcher = None
            self.ComponentInfo = None
            self.Position = None
            self.services_available['pattern_detector'] = False
        
        try:
            # Import existing component type detector
            from app.utils.component_type_detector import ComponentTypeDetector
            self.component_detector = ComponentTypeDetector()
            self.services_available['component_detector'] = True
            logger.info("✓ Component type detector integrated")
        except Exception as e:
            logger.warning(f"Component detector not available: {str(e)}")
            self.component_detector = None
            self.services_available['component_detector'] = False
        
        try:
            # Import existing net label generator
            from app.services.net_label_generator import LabelNameGenerator
            self.label_generator = LabelNameGenerator()
            self.services_available['label_generator'] = True
            logger.info("✓ Net label generator integrated")
        except Exception as e:
            logger.warning(f"Label generator not available: {str(e)}")
            self.label_generator = None
            self.services_available['label_generator'] = False
        
        # AI is available if Ollama service works
        self.ai_available = self.services_available['ollama']
        
        # Setup confidence scoring system
        self._setup_confidence_scoring()
        
        # Setup intelligent net naming
        self._setup_intelligent_naming()
        
        services_count = sum(self.services_available.values())
        logger.info(f"AI Connection Engine: {services_count}/4 services integrated")
    
    def _setup_confidence_scoring(self):
        """Setup confidence scoring system based on electrical engineering standards."""
        
        # Confidence scoring thresholds following electrical engineering best practices
        self.confidence_levels = {
            # 1.0: Required connections (power, ground) - Must have for functionality
            'CRITICAL_POWER': 1.0,
            'CRITICAL_GROUND': 1.0,
            
            # 0.9: Standard patterns (LED drivers, crystal) - Industry standard practices
            'STANDARD_LED_DRIVER': 0.95,
            'STANDARD_CRYSTAL': 0.92,
            'STANDARD_RESET': 0.90,
            
            # 0.7-0.8: Common practices (pull-ups, decoupling) - Good engineering practice
            'COMMON_PULLUP': 0.85,
            'COMMON_DECOUPLING': 0.82,
            'COMMON_FILTERING': 0.78,
            'COMMON_PROTECTION': 0.75,
            
            # 0.5-0.6: Optional but recommended - Enhancement features
            'OPTIONAL_COMMUNICATION': 0.65,
            'OPTIONAL_INDICATORS': 0.60,
            'OPTIONAL_TEST_POINTS': 0.55,
            
            # Below 0.5: Possible but needs review - Requires engineering judgment
            'REVIEW_EXPERIMENTAL': 0.45,
            'REVIEW_ALTERNATIVE': 0.40,
            'REVIEW_UNCERTAIN': 0.35
        }
        
        # Connection type to confidence mapping
        self.connection_confidence_map = {
            # Critical connections
            ConnectionCategory.POWER: 'CRITICAL_POWER',
            ConnectionCategory.GROUND: 'CRITICAL_GROUND',
            
            # Standard patterns
            'led_driver': 'STANDARD_LED_DRIVER',
            'crystal_oscillator': 'STANDARD_CRYSTAL',
            'reset_circuit': 'STANDARD_RESET',
            
            # Common practices
            'pull_up': 'COMMON_PULLUP',
            'bypass_capacitor': 'COMMON_DECOUPLING',
            'rc_filter': 'COMMON_FILTERING',
            'protection': 'COMMON_PROTECTION',
            
            # Optional features
            ConnectionCategory.COMMUNICATION: 'OPTIONAL_COMMUNICATION',
            'status_led': 'OPTIONAL_INDICATORS',
            'test_point': 'OPTIONAL_TEST_POINTS',
            
            # Needs review
            'experimental': 'REVIEW_EXPERIMENTAL',
            'alternative': 'REVIEW_ALTERNATIVE'
        }
    
    def _setup_intelligent_naming(self):
        """Setup intelligent net naming conventions following industry standards."""
        
        # Standard net naming patterns
        self.net_naming_patterns = {
            # Power nets with voltage level specification
            'power': {
                'vcc': 'VCC',
                'vdd': 'VDD', 
                '3v3': '+3V3',
                '5v': '+5V',
                '12v': '+12V',
                'vbat': 'VBAT',
                'vusb': 'VUSB',
                'vref': 'VREF'
            },
            
            # Ground nets with type specification
            'ground': {
                'gnd': 'GND',
                'vss': 'VSS',
                'agnd': 'AGND',  # Analog ground
                'dgnd': 'DGND',  # Digital ground
                'pgnd': 'PGND'   # Power ground
            },
            
            # LED nets with descriptive naming
            'led': {
                'drive': 'LED_DRIVE_{index}',
                'anode': 'LED_ANODE_{index}',
                'cathode': 'LED_CATHODE_{index}',
                'status': 'STATUS_LED_{index}',
                'power': 'PWR_LED_{index}',
                'error': 'ERR_LED_{index}'
            },
            
            # Communication nets with protocol specification
            'communication': {
                'i2c_sda': 'I2C_SDA',
                'i2c_scl': 'I2C_SCL',
                'spi_mosi': 'SPI_MOSI',
                'spi_miso': 'SPI_MISO',
                'spi_sclk': 'SPI_SCLK',
                'spi_cs': 'SPI_CS_{index}',
                'uart_tx': 'UART_TX',
                'uart_rx': 'UART_RX',
                'can_h': 'CAN_H',
                'can_l': 'CAN_L'
            },
            
            # Control signals with function indication
            'control': {
                'reset': 'RESET',
                'enable': 'ENABLE',
                'interrupt': 'INT_{index}',
                'pwm': 'PWM_{index}',
                'clock': 'CLK_{index}',
                'strobe': 'STROBE_{index}',
                'chip_select': 'CS_{index}',
                'output_enable': 'OE_{index}'
            },
            
            # Analog signals with type indication
            'analog': {
                'adc': 'ADC_{index}',
                'dac': 'DAC_{index}',
                'analog_in': 'AIN_{index}',
                'analog_out': 'AOUT_{index}',
                'reference': 'VREF_{index}',
                'sense': 'SENSE_{index}'
            },
            
            # Clock and timing signals
            'timing': {
                'crystal': 'XTAL{index}',
                'oscillator': 'OSC_{index}',
                'clock_in': 'CLK_IN',
                'clock_out': 'CLK_OUT'
            }
        }
        
        # Component type to net category mapping
        self.component_net_mapping = {
            'led': 'led',
            'microcontroller': ['power', 'ground', 'communication', 'control'],
            'crystal': 'timing',
            'resistor': 'control',  # Often used for pull-ups, current limiting
            'capacitor': 'power',   # Often used for decoupling
            'sensor': ['communication', 'analog'],
            'memory': 'communication'
        }
    
    def _generate_intelligent_net_name(
        self, 
        pattern_type: str, 
        components: List[Dict], 
        index: int = 1
    ) -> str:
        """Generate intelligent net name based on circuit pattern and components"""
        
        # Map pattern types to naming categories
        pattern_to_category = {
            'power_rail': 'power',
            'ground_rail': 'ground',
            'led_driver': 'led',
            'crystal_oscillator': 'timing',
            'communication_bus': 'communication',
            'pullup_resistor': 'control',
            'bypass_capacitor': 'power'
        }
        
        category = pattern_to_category.get(pattern_type, 'control')
        
        if category == 'power':
            # Determine power rail voltage
            voltage_indicators = ['3.3', '3v3', '5v', '5.0', '12v']
            for comp in components:
                comp_value = (comp.get('value') or '').lower()
                if '3.3' in comp_value or '3v3' in comp_value:
                    return 'VCC_3V3'
                elif '5' in comp_value and 'v' in comp_value:
                    return 'VCC_5V'
                elif '12' in comp_value and 'v' in comp_value:
                    return 'VCC_12V'
            return 'VCC'

        elif category == 'ground':
            # Check for specialized ground types
            for comp in components:
                comp_desc = (comp.get('description') or '').lower()
                if 'analog' in comp_desc:
                    return 'AGND'
                elif 'digital' in comp_desc:
                    return 'DGND'
            return 'GND'
            
        elif category == 'led':
            # Determine LED type from description
            led_comp = next((c for c in components if c.get('type') == 'led'), None)
            if led_comp:
                led_desc = (led_comp.get('description') or '').lower()
                if 'status' in led_desc:
                    return f'STATUS_LED_{index}'
                elif 'power' in led_desc or 'pwr' in led_desc:
                    return f'PWR_LED_{index}'
                elif 'error' in led_desc or 'err' in led_desc:
                    return f'ERR_LED_{index}'
            return f'LED_DRIVE_{index}'
            
        elif category == 'timing':
            # Crystal oscillator naming
            crystal_comp = next((c for c in components if c.get('type') == 'crystal'), None)
            if crystal_comp and index <= 2:
                return f'XTAL{index}'
            return f'OSC_{index}'
            
        elif category == 'communication':
            # Communication protocol specific
            if 'i2c' in pattern_type.lower():
                return 'I2C_SDA' if index == 1 else 'I2C_SCL'
            elif 'spi' in pattern_type.lower():
                spi_signals = ['SPI_MOSI', 'SPI_MISO', 'SPI_SCLK', 'SPI_CS']
                return spi_signals[min(index-1, len(spi_signals)-1)]
            elif 'uart' in pattern_type.lower():
                return 'UART_TX' if index == 1 else 'UART_RX'
            return f'COMM_{index}'
            
        else:
            # Control signals with descriptive names
            return f'CTRL_{index}'
    
    def _apply_existing_label_generator_rules(
        self, 
        components: List[Dict], 
        connections: List[Connection]
    ) -> List[Connection]:
        """Apply rules from existing net_label_generator patterns"""
        
        if not self.label_generator:
            return connections
        
        try:
            # Convert components to format expected by label generator
            for connection in connections:
                # Apply intelligent naming based on existing patterns
                if self.services_available.get('label_generator'):
                    # Use existing service to generate better net names
                    enhanced_name = self._enhance_net_name_with_service(
                        connection.net_name, 
                        components
                    )
                    if enhanced_name:
                        connection.net_name = enhanced_name
                        
        except Exception as e:
            logger.warning(f"Failed to apply label generator rules: {str(e)}")
        
        return connections
    
    def _enhance_net_name_with_service(
        self, 
        current_name: str, 
        components: List[Dict]
    ) -> Optional[str]:
        """Enhance net name using existing label generator service"""
        
        try:
            # Map current name to enhanced version using existing patterns
            name_lower = current_name.lower()
            
            # Power and ground standardization
            if any(power_kw in name_lower for power_kw in ['vcc', 'vdd', 'power']):
                return 'VCC'
            elif any(gnd_kw in name_lower for gnd_kw in ['gnd', 'ground', 'vss']):
                return 'GND'
            
            # LED patterns from existing service
            elif 'led' in name_lower:
                if 'drive' in name_lower:
                    return current_name  # Keep LED_DRIVE_x format
                elif 'status' in name_lower:
                    return current_name.replace('led', 'STATUS_LED')
                
            # Communication patterns
            elif 'i2c' in name_lower:
                if 'sda' in name_lower:
                    return 'I2C_SDA'
                elif 'scl' in name_lower:
                    return 'I2C_SCL'
                    
            elif 'spi' in name_lower:
                if 'mosi' in name_lower:
                    return 'SPI_MOSI'
                elif 'miso' in name_lower:
                    return 'SPI_MISO'
                elif 'sclk' in name_lower or 'clk' in name_lower:
                    return 'SPI_SCLK'
                elif 'cs' in name_lower:
                    return 'SPI_CS'
                    
            # Crystal/timing patterns
            elif 'xtal' in name_lower or 'crystal' in name_lower:
                if '1' in current_name:
                    return 'XTAL1'
                elif '2' in current_name:
                    return 'XTAL2'
                    
            return None  # No enhancement needed
            
        except Exception as e:
            logger.debug(f"Net name enhancement failed: {str(e)}")
            return None
    
    def _setup_component_knowledge(self):
        """Setup component knowledge base."""
        
        self.component_knowledge = {
            'resistor': {
                'pins': ['1', '2'],
                'pin_types': {
                    '1': PinType.PASSIVE,
                    '2': PinType.PASSIVE
                },
                'typical_applications': ['current_limiting', 'pull_up', 'pull_down', 'voltage_divider'],
                'common_values': ['220', '470', '1K', '4.7K', '10K'],
                'power_ratings': [0.125, 0.25, 0.5, 1.0]
            },
            'capacitor': {
                'pins': ['1', '2'],
                'pin_types': {
                    '1': PinType.PASSIVE,
                    '2': PinType.PASSIVE
                },
                'typical_applications': ['decoupling', 'filtering', 'energy_storage'],
                'common_values': ['10pF', '100nF', '1µF', '10µF'],
                'voltage_ratings': [6.3, 16, 25, 50, 100]
            },
            'led': {
                'pins': ['1', '2'],
                'pin_types': {
                    '1': PinType.INPUT,  # Anode
                    '2': PinType.GROUND  # Cathode
                },
                'typical_applications': ['indicator', 'status', 'display'],
                'forward_voltage': {'red': 1.8, 'green': 2.1, 'blue': 3.2, 'white': 3.2},
                'typical_current': 0.02  # 20mA
            },
            'microcontroller': {
                'typical_pins': ['VCC', 'GND', 'XTAL1', 'XTAL2', 'RST', 'GPIO'],
                'pin_types': {
                    'VCC': PinType.POWER,
                    'GND': PinType.GROUND,
                    'XTAL1': PinType.INPUT,
                    'XTAL2': PinType.OUTPUT,
                    'RST': PinType.INPUT,
                    'GPIO': PinType.BIDIRECTIONAL
                },
                'voltage_levels': [3.3, 5.0],
                'communication_interfaces': ['I2C', 'SPI', 'UART'],
                'requires': ['power', 'ground', 'decoupling_capacitor']
            },
            'crystal': {
                'pins': ['1', '2'],
                'pin_types': {
                    '1': PinType.BIDIRECTIONAL,
                    '2': PinType.BIDIRECTIONAL
                },
                'typical_applications': ['timing', 'clock_generation'],
                'common_frequencies': [8000000, 16000000, 20000000, 32768],
                'requires': ['load_capacitors']
            }
        }
    
    async def suggest_connections(
        self,
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """
        Generate intelligent connection suggestions for components with real logic.
        
        Args:
            components: List of BOM components
            
        Returns:
            List of connection suggestions with reasoning and confidence
        """
        logger.info(f"Generating connection suggestions for {len(components)} components")
        
        suggestions = []
        
        try:
            # Phase 1: Power distribution (with timeout)
            try:
                power_suggestions = await asyncio.wait_for(
                    asyncio.to_thread(self._suggest_power_connections, components),
                    timeout=3.0
                )
                suggestions.extend(power_suggestions)
            except asyncio.TimeoutError:
                logger.warning("Power suggestion phase timed out after 3 seconds")
            
            # Phase 2: Circuit patterns (built-in detection, with timeout)
            try:
                pattern_suggestions = await asyncio.wait_for(
                    asyncio.to_thread(self._detect_and_suggest_patterns, components),
                    timeout=3.0
                )
                suggestions.extend(pattern_suggestions)
            except asyncio.TimeoutError:
                logger.warning("Pattern suggestion phase timed out after 3 seconds")
            
            # Phase 2.5: Enhanced pattern detection using existing service
            if self.services_available.get('pattern_detector'):
                enhanced_pattern_suggestions = await self._integrate_existing_pattern_detection(components)
                suggestions.extend(enhanced_pattern_suggestions)
            
            # Phase 3: Communication interfaces (with timeout)
            try:
                comm_suggestions = await asyncio.wait_for(
                    asyncio.to_thread(self._suggest_communication_buses, components),
                    timeout=3.0
                )
                suggestions.extend(comm_suggestions)
            except asyncio.TimeoutError:
                logger.warning("Communication suggestion phase timed out after 3 seconds")
            
            # Phase 4: Safety additions (pull-ups, current limiting, with timeout)
            try:
                safety_suggestions = await asyncio.wait_for(
                    asyncio.to_thread(self._suggest_safety_components, components),
                    timeout=3.0
                )
                suggestions.extend(safety_suggestions)
            except asyncio.TimeoutError:
                logger.warning("Safety suggestion phase timed out after 3 seconds")
            
            # Phase 5: AI-enhanced suggestions if available
            if self.ai_available:
                ai_suggestions = await self._get_ai_enhanced_suggestions(components)
                suggestions.extend(ai_suggestions)
            
            # Phase 6: Apply existing net label generator rules (with timeout)
            if self.services_available.get('label_generator'):
                try:
                    suggestions = await asyncio.wait_for(
                        self._apply_existing_label_generator_integration(components, suggestions),
                        timeout=5.0
                    )
                except asyncio.TimeoutError:
                    logger.warning("Label generator integration timed out after 5 seconds")
            
            # Phase 7: Validate electrical engineering best practices (with timeout)
            try:
                suggestions = await asyncio.wait_for(
                    asyncio.to_thread(self._validate_electrical_engineering_practices, suggestions),
                    timeout=3.0
                )
            except asyncio.TimeoutError:
                logger.warning("Engineering practices validation timed out after 3 seconds")
            
            # Rank and optimize suggestions (with timeout)
            try:
                ranked_suggestions = await asyncio.wait_for(
                    asyncio.to_thread(self._rank_suggestions, suggestions),
                    timeout=2.0
                )
            except asyncio.TimeoutError:
                logger.warning("Suggestion ranking timed out after 2 seconds, returning unranked suggestions")
                ranked_suggestions = suggestions
            
            logger.info(f"Generated {len(ranked_suggestions)} connection suggestions")
            return ranked_suggestions[:15]  # Limit to top 15 suggestions
            
        except Exception as e:
            logger.error(f"Error generating connection suggestions: {str(e)}")
            return []
    
    async def apply_circuit_pattern(
        self,
        pattern_name: str,
        components: List[Dict[str, Any]]
    ) -> List[Connection]:
        """
        Apply specific circuit pattern to components.
        
        Args:
            pattern_name: Name of circuit pattern to apply
            components: Available components
            
        Returns:
            List of connections implementing the pattern
        """
        logger.info(f"Applying circuit pattern: {pattern_name}")
        
        if pattern_name not in self.circuit_patterns:
            raise ValueError(f"Unknown circuit pattern: {pattern_name}")
        
        pattern = self.circuit_patterns[pattern_name]
        connections = []
        
        try:
            # Find suitable components for pattern
            suitable_components = self._find_pattern_components(pattern, components)
            
            if not suitable_components:
                logger.warning(f"No suitable components found for pattern {pattern_name}")
                return []
            
            # Generate connections based on pattern
            connections = await self._create_pattern_connections(pattern, suitable_components)
            
            logger.info(f"Created {len(connections)} connections for pattern {pattern_name}")
            return connections
            
        except Exception as e:
            logger.error(f"Error applying pattern {pattern_name}: {str(e)}")
            return []
    
    async def validate_electrical_rules(
        self,
        connections: List[Connection]
    ) -> List[ValidationResult]:
        """
        Validate connections against electrical design rules.
        
        Args:
            connections: List of connections to validate
            
        Returns:
            List of validation results with issues and suggestions
        """
        logger.info(f"Validating {len(connections)} connections against electrical rules")
        
        results = []
        
        try:
            for rule in self.electrical_rules:
                result = await self._apply_electrical_rule(rule, connections)
                if result:
                    results.append(result)
            
            logger.info(f"Validation complete: {len(results)} rule results")
            return results
            
        except Exception as e:
            logger.error(f"Error during electrical validation: {str(e)}")
            return []
    
    async def optimize_connections(
        self,
        connections: List[Connection]
    ) -> List[Connection]:
        """
        Optimize connections for better performance and reliability.
        
        Args:
            connections: Original connections to optimize
            
        Returns:
            Optimized list of connections
        """
        logger.info(f"Optimizing {len(connections)} connections")
        
        try:
            optimized = list(connections)  # Start with copy
            
            # Remove redundant connections
            optimized = self._remove_redundant_connections(optimized)
            
            # Merge compatible connections
            optimized = self._merge_compatible_connections(optimized)
            
            # Optimize net naming
            optimized = self._optimize_net_names(optimized)
            
            # Sort by importance
            optimized = self._sort_by_importance(optimized)
            
            logger.info(f"Optimization complete: {len(optimized)} connections")
            return optimized
            
        except Exception as e:
            logger.error(f"Error optimizing connections: {str(e)}")
            return connections
    
    async def _analyze_components(
        self,
        components: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Analyze components with enhanced type detection."""
        
        analyzed = []
        
        for comp in components:
            analysis = {
                'reference': comp.get('reference', ''),
                'type': (comp.get('type') or 'unknown').lower(),
                'value': comp.get('value', ''),
                'description': comp.get('description', ''),
                'footprint': comp.get('footprint', ''),
                'pins': [],
                'electrical_properties': {},
                'applications': []
            }
            
            # Enhanced type detection if component detector available
            if self.component_detector and analysis['type'] == 'unknown':
                try:
                    detection_result = self.component_detector.analyze_component(
                        reference=comp.get('reference', ''),
                        value=comp.get('value', ''),
                        description=comp.get('description', ''),
                        footprint=comp.get('footprint', ''),
                        manufacturer=comp.get('manufacturer', ''),
                        part_number=comp.get('part_number', '')
                    )
                    
                    if detection_result and hasattr(detection_result, 'detected_type'):
                        analysis['type'] = detection_result.detected_type.value.lower()
                        analysis['detection_confidence'] = detection_result.confidence
                        analysis['detection_reasoning'] = detection_result.reasoning
                        analysis['alternative_types'] = [t.value for t in detection_result.alternative_types]
                        
                        # Log successful detection
                        logger.info(f"Enhanced detection for {comp.get('reference')}: {analysis['type']} (confidence: {detection_result.confidence:.2f})")
                        
                except Exception as e:
                    logger.warning(f"Component detection failed for {comp.get('reference', 'unknown')}: {str(e)}")
            
            # Add knowledge-based information
            comp_type = analysis['type']
            if comp_type in self.component_knowledge:
                knowledge = self.component_knowledge[comp_type]
                analysis['pins'] = knowledge.get('pins', [])
                analysis['pin_types'] = knowledge.get('pin_types', {})
                analysis['applications'] = knowledge.get('typical_applications', [])
                
                # Add electrical properties
                if 'voltage_levels' in knowledge:
                    analysis['electrical_properties']['voltage_levels'] = knowledge['voltage_levels']
                if 'typical_current' in knowledge:
                    analysis['electrical_properties']['current'] = knowledge['typical_current']
            
            analyzed.append(analysis)
        
        return analyzed
    
    async def _generate_ai_suggestions(
        self,
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """Generate suggestions using AI assistance."""
        
        suggestions = []
        
        try:
            # Prepare component context for AI
            component_context = []
            for comp in components:
                context = f"{comp['reference']}: {comp['type']}"
                if comp.get('value'):
                    context += f" ({comp['value']})"
                if comp.get('applications'):
                    context += f" - Applications: {', '.join(comp['applications'])}"
                component_context.append(context)
            
            prompt = f"""
Analyze these PCB components and suggest intelligent connections:

Components:
{chr(10).join(component_context)}

Generate connection suggestions focusing on:
1. Power distribution (VCC, GND connections)
2. Communication interfaces (I2C, SPI, UART)
3. Circuit patterns (LED drivers, oscillators, pull-up resistors)
4. Safety considerations (current limiting, voltage levels)

Return JSON array of suggestions:
[{{
    "from_component": "component_ref",
    "from_pin": "pin_id",
    "to_component": "component_ref", 
    "to_pin": "pin_id",
    "net_name": "net_name",
    "category": "power|ground|signal|communication|clock",
    "reasoning": "explanation",
    "confidence": 0.0-1.0,
    "pattern": "circuit_pattern_if_applicable",
    "warnings": ["warning_messages"],
    "best_practices": ["recommendations"]
}}]
"""
            
            response = await self.ollama_service.generate_component_analysis(prompt, model="gpt-oss:120b")
            
            if response and response.get('content'):
                ai_results = json.loads(response['content'])
                
                for result in ai_results:
                    # Create connection from AI result
                    connection = Connection(
                        net_name=result.get('net_name', 'AI_NET'),
                        from_pin=PinReference(
                            component_ref=result.get('from_component', ''),
                            pin_id=result.get('from_pin', '1')
                        ),
                        to_pins=[PinReference(
                            component_ref=result.get('to_component', ''),
                            pin_id=result.get('to_pin', '1')
                        )],
                        category=ConnectionCategory(result.get('category', 'signal'))
                    )
                    
                    # Create suggestion
                    suggestion = ConnectionSuggestion(
                        connection=connection,
                        reasoning=result.get('reasoning', 'AI suggested connection'),
                        confidence=min(max(result.get('confidence', 0.5), 0.0), 1.0),
                        circuit_pattern=result.get('pattern'),
                        warnings=result.get('warnings', []),
                        prerequisites=result.get('best_practices', [])
                    )
                    
                    suggestions.append(suggestion)
            
        except Exception as e:
            logger.warning(f"AI suggestion generation failed: {str(e)}")
        
        return suggestions
    
    async def _generate_pattern_suggestions(
        self,
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """Generate suggestions based on recognized circuit patterns."""
        
        suggestions = []
        
        # Check each pattern against available components
        for pattern_name, pattern in self.circuit_patterns.items():
            suitable_components = self._find_pattern_components(pattern, components)
            
            if suitable_components:
                pattern_connections = await self._create_pattern_connections(pattern, suitable_components)
                
                for connection in pattern_connections:
                    suggestion = ConnectionSuggestion(
                        connection=connection,
                        reasoning=f"Detected {pattern.description} pattern",
                        confidence=pattern.confidence,
                        circuit_pattern=pattern_name,
                        prerequisites=pattern.requirements,
                        warnings=pattern.warnings
                    )
                    suggestions.append(suggestion)
        
        return suggestions
    
    async def _generate_fundamental_connections(
        self,
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """Generate fundamental connections (power, ground, etc.)."""
        
        suggestions = []
        
        # Power connections
        power_suggestions = await self._generate_power_connections(components)
        suggestions.extend(power_suggestions)
        
        # Ground connections  
        ground_suggestions = await self._generate_ground_connections(components)
        suggestions.extend(ground_suggestions)
        
        # Communication interfaces
        comm_suggestions = await self._generate_communication_connections(components)
        suggestions.extend(comm_suggestions)
        
        return suggestions
    
    async def _generate_power_connections(
        self,
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """Generate power distribution connections."""
        
        suggestions = []
        power_components = []
        
        # Find components that need power
        for comp in components:
            if comp['type'] in ['microcontroller', 'ic']:
                power_components.append(comp)
        
        # Create power rail connections
        if len(power_components) > 1:
            for i in range(len(power_components) - 1):
                from_comp = power_components[i]
                to_comp = power_components[i + 1]
                
                connection = Connection(
                    net_name='VCC',
                    from_pin=PinReference(
                        component_ref=from_comp['reference'],
                        pin_id='VCC',
                        pin_type=PinType.POWER
                    ),
                    to_pins=[PinReference(
                        component_ref=to_comp['reference'],
                        pin_id='VCC',
                        pin_type=PinType.POWER
                    )],
                    category=ConnectionCategory.POWER,
                    voltage_level=3.3
                )
                
                suggestion = ConnectionSuggestion(
                    connection=connection,
                    reasoning="All active components need power supply connection",
                    confidence=PatternConfidence.VERY_HIGH.value,
                    circuit_pattern='power_distribution',
                    prerequisites=['Verify voltage compatibility'],
                    warnings=['Add decoupling capacitors near each IC']
                )
                suggestions.append(suggestion)
        
        return suggestions
    
    async def _generate_ground_connections(
        self,
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """Generate ground connections."""
        
        suggestions = []
        ground_components = []
        
        # Find components that need ground
        for comp in components:
            if comp['type'] in ['microcontroller', 'ic', 'led', 'capacitor']:
                ground_components.append(comp)
        
        # Create ground connections
        if len(ground_components) > 1:
            for comp in ground_components[1:]:
                connection = Connection(
                    net_name='GND',
                    from_pin=PinReference(
                        component_ref=ground_components[0]['reference'],
                        pin_id='GND' if ground_components[0]['type'] in ['microcontroller', 'ic'] else '2',
                        pin_type=PinType.GROUND
                    ),
                    to_pins=[PinReference(
                        component_ref=comp['reference'],
                        pin_id='GND' if comp['type'] in ['microcontroller', 'ic'] else '2',
                        pin_type=PinType.GROUND
                    )],
                    category=ConnectionCategory.GROUND
                )
                
                suggestion = ConnectionSuggestion(
                    connection=connection,
                    reasoning="Common ground connection required for all components",
                    confidence=PatternConfidence.VERY_HIGH.value,
                    circuit_pattern='power_distribution'
                )
                suggestions.append(suggestion)
        
        return suggestions
    
    async def _generate_communication_connections(
        self,
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """Generate communication interface connections."""
        
        suggestions = []
        
        # Find microcontrollers and communication-capable ICs
        mcus = [comp for comp in components if comp['type'] == 'microcontroller']
        ics = [comp for comp in components if comp['type'] == 'ic']
        
        # Generate I2C connections if applicable
        if mcus and ics:
            for mcu in mcus:
                for ic in ics:
                    # I2C SDA connection
                    sda_connection = Connection(
                        net_name='I2C_SDA',
                        from_pin=PinReference(
                            component_ref=mcu['reference'],
                            pin_id='SDA',
                            pin_type=PinType.BIDIRECTIONAL
                        ),
                        to_pins=[PinReference(
                            component_ref=ic['reference'],
                            pin_id='SDA',
                            pin_type=PinType.BIDIRECTIONAL
                        )],
                        category=ConnectionCategory.COMMUNICATION
                    )
                    
                    sda_suggestion = ConnectionSuggestion(
                        connection=sda_connection,
                        reasoning="I2C SDA line for data communication",
                        confidence=PatternConfidence.MEDIUM.value,
                        circuit_pattern='i2c_bus',
                        prerequisites=['Verify I2C capability of both components'],
                        warnings=['Add 4.7kΩ pull-up resistor to SDA line']
                    )
                    suggestions.append(sda_suggestion)
                    
                    # I2C SCL connection
                    scl_connection = Connection(
                        net_name='I2C_SCL',
                        from_pin=PinReference(
                            component_ref=mcu['reference'],
                            pin_id='SCL',
                            pin_type=PinType.BIDIRECTIONAL
                        ),
                        to_pins=[PinReference(
                            component_ref=ic['reference'],
                            pin_id='SCL',
                            pin_type=PinType.BIDIRECTIONAL
                        )],
                        category=ConnectionCategory.COMMUNICATION
                    )
                    
                    scl_suggestion = ConnectionSuggestion(
                        connection=scl_connection,
                        reasoning="I2C SCL line for clock communication",
                        confidence=PatternConfidence.MEDIUM.value,
                        circuit_pattern='i2c_bus',
                        prerequisites=['Verify I2C capability of both components'],
                        warnings=['Add 4.7kΩ pull-up resistor to SCL line']
                    )
                    suggestions.append(scl_suggestion)
        
        return suggestions
    
    def _find_pattern_components(
        self,
        pattern: CircuitPattern,
        components: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Find components suitable for a circuit pattern."""
        
        suitable = {}
        
        for required_type in pattern.components:
            if required_type == '*':  # Any component type
                suitable[required_type] = components
            else:
                matching = [comp for comp in components if comp['type'] == required_type]
                if matching:
                    suitable[required_type] = matching
        
        # Check if we have all required component types
        required_types = [t for t in pattern.components if t != '*']
        if all(t in suitable for t in required_types):
            return suitable
        
        return {}
    
    async def _create_pattern_connections(
        self,
        pattern: CircuitPattern,
        suitable_components: Dict[str, List[Dict[str, Any]]]
    ) -> List[Connection]:
        """Create connections based on circuit pattern."""
        
        connections = []
        
        for conn_spec in pattern.connections:
            from_type = conn_spec.get('from_type')
            to_type = conn_spec.get('to_type')
            
            # Find suitable components for this connection
            from_components = suitable_components.get(from_type, [])
            to_components = suitable_components.get(to_type, [])
            
            if from_components and to_components:
                from_comp = from_components[0]  # Use first available
                to_comp = to_components[0] if to_components != from_components else from_components[1] if len(from_components) > 1 else to_components[0]
                
                connection = Connection(
                    net_name=conn_spec.get('net', f"NET_{from_comp['reference']}_{to_comp['reference']}"),
                    from_pin=PinReference(
                        component_ref=from_comp['reference'],
                        pin_id=conn_spec.get('from_pin', '1')
                    ),
                    to_pins=[PinReference(
                        component_ref=to_comp['reference'],
                        pin_id=conn_spec.get('to_pin', '1')
                    )],
                    category=self._determine_connection_category(conn_spec.get('net', ''))
                )
                
                connections.append(connection)
        
        return connections
    
    def _determine_connection_category(self, net_name: str) -> ConnectionCategory:
        """Determine connection category from net name."""
        net_lower = net_name.lower()
        
        if any(keyword in net_lower for keyword in ['vcc', 'vdd', 'power']):
            return ConnectionCategory.POWER
        elif any(keyword in net_lower for keyword in ['gnd', 'ground', 'vss']):
            return ConnectionCategory.GROUND
        elif any(keyword in net_lower for keyword in ['i2c', 'spi', 'uart']):
            return ConnectionCategory.COMMUNICATION
        elif any(keyword in net_lower for keyword in ['xtal', 'clk', 'clock']):
            return ConnectionCategory.CLOCK
        elif any(keyword in net_lower for keyword in ['adc', 'dac', 'analog']):
            return ConnectionCategory.ANALOG
        elif any(keyword in net_lower for keyword in ['rst', 'reset', 'en', 'enable']):
            return ConnectionCategory.SPECIAL
        else:
            return ConnectionCategory.SIGNAL
    
    async def _optimize_suggestions(
        self,
        suggestions: List[ConnectionSuggestion]
    ) -> List[ConnectionSuggestion]:
        """Optimize and rank connection suggestions."""
        
        # Remove duplicates based on connection signature
        unique_suggestions = []
        seen_signatures = set()
        
        for suggestion in suggestions:
            signature = self._get_connection_signature(suggestion.connection)
            if signature not in seen_signatures:
                seen_signatures.add(signature)
                unique_suggestions.append(suggestion)
        
        # Sort by confidence and importance
        unique_suggestions.sort(key=lambda s: (s.confidence, self._get_importance_score(s)), reverse=True)
        
        return unique_suggestions
    
    def _get_connection_signature(self, connection: Connection) -> str:
        """Generate unique signature for connection."""
        from_sig = f"{connection.from_pin.component_ref}.{connection.from_pin.pin_id}"
        to_sigs = [f"{pin.component_ref}.{pin.pin_id}" for pin in connection.to_pins]
        return f"{from_sig} -> {','.join(sorted(to_sigs))}"
    
    def _get_importance_score(self, suggestion: ConnectionSuggestion) -> float:
        """Calculate importance score for suggestion ranking."""
        score = 0.0
        
        # Power and ground connections are most important
        if suggestion.connection.category == ConnectionCategory.POWER:
            score += 1.0
        elif suggestion.connection.category == ConnectionCategory.GROUND:
            score += 0.9
        elif suggestion.connection.category == ConnectionCategory.COMMUNICATION:
            score += 0.7
        elif suggestion.connection.category == ConnectionCategory.CLOCK:
            score += 0.6
        else:
            score += 0.4
        
        # Pattern-based connections are more important
        if suggestion.circuit_pattern:
            score += 0.2
        
        # Fewer warnings means higher importance
        score -= len(suggestion.warnings) * 0.05
        
        return score
    
    async def _apply_electrical_rule(
        self,
        rule: ElectricalRule,
        connections: List[Connection]
    ) -> Optional[ValidationResult]:
        """Apply single electrical rule to connections."""
        
        issues = []
        
        # Apply rule based on check function
        if rule.check_function == 'check_power_ground_short':
            issues = self._check_power_ground_short(connections)
        elif rule.check_function == 'check_voltage_compatibility':
            issues = self._check_voltage_compatibility(connections, rule.parameters)
        elif rule.check_function == 'check_current_limits':
            issues = self._check_current_limits(connections, rule.parameters)
        elif rule.check_function == 'check_floating_inputs':
            issues = self._check_floating_inputs(connections)
        elif rule.check_function == 'check_multiple_drivers':
            issues = self._check_multiple_drivers(connections)
        
        if issues:
            return ValidationResult(
                is_valid=rule.severity != ValidationStatus.ERROR,
                total_connections=len(connections),
                issues=issues,
                rules_applied=[rule.rule_id],
                validation_time=0.1,
                confidence=0.8
            )
        
        return None
    
    def _check_power_ground_short(self, connections: List[Connection]) -> List[ValidationIssue]:
        """Check for direct power to ground shorts."""
        issues = []
        
        for conn in connections:
            if (conn.category == ConnectionCategory.POWER and 
                any(pin.pin_type == PinType.GROUND for pin in conn.to_pins)):
                issues.append(ValidationIssue(
                    rule_id='power_to_ground_short',
                    status=ValidationStatus.ERROR,
                    message=f"Direct power to ground short in connection {conn.connection_id}",
                    connection_id=conn.connection_id,
                    suggestions=['Remove direct connection', 'Add load resistance']
                ))
        
        return issues
    
    def _check_voltage_compatibility(
        self,
        connections: List[Connection],
        parameters: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check voltage level compatibility."""
        issues = []
        tolerance = parameters.get('tolerance', 0.1)
        
        for conn in connections:
            if conn.voltage_level:
                # Check if all pins can handle this voltage level
                # This would require component pin specifications
                pass  # Placeholder for detailed voltage checking
        
        return issues
    
    def _check_current_limits(
        self,
        connections: List[Connection],
        parameters: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Check current rating limits."""
        issues = []
        safety_factor = parameters.get('safety_factor', 0.8)
        
        for conn in connections:
            if conn.current_rating:
                # Check against component current ratings
                # This would require component specifications
                pass  # Placeholder for detailed current checking
        
        return issues
    
    def _check_floating_inputs(self, connections: List[Connection]) -> List[ValidationIssue]:
        """Check for floating digital inputs."""
        issues = []
        
        # This would require analysis of which pins are inputs without connections
        # Placeholder for floating input detection
        
        return issues
    
    def _check_multiple_drivers(self, connections: List[Connection]) -> List[ValidationIssue]:
        """Check for multiple outputs driving same net."""
        issues = []
        
        # Group connections by net name
        net_groups = {}
        for conn in connections:
            if conn.net_name not in net_groups:
                net_groups[conn.net_name] = []
            net_groups[conn.net_name].append(conn)
        
        # Check each net for multiple drivers
        for net_name, net_connections in net_groups.items():
            output_pins = []
            for conn in net_connections:
                if conn.from_pin.pin_type == PinType.OUTPUT:
                    output_pins.append(conn.from_pin)
            
            if len(output_pins) > 1:
                issues.append(ValidationIssue(
                    rule_id='multiple_drivers',
                    status=ValidationStatus.ERROR,
                    message=f"Multiple outputs driving net {net_name}",
                    suggestions=['Use tri-state outputs', 'Add bus arbitration', 'Separate into different nets']
                ))
        
        return issues
    
    def _remove_redundant_connections(self, connections: List[Connection]) -> List[Connection]:
        """Remove redundant connections."""
        # Remove exact duplicates based on signature
        unique_connections = []
        seen_signatures = set()
        
        for conn in connections:
            signature = self._get_connection_signature(conn)
            if signature not in seen_signatures:
                seen_signatures.add(signature)
                unique_connections.append(conn)
        
        return unique_connections
    
    def _merge_compatible_connections(self, connections: List[Connection]) -> List[Connection]:
        """Merge compatible connections on same net."""
        # Group by net name
        net_groups = {}
        for conn in connections:
            if conn.net_name not in net_groups:
                net_groups[conn.net_name] = []
            net_groups[conn.net_name].append(conn)
        
        merged_connections = []
        
        for net_name, net_connections in net_groups.items():
            if len(net_connections) == 1:
                merged_connections.append(net_connections[0])
            else:
                # Merge multiple connections on same net
                base_conn = net_connections[0]
                all_to_pins = list(base_conn.to_pins)
                
                for conn in net_connections[1:]:
                    all_to_pins.extend(conn.to_pins)
                
                # Remove duplicate pins
                unique_pins = []
                seen_pins = set()
                for pin in all_to_pins:
                    pin_sig = f"{pin.component_ref}.{pin.pin_id}"
                    if pin_sig not in seen_pins:
                        seen_pins.add(pin_sig)
                        unique_pins.append(pin)
                
                base_conn.to_pins = unique_pins
                merged_connections.append(base_conn)
        
        return merged_connections
    
    def _optimize_net_names(self, connections: List[Connection]) -> List[Connection]:
        """Optimize net names for clarity and consistency."""
        for conn in connections:
            # Standardize common net names
            if conn.category == ConnectionCategory.POWER:
                if '3.3' in conn.net_name or conn.voltage_level == 3.3:
                    conn.net_name = 'VCC_3V3'
                elif '5' in conn.net_name or conn.voltage_level == 5.0:
                    conn.net_name = 'VCC_5V'
                elif conn.net_name.upper() in ['VCC', 'VDD', 'POWER']:
                    conn.net_name = 'VCC'
            elif conn.category == ConnectionCategory.GROUND:
                conn.net_name = 'GND'
            elif conn.category == ConnectionCategory.COMMUNICATION:
                if 'sda' in conn.net_name.lower():
                    conn.net_name = 'I2C_SDA'
                elif 'scl' in conn.net_name.lower():
                    conn.net_name = 'I2C_SCL'
        
        return connections
    
    def _sort_by_importance(self, connections: List[Connection]) -> List[Connection]:
        """Sort connections by importance."""
        def importance_key(conn):
            if conn.category == ConnectionCategory.POWER:
                return 1
            elif conn.category == ConnectionCategory.GROUND:
                return 2
            elif conn.category == ConnectionCategory.CLOCK:
                return 3
            elif conn.category == ConnectionCategory.COMMUNICATION:
                return 4
            else:
                return 5
        
        return sorted(connections, key=importance_key)
    
    def is_ai_available(self) -> bool:
        """Check if AI services are available."""
        return self.ai_available
    
    def get_supported_patterns(self) -> List[str]:
        """Get list of supported circuit patterns."""
        return list(self.circuit_patterns.keys())
    
    def get_electrical_rules(self) -> List[str]:
        """Get list of electrical rules."""
        return [rule.rule_id for rule in self.electrical_rules]
    
    async def get_pattern_suggestions(
        self,
        components: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """Get pattern match scores for components."""
        
        pattern_scores = {}
        
        for pattern_name, pattern in self.circuit_patterns.items():
            suitable = self._find_pattern_components(pattern, components)
            
            if suitable:
                # Calculate match score based on component availability
                required_count = len([t for t in pattern.components if t != '*'])
                available_count = len(suitable)
                
                if available_count >= required_count:
                    score = min(pattern.confidence, available_count / required_count)
                    pattern_scores[pattern_name] = score
        
        return pattern_scores
    
    # ============================================================================
    # Implementation of Required Helper Methods
    # ============================================================================
    
    def _suggest_power_connections(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Connect all VCC, GND, power pins."""
        suggestions = []
        
        # Find all components that need power
        power_components = [comp for comp in components 
                          if comp.get('type') in ['microcontroller', 'ic', 'led', 'sensor']]
        
        if not power_components:
            return suggestions
        
        # VCC power rail suggestion
        vcc_suggestion = ConnectionSuggestion(
            suggestion_id=f"power_vcc_{len(power_components)}",
            connection=Connection(
                net_name="VCC",
                from_pin=PinReference(component_ref="POWER", pin_id="VCC"),
                to_pins=[PinReference(component_ref=comp['reference'], pin_id="VCC") 
                        for comp in power_components if comp.get('reference')],
                connection_type=ConnectionType.POWER_RAIL,
                category=ConnectionCategory.POWER,
                voltage_level=3.3,
                description="3.3V power distribution"
            ),
            reasoning="All digital components require stable power supply for operation",
            confidence=0.95,
            circuit_pattern="power_rail",
            prerequisites=["Verify power supply capacity", "Add bulk capacitor for filtering"],
            warnings=[]
        )
        suggestions.append(vcc_suggestion)
        
        # GND ground plane suggestion
        gnd_connection = Connection(
            net_name="GND",
            from_pin=PinReference(component_ref="GROUND", pin_id="GND"),
            to_pins=[PinReference(component_ref=comp['reference'], pin_id="GND") 
                    for comp in components if comp.get('reference')],
            connection_type=ConnectionType.GROUND_PLANE,
            category=ConnectionCategory.GROUND,
            description="Ground reference for all components"
        )
        
        gnd_suggestion = ConnectionSuggestion(
            suggestion_id=f"ground_gnd_{len(components)}",
            connection=gnd_connection,
            reasoning="Ground plane provides stable reference and current return path",
            confidence=0.98,
            circuit_pattern="ground_plane",
            prerequisites=["Use solid ground plane", "Minimize ground loops"],
            warnings=[]
        )
        suggestions.append(gnd_suggestion)
        
        return suggestions
    
    def _detect_and_suggest_patterns(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Detect and suggest common circuit patterns."""
        suggestions = []
        
        # LED driver pattern detection
        led_suggestions = self._detect_led_driver_pattern(components)
        suggestions.extend(led_suggestions)
        
        # Crystal oscillator pattern detection
        crystal_suggestions = self._detect_crystal_pattern(components)
        suggestions.extend(crystal_suggestions)
        
        return suggestions
    
    def _detect_led_driver_pattern(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Find LED+resistor pairs and suggest connections."""
        suggestions = []
        
        leds = [comp for comp in components if comp.get('type') == 'led']
        resistors = [comp for comp in components if comp.get('type') == 'resistor']
        mcus = [comp for comp in components if comp.get('type') == 'microcontroller']
        
        if not (leds and resistors):
            return suggestions
        
        for i, led in enumerate(leds):
            if i < len(resistors):  # Pair LEDs with resistors
                resistor = resistors[i]
                led_ref = led.get('reference', f'D{i+1}')
                res_ref = resistor.get('reference', f'R{i+1}')
                
                # Create primary LED drive connection
                led_drive_connection = Connection(
                    net_name=f"LED_DRIVE_{i+1}",
                    from_pin=PinReference(component_ref=res_ref, pin_id="2"),
                    to_pins=[PinReference(component_ref=led_ref, pin_id="1")],
                    connection_type=ConnectionType.NET_LABEL,
                    category=ConnectionCategory.SIGNAL,
                    current_rating=0.02,  # 20mA typical LED current
                    description=f"Current limited drive for {led_ref}"
                )
                
                suggestion = ConnectionSuggestion(
                    suggestion_id=f"led_driver_{led_ref}_{res_ref}",
                    connection=led_drive_connection,
                    reasoning=f"LED {led_ref} requires current limiting resistor {res_ref} to prevent damage",
                    confidence=0.90,
                    circuit_pattern="led_driver",
                    prerequisites=[f"Verify {res_ref} value is appropriate for LED forward voltage"],
                    warnings=[f"Typical values: 220Ω for 3.3V, 470Ω for 5V supply"]
                )
                suggestions.append(suggestion)
                
                # If MCU available, suggest GPIO connection
                if mcus:
                    mcu = mcus[0]
                    mcu_ref = mcu.get('reference', 'U1')
                    
                    gpio_connection = Connection(
                        net_name=f"GPIO_LED_{i+1}",
                        from_pin=PinReference(component_ref=mcu_ref, pin_id=f"GPIO{i+2}"),
                        to_pins=[PinReference(component_ref=res_ref, pin_id="1")],
                        connection_type=ConnectionType.NET_LABEL,
                        category=ConnectionCategory.SIGNAL,
                        voltage_level=3.3,
                        description=f"GPIO control for LED {led_ref}"
                    )
                    
                    gpio_suggestion = ConnectionSuggestion(
                        suggestion_id=f"led_gpio_{led_ref}_{mcu_ref}",
                        connection=gpio_connection,
                        reasoning=f"MCU {mcu_ref} can control LED {led_ref} via GPIO pin",
                        confidence=0.85,
                        circuit_pattern="led_driver",
                        prerequisites=[f"Configure {mcu_ref} GPIO as output"],
                        warnings=[]
                    )
                    suggestions.append(gpio_suggestion)
        
        return suggestions
    
    def _detect_crystal_pattern(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Find crystal+capacitors and connect to MCU."""
        suggestions = []
        
        crystals = [comp for comp in components if comp.get('type') == 'crystal']
        capacitors = [comp for comp in components if comp.get('type') == 'capacitor']
        mcus = [comp for comp in components if comp.get('type') == 'microcontroller']
        
        if not (crystals and mcus):
            return suggestions
        
        for crystal in crystals:
            mcu = mcus[0]  # Use first MCU
            crystal_ref = crystal.get('reference', 'X1')
            mcu_ref = mcu.get('reference', 'U1')
            
            # Create XTAL1 connection (primary)
            xtal1_connection = Connection(
                net_name="XTAL1",
                from_pin=PinReference(component_ref=crystal_ref, pin_id="1"),
                to_pins=[PinReference(component_ref=mcu_ref, pin_id="XTAL1")],
                connection_type=ConnectionType.NET_LABEL,
                category=ConnectionCategory.CLOCK,
                description="Crystal to MCU XTAL1 pin"
            )
            
            suggestion = ConnectionSuggestion(
                suggestion_id=f"crystal_osc_{crystal_ref}_{mcu_ref}",
                connection=xtal1_connection,
                reasoning=f"Crystal {crystal_ref} provides stable clock source for {mcu_ref}",
                confidence=0.92,
                circuit_pattern="crystal_oscillator",
                prerequisites=[f"Add 22pF load capacitors on each crystal pin"],
                warnings=["Keep crystal traces short", "Avoid routing other signals near crystal"]
            )
            suggestions.append(suggestion)
            
            # Add load capacitor suggestions if available
            if len(capacitors) >= 2:
                for i, cap in enumerate(capacitors[:2]):
                    cap_ref = cap.get('reference', f'C{i+1}')
                    # Create primary capacitor connection to crystal
                    cap_connection = Connection(
                        net_name=f"XTAL{i+1}",
                        from_pin=PinReference(component_ref=cap_ref, pin_id="1"),
                        to_pins=[PinReference(component_ref=crystal_ref, pin_id=str(i+1))],
                        connection_type=ConnectionType.NET_LABEL,
                        category=ConnectionCategory.CLOCK,
                        description=f"Load capacitor for crystal pin {i+1}"
                    )
                    
                    cap_suggestion = ConnectionSuggestion(
                        suggestion_id=f"crystal_cap_{crystal_ref}_{cap_ref}",
                        connection=cap_connection,
                        reasoning=f"Load capacitor {cap_ref} ensures proper crystal oscillation",
                        confidence=0.88,
                        circuit_pattern="crystal_oscillator",
                        prerequisites=[f"Use 22pF capacitor for {cap_ref}"],
                        warnings=[]
                    )
                    suggestions.append(cap_suggestion)
        
        return suggestions
    
    def _suggest_communication_buses(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Detect and suggest I2C, SPI, UART connections."""
        suggestions = []
        
        # I2C bus suggestions
        i2c_suggestions = self._suggest_i2c_connections(components)
        suggestions.extend(i2c_suggestions)
        
        # SPI bus suggestions  
        spi_suggestions = self._suggest_spi_connections(components)
        suggestions.extend(spi_suggestions)
        
        return suggestions
    
    def _suggest_i2c_connections(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Detect I2C devices and create bus with pull-ups."""
        suggestions = []
        
        mcus = [comp for comp in components if comp.get('type') == 'microcontroller']
        sensors = [comp for comp in components if 'i2c' in comp.get('description', '').lower()]
        resistors = [comp for comp in components if comp.get('type') == 'resistor']
        
        if not (mcus and sensors):
            return suggestions
        
        mcu = mcus[0]
        mcu_ref = mcu.get('reference', 'U1')
        
        # I2C bus suggestion
        i2c_devices = sensors + [mcu]
        suggestion = ConnectionSuggestion(
            suggestion_id=f"i2c_bus_{len(i2c_devices)}",
            description=f"I2C bus connecting {len(i2c_devices)} devices",
            connections=[
                Connection(
                    net_name="I2C_SDA",
                    from_pin=PinReference(component_ref=mcu_ref, pin_id="SDA"),
                    to_pins=[PinReference(component_ref=comp['reference'], pin_id="SDA") 
                            for comp in sensors if comp.get('reference')],
                    connection_type=ConnectionType.BUS,
                    category=ConnectionCategory.COMMUNICATION,
                    description="I2C Serial Data line"
                ),
                Connection(
                    net_name="I2C_SCL",
                    from_pin=PinReference(component_ref=mcu_ref, pin_id="SCL"),
                    to_pins=[PinReference(component_ref=comp['reference'], pin_id="SCL") 
                            for comp in sensors if comp.get('reference')],
                    connection_type=ConnectionType.BUS,
                    category=ConnectionCategory.COMMUNICATION,
                    description="I2C Serial Clock line"
                )
            ],
            reasoning=f"I2C bus enables communication between {mcu_ref} and {len(sensors)} sensor(s)",
            confidence=0.85,
            category=ConnectionCategory.COMMUNICATION,
            circuit_pattern="i2c_bus",
            electrical_requirements={'voltage': 3.3, 'pull_up_resistance': 4700},
            prerequisites=["Add 4.7kΩ pull-up resistors on SDA and SCL lines"],
            warnings=["Verify all devices operate at same voltage level"]
        )
        suggestions.append(suggestion)
        
        # Pull-up resistor suggestions
        if len(resistors) >= 2:
            for i, line in enumerate(['SDA', 'SCL']):
                if i < len(resistors):
                    res_ref = resistors[i].get('reference', f'R{i+10}')
                    pullup_suggestion = ConnectionSuggestion(
                        suggestion_id=f"i2c_pullup_{line}_{res_ref}",
                        description=f"I2C {line} pull-up resistor {res_ref}",
                        connections=[
                            Connection(
                                net_name=f"I2C_{line}",
                                from_pin=PinReference(component_ref=res_ref, pin_id="1"),
                                to_pins=[PinReference(component_ref="I2C_BUS", pin_id=line)],
                                connection_type=ConnectionType.NET_LABEL,
                                category=ConnectionCategory.COMMUNICATION,
                                description=f"Pull-up for {line} line"
                            ),
                            Connection(
                                net_name="VCC",
                                from_pin=PinReference(component_ref=res_ref, pin_id="2"),
                                to_pins=[PinReference(component_ref="POWER", pin_id="VCC")],
                                connection_type=ConnectionType.POWER_RAIL,
                                category=ConnectionCategory.POWER,
                                description="Pull-up to VCC"
                            )
                        ],
                        reasoning=f"Pull-up resistor {res_ref} ensures proper {line} signal levels",
                        confidence=0.90,
                                    category=ConnectionCategory.COMMUNICATION,
                        circuit_pattern="pull_up",
                        electrical_requirements={'resistance': 4700},
                        prerequisites=[f"Use 4.7kΩ resistor for {res_ref}"],
                        warnings=[]
                    )
                    suggestions.append(pullup_suggestion)
        
        return suggestions
    
    def _suggest_spi_connections(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Create SPI bus with proper CS management."""
        suggestions = []
        
        mcus = [comp for comp in components if comp.get('type') == 'microcontroller']
        spi_devices = [comp for comp in components if 'spi' in comp.get('description', '').lower()]
        
        if not (mcus and spi_devices):
            return suggestions
        
        mcu = mcus[0]
        mcu_ref = mcu.get('reference', 'U1')
        
        suggestion = ConnectionSuggestion(
            suggestion_id=f"spi_bus_{len(spi_devices)}",
            description=f"SPI bus connecting {len(spi_devices)} devices to {mcu_ref}",
            connections=[
                Connection(
                    net_name="SPI_MOSI",
                    from_pin=PinReference(component_ref=mcu_ref, pin_id="MOSI"),
                    to_pins=[PinReference(component_ref=comp['reference'], pin_id="MOSI") 
                            for comp in spi_devices if comp.get('reference')],
                    connection_type=ConnectionType.BUS,
                    category=ConnectionCategory.COMMUNICATION,
                    description="SPI Master Out Slave In"
                ),
                Connection(
                    net_name="SPI_MISO",
                    from_pin=PinReference(component_ref=mcu_ref, pin_id="MISO"),
                    to_pins=[PinReference(component_ref=comp['reference'], pin_id="MISO") 
                            for comp in spi_devices if comp.get('reference')],
                    connection_type=ConnectionType.BUS,
                    category=ConnectionCategory.COMMUNICATION,
                    description="SPI Master In Slave Out"
                ),
                Connection(
                    net_name="SPI_SCLK",
                    from_pin=PinReference(component_ref=mcu_ref, pin_id="SCLK"),
                    to_pins=[PinReference(component_ref=comp['reference'], pin_id="SCLK") 
                            for comp in spi_devices if comp.get('reference')],
                    connection_type=ConnectionType.BUS,
                    category=ConnectionCategory.COMMUNICATION,
                    description="SPI Serial Clock"
                )
            ],
            reasoning=f"SPI bus provides high-speed communication between {mcu_ref} and devices",
            confidence=0.82,
            category=ConnectionCategory.COMMUNICATION,
            circuit_pattern="spi",
            electrical_requirements={'voltage': 3.3, 'frequency': 1000000},  # 1MHz typical
            prerequisites=["Each SPI device needs individual CS (Chip Select) line"],
            warnings=["Keep SPI traces short for high-speed operation"]
        )
        suggestions.append(suggestion)
        
        return suggestions
    
    def _suggest_safety_components(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Safety additions: pull-ups, current limiting, bypass capacitors."""
        suggestions = []
        
        # Bypass capacitor suggestions
        bypass_suggestions = self._suggest_bypass_capacitors(components)
        suggestions.extend(bypass_suggestions)
        
        return suggestions
    
    def _suggest_bypass_capacitors(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """Suggest bypass capacitors for power supply filtering."""
        suggestions = []
        
        mcus = [comp for comp in components if comp.get('type') in ['microcontroller', 'ic']]
        capacitors = [comp for comp in components if comp.get('type') == 'capacitor']
        
        if not (mcus and capacitors):
            return suggestions
        
        for i, mcu in enumerate(mcus):
            if i < len(capacitors):
                cap = capacitors[i]
                mcu_ref = mcu.get('reference', f'U{i+1}')
                cap_ref = cap.get('reference', f'C{i+10}')
                
                suggestion = ConnectionSuggestion(
                    suggestion_id=f"bypass_cap_{mcu_ref}_{cap_ref}",
                    description=f"Bypass capacitor {cap_ref} for {mcu_ref} power supply filtering",
                    connections=[
                        Connection(
                            net_name="VCC",
                            from_pin=PinReference(component_ref=cap_ref, pin_id="1"),
                            to_pins=[PinReference(component_ref=mcu_ref, pin_id="VCC")],
                            connection_type=ConnectionType.NET_LABEL,
                            category=ConnectionCategory.POWER,
                            description="Bypass capacitor to VCC"
                        ),
                        Connection(
                            net_name="GND",
                            from_pin=PinReference(component_ref=cap_ref, pin_id="2"),
                            to_pins=[PinReference(component_ref=mcu_ref, pin_id="GND")],
                            connection_type=ConnectionType.GROUND_PLANE,
                            category=ConnectionCategory.GROUND,
                            description="Bypass capacitor to ground"
                        )
                    ],
                    reasoning=f"Bypass capacitor {cap_ref} filters power supply noise for {mcu_ref}",
                    confidence=0.95,
                            category=ConnectionCategory.POWER,
                    circuit_pattern="bypass_capacitor",
                    electrical_requirements={'capacitance': 100e-9},  # 100nF
                    prerequisites=[f"Place {cap_ref} as close as possible to {mcu_ref} power pins"],
                    warnings=["Use 100nF ceramic capacitor for best high-frequency filtering"]
                )
                suggestions.append(suggestion)
        
        return suggestions
    
    async def _get_ai_enhanced_suggestions(self, components: List[Dict[str, Any]]) -> List[ConnectionSuggestion]:
        """LLM-enhanced suggestion generation using gpt-oss:120b."""
        suggestions = []
        
        if not self.ollama_service:
            return suggestions
        
        try:
            prompt = f"""
            Analyze this BOM and suggest connections:
            {json.dumps(components, indent=2)}
            
            Consider:
            1. Required power connections (VCC, GND)
            2. Common circuit patterns (LED drivers, crystal oscillators, communication buses)
            3. Safety requirements (current limiting resistors, pull-up resistors, bypass capacitors)
            4. Communication protocols (I2C, SPI, UART)
            5. Electrical best practices
            
            Return structured connection suggestions with reasoning.
            Focus on practical, implementable connections.
            
            Format as JSON array of connection suggestions.
            """
            
            # Add timeout to prevent hanging on LLM calls
            response = await asyncio.wait_for(
                asyncio.to_thread(
                    self.ollama_service.generate_with_fallback,
                    prompt, 
                    preferred_model="gpt-oss:120b"
                ),
                timeout=30.0  # 30 second timeout for LLM calls
            )
            
            if response.get('success') and response.get('response'):
                # Parse AI response for additional suggestions
                ai_content = response['response']
                logger.info(f"AI provided {len(ai_content)} characters of connection analysis")
                
                # Create a dummy connection for AI analysis (since connection field is required)
                ai_connection = Connection(
                    net_name="AI_ANALYSIS",
                    from_pin=PinReference(component_ref="AI", pin_id="analysis"),
                    to_pins=[PinReference(component_ref="ENGINEER", pin_id="review")],
                    connection_type=ConnectionType.NET_LABEL,
                    category=ConnectionCategory.SPECIAL,
                    description="AI analysis placeholder connection"
                )
                
                ai_suggestion = ConnectionSuggestion(
                    suggestion_id="ai_enhanced_analysis",
                    connection=ai_connection,
                    reasoning=f"AI analysis using {response.get('model_used', 'gpt-oss:120b')}: Additional connection considerations provided",
                    confidence=0.75,
                    circuit_pattern="ai_analysis",
                    prerequisites=[f"Review AI analysis: {ai_content[:200]}..."],
                    warnings=["AI suggestions should be validated by engineer"]
                )
                suggestions.append(ai_suggestion)
                
        except asyncio.TimeoutError:
            logger.warning("AI enhancement timed out after 30 seconds")
        except Exception as e:
            logger.warning(f"AI enhancement failed: {str(e)}")
        
        return suggestions
    
    def _rank_suggestions(self, suggestions: List[ConnectionSuggestion]) -> List[ConnectionSuggestion]:
        """Rank suggestions by priority, confidence, and safety."""
        
        def ranking_score(suggestion: ConnectionSuggestion) -> Tuple[int, float, int]:
            # Primary sort: pattern priority (lower number = higher priority)
            pattern_priority = {
                'power_rail': 1,
                'ground_plane': 1, 
                'led_driver': 2,
                'crystal_oscillator': 3,
                'communication_bus': 4,
                'ai_analysis': 10
            }.get(suggestion.circuit_pattern or '', 5)
            
            # Secondary sort: confidence (higher = better)
            confidence = suggestion.confidence
            
            # Tertiary sort: safety importance
            safety_score = 0
            if suggestion.connection and suggestion.connection.category == ConnectionCategory.POWER:
                safety_score = 10
            elif suggestion.connection and suggestion.connection.category == ConnectionCategory.GROUND:
                safety_score = 9
            elif suggestion.circuit_pattern in ['bypass_capacitor', 'current_limiting']:
                safety_score = 8
            elif suggestion.connection and suggestion.connection.category == ConnectionCategory.COMMUNICATION:
                safety_score = 5
            else:
                safety_score = 3
            
            return (pattern_priority, -confidence, -safety_score)  # Negative for descending order
        
        return sorted(suggestions, key=ranking_score)
    
    async def _integrate_existing_pattern_detection(
        self, 
        components: List[Dict[str, Any]]
    ) -> List[ConnectionSuggestion]:
        """Integrate with existing circuit pattern detector for enhanced suggestions"""
        
        suggestions = []
        
        if not self.pattern_matcher or not self.ComponentInfo:
            logger.warning("Pattern matcher not available for integration")
            return suggestions
        
        try:
            # Convert components to ComponentInfo objects for pattern matcher
            component_infos = []
            for i, comp in enumerate(components):
                if self.Position:
                    position = self.Position(
                        x=float((i % 5) * 80 + 30),  # Grid layout
                        y=float((i // 5) * 70 + 30)
                    )
                else:
                    # Fallback position
                    class SimplePosition:
                        def __init__(self, x, y):
                            self.x = x
                            self.y = y
                    position = SimplePosition(
                        x=(i % 5) * 80 + 30,
                        y=(i // 5) * 70 + 30
                    )
                
                component_info = self.ComponentInfo(
                    reference=comp.get('reference', f'COMP{i+1}'),
                    component_type=comp.get('type', 'unknown'),
                    value=comp.get('value', ''),
                    description=comp.get('description', ''),
                    position=position,
                    footprint=comp.get('footprint', '')
                )
                component_infos.append(component_info)
            
            # Use pattern matcher to detect patterns with pin connections (with timeout)
            try:
                pattern_result = await asyncio.wait_for(
                    asyncio.to_thread(self.pattern_matcher.detect_patterns, components),
                    timeout=10.0  # 10 second timeout for pattern detection
                )
            except asyncio.TimeoutError:
                logger.warning("Pattern detection timed out after 10 seconds")
                return suggestions
            except Exception as e:
                logger.warning(f"Pattern detection failed: {str(e)}")
                return suggestions
            
            if pattern_result and isinstance(pattern_result, dict):
                detected_patterns = pattern_result.get('patterns', [])
                pin_connections = pattern_result.get('pin_connections', {})
                
                logger.info(f"Pattern detector found {len(detected_patterns)} patterns with pin mappings")
                
                # Convert detected patterns to connection suggestions
                for pattern in detected_patterns:
                    pattern_suggestions = self._convert_pattern_to_suggestions(
                        pattern, 
                        pin_connections, 
                        components
                    )
                    suggestions.extend(pattern_suggestions)
                    
        except Exception as e:
            logger.error(f"Pattern detection integration failed: {str(e)}")
        
        return suggestions
    
    def _convert_pattern_to_suggestions(
        self, 
        pattern, 
        pin_connections: Dict[str, Dict[str, str]], 
        components: List[Dict]
    ) -> List[ConnectionSuggestion]:
        """Convert detected pattern to connection suggestions"""
        
        suggestions = []
        
        try:
            # Extract pattern information
            pattern_type = getattr(pattern, 'pattern_type', None)
            pattern_components = getattr(pattern, 'components', [])
            pattern_nets = getattr(pattern, 'nets', [])
            pattern_confidence = getattr(pattern, 'confidence', 0.8)
            pattern_description = getattr(pattern, 'description', 'Detected circuit pattern')
            
            if not pattern_components or not pattern_nets:
                return suggestions
            
            # Convert pattern type to string for processing
            if hasattr(pattern_type, 'value'):
                pattern_type_str = pattern_type.value
            else:
                pattern_type_str = str(pattern_type).lower()
            
            # Map pattern types to confidence categories
            confidence_mapping = {
                'power_rail': 'CRITICAL_POWER',
                'led_driver': 'STANDARD_LED_DRIVER', 
                'crystal_oscillator': 'STANDARD_CRYSTAL',
                'communication_bus': 'OPTIONAL_COMMUNICATION',
                'rc_filter': 'COMMON_FILTERING',
                'voltage_divider': 'OPTIONAL_MONITORING'
            }
            
            confidence_category = confidence_mapping.get(pattern_type_str, 'REVIEW_UNCERTAIN')
            final_confidence = self.confidence_levels.get(confidence_category, pattern_confidence)
            
            # Create connections based on pin mappings
            connections = []
            for net_name in pattern_nets:
                # Find all pins connected to this net
                net_pins = []
                from_pin = None
                
                for comp_ref, pin_map in pin_connections.items():
                    for pin_id, net in pin_map.items():
                        if net == net_name:
                            pin_ref = PinReference(
                                component_ref=comp_ref,
                                pin_id=pin_id
                            )
                            
                            if from_pin is None:
                                from_pin = pin_ref
                            else:
                                net_pins.append(pin_ref)
                
                if from_pin and net_pins:
                    # Enhance net name using intelligent naming
                    enhanced_net_name = self._generate_intelligent_net_name(
                        pattern_type_str, 
                        [comp for comp in components if comp.get('reference') in pattern_components],
                        index=len(connections) + 1
                    )
                    
                    connection = Connection(
                        net_name=enhanced_net_name or net_name,
                        from_pin=from_pin,
                        to_pins=net_pins,
                        connection_type=self._map_pattern_to_connection_type(pattern_type_str),
                        category=self._determine_connection_category(enhanced_net_name or net_name),
                        description=f"Connection for {pattern_description}"
                    )
                    connections.append(connection)
            
            # Create suggestion from pattern
            if connections:
                suggestion = ConnectionSuggestion(
                    suggestion_id=f"pattern_{pattern_type_str}_{len(pattern_components)}",
                    connection=connections[0] if len(connections) == 1 else None,
                    reasoning=f"Detected {pattern_description} using existing pattern recognition",
                    confidence=final_confidence,
                    circuit_pattern=pattern_type_str,
                    prerequisites=self._get_pattern_prerequisites(pattern_type_str, pattern_components),
                    warnings=self._get_pattern_warnings(pattern_type_str, pattern_components)
                )
                suggestions.append(suggestion)
                
                # Add additional connections as separate suggestions if needed
                for connection in connections[1:]:
                    additional_suggestion = ConnectionSuggestion(
                        suggestion_id=f"pattern_{pattern_type_str}_conn_{len(suggestions)}",
                        connection=connection,
                        reasoning=f"Additional connection for {pattern_description}",
                        confidence=final_confidence,
                        circuit_pattern=pattern_type_str,
                        prerequisites=[],
                        warnings=[]
                    )
                    suggestions.append(additional_suggestion)
                    
        except Exception as e:
            logger.error(f"Pattern conversion failed: {str(e)}")
        
        return suggestions
    
    def _map_pattern_to_connection_type(self, pattern_type: str) -> ConnectionType:
        """Map pattern type to connection type"""
        
        mapping = {
            'power_rail': ConnectionType.POWER_RAIL,
            'ground_rail': ConnectionType.GROUND_PLANE,
            'led_driver': ConnectionType.NET_LABEL,
            'crystal_oscillator': ConnectionType.NET_LABEL,
            'communication_bus': ConnectionType.BUS,
            'rc_filter': ConnectionType.NET_LABEL,
            'voltage_divider': ConnectionType.NET_LABEL
        }
        
        return mapping.get(pattern_type, ConnectionType.NET_LABEL)
    
    def _get_pattern_prerequisites(self, pattern_type: str, components: List[str]) -> List[str]:
        """Get prerequisites for pattern type"""
        
        prerequisites = {
            'power_rail': ["Verify power supply capacity", "Add bulk capacitor"],
            'led_driver': [f"Verify resistor value for LED current"],
            'crystal_oscillator': ["Add 22pF load capacitors", "Keep traces short"],
            'communication_bus': ["Add pull-up resistors", "Verify voltage levels"],
            'rc_filter': ["Calculate RC time constant", "Verify cutoff frequency"],
            'voltage_divider': ["Calculate voltage ratio", "Consider loading effects"]
        }
        
        return prerequisites.get(pattern_type, [])
    
    def _get_pattern_warnings(self, pattern_type: str, components: List[str]) -> List[str]:
        """Get warnings for pattern type"""
        
        warnings = {
            'led_driver': ["Use appropriate resistor value", "Check LED forward voltage"],
            'crystal_oscillator': ["Avoid routing signals near crystal", "Match trace lengths"],
            'communication_bus': ["Verify all devices use same voltage", "Check bus loading"],
            'rc_filter': ["Consider component tolerances", "Verify frequency response"],
            'voltage_divider': ["High impedance load required", "Consider temperature drift"]
        }
        
        return warnings.get(pattern_type, [])
    
    async def _apply_existing_label_generator_integration(
        self, 
        components: List[Dict[str, Any]], 
        suggestions: List[ConnectionSuggestion]
    ) -> List[ConnectionSuggestion]:
        """Apply existing net label generator patterns to enhance suggestions"""
        
        if not self.label_generator:
            return suggestions
        
        try:
            # Extract connections from suggestions for enhancement
            connections_to_enhance = []
            for suggestion in suggestions:
                if suggestion.connection:
                    connections_to_enhance.append(suggestion.connection)
            
            # Apply existing label generator rules
            enhanced_connections = self._apply_existing_label_generator_rules(
                components, 
                connections_to_enhance
            )
            
            # Update suggestions with enhanced connections
            enhanced_suggestions = []
            connection_index = 0
            
            for suggestion in suggestions:
                if suggestion.connection and connection_index < len(enhanced_connections):
                    # Create new suggestion with enhanced connection
                    enhanced_suggestion = ConnectionSuggestion(
                        suggestion_id=suggestion.suggestion_id,
                        connection=enhanced_connections[connection_index],
                        reasoning=suggestion.reasoning + " (Enhanced with existing label patterns)",
                        confidence=min(suggestion.confidence + 0.05, 1.0),  # Slight confidence boost
                        circuit_pattern=suggestion.circuit_pattern,
                        prerequisites=suggestion.prerequisites,
                        warnings=suggestion.warnings
                    )
                    enhanced_suggestions.append(enhanced_suggestion)
                    connection_index += 1
                else:
                    enhanced_suggestions.append(suggestion)
            
            logger.info(f"Enhanced {connection_index} suggestions with existing label generator patterns")
            return enhanced_suggestions
            
        except Exception as e:
            logger.warning(f"Label generator integration failed: {str(e)}")
            return suggestions
    
    def _validate_electrical_engineering_practices(
        self, 
        suggestions: List[ConnectionSuggestion]
    ) -> List[ConnectionSuggestion]:
        """Validate suggestions against electrical engineering best practices"""
        
        validated_suggestions = []
        
        for suggestion in suggestions:
            # Apply electrical engineering validation
            validation_passed = True
            additional_warnings = []
            
            if suggestion.connection:
                connection = suggestion.connection
                
                # Validate power connections
                if connection.category == ConnectionCategory.POWER:
                    if connection.voltage_level and connection.voltage_level > 5.5:
                        additional_warnings.append("High voltage connection - verify component ratings")
                    if not connection.current_rating:
                        additional_warnings.append("Specify current rating for power connection")
                
                # Validate LED connections
                if suggestion.circuit_pattern == "led_driver":
                    if connection.current_rating and connection.current_rating > 0.03:  # 30mA
                        additional_warnings.append("LED current may be too high - verify LED specifications")
                    if not any("resistor" in warning.lower() for warning in suggestion.warnings):
                        additional_warnings.append("Ensure current limiting resistor is properly sized")
                
                # Validate communication buses
                if connection.category == ConnectionCategory.COMMUNICATION:
                    if "i2c" in connection.net_name.lower():
                        if not any("pull-up" in warning.lower() for warning in suggestion.warnings):
                            additional_warnings.append("I2C requires pull-up resistors on SDA and SCL")
                    if "spi" in connection.net_name.lower():
                        if connection.description and "cs" not in connection.description.lower():
                            additional_warnings.append("SPI requires chip select (CS) for each slave device")
                
                # Validate ground connections
                if connection.category == ConnectionCategory.GROUND:
                    if len(connection.to_pins) > 10:
                        additional_warnings.append("Consider star grounding for low noise")
                
                # Update suggestion with additional warnings
                if additional_warnings:
                    suggestion.warnings.extend(additional_warnings)
                    # Slightly reduce confidence if warnings added
                    suggestion.confidence = max(suggestion.confidence - 0.05, 0.0)
            
            if validation_passed:
                validated_suggestions.append(suggestion)
        
        logger.info(f"Validated {len(validated_suggestions)} suggestions against electrical engineering practices")
        return validated_suggestions