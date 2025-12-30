"""
Label-Based S-Expression Generator for KiCad Schematics

This service generates KiCad schematic files using net labels for connectivity
instead of physical wire routing, producing cleaner, more professional schematics.
"""

import logging
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

try:
    from ..models.net_labels import NetLabel, LabelAssignmentResult, Position, LabelOrientation
    from ..services.net_label_generator import NetLabelGenerator
    from ..services.pin_position_extractor import PinPositionExtractor
    from ..utils.component_reference_fixer import fix_component_references, ComponentFix
    from ..utils.label_deduplicator import deduplicate_net_labels
    from ..utils.component_metadata import ComponentMetadata
except ImportError:
    from app.models.net_labels import NetLabel, LabelAssignmentResult, Position, LabelOrientation
    from app.services.net_label_generator import NetLabelGenerator
    from app.services.pin_position_extractor import PinPositionExtractor
    from app.utils.component_reference_fixer import fix_component_references, ComponentFix
    from app.utils.label_deduplicator import deduplicate_net_labels
    from app.utils.component_metadata import ComponentMetadata

logger = logging.getLogger(__name__)

class LabelBasedSExpressionGenerator:
    """
    S-expression generator that uses net labels for connectivity.
    
    Replaces physical wire routing with intelligent label placement,
    creating professional, clean schematics with automatic electrical connectivity.
    """
    
    def __init__(self):
        self.label_generator = NetLabelGenerator()
        self.pin_extractor = PinPositionExtractor()
        self.schematic_uuid = str(uuid.uuid4())
        self._components_cache = []  # Cache for component count calculation
        
        # KiCad coordinate conversion
        self.mm_to_units = 10  # KiCad uses 0.1mm internal units
        
        # Standard component symbol definitions
        self.component_symbols = {
            'resistor': self._get_resistor_symbol,
            'capacitor': self._get_capacitor_symbol,
            'inductor': self._get_inductor_symbol,
            'led': self._get_led_symbol,
            'diode': self._get_diode_symbol,
            'microcontroller': self._get_mcu_symbol,
            'ic': self._get_ic_symbol,
            'crystal': self._get_crystal_symbol,
            'battery': self._get_battery_symbol,
            'switch': self._get_switch_symbol,
            'connector': self._get_connector_symbol
        }
    
    def generate_schematic_with_labels(self, 
                                     bom_components: List[Dict[str, Any]],
                                     title: str = "Generated Schematic",
                                     company: str = "PCB Agent",
                                     revision: str = "1.0") -> Tuple[str, List[str]]:
        """
        Generate complete KiCad schematic with net labels (standard BOM workflow).
        
        Args:
            bom_components: BOM component data
            title: Schematic title
            company: Company name for title block
            revision: Schematic revision
            
        Returns:
            Tuple of (schematic_content, warnings)
        """
        return self._generate_schematic_internal(bom_components, None, title, company, revision)
    
    def generate_schematic_with_wizard_connections(self,
                                                 bom_components: List[Dict[str, Any]],
                                                 wizard_data: Dict[str, Any],
                                                 title: str = "Wizard Generated Schematic",
                                                 company: str = "PCB Agent",
                                                 revision: str = "1.0") -> Tuple[str, List[str]]:
        """
        ⚠️ DEPRECATED: This method has component preservation issues!

        **DO NOT USE**: This method generates NEW schematics from scratch, which can:
        - Lose or duplicate components during generation
        - Fail to preserve component references properly
        - Miss user-defined connections

        **USE INSTEAD**: Enhanced two-step workflow for reliable component preservation:

        Step 1: Generate base schematic
        POST /api/v1/bom/convert-with-labels?enable_wizard=true
        Returns: { "wizard_session_id": "abc123...", "schematic_content": "..." }

        Step 2: Enhance with user connections
        POST /api/v1/wizard/enhance/{session_id}
        Body: { "user_connections": "Connect LED D1 to MCU U1 pin 5...", "model": "gpt-oss:120b" }
        Returns: Enhanced schematic with ALL components preserved + new connections

        Or use direct LangChain enhancement:
        POST /api/v1/langchain/enhance-base-schematic

        **Why This Method is Broken**:
        - Generates NEW schematic from scratch instead of enhancing existing base
        - Component references get lost/duplicated during internal generation
        - Uses `_generate_schematic_internal()` which doesn't preserve components
        - No validation guards for component preservation

        **Migration Path**:
        1. Stop using /api/v1/bom/convert-with-wizard endpoint
        2. Switch to /api/v1/wizard/enhance/{session_id} endpoint
        3. Or use /api/v1/langchain/enhance-base-schematic for direct enhancement

        ⚠️ This method is maintained for backward compatibility only.

        ---

        Legacy Documentation:
        Generate complete KiCad schematic with wizard-defined connections.

        This method integrates with the Connection Wizard system to generate
        schematics using user-defined or AI-suggested connections instead of
        auto-generated patterns.

        Args:
            bom_components: BOM component data
            wizard_data: Wizard connection data from IntegrationBridge
            title: Schematic title
            company: Company name for title block
            revision: Schematic revision

        Returns:
            Tuple of (schematic_content, warnings)
        """
        # ⚠️ DEPRECATION WARNING
        logger.warning("⚠️ DEPRECATED METHOD CALLED: generate_schematic_with_wizard_connections()")
        logger.warning("⚠️ This method has component preservation issues - use enhanced workflow instead!")
        logger.warning("⚠️ See method documentation for correct two-step workflow")

        return self._generate_schematic_internal(bom_components, wizard_data, title, company, revision)

    def generate_schematic_with_langchain_connections(self,
                                                    bom_components: List[Dict[str, Any]],
                                                    langchain_connections: List[Dict[str, Any]],
                                                    ai_analysis: Optional[str] = None,
                                                    ai_recommendations: Optional[List[str]] = None,
                                                    title: str = "LangChain Enhanced Schematic",
                                                    company: str = "PCB Agent",
                                                    revision: str = "1.0") -> Tuple[str, List[str]]:
        """
        Generate KiCad schematic with LangChain AI-analyzed connections.

        This method processes the structured connection data from LangChain AI analysis
        and converts it to meaningful net labels for professional schematic generation.

        Args:
            bom_components: BOM component data
            langchain_connections: AI-analyzed connection data from LangChain
            ai_analysis: AI analysis text
            ai_recommendations: AI recommendations list
            title: Schematic title
            company: Company name for title block
            revision: Schematic revision

        Returns:
            Tuple of (schematic_content, warnings)
        """
        warnings = []

        try:
            logger.info(f"🔗 LANGCHAIN: Generating schematic with {len(langchain_connections)} AI-analyzed connections")
            logger.info(f"📋 LANGCHAIN: Processing {len(bom_components)} BOM components")

            # Convert LangChain connections to net labels
            enhanced_net_labels = self._convert_langchain_connections_to_net_labels(
                langchain_connections, bom_components, ai_analysis
            )

            # Create wizard-like data structure for compatibility with existing generator
            langchain_wizard_data = {
                'connections': langchain_connections,
                'net_labels': enhanced_net_labels,
                'ai_analysis': ai_analysis,
                'ai_recommendations': ai_recommendations,
                'connection_stats': {
                    'total_connections': len(langchain_connections),
                    'total_nets': len(enhanced_net_labels),
                    'ai_generated': True
                }
            }

            logger.info(f"✨ LANGCHAIN: Generated {len(enhanced_net_labels)} semantic net labels from AI analysis")

            # Use internal generator with enhanced data
            return self._generate_schematic_internal(
                bom_components, langchain_wizard_data, title, company, revision
            )

        except Exception as e:
            logger.error(f"❌ LANGCHAIN: Failed to generate schematic with LangChain connections: {e}")
            warnings.append(f"LangChain generation failed: {e}")

            # Fallback to standard generation
            logger.info("🔄 LANGCHAIN: Falling back to standard label generation")
            return self._generate_schematic_internal(
                bom_components, None, title, company, revision
            )

    def _convert_langchain_connections_to_net_labels(self,
                                                   langchain_connections: List[Dict[str, Any]],
                                                   bom_components: List[Dict[str, Any]],
                                                   ai_analysis: Optional[str] = None) -> Dict[str, Any]:
        """
        Convert LangChain AI-analyzed connections to semantic net labels.

        Args:
            langchain_connections: AI-analyzed connection data
            bom_components: BOM component data for validation
            ai_analysis: AI analysis text for context

        Returns:
            Dictionary of semantic net labels
        """
        net_labels = {}
        component_refs = {comp.get('reference', comp.get('designator', '')): comp for comp in bom_components}

        logger.info(f"🏷️ LANGCHAIN: Converting {len(langchain_connections)} connections to net labels")

        for i, connection in enumerate(langchain_connections):
            try:
                # Extract connection details from LangChain format
                net_name = connection.get('net_name', f"AI_NET_{i+1}")
                from_comp = connection.get('from_component', '')
                from_pin = connection.get('from_pin', '')
                to_comp = connection.get('to_component', '')
                to_pin = connection.get('to_pin', '')
                category = connection.get('category', 'signal')
                description = connection.get('description', '')
                reasoning = connection.get('reasoning', '')

                # Create semantic net name based on AI analysis
                semantic_net_name = self._create_semantic_net_name(
                    net_name, category, from_comp, to_comp, description
                )

                # Create net label entry
                net_labels[semantic_net_name] = {
                    'name': semantic_net_name,
                    'category': category,
                    'connections': [
                        {
                            'component': from_comp,
                            'pin': from_pin,
                            'pin_name': from_pin
                        },
                        {
                            'component': to_comp,
                            'pin': to_pin,
                            'pin_name': to_pin
                        }
                    ],
                    'description': description,
                    'ai_reasoning': reasoning,
                    'source': 'langchain_ai'
                }

                logger.debug(f"🔗 LANGCHAIN: Created net '{semantic_net_name}': {from_comp}.{from_pin} → {to_comp}.{to_pin}")

            except Exception as e:
                logger.warning(f"⚠️ LANGCHAIN: Failed to process connection {i}: {e}")
                continue

        logger.info(f"✨ LANGCHAIN: Successfully created {len(net_labels)} semantic net labels")
        return net_labels

    def _create_semantic_net_name(self,
                                net_name: str,
                                category: str,
                                from_comp: str,
                                to_comp: str,
                                description: str) -> str:
        """
        Create semantic net name based on AI analysis.

        Args:
            net_name: Original AI-suggested net name
            category: Connection category (power, signal, ground, data)
            from_comp: Source component
            to_comp: Target component
            description: Connection description

        Returns:
            Semantic net name for professional schematics
        """
        # Use AI-suggested name if it's already semantic
        if net_name and not net_name.startswith(('NET_', 'AI_NET_')):
            return net_name.upper().replace(' ', '_')

        # Generate semantic name based on category and components
        if category == 'power':
            if 'vcc' in description.lower() or 'power' in description.lower():
                return 'VCC'
            elif '3v' in description.lower():
                return 'VCC_3V'
            elif '5v' in description.lower():
                return 'VCC_5V'
            else:
                return f"PWR_{from_comp}_{to_comp}"

        elif category == 'ground':
            return 'GND'

        elif category == 'data':
            if 'sda' in description.lower():
                return 'I2C_SDA'
            elif 'scl' in description.lower():
                return 'I2C_SCL'
            elif 'tx' in description.lower():
                return 'UART_TX'
            elif 'rx' in description.lower():
                return 'UART_RX'
            elif 'mosi' in description.lower():
                return 'SPI_MOSI'
            elif 'miso' in description.lower():
                return 'SPI_MISO'
            elif 'sck' in description.lower():
                return 'SPI_SCK'
            else:
                return f"DATA_{from_comp}_{to_comp}"

        elif category == 'signal':
            if 'led' in description.lower():
                led_num = ''.join(filter(str.isdigit, to_comp))
                return f"LED_DRIVE_{led_num or '1'}"
            elif 'clock' in description.lower() or 'xtal' in description.lower():
                return f"XTAL_{from_comp}_{to_comp}"
            else:
                return f"SIG_{from_comp}_{to_comp}"

        else:
            # Default semantic naming
            return f"{category.upper()}_{from_comp}_{to_comp}"

    def _generate_schematic_internal(self, 
                                   bom_components: List[Dict[str, Any]],
                                   wizard_data: Optional[Dict[str, Any]],
                                   title: str,
                                   company: str,
                                   revision: str) -> Tuple[str, List[str]]:
        """
        Internal method for schematic generation with optional wizard integration.
        
        Args:
            bom_components: BOM component data
            wizard_data: Optional wizard connection data from IntegrationBridge
            title: Schematic title
            company: Company name
            revision: Revision number
            
        Returns:
            Tuple of (schematic_content, warnings)
        """
        warnings = []
        
        try:
            logger.info(f"Generating schematic: {len(bom_components)} components, wizard={'enabled' if wizard_data else 'disabled'}")
            
            # Apply component reference standardization
            logger.info(f"📋 Applying component reference fixes to {len(bom_components)} components")
            fixed_components_list, fix_warnings = fix_component_references(bom_components)
            warnings.extend(fix_warnings)
            
            # Convert ComponentFix objects to standard component dictionaries
            processed_components = []
            for i, fixed_comp in enumerate(fixed_components_list):
                processed_comp = {
                    'reference': fixed_comp.fixed_reference,
                    'value': fixed_comp.value,
                    'description': fixed_comp.description,
                    'footprint': fixed_comp.footprint,
                    'component_type': fixed_comp.component_type,
                    'symbol_lib_id': fixed_comp.symbol_lib_id,
                    'pin_count': fixed_comp.pin_count,
                    'quantity': bom_components[i].get('quantity', 1),
                    'manufacturer': bom_components[i].get('manufacturer', ''),
                    'part_number': bom_components[i].get('part_number', ''),
                    'fixes_applied': fixed_comp.fixes_applied,
                    'component_warnings': fixed_comp.warnings
                }
                processed_components.append(processed_comp)
                
                # Log fixes for this component
                if fixed_comp.fixes_applied:
                    logger.info(f"  🔧 {fixed_comp.fixed_reference}: {', '.join(fixed_comp.fixes_applied)}")
                if fixed_comp.warnings:
                    logger.warning(f"  ⚠️ {fixed_comp.fixed_reference}: {', '.join(fixed_comp.warnings)}")
            
            # Cache components for layout calculation
            self._components_cache = processed_components
            
            # Wizard Connection Integration
            if wizard_data:
                logger.info(f"🧙 Using wizard-defined connections")
                all_pin_labels = self._process_wizard_connections(wizard_data, processed_components)
                wizard_warnings = wizard_data.get('warnings', [])
                warnings.extend(wizard_warnings)
                
                # Add any additional pattern labels not covered by wizard
                if wizard_data.get('wizard_used', False):
                    logger.info("Adding supplemental pattern labels for non-wizard components")
                    pattern_labels = self._generate_supplemental_pattern_labels(processed_components, wizard_data)
                    all_pin_labels.extend(pattern_labels)
            else:
                # Standard workflow: Generate labels using accurate pin positions
                logger.info(f"📍 Generating pin-based labels for {len(processed_components)} components")
                all_pin_labels = []
                
                # For each component, generate labels based on actual pin positions
                for idx, component in enumerate(processed_components):
                    comp_pos = self.calculate_component_position(idx, len(processed_components))
                    component_labels = self._generate_labels_for_component(component, comp_pos)
                    all_pin_labels.extend(component_labels)
                
                logger.info(f"Generated {len(all_pin_labels)} pin-based labels")
                
                # Generate additional circuit pattern labels
                pattern_labels = self._generate_circuit_pattern_labels(processed_components)
                all_pin_labels.extend(pattern_labels)
                
                logger.info(f"Total labels after patterns: {len(all_pin_labels)}")
            
            # Deduplicate labels to remove redundancy (same net names)
            logger.info(f"🧹 Deduplicating {len(all_pin_labels)} generated labels")
            deduplicated_labels = deduplicate_net_labels(all_pin_labels)
            
            # Validate label positions and apply corrections
            logger.info(f"✅ Validating {len(deduplicated_labels)} label positions")
            validation_warnings = self._validate_label_positions(deduplicated_labels, processed_components)
            warnings.extend(validation_warnings)
            
            # Create label result object
            label_result = LabelAssignmentResult(
                labels=deduplicated_labels,
                warnings=warnings,
                errors=[],
                statistics={'total_labels': len(deduplicated_labels), 'pin_based': True}
            )
            
            original_count = len(all_pin_labels)
            final_count = len(deduplicated_labels)
            removed_labels = original_count - final_count
            
            if removed_labels > 0:
                logger.info(f"✅ Removed {removed_labels} duplicate/redundant labels")
                warnings.append(f"Removed {removed_labels} duplicate labels for cleaner schematic")
            
            logger.info(f"✅ Final schematic uses {final_count} accurately positioned labels")
            
            # Generate S-expression content
            schematic_content = self._generate_schematic_sexp(
                processed_components, label_result, title, company, revision
            )
            
            logger.info(f"Generated schematic with {len(label_result.labels)} labels")
            
            # Step 3: Apply comprehensive S-expression fixes
            try:
                # Import the existing fixer
                import sys
                import os
                sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
                from kicad_sexp_fix import fix_kicad_schematic_syntax
                
                logger.info("🔧 Applying comprehensive S-expression fixes...")
                fixed_content, fixes_applied = fix_kicad_schematic_syntax(schematic_content)
                
                if fixes_applied:
                    logger.info(f"✅ Applied {len(fixes_applied)} comprehensive S-expression fixes")
                    schematic_content = fixed_content
                    warnings.extend([f"Applied fix: {fix}" for fix in fixes_applied])
                else:
                    logger.info("✅ No S-expression fixes needed")
                
                # Also try the syntax validator for additional fixes
                sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
                from sexp_syntax_validator import SExpSyntaxValidator
                
                validator = SExpSyntaxValidator()
                if hasattr(validator, 'fix_common_issues'):
                    logger.info("🔧 Applying additional syntax validator fixes...")
                    additional_fixed = validator.fix_common_issues(schematic_content)
                    if additional_fixed != schematic_content:
                        logger.info("✅ Applied additional syntax fixes")
                        schematic_content = additional_fixed
                        warnings.append("Applied additional syntax validator fixes")
                
            except Exception as e:
                logger.warning(f"⚠️ S-expression fix error (non-critical): {e}")
                warnings.append(f"S-expression fix warning: {e}")
            
            return schematic_content, warnings
            
        except Exception as e:
            error_msg = f"Schematic generation failed: {str(e)}"
            logger.error(error_msg)
            warnings.append(error_msg)
            
            # Return minimal schematic on error
            return self._generate_minimal_schematic(title), warnings
    
    def validate_generated_schematic(self, schematic_content: str) -> Tuple[bool, List[str], Optional[str]]:
        """Validate generated schematic and return fixes if needed"""
        try:
            from ..utils.comprehensive_sexp_validator import validate_kicad_schematic, ValidationLevel
            
            result = validate_kicad_schematic(
                schematic_content,
                validation_level=ValidationLevel.STANDARD,
                auto_fix=True
            )
            
            issues = [issue.message for issue in result.issues if issue.severity in ['error', 'warning']]
            return result.is_valid, issues, result.fixed_content
            
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            return False, [f"Validation error: {str(e)}"], None
    
    def _generate_schematic_sexp(self, 
                                components: List[Dict[str, Any]],
                                label_result: LabelAssignmentResult,
                                title: str,
                                company: str,
                                revision: str) -> str:
        """Generate complete KiCad S-expression schematic"""
        
        # Generate header
        header = self._generate_header(title, company, revision)
        
        # Generate lib_symbols section (CRITICAL FIX)
        lib_symbols = self._generate_lib_symbols(components)
        
        # Generate components
        component_sexp = self._generate_components_sexp(components)
        
        # Generate net labels (no wires or junctions needed!)
        labels_sexp = self._generate_labels_sexp(label_result.labels)
        
        # Combine all sections in proper order
        schematic_content = f"""(kicad_sch
  (version 20230121)
  (generator "pcb_agent")
  (generator_version "2.0")

  (uuid "{self.schematic_uuid}")

{header}

{lib_symbols}

{component_sexp}

{labels_sexp}

  (sheet_instances
    (path "/" (page "1"))
  )
)"""
        
        return schematic_content
    
    def _generate_header(self, title: str, company: str, revision: str) -> str:
        """Generate schematic header with title block"""
        current_date = datetime.now().strftime("%Y-%m-%d")
        
        return f"""  (paper "A4")
  
  (title_block
    (title "{title}")
    (date "{current_date}")
    (rev "{revision}")
    (company "{company}")
    (comment 1 "Generated by PCB Agent with Net Labels")
    (comment 2 "Professional schematic with intelligent connectivity")
  )"""
    
    def _generate_lib_symbols(self, components: List[Dict[str, Any]]) -> str:
        """Generate lib_symbols section with complete symbol definitions (CRITICAL FIX)"""
        
        # Get unique symbol lib_ids used in this schematic (NO DUPLICATES)
        unique_lib_ids = set()
        for comp in components:
            lib_id = comp.get('symbol_lib_id', 'Device:R')
            unique_lib_ids.add(lib_id)
        
        lib_symbols_content = ["  (lib_symbols"]
        
        # Add symbol definitions for each unique lib_id (PREVENTS DUPLICATES)
        for lib_id in sorted(unique_lib_ids):
            if lib_id == 'Device:R':
                lib_symbols_content.append(self._get_resistor_lib_symbol())
            elif lib_id == 'Device:C':
                lib_symbols_content.append(self._get_capacitor_lib_symbol())
            elif lib_id == 'Device:LED':
                lib_symbols_content.append(self._get_led_lib_symbol())
            elif lib_id == 'MCU_Microchip_ATtiny:ATtiny85-20PU':
                lib_symbols_content.append(self._get_mcu_lib_symbol())
            elif lib_id == 'Device:IC':
                lib_symbols_content.append(self._get_ic_lib_symbol())
            elif lib_id == 'Connector_Generic:Conn_01x02_Male':
                lib_symbols_content.append(self._get_connector_lib_symbol())
            elif lib_id == 'Connector_Generic:Conn_02x03_Odd_Even':
                lib_symbols_content.append(self._get_connector_02x03_lib_symbol())
            elif lib_id == 'Device:D':
                lib_symbols_content.append(self._get_diode_lib_symbol())
            elif lib_id == 'Device:L':
                lib_symbols_content.append(self._get_inductor_lib_symbol())
            elif lib_id == 'Device:Crystal':
                lib_symbols_content.append(self._get_crystal_lib_symbol())
            elif lib_id == 'Device:Battery_Cell':
                lib_symbols_content.append(self._get_battery_lib_symbol())
            elif lib_id == 'Switch:SW_Push':
                lib_symbols_content.append(self._get_switch_lib_symbol())
            elif lib_id == 'Regulator_Linear:AMS1117-3.3':
                lib_symbols_content.append(self._get_regulator_lib_symbol())
            elif lib_id in ['Device:R_Generic', 'unknown', 'generic']:
                lib_symbols_content.append(self._get_generic_lib_symbol())
            else:
                # Fallback for any unhandled lib_ids
                logger.warning(f"Unhandled lib_id '{lib_id}', using generic symbol")
                lib_symbols_content.append(self._get_generic_lib_symbol())
                
        lib_symbols_content.append("  )")
        
        logger.info(f"✅ Generated lib_symbols with {len(unique_lib_ids)} unique symbol definitions")
        return "\n".join(lib_symbols_content)
    
    def _get_resistor_lib_symbol(self) -> str:
        """Generate Device:R symbol definition with complete graphics (CRITICAL FIX 1)"""
        return '''    (symbol "Device:R" (pin_numbers hide) (pin_names (offset 0))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 2.032 0 90)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "R" (at 0 0 90)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at -1.778 0 90)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "R res resistor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "Resistor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_fp_filters" "R_*" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "R_0_1"
        (rectangle (start -1.016 -2.54) (end 1.016 2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "R_1_1"
        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_capacitor_lib_symbol(self) -> str:
        """Generate Device:C symbol definition with complete graphics (CRITICAL FIX 1)"""
        return '''    (symbol "Device:C" (pin_numbers hide) (pin_names (offset 0.254))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "C" (at 0.635 2.54 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Value" "C" (at 0.635 -2.54 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Footprint" "" (at 0.9652 -3.81 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "cap capacitor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "Unpolarized capacitor" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_fp_filters" "C_*" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "C_0_1"
        (polyline
          (pts
            (xy -2.032 -0.762)
            (xy 2.032 -0.762)
          )
          (stroke (width 0.508) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.032 0.762)
            (xy 2.032 0.762)
          )
          (stroke (width 0.508) (type default))
          (fill (type none))
        )
      )
      (symbol "C_1_1"
        (pin passive line (at 0 3.81 270) (length 2.794)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 2.794)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_led_lib_symbol(self) -> str:
        """Generate Device:LED symbol definition with complete graphics (CRITICAL FIX 1)"""
        return '''    (symbol "Device:LED" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "LED" (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "LED diode" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "Light emitting diode" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_fp_filters" "LED*" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "LED_0_1"
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 0)
            (xy 1.27 0)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
            (xy -1.27 0)
            (xy 1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -0.508 -1.143)
            (xy -0.254 -1.397)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -0.508 -1.143)
            (xy -0.508 -0.889)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -0.254 -1.397)
            (xy 0 -1.143)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 -1.143)
            (xy 0 -1.397)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
      )
      (symbol "LED_1_1"
        (pin passive line (at -3.81 0 0) (length 2.54)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 2.54)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_mcu_lib_symbol(self) -> str:
        """Generate MCU_Microchip_ATtiny:ATtiny85-20PU with 8 pins (CRITICAL FIX 2)"""
        return '''    (symbol "MCU_Microchip_ATtiny:ATtiny85-20PU" (in_bom yes) (on_board yes)
      (property "Reference" "U" (at -12.7 13.97 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Value" "ATtiny85-20PU" (at 2.54 -13.97 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Footprint" "Package_DIP:DIP-8_W7.62mm" (at 0 0 0)
        (effects (font (size 1.27 1.27) italic) hide)
      )
      (property "Datasheet" "http://ww1.microchip.com/downloads/en/DeviceDoc/atmel-2586-avr-8-bit-microcontroller-attiny25-attiny45-attiny85_datasheet.pdf" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "AVR 8bit Microcontroller tinyAVR" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "8-bit Microcontroller, 8kB Flash, 512B SRAM, 512B EEPROM, DIP-8/SOIC-8" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_fp_filters" "DIP*W7.62mm* SOIC*3.9x4.9mm*" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "ATtiny85-20PU_0_1"
        (rectangle (start -12.7 -12.7) (end 12.7 12.7)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
      )
      (symbol "ATtiny85-20PU_1_1"
        (pin bidirectional line (at 15.24 -5.08 180) (length 2.54)
          (name "~{RESET}/PB5" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin bidirectional line (at 15.24 -2.54 180) (length 2.54)
          (name "XTAL1/PB3" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin bidirectional line (at 15.24 0 180) (length 2.54)
          (name "XTAL2/PB4" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 -15.24 90) (length 2.54)
          (name "GND" (effects (font (size 1.27 1.27))))
          (number "4" (effects (font (size 1.27 1.27))))
        )
        (pin bidirectional line (at 15.24 5.08 180) (length 2.54)
          (name "AREF/PB0" (effects (font (size 1.27 1.27))))
          (number "5" (effects (font (size 1.27 1.27))))
        )
        (pin bidirectional line (at 15.24 2.54 180) (length 2.54)
          (name "PB1" (effects (font (size 1.27 1.27))))
          (number "6" (effects (font (size 1.27 1.27))))
        )
        (pin bidirectional line (at 15.24 7.62 180) (length 2.54)
          (name "PB2" (effects (font (size 1.27 1.27))))
          (number "7" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at 0 15.24 270) (length 2.54)
          (name "VCC" (effects (font (size 1.27 1.27))))
          (number "8" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_ic_lib_symbol(self) -> str:
        """Generate Device:IC symbol definition with complete graphics"""
        return '''    (symbol "Device:IC" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 0 5.08 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "IC" (at 0 -5.08 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "IC_0_1"
        (rectangle (start -6.35 3.81) (end 6.35 -3.81)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
        (text "IC" (at 0 0 0) (effects (font (size 1.27 1.27))))
      )
      (symbol "IC_1_1"
        (pin passive line (at -8.89 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 8.89 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_connector_lib_symbol(self) -> str:
        """Generate Connector_Generic:Conn_01x02 with complete graphics"""
        return '''    (symbol "Connector_Generic:Conn_01x02" (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "J" (at 0 7.62 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "Conn_01x02" (at 0 -5.08 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "Conn_01x02_0_1"
        (rectangle (start -1.27 -2.413) (end 1.27 2.667)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
      )
      (symbol "Conn_01x02_1_1"
        (pin passive line (at -5.08 1.27 0) (length 3.81)
          (name "Pin_1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at -5.08 -1.27 0) (length 3.81)
          (name "Pin_2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_generic_lib_symbol(self) -> str:
        """Generate Device:R_Generic complete symbol definition for unknown components"""
        return '''    (symbol "Device:R_Generic" (pin_numbers hide) (pin_names (offset 0))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 2.032 0 90)
        (effects (font (size 1.27 1.27))))
      (property "Value" "Generic" (at 0 0 90)
        (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at -1.778 0 90)
        (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "R res resistor generic" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Generic component" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide))
      (symbol "R_Generic_0_1"
        (rectangle (start -2.54 -5.08) (end 2.54 5.08)
          (stroke (width 0.254) (type default))
          (fill (type background)))
        (text "?" (at 0 0 0)
          (effects (font (size 2.54 2.54)))))
      (symbol "R_Generic_1_1"
        (pin passive line (at 0 7.62 270) (length 2.54)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -7.62 90) (length 2.54)
          (name "~" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27)))))))'''
    
    def _get_diode_lib_symbol(self) -> str:
        """Generate Device:D symbol definition"""
        return '''    (symbol "Device:D" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 0 2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "D" (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "D_0_1"
        (polyline
          (pts
            (xy -1.27 -1.27)
            (xy -1.27 1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.27 0)
            (xy 1.27 0)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.27 -1.27)
            (xy 1.27 1.27)
            (xy -1.27 0)
            (xy 1.27 -1.27)
          )
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "D_1_1"
        (pin passive line (at -3.81 0 0) (length 2.54)
          (name "K" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 2.54)
          (name "A" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

    def _get_inductor_lib_symbol(self) -> str:
        """Generate Device:L symbol definition"""
        return '''    (symbol "Device:L" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "L" (at -1.27 0 90)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "L" (at 1.905 0 90)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "L_0_1"
        (arc (start 0 -2.54) (mid 0.635 -1.905) (end 0 -1.27)
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (arc (start 0 -1.27) (mid 0.635 -0.635) (end 0 0)
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (arc (start 0 0) (mid 0.635 0.635) (end 0 1.27)
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (arc (start 0 1.27) (mid 0.635 1.905) (end 0 2.54)
          (stroke (width 0) (type default))
          (fill (type none))
        )
      )
      (symbol "L_1_1"
        (pin passive line (at 0 3.81 270) (length 1.27)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -3.81 90) (length 1.27)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

    def _get_crystal_lib_symbol(self) -> str:
        """Generate Device:Crystal symbol definition"""
        return '''    (symbol "Device:Crystal" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "Y" (at 0 3.175 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "Crystal" (at 0 -3.175 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "Crystal_0_1"
        (rectangle (start -1.143 2.54) (end 1.143 -2.54)
          (stroke (width 0.3048) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -2.54 0)
            (xy -1.905 0)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy -1.905 -1.27)
            (xy -1.905 1.27)
          )
          (stroke (width 0.508) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 1.905 -1.27)
            (xy 1.905 1.27)
          )
          (stroke (width 0.508) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 2.54 0)
            (xy 1.905 0)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
      )
      (symbol "Crystal_1_1"
        (pin passive line (at -3.81 0 0) (length 1.27)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 3.81 0 180) (length 1.27)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

    def _get_battery_lib_symbol(self) -> str:
        """Generate Device:Battery symbol definition"""
        return '''    (symbol "Device:Battery" (pin_numbers hide) (pin_names (offset 0) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "BT" (at 2.54 2.54 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Value" "Battery" (at 2.54 0 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Footprint" "" (at 0 1.524 90)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 1.524 90)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "Battery_0_1"
        (rectangle (start -2.286 1.778) (end 2.286 1.524)
          (stroke (width 0) (type default))
          (fill (type outline))
        )
        (rectangle (start -1.524 1.016) (end 1.524 0.508)
          (stroke (width 0) (type default))
          (fill (type outline))
        )
        (polyline
          (pts
            (xy 0 0.762)
            (xy 0 0)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 1.778)
            (xy 0 2.54)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
      )
      (symbol "Battery_1_1"
        (pin passive line (at 0 5.08 270) (length 2.54)
          (name "+" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 0 -2.54 90) (length 2.54)
          (name "-" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''

    def _get_switch_lib_symbol(self) -> str:
        """Generate Switch:SW_Push symbol definition"""
        return '''    (symbol "Switch:SW_Push" (pin_numbers hide) (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "SW" (at 1.27 2.54 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Value" "SW_Push" (at 0 -1.524 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 5.08 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 5.08 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "SW_Push_0_1"
        (circle (center -2.032 0) (radius 0.508)
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 0 1.27)
            (xy 0 3.048)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (polyline
          (pts
            (xy 2.54 1.27)
            (xy -2.54 1.27)
          )
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (circle (center 2.032 0) (radius 0.508)
          (stroke (width 0) (type default))
          (fill (type none))
        )
        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_connector_02x03_lib_symbol(self) -> str:
        """Generate Connector_Generic:Conn_02x03_Odd_Even symbol definition for ISP headers"""
        return '''    (symbol "Connector_Generic:Conn_02x03_Odd_Even" (pin_names (offset 1.016) hide)
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "J" (at 1.27 7.62 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "Conn_02x03_Odd_Even" (at 1.27 -7.62 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "~" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "Conn_02x03_Odd_Even_0_1"
        (rectangle (start -1.27 -4.953) (end 3.81 6.477)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
      )
      (symbol "Conn_02x03_Odd_Even_1_1"
        (pin passive line (at -5.08 5.08 0) (length 3.81)
          (name "Pin_1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 7.62 5.08 180) (length 3.81)
          (name "Pin_2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at -5.08 2.54 0) (length 3.81)
          (name "Pin_3" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 7.62 2.54 180) (length 3.81)
          (name "Pin_4" (effects (font (size 1.27 1.27))))
          (number "4" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at -5.08 0 0) (length 3.81)
          (name "Pin_5" (effects (font (size 1.27 1.27))))
          (number "5" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 7.62 0 180) (length 3.81)
          (name "Pin_6" (effects (font (size 1.27 1.27))))
          (number "6" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _get_regulator_lib_symbol(self) -> str:
        """Generate Regulator_Linear:AMS1117-3.3 symbol definition"""
        return '''    (symbol "Regulator_Linear:AMS1117-3.3" (pin_names (offset 0.254))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "U" (at -3.81 3.175 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "AMS1117-3.3" (at 0 3.175 0)
        (effects (font (size 1.27 1.27)) (justify left))
      )
      (property "Footprint" "Package_TO_SOT_SMD:SOT-223-3_TabPin2" (at 0 5.08 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "Datasheet" "http://www.advanced-monolithic.com/pdf/ds1117.pdf" (at 2.54 -6.35 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_keywords" "linear regulator ldo fixed positive" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_description" "1A Low Dropout regulator, positive, 3.3V fixed output, SOT-223" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (property "ki_fp_filters" "SOT?223*TabPin2*" (at 0 0 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "AMS1117-3.3_0_1"
        (rectangle (start -5.08 -5.08) (end 5.08 1.905)
          (stroke (width 0.254) (type default))
          (fill (type background))
        )
      )
      (symbol "AMS1117-3.3_1_1"
        (pin power_in line (at 0 -7.62 90) (length 2.54)
          (name "GND" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin power_out line (at 7.62 0 180) (length 2.54)
          (name "VO" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
        (pin power_in line (at -7.62 0 0) (length 2.54)
          (name "VI" (effects (font (size 1.27 1.27))))
          (number "3" (effects (font (size 1.27 1.27))))
        )
      )
    )'''
    
    def _generate_components_sexp(self, components: List[Dict[str, Any]]) -> str:
        """Generate S-expression for all components"""
        components_sexp = []
        
        for i, comp in enumerate(components):
            try:
                comp_sexp = self._generate_single_component_sexp(comp, i)
                components_sexp.append(comp_sexp)
            except Exception as e:
                logger.warning(f"Failed to generate component {comp.get('reference', f'U{i+1}')}: {e}")
                continue
        
        return "\n\n".join(components_sexp)
    
    def _generate_single_component_sexp(self, comp: Dict[str, Any], index: int) -> str:
        """Generate S-expression for a single component with FIXED references and symbols"""
        
        # CRITICAL FIX: Use fixed reference and symbol lib_id
        reference = comp.get('reference', f'U{index+1}')
        value = comp.get('value', 'Unknown')
        footprint = comp.get('footprint', 'Package_DIP:DIP-8_W7.62mm')
        component_type = comp.get('component_type', 'generic')
        symbol_lib_id = comp.get('symbol_lib_id', 'Device:R')
        pin_count = comp.get('pin_count', 2)
        
        # FIXED: Better component positioning with larger spacing and better distribution
        components_per_row = 3 if len(self._components_cache) <= 9 else 4
        row = index // components_per_row
        col = index % components_per_row
        
        # Much larger spacing for better visibility - KiCad coordinates in mm * 10
        x_spacing = 80  # 80mm spacing between components
        y_spacing = 70  # 70mm spacing between rows
        x_start = 30    # Start further from edge
        y_start = 30    # Start further from edge
        
        x = x_start + col * x_spacing
        y = y_start + row * y_spacing
        
        # CRITICAL FIX: Generate symbol with correct lib_id and pin count
        symbol_sexp = self._generate_component_symbol_with_lib_id(
            reference, value, x, y, footprint, symbol_lib_id, pin_count
        )
        
        return symbol_sexp
    
    def _generate_component_symbol_with_lib_id(self, reference: str, value: str, x: float, y: float, 
                                               footprint: str, symbol_lib_id: str, pin_count: int) -> str:
        """Generate component symbol S-expression with correct lib_id and pin count (CRITICAL FIX)"""
        symbol_uuid = str(uuid.uuid4())
        
        # Generate pins based on actual pin count
        pins_sexp = []
        for i in range(1, pin_count + 1):
            pin_uuid = str(uuid.uuid4())
            pins_sexp.append(f'    (pin "{i}"\n      (uuid "{pin_uuid}")\n    )')
        
        pins_content = "\n".join(pins_sexp)
        
        return f"""  (symbol
    (lib_id "{symbol_lib_id}")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-8} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+8} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
{pins_content}
    (instances
      (project "generated_schematic"
        (path "/generated"
          (reference "{reference}")
          (unit 1)
        )
      )
    )
  )"""
    
    def _generate_labels_sexp(self, labels: List[NetLabel]) -> str:
        """Generate S-expression for all net labels"""
        if not labels:
            return "  ; No net labels generated"
        
        labels_sexp = []
        
        for label in labels:
            try:
                label_sexp = self._generate_single_label_sexp(label)
                labels_sexp.append(label_sexp)
            except Exception as e:
                logger.warning(f"Failed to generate label {label.name}: {e}")
                continue
        
        return "\n\n".join(labels_sexp)
    
    def _generate_single_label_sexp(self, label: NetLabel) -> str:
        """Generate S-expression for a single net label"""
        # CRITICAL FIX: KiCad schematic coordinates are in mm, no conversion needed
        x = label.position.x
        y = label.position.y
        
        # Convert orientation to KiCad angle
        angle_map = {
            LabelOrientation.HORIZONTAL: 0,
            LabelOrientation.VERTICAL_UP: 90,
            LabelOrientation.HORIZONTAL_FLIPPED: 180,
            LabelOrientation.VERTICAL_DOWN: 270
        }
        angle = angle_map.get(label.orientation, 0)
        
        # CRITICAL FIX: Determine label shape based on net type for proper KiCad compatibility
        name_upper = label.name.upper()
        if any(power in name_upper for power in ['VCC', 'VDD', 'V+', '+5V', '+3V3', '+12V', 'VBAT', 'POWER']):
            shape = "input"  # Power nets are inputs
        elif any(gnd in name_upper for gnd in ['GND', 'VSS', 'V-', 'GROUND']):
            shape = "output"  # Ground nets are outputs
        elif any(bus in name_upper for bus in ['SDA', 'SCL', 'MOSI', 'MISO', 'SCK', 'TX', 'RX']):
            shape = "bidirectional"  # Communication buses are bidirectional
        else:
            shape = "passive"  # Generic signals are passive
        
        return f"""  (label "{label.name}"
    (at {x} {y} {angle})
    (effects
      (font
        (size 1.27 1.27)
      )
    )
    (uuid "{label.uuid}")
    (property "Sheet" "1" (at 0 0 0)
      (effects (font (size 1.27 1.27)) hide)
    )
  )"""
    
    def _mm_to_kicad(self, mm: float) -> float:
        """Convert millimeters to KiCad internal units"""
        return round(mm * self.mm_to_units, 1)
    
    def _get_component_position(self, label: NetLabel) -> Position:
        """Get the position of the component associated with this label"""
        # Extract component reference from label context or use default positioning
        if hasattr(label, 'component_ref') and label.component_ref:
            component_ref = label.component_ref
        else:
            # Try to extract from label name or use default
            component_ref = getattr(label, 'component_reference', None)
        
        if component_ref and self._components_cache:
            # Find component position from cache
            for i, comp in enumerate(self._components_cache):
                if comp.get('reference') == component_ref:
                    # Calculate component position using same algorithm as _generate_single_component_sexp
                    components_per_row = 3 if len(self._components_cache) <= 9 else 4
                    row = i // components_per_row
                    col = i % components_per_row
                    
                    x_spacing = 80  # Same spacing as component generation
                    y_spacing = 70
                    x_start = 30
                    y_start = 30
                    
                    x = x_start + col * x_spacing
                    y = y_start + row * y_spacing
                    
                    return Position(x=x, y=y)
        
        # Fallback: default position
        return Position(x=50, y=50)
    
    def _get_pin_offset_for_component(self, label: NetLabel) -> Position:
        """
        Get pin offset for the component type and pin number.

        Uses ComponentMetadata database for accurate pin positions based on
        actual KiCad symbol definitions (extracted from Device library).

        NOTE: This method now delegates to ComponentMetadata.get_pin_position()
        for ground-truth pin positions. The old hardcoded offsets have been replaced.
        """
        component_ref = getattr(label, 'component_reference', None)
        pin_number = getattr(label, 'pin_number', 1)

        if not component_ref:
            return Position(x=0, y=0)

        # Find component type from cache
        component_type = 'generic'
        if self._components_cache:
            for comp in self._components_cache:
                if comp.get('reference') == component_ref:
                    component_type = comp.get('component_type', 'generic')
                    break

        # Use ComponentMetadata for accurate pin positions
        # This delegates to the centralized pin position database
        try:
            # Get pin position with zero base position (we only want the offset)
            pin_x, pin_y = ComponentMetadata.get_pin_position(
                component_ref=component_ref,
                component_type=component_type,
                pin_number=str(pin_number),
                base_position=(0.0, 0.0),
                rotation=0  # No rotation for offset calculation
            )
            return Position(x=pin_x, y=pin_y)
        except Exception as e:
            logger.warning(
                f"Failed to get pin position from ComponentMetadata for {component_ref} pin {pin_number}: {e}. "
                f"Using default offset."
            )
            # Fallback to safe default
            return Position(x=0, y=0)
    
    def _calculate_label_position(self, component_pos: Position, pin_offset: Position, label_name: str) -> Position:
        """Calculate optimal label position near component pin"""
        # Calculate actual pin position
        pin_x = component_pos.x + pin_offset.x
        pin_y = component_pos.y + pin_offset.y
        
        # Determine label offset based on pin position and signal type
        label_offset_distance = 7.62  # 7.62mm (3 grid units) from pin
        
        # Default label positioning
        label_x = pin_x
        label_y = pin_y
        
        # Adjust label position based on pin location relative to component center
        if pin_offset.x > 0:  # Right side pins
            label_x = pin_x + label_offset_distance
        elif pin_offset.x < 0:  # Left side pins
            label_x = pin_x - label_offset_distance
        elif pin_offset.y > 0:  # Top pins
            label_y = pin_y + label_offset_distance
        elif pin_offset.y < 0:  # Bottom pins
            label_y = pin_y - label_offset_distance
        else:  # Center pins, place to the right
            label_x = pin_x + label_offset_distance
        
        # Special positioning for power and ground labels
        name_upper = label_name.upper()
        if any(power in name_upper for power in ['VCC', 'VDD', 'V+', '+5V', '+3V3']):
            # Power labels go above pins
            if pin_offset.y == 0:  # Horizontal pins
                label_y = pin_y + label_offset_distance
        elif any(gnd in name_upper for gnd in ['GND', 'VSS', 'V-']):
            # Ground labels go below pins
            if pin_offset.y == 0:  # Horizontal pins
                label_y = pin_y - label_offset_distance
        
        return Position(x=label_x, y=label_y)
    
    def _calculate_component_positions(self, components: List[Dict[str, Any]]) -> Dict[str, Position]:
        """Calculate component positions using the same algorithm as schematic generation"""
        positions = {}
        
        for i, comp in enumerate(components):
            reference = comp.get('reference', f'U{i+1}')
            
            # Use exact same positioning logic as _generate_single_component_sexp
            components_per_row = 3 if len(components) <= 9 else 4
            row = i // components_per_row
            col = i % components_per_row
            
            # Same spacing parameters
            x_spacing = 80  # 80mm spacing between components
            y_spacing = 70  # 70mm spacing between rows
            x_start = 30    # Start further from edge
            y_start = 30    # Start further from edge
            
            x = x_start + col * x_spacing
            y = y_start + row * y_spacing
            
            positions[reference] = Position(x=x, y=y)
        
        return positions
    
    def calculate_component_position(self, idx: int, total_components: int) -> Tuple[float, float]:
        """Calculate component position using consistent grid layout."""
        components_per_row = 3 if total_components <= 9 else 4
        row = idx // components_per_row
        col = idx % components_per_row
        
        x_spacing = 80  # 80mm spacing between components
        y_spacing = 70  # 70mm spacing between rows
        x_start = 30    # Start further from edge
        y_start = 30    # Start further from edge
        
        x = x_start + col * x_spacing
        y = y_start + row * y_spacing
        
        return (x, y)
    
    def _generate_labels_for_component(self, component: Dict[str, Any], comp_pos: Tuple[float, float]) -> List[NetLabel]:
        """
        Generate labels for a specific component using accurate pin positions from ComponentMetadata.

        Args:
            component: Component data dictionary
            comp_pos: Component center position (x, y)

        Returns:
            List of NetLabel objects positioned near component pins
        """
        labels = []

        try:
            # Get component type and reference
            comp_type = component.get('type', 'unknown').lower()
            comp_ref = component.get('reference', 'U1')
            rotation = component.get('rotation', 0)

            # Get available pins for this component type from ComponentMetadata
            available_pins = ComponentMetadata.get_available_pins(comp_type)

            if not available_pins:
                logger.warning(f"No pin positions found for component {comp_ref} (type: {comp_type})")
                return labels

            # Generate labels for each pin using ComponentMetadata
            for pin_number in available_pins:
                try:
                    # Get accurate pin position using ComponentMetadata
                    pin_world_pos = ComponentMetadata.get_pin_position(
                        component_ref=comp_ref,
                        component_type=comp_type,
                        pin_number=str(pin_number),
                        base_position=comp_pos,
                        rotation=rotation
                    )

                    # Calculate label position (5mm offset from pin)
                    # Determine offset direction based on pin position relative to component center
                    pin_offset_x = pin_world_pos[0] - comp_pos[0]
                    pin_offset_y = pin_world_pos[1] - comp_pos[1]

                    # Calculate label offset direction (5mm away from component)
                    label_offset_distance = 5.0
                    if abs(pin_offset_x) > abs(pin_offset_y):  # Horizontal pin
                        label_x = pin_world_pos[0] + (label_offset_distance if pin_offset_x > 0 else -label_offset_distance)
                        label_y = pin_world_pos[1]
                    else:  # Vertical pin
                        label_x = pin_world_pos[0]
                        label_y = pin_world_pos[1] + (label_offset_distance if pin_offset_y > 0 else -label_offset_distance)

                    # Snap label position to KiCad grid (2.54mm)
                    grid_size = 2.54
                    label_x = round(label_x / grid_size) * grid_size
                    label_y = round(label_y / grid_size) * grid_size

                    # Determine net name based on pin number/name
                    pin_str = str(pin_number).upper()
                    net_name = None

                    # Power pins
                    if any(x in pin_str for x in ['VCC', 'VDD', 'V+']):
                        net_name = f"VCC_{len([l for l in labels if 'VCC' in l.name]) + 1}" if any('VCC' in l.name for l in labels) else "VCC"
                    elif any(x in pin_str for x in ['GND', 'VSS', 'V-']):
                        net_name = f"GND_{len([l for l in labels if 'GND' in l.name]) + 1}" if any('GND' in l.name for l in labels) else "GND"
                    # Special function pins
                    elif any(x in pin_str for x in ['RESET', 'RST']):
                        net_name = "RESET"
                    elif any(x in pin_str for x in ['XTAL', 'OSC']):
                        net_name = f"OSC_{pin_number}"
                    else:
                        # Generic net labels for other pins
                        net_name = f"NET_{comp_ref}_{pin_number}"

                    if net_name:
                        label = NetLabel(
                            name=net_name,
                            component_ref=comp_ref,
                            pin_number=str(pin_number),
                            position=Position(x=label_x, y=label_y),
                            orientation=LabelOrientation.HORIZONTAL
                        )
                        labels.append(label)

                except Exception as pin_error:
                    logger.warning(f"Failed to process pin {pin_number} for {comp_ref}: {pin_error}")
                    continue

            logger.info(f"Generated {len(labels)} pin-based labels for {comp_ref} using ComponentMetadata")
            return labels

        except Exception as e:
            logger.error(f"Failed to generate labels for component {component.get('reference')}: {e}")
            return labels
    
    def _get_kicad_lib_id(self, comp_type: str) -> str:
        """Map component type to KiCad library ID."""
        type_mapping = {
            'resistor': 'Device:R',
            'r': 'Device:R',
            'capacitor': 'Device:C', 
            'c': 'Device:C',
            'led': 'Device:LED',
            'diode': 'Device:LED',
            'microcontroller': 'MCU_Microchip_ATtiny:ATtiny85-20PU',
            'mcu': 'MCU_Microchip_ATtiny:ATtiny85-20PU',
            'ic': 'MCU_Microchip_ATtiny:ATtiny85-20PU'
        }
        return type_mapping.get(comp_type, 'Device:R')
    
    def _validate_label_positions(self, labels: List[NetLabel], components: List[Dict[str, Any]]) -> List[str]:
        """
        Validate label positions to ensure they meet requirements.
        
        Returns:
            List of validation warnings
        """
        warnings = []
        
        # Build component position map
        component_positions = {}
        for i, comp in enumerate(components):
            comp_pos = self.calculate_component_position(i, len(components))
            component_positions[comp.get('reference', f'U{i+1}')] = comp_pos
        
        for label in labels:
            try:
                # Check if label is within 10mm of its target component
                if label.component_ref in component_positions:
                    comp_pos = component_positions[label.component_ref]
                    label_pos = (label.position.x, label.position.y)
                    
                    distance = ((label_pos[0] - comp_pos[0])**2 + (label_pos[1] - comp_pos[1])**2)**0.5
                    
                    if distance > 15:  # 15mm tolerance (more lenient for pin-based positioning)
                        warnings.append(f"Label {label.name} is {distance:.1f}mm from component {label.component_ref}")
                
                # Check grid alignment (2.54mm grid)
                grid_size = 2.54
                x_aligned = abs(label.position.x % grid_size) < 0.1
                y_aligned = abs(label.position.y % grid_size) < 0.1
                
                if not (x_aligned and y_aligned):
                    # Auto-correct to grid if close
                    corrected_x = round(label.position.x / grid_size) * grid_size
                    corrected_y = round(label.position.y / grid_size) * grid_size
                    label.position.x = corrected_x
                    label.position.y = corrected_y
                    warnings.append(f"Grid-aligned label {label.name} to ({corrected_x}, {corrected_y})")
                    
            except Exception as e:
                logger.warning(f"Failed to validate label {label.name}: {e}")
        
        return warnings
    
    def _generate_circuit_pattern_labels(self, components: List[Dict[str, Any]]) -> List[NetLabel]:
        """
        Generate additional circuit pattern labels (LED drivers, RC filters, etc.) using ComponentMetadata.

        Args:
            components: List of component data

        Returns:
            List of pattern-based NetLabel objects
        """
        pattern_labels = []

        try:
            # Detect LED + Resistor patterns for LED drivers
            leds = [c for c in components if c.get('type', '').lower() in ['led', 'diode']]
            resistors = [c for c in components if c.get('type', '').lower() in ['resistor', 'r']]

            for i, led in enumerate(leds):
                try:
                    # For each LED, create a LED_DRIVE label
                    led_idx = next(idx for idx, comp in enumerate(components) if comp == led)
                    led_pos = self.calculate_component_position(led_idx, len(components))
                    led_ref = led.get('reference', f'D{i+1}')
                    led_type = led.get('type', 'led').lower()
                    rotation = led.get('rotation', 0)

                    # Position LED_DRIVE label near the LED cathode (pin K or pin 1)
                    # ComponentMetadata uses 'K' for LED cathode, but fallback to '1'
                    cathode_pin = 'K'  # LED cathode pin in ComponentMetadata

                    # Get accurate pin position using ComponentMetadata
                    pin_world_pos = ComponentMetadata.get_pin_position(
                        component_ref=led_ref,
                        component_type=led_type,
                        pin_number=cathode_pin,
                        base_position=led_pos,
                        rotation=rotation
                    )

                    # Calculate label position (5mm offset from pin)
                    pin_offset_x = pin_world_pos[0] - led_pos[0]
                    pin_offset_y = pin_world_pos[1] - led_pos[1]

                    # Calculate label offset direction (5mm away from component)
                    label_offset_distance = 5.0
                    if abs(pin_offset_x) > abs(pin_offset_y):  # Horizontal pin
                        label_x = pin_world_pos[0] + (label_offset_distance if pin_offset_x > 0 else -label_offset_distance)
                        label_y = pin_world_pos[1]
                    else:  # Vertical pin
                        label_x = pin_world_pos[0]
                        label_y = pin_world_pos[1] + (label_offset_distance if pin_offset_y > 0 else -label_offset_distance)

                    # Snap label position to KiCad grid (2.54mm)
                    grid_size = 2.54
                    label_x = round(label_x / grid_size) * grid_size
                    label_y = round(label_y / grid_size) * grid_size

                    pattern_labels.append(NetLabel(
                        name=f"LED_DRIVE_{i+1}",
                        component_ref=led_ref,
                        pin_number=cathode_pin,
                        position=Position(x=label_x, y=label_y),
                        orientation=LabelOrientation.HORIZONTAL
                    ))

                except Exception as led_error:
                    logger.warning(f"Failed to generate pattern label for LED {i+1}: {led_error}")
                    continue

            logger.info(f"Generated {len(pattern_labels)} circuit pattern labels using ComponentMetadata")

        except Exception as e:
            logger.error(f"Failed to generate circuit pattern labels: {e}")

        return pattern_labels
    
    def _get_resistor_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate resistor symbol S-expression"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:R")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-3} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+3} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin "1"
      (uuid "{str(uuid.uuid4())}")
    )
    (pin "2"
      (uuid "{str(uuid.uuid4())}")
    )
    (instances
      (project "generated_schematic"
        (path "/generated"
          (reference "{reference}")
          (unit 1)
        )
      )
    )
  )"""
    
    def _get_capacitor_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate capacitor symbol S-expression"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:C")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-3} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+3} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin "1"
      (uuid "{str(uuid.uuid4())}")
    )
    (pin "2"
      (uuid "{str(uuid.uuid4())}")
    )
    (instances
      (project "generated_schematic"
        (path "/generated"
          (reference "{reference}")
          (unit 1)
        )
      )
    )
  )"""
    
    def _get_led_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate LED symbol S-expression"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:LED")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-3} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+3} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin "1"
      (uuid "{str(uuid.uuid4())}")
    )
    (pin "2"
      (uuid "{str(uuid.uuid4())}")
    )
    (instances
      (project "generated_schematic"
        (path "/generated"
          (reference "{reference}")
          (unit 1)
        )
      )
    )
  )"""
    
    def _get_mcu_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate microcontroller symbol S-expression"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "MCU_Microchip_ATtiny:ATtiny85-20PU")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-8} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+8} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "http://ww1.microchip.com/downloads/en/DeviceDoc/ATmega328_P%20AVR%20MCU%20with%20picoPower%20Technology%20Data%20Sheet%2040001984A.pdf"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )""" + "\n".join([f'    (pin "{i+1}"\n      (uuid "{str(uuid.uuid4())}")\n    )' for i in range(28)]) + f"""
    (instances
      (project "generated_schematic"
        (path "/generated"
          (reference "{reference}")
          (unit 1)
        )
      )
    )
  )"""
    
    def _get_generic_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate generic component symbol S-expression with better display"""
        symbol_uuid = str(uuid.uuid4())
        display_value = value if value and value != 'Unknown' else 'Generic Component'
        
        return f"""  (symbol
    (lib_id "Device:R")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-8} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{display_value}"
      (at {x} {y+8} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin "1"
      (uuid "{str(uuid.uuid4())}")
    )
    (pin "2"
      (uuid "{str(uuid.uuid4())}")
    )
    (instances
      (project "generated_schematic"
        (path "/generated"
          (reference "{reference}")
          (unit 1)
        )
      )
    )
  )"""
    
    def _get_inductor_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate inductor symbol S-expression with proper coil graphics"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:L")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x-5} {y} 90)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x+5} {y} 90)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin passive line (at {x} {y+6.35} 270) (length 2.54)
      (name "1" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at {x} {y-6.35} 90) (length 2.54)
      (name "2" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )"""
    
    def _get_diode_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate diode symbol S-expression with proper graphics"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:D")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-5} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+5} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin passive line (at {x-6.35} {y} 0) (length 2.54)
      (name "K" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at {x+6.35} {y} 180) (length 2.54)
      (name "A" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )"""
    
    def _get_ic_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate IC symbol S-expression with proper rectangle graphics"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:IC")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-7} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+7} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin passive line (at {x-7.62} {y} 0) (length 2.54)
      (name "1" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at {x+7.62} {y} 180) (length 2.54)
      (name "2" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )"""
    
    def _get_crystal_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate crystal symbol S-expression with proper graphics"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:Crystal")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-5} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+5} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin passive line (at {x-5.08} {y} 0) (length 2.54)
      (name "1" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at {x+5.08} {y} 180) (length 2.54)
      (name "2" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )"""
    
    def _get_battery_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate battery symbol S-expression with proper graphics"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Device:Battery_Cell")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-7} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+7} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin passive line (at {x} {y+7.62} 270) (length 2.54)
      (name "+" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at {x} {y-2.54} 90) (length 2.54)
      (name "-" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )"""
    
    def _get_switch_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate switch symbol S-expression with proper graphics"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Switch:SW_Push")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-5} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+5} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin passive line (at {x-7.62} {y} 0) (length 2.54)
      (name "1" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at {x+7.62} {y} 180) (length 2.54)
      (name "2" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )"""
    
    def _get_connector_symbol(self, reference: str, value: str, x: float, y: float, footprint: str) -> str:
        """Generate connector symbol S-expression with proper graphics"""
        symbol_uuid = str(uuid.uuid4())
        
        return f"""  (symbol
    (lib_id "Connector_Generic:Conn_01x02")
    (at {x} {y} 0)
    (unit 1)
    (exclude_from_sim no)
    (in_bom yes)
    (on_board yes)
    (dnp no)
    (uuid "{symbol_uuid}")
    (property "Reference" "{reference}"
      (at {x} {y-7} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Value" "{value}"
      (at {x} {y+7} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
      )
    )
    (property "Footprint" "{footprint}"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (property "Datasheet" "~"
      (at {x} {y} 0)
      (effects
        (font
          (size 1.27 1.27)
        )
        hide
      )
    )
    (pin passive line (at {x-7.62} {y+1.27} 0) (length 3.81)
      (name "Pin_1" (effects (font (size 1.27 1.27))))
      (number "1" (effects (font (size 1.27 1.27))))
    )
    (pin passive line (at {x-7.62} {y-1.27} 0) (length 3.81)
      (name "Pin_2" (effects (font (size 1.27 1.27))))
      (number "2" (effects (font (size 1.27 1.27))))
    )
  )"""
    
    def _generate_minimal_schematic(self, title: str) -> str:
        """Generate minimal schematic on error"""
        return f"""(kicad_sch
  (version 20230121)
  (generator "pcb_agent")
  (generator_version "2.0")

  (uuid "{str(uuid.uuid4())}")

  (paper "A4")
  
  (title_block
    (title "{title}")
    (date "{datetime.now().strftime('%Y-%m-%d')}")
    (rev "1.0")
    (company "PCB Agent")
    (comment 1 "Error occurred during generation")
  )
)"""
    
    def _process_wizard_connections(self, wizard_data: Dict[str, Any], 
                                  processed_components: List[Dict[str, Any]]) -> List[NetLabel]:
        """
        Process wizard connection data to generate net labels.
        
        Args:
            wizard_data: Wizard data from IntegrationBridge
            processed_components: Component data
            
        Returns:
            List of NetLabel objects for wizard connections
        """
        labels = []
        
        try:
            # Extract net labels from wizard data
            net_labels_data = wizard_data.get('net_labels', {})
            logger.info(f"Processing {len(net_labels_data)} wizard-defined nets")
            
            for net_name, net_info in net_labels_data.items():
                # Create labels for each pin in the net
                for pin_info in net_info.get('pins', []):
                    component_ref = pin_info.get('component')
                    pin_id = pin_info.get('pin')
                    
                    # Find component position
                    comp_position = self._find_component_position(component_ref, processed_components)
                    if comp_position is None:
                        logger.warning(f"Component {component_ref} not found for wizard connection")
                        continue
                    
                    # Calculate label position near pin
                    label_pos = self._calculate_wizard_label_position(
                        comp_position, pin_id, component_ref, processed_components
                    )
                    
                    # Create net label
                    label = NetLabel(
                        net_name=net_name,
                        position=label_pos,
                        orientation=LabelOrientation.HORIZONTAL_LEFT,
                        size=1.27,
                        metadata={
                            'component_ref': component_ref,
                            'pin_id': pin_id,
                            'wizard_generated': True,
                            'category': net_info.get('category', 'signal'),
                            'voltage_level': net_info.get('voltage_level'),
                            'description': net_info.get('description', '')
                        }
                    )
                    
                    labels.append(label)
                    logger.debug(f"Created wizard label: {net_name} at {component_ref}.{pin_id}")
            
            logger.info(f"Generated {len(labels)} wizard connection labels")
            return labels
            
        except Exception as e:
            logger.error(f"Error processing wizard connections: {e}")
            # Return empty list on error - fall back to standard generation
            return []
    
    def _generate_supplemental_pattern_labels(self, processed_components: List[Dict[str, Any]],
                                           wizard_data: Dict[str, Any]) -> List[NetLabel]:
        """
        Generate pattern-based labels for components not covered by wizard connections.
        
        Args:
            processed_components: All components
            wizard_data: Wizard data to check coverage
            
        Returns:
            List of supplemental NetLabel objects
        """
        labels = []
        
        try:
            # Get components covered by wizard
            wizard_components = set()
            net_labels_data = wizard_data.get('net_labels', {})
            
            for net_info in net_labels_data.values():
                for pin_info in net_info.get('pins', []):
                    wizard_components.add(pin_info.get('component'))
            
            # Find uncovered components
            uncovered_components = [
                comp for comp in processed_components 
                if comp['reference'] not in wizard_components
            ]
            
            if uncovered_components:
                logger.info(f"Generating pattern labels for {len(uncovered_components)} uncovered components")
                
                # Generate standard pattern labels for uncovered components
                pattern_labels = self._generate_circuit_pattern_labels(uncovered_components)
                labels.extend(pattern_labels)
                
                # Mark these as supplemental
                for label in pattern_labels:
                    label.metadata['supplemental_pattern'] = True
                    label.metadata['reason'] = 'not_covered_by_wizard'
            
            return labels
            
        except Exception as e:
            logger.error(f"Error generating supplemental pattern labels: {e}")
            return []
    
    def _find_component_position(self, component_ref: str, 
                               processed_components: List[Dict[str, Any]]) -> Optional[Position]:
        """Find the position of a component by reference."""
        for idx, component in enumerate(processed_components):
            if component['reference'] == component_ref:
                return self.calculate_component_position(idx, len(processed_components))
        return None
    
    def _calculate_wizard_label_position(self, comp_position: Position, pin_id: str,
                                       component_ref: str, 
                                       processed_components: List[Dict[str, Any]]) -> Position:
        """
        Calculate optimal label position for wizard-defined connection.
        
        Args:
            comp_position: Component position
            pin_id: Pin identifier
            component_ref: Component reference
            processed_components: All components for collision avoidance
            
        Returns:
            Optimal Position for the label
        """
        try:
            # Get component info
            component = next((c for c in processed_components if c['reference'] == component_ref), None)
            if not component:
                # Fallback to basic offset
                return Position(comp_position.x + 10.0, comp_position.y)
            
            # Use pin position extractor if available
            pin_positions = self.pin_extractor.extract_pin_positions(component)
            
            if pin_id in pin_positions:
                pin_pos = pin_positions[pin_id]
                # Handle different position formats
                if hasattr(pin_pos, 'x') and hasattr(pin_pos, 'y'):
                    # Position object
                    return Position(
                        comp_position.x + pin_pos.x + 5.0,
                        comp_position.y + pin_pos.y
                    )
                elif isinstance(pin_pos, (tuple, list)) and len(pin_pos) >= 2:
                    # Tuple/list format
                    return Position(
                        comp_position.x + pin_pos[0] + 5.0,
                        comp_position.y + pin_pos[1]
                    )
                elif isinstance(pin_pos, dict):
                    # Dictionary format
                    return Position(
                        comp_position.x + pin_pos.get('x', 0) + 5.0,
                        comp_position.y + pin_pos.get('y', 0)
                    )
            else:
                # Fallback positioning based on pin ID if numeric
                try:
                    pin_num = int(pin_id)
                    # Distribute pins around component
                    angle = (pin_num - 1) * (360 / max(4, int(component.get('pin_count', 4))))
                    offset_x = 10.0 * (1 if angle < 180 else -1)
                    offset_y = 5.0 * (1 if 90 < angle < 270 else -1)
                    
                    return Position(comp_position.x + offset_x, comp_position.y + offset_y)
                except ValueError:
                    # Named pins (VCC, GND, etc.) - position based on name
                    if pin_id.upper() in ['VCC', 'VDD', 'POWER']:
                        return Position(comp_position.x, comp_position.y - 10.0)  # Top
                    elif pin_id.upper() in ['GND', 'VSS', 'GROUND']:
                        return Position(comp_position.x, comp_position.y + 10.0)  # Bottom
                    else:
                        return Position(comp_position.x + 10.0, comp_position.y)  # Right side
        
        except Exception as e:
            logger.warning(f"Error calculating wizard label position: {e}")
            # Safe fallback
            return Position(comp_position.x + 10.0, comp_position.y)