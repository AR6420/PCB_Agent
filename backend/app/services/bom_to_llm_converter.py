"""
BOM to LLM converter for component-specific S-expression generation.
Converts BOM data to optimized prompts for gpt-oss:120b and processes responses.
Optimized for the high-performance gpt-oss:120b model (120 billion parameters).
"""

import logging
import json
import time
from typing import List, Dict, Any, Tuple, Optional
from pathlib import Path
import sys
import re

# Add parent directories to path for imports
parent_path = Path(__file__).parent.parent
sys.path.insert(0, str(parent_path))

try:
    from services.ollama_client import OllamaClient
    from services.llm_response_parser import LLMResponseParser
    from llm.expert_kicad_prompt import ExpertKiCadPrompt
    from llm.component_symbol_prompts import ComponentSymbolPrompts
    from llm.kicad_examples import KiCadExamples
    from utils.complete_symbol_library import CompleteSymbolLibraryGenerator
    from mapping.component_to_symbol_complete import ComponentToSymbolMapper
except ImportError as e:
    logging.warning(f"Import error in BOM converter: {e}")

logger = logging.getLogger(__name__)

class BOMToLLMConverter:
    """
    Converts BOM data to LLM-optimized prompts and generates KiCad S-expressions.
    Handles component analysis, prompt generation, LLM interaction, and response processing.
    """
    
    def __init__(self, model: str = "gpt-oss:120b"):
        """
        Initialize the BOM to LLM converter.
        
        Args:
            model: LLM model name to use
        """
        self.model = model
        self.ollama_client = None
        self.response_parser = None
        self.expert_prompt = None
        self.component_prompts = None
        self.examples = None
        self.fallback_generator = None
        self.component_mapper = None
        
        # Statistics
        self.conversion_stats = {
            'total_conversions': 0,
            'llm_successful': 0,
            'fallback_used': 0,
            'parsing_errors': 0,
            'average_generation_time': 0.0
        }
        
        self._initialize_components()
    
    def _initialize_components(self):
        """Initialize all required components with error handling."""
        try:
            # Initialize LLM client
            self.ollama_client = OllamaClient(model=self.model)
            logger.info(f"✅ Ollama client initialized for {self.model}")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize Ollama client: {e}")
        
        try:
            # Initialize LLM response parser
            from services.llm_response_parser import LLMResponseParser
            self.response_parser = LLMResponseParser()
            logger.info("✅ LLM response parser initialized")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize response parser: {e}")
        
        try:
            # Initialize prompt systems
            self.expert_prompt = ExpertKiCadPrompt()
            self.component_prompts = ComponentSymbolPrompts()
            self.examples = KiCadExamples()
            logger.info("✅ Prompt systems initialized")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize prompt systems: {e}")
        
        try:
            # Initialize fallback systems
            self.fallback_generator = CompleteSymbolLibraryGenerator()
            self.component_mapper = ComponentToSymbolMapper()
            logger.info("✅ Fallback systems initialized")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize fallback systems: {e}")
    
    def convert_bom_to_schematic(
        self,
        bom_components: List[Dict[str, Any]],
        project_info: Dict[str, str] = None,
        use_llm: bool = True,
        temperature: float = 0.3,
        max_tokens: int = 4000
    ) -> Tuple[str, str, List[str], Dict[str, Any]]:
        """
        Convert BOM components to complete KiCad schematic using LLM.
        
        Args:
            bom_components: List of BOM component dictionaries
            project_info: Project metadata (title, company, revision)
            use_llm: Whether to use LLM or fallback to traditional generation
            temperature: LLM sampling temperature
            max_tokens: Maximum tokens for LLM response
            
        Returns:
            Tuple of (schematic_content, lib_table_content, warnings, metadata)
        """
        start_time = time.time()
        self.conversion_stats['total_conversions'] += 1
        
        logger.info(f"🔄 Converting BOM with {len(bom_components)} components to schematic")
        
        # Process project info
        if not project_info:
            project_info = {
                'title': 'LLM Generated Circuit',
                'company': 'PCB Agent',
                'revision': '1.0'
            }
        
        warnings = []
        metadata = {
            'conversion_method': 'unknown',
            'llm_model': self.model,
            'generation_time': 0.0,
            'component_count': len(bom_components),
            'llm_available': self._is_llm_available()
        }
        
        try:
            if use_llm and self._is_llm_available():
                # Use LLM-powered generation
                schematic, lib_table, llm_warnings, llm_metadata = self._convert_with_llm(
                    bom_components, project_info, temperature, max_tokens
                )
                warnings.extend(llm_warnings)
                metadata.update(llm_metadata)
                metadata['conversion_method'] = 'llm'
                self.conversion_stats['llm_successful'] += 1
                
            else:
                # Use fallback generation
                logger.info("📚 Using fallback generation")
                schematic, lib_table, fallback_warnings = self._convert_with_fallback(
                    bom_components, project_info
                )
                warnings.extend(fallback_warnings)
                metadata['conversion_method'] = 'fallback'
                self.conversion_stats['fallback_used'] += 1
                
                if not self._is_llm_available():
                    warnings.append("LLM not available, used fallback generation")
            
            # Final validation and cleanup
            if schematic and self.response_parser:
                schematic = self.response_parser.clean_schematic_content(schematic)
                validation_issues = self.response_parser.validate_schematic_syntax(schematic)
                if validation_issues:
                    warnings.extend([f"Validation: {issue}" for issue in validation_issues])
            
            # Update statistics
            generation_time = time.time() - start_time
            metadata['generation_time'] = generation_time
            self._update_average_time(generation_time)
            
            logger.info(f"✅ BOM conversion completed in {generation_time:.2f}s")
            
            return schematic, lib_table, warnings, metadata
            
        except Exception as e:
            logger.error(f"❌ BOM conversion failed: {e}")
            
            # Emergency fallback
            try:
                schematic, lib_table, emergency_warnings = self._emergency_fallback(
                    bom_components, project_info
                )
                warnings.extend(emergency_warnings)
                warnings.append(f"Emergency fallback used due to error: {str(e)}")
                metadata['conversion_method'] = 'emergency_fallback'
                metadata['generation_time'] = time.time() - start_time
                
                return schematic, lib_table, warnings, metadata
                
            except Exception as emergency_error:
                logger.error(f"❌ Emergency fallback also failed: {emergency_error}")
                raise Exception(f"All conversion methods failed: {str(e)}")
    
    def _convert_with_llm(
        self,
        components: List[Dict[str, Any]],
        project_info: Dict[str, str],
        temperature: float,
        max_tokens: int
    ) -> Tuple[str, str, List[str], Dict[str, Any]]:
        """Convert BOM using LLM-powered generation."""
        logger.info("🤖 Using LLM-powered conversion")
        
        warnings = []
        metadata = {}
        
        # Step 1: Analyze and enhance components
        enhanced_components = self._analyze_components_with_llm(components, temperature)
        metadata['components_analyzed'] = len(enhanced_components)
        
        # Step 2: Generate optimized prompt
        prompt = self._create_optimized_prompt(enhanced_components, project_info)
        metadata['prompt_length'] = len(prompt)
        
        # Step 3: Call LLM for generation
        llm_response, llm_time = self._call_llm_for_generation(prompt, temperature, max_tokens)
        metadata['llm_response_time'] = llm_time
        metadata['llm_response_length'] = len(llm_response)
        
        # Step 4: Parse and validate LLM response
        if self.response_parser:
            try:
                schematic_content = self.response_parser.extract_schematic_content(llm_response)
                lib_table_content = self.response_parser.extract_lib_table_content(llm_response)
                
                # If no lib table in response, generate one
                if not lib_table_content:
                    lib_table_content = self._generate_lib_table_from_components(enhanced_components)
                
                # Validate and enhance the output
                validation_issues = self.response_parser.validate_schematic_syntax(schematic_content)
                if validation_issues:
                    warnings.extend([f"LLM validation: {issue}" for issue in validation_issues])
                
                metadata['parsing_successful'] = True
                
            except Exception as e:
                logger.warning(f"⚠️ LLM response parsing failed: {e}")
                warnings.append(f"LLM parsing failed: {str(e)}")
                metadata['parsing_successful'] = False
                self.conversion_stats['parsing_errors'] += 1
                
                # Fallback to traditional generation with LLM-analyzed components
                schematic_content, lib_table_content, fallback_warnings = self._convert_with_fallback(
                    enhanced_components, project_info
                )
                warnings.extend(fallback_warnings)
        else:
            # No parser available, use raw response (risky)
            schematic_content = llm_response
            lib_table_content = self._generate_lib_table_from_components(enhanced_components)
            warnings.append("No response parser available, using raw LLM output")
        
        return schematic_content, lib_table_content, warnings, metadata
    
    def _analyze_components_with_llm(
        self,
        components: List[Dict[str, Any]],
        temperature: float
    ) -> List[Dict[str, Any]]:
        """Analyze components using LLM for better symbol mapping."""
        logger.info("🔍 Analyzing components with LLM")
        
        enhanced_components = []
        
        for component in components:
            try:
                # Create component analysis prompt
                analysis_prompt = self._create_component_analysis_prompt(component)
                
                # Get LLM analysis
                analysis_response = self.ollama_client.generate_response(
                    analysis_prompt,
                    temperature=temperature,
                    max_tokens=300
                )
                
                # Parse analysis results
                analysis_data = self._parse_component_analysis(analysis_response)
                
                # Enhance component with LLM insights
                enhanced_component = component.copy()
                enhanced_component.update(analysis_data)
                
                # Ensure required fields with fallback
                if not enhanced_component.get('lib_name') or not enhanced_component.get('symbol_name'):
                    lib_name, symbol_name, graphics_type = self.component_mapper.map_component_to_symbol(component)
                    enhanced_component.setdefault('lib_name', lib_name)
                    enhanced_component.setdefault('symbol_name', symbol_name)
                    enhanced_component.setdefault('graphics_type', graphics_type)
                
                enhanced_components.append(enhanced_component)
                
                logger.debug(f"📊 Enhanced {component['reference']}: {enhanced_component.get('lib_name')}:{enhanced_component.get('symbol_name')}")
                
            except Exception as e:
                logger.warning(f"⚠️ Component analysis failed for {component['reference']}: {e}")
                
                # Fallback to traditional mapping
                lib_name, symbol_name, graphics_type = self.component_mapper.map_component_to_symbol(component)
                enhanced_component = component.copy()
                enhanced_component.update({
                    'lib_name': lib_name,
                    'symbol_name': symbol_name,
                    'graphics_type': graphics_type,
                    'analysis_method': 'fallback'
                })
                enhanced_components.append(enhanced_component)
        
        return enhanced_components
    
    def _create_component_analysis_prompt(self, component: Dict[str, Any]) -> str:
        """Create prompt for component analysis."""
        component_info = []
        for field in ['reference', 'value', 'description', 'footprint', 'manufacturer', 'part_number']:
            if component.get(field):
                component_info.append(f"{field.capitalize()}: {component[field]}")
        
        component_text = "\n".join(component_info)
        
        return f"""You are a KiCad expert engineer. Analyze this component and determine the optimal symbol mapping:

{component_text}

Based on the reference designator, value, and description, determine:
1. Which KiCad library contains the appropriate symbol
2. The exact symbol name to use
3. The graphics type for proper circuit representation

Respond with JSON format:
{{
  "lib_name": "Device",
  "symbol_name": "R",
  "graphics_type": "resistor",
  "confidence": 0.95,
  "reasoning": "R1 reference with 10K value indicates resistor component"
}}

Component reference patterns:
- R1, R2 → Device:R (resistor with zigzag)
- D1, D2 → Device:D (diode with triangle)
- LED1, LED2 → Device:LED (LED with arrows)
- C1, C2 → Device:C (capacitor with plates)
- BT1, BT2 → Device:Generic (battery)
- J1, J2 → Connector:Conn_01x02_Pin (connector)
- U1, U2 → Device:U (IC/microcontroller)

Analyze the component and provide accurate mapping."""
    
    def _parse_component_analysis(self, response: str) -> Dict[str, Any]:
        """Parse LLM component analysis response."""
        try:
            # Try to extract JSON from response
            if '{' in response and '}' in response:
                start_idx = response.find('{')
                end_idx = response.rfind('}') + 1
                json_str = response[start_idx:end_idx]
                analysis_data = json.loads(json_str)
                
                # Validate required fields
                required_fields = ['lib_name', 'symbol_name', 'graphics_type']
                if all(field in analysis_data for field in required_fields):
                    analysis_data['analysis_method'] = 'llm'
                    return analysis_data
            
            # Fallback: try to extract from structured text
            analysis_data = {}
            lines = response.strip().split('\n')
            
            for line in lines:
                line = line.strip()
                if ':' in line and any(keyword in line.lower() for keyword in ['lib_name', 'symbol_name', 'graphics']):
                    try:
                        key, value = line.split(':', 1)
                        clean_key = key.strip().lower().replace(' ', '_').replace('"', '')
                        clean_value = value.strip().strip('"').strip(',')
                        analysis_data[clean_key] = clean_value
                    except:
                        continue
            
            if analysis_data:
                analysis_data['analysis_method'] = 'text_parsing'
                return analysis_data
            
            return {}
            
        except Exception as e:
            logger.warning(f"Failed to parse component analysis: {e}")
            return {}
    
    def _create_optimized_prompt(
        self,
        components: List[Dict[str, Any]],
        project_info: Dict[str, str]
    ) -> str:
        """Create optimized prompt for complete schematic generation."""
        logger.info("📝 Creating optimized LLM prompt")
        
        # Use expert prompt system with few-shot examples
        base_prompt = self.expert_prompt.create_complete_schematic_prompt(
            components,
            title=project_info.get('title', 'Generated Circuit'),
            company=project_info.get('company', 'PCB Agent'),
            revision=project_info.get('revision', '1.0')
        )
        
        # Enhance with few-shot examples
        if self.examples:
            enhanced_prompt = self.examples.create_improved_prompt_with_examples(
                base_prompt,
                'complete_schematic',
                components
            )
            return enhanced_prompt
        
        return base_prompt
    
    def _call_llm_for_generation(
        self,
        prompt: str,
        temperature: float,
        max_tokens: int
    ) -> Tuple[str, float]:
        """Call LLM for schematic generation."""
        logger.info(f"🤖 Calling {self.model} for generation")
        
        start_time = time.time()
        
        try:
            # Optimize prompt for the specific model
            optimized_prompt = self.ollama_client.optimize_prompt_for_model(prompt)
            
            # Generate response
            response = self.ollama_client.generate_response(
                optimized_prompt,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            generation_time = time.time() - start_time
            
            logger.info(f"✅ LLM generation completed in {generation_time:.2f}s")
            logger.info(f"📊 Response length: {len(response):,} characters")
            
            return response, generation_time
            
        except Exception as e:
            logger.error(f"❌ LLM generation failed: {e}")
            raise
    
    def _convert_with_fallback(
        self,
        components: List[Dict[str, Any]],
        project_info: Dict[str, str]
    ) -> Tuple[str, str, List[str]]:
        """Convert using traditional fallback methods."""
        logger.info("📚 Using fallback conversion")
        
        warnings = []
        
        try:
            # Ensure components have required mappings
            for comp in components:
                if not comp.get('lib_name') or not comp.get('symbol_name'):
                    lib_name, symbol_name, graphics_type = self.component_mapper.map_component_to_symbol(comp)
                    comp['lib_name'] = lib_name
                    comp['symbol_name'] = symbol_name
                    comp['graphics_type'] = graphics_type
            
            # Generate using complete symbol library
            lib_symbols_section = self.fallback_generator.generate_complete_lib_symbols(components)
            
            # Generate component placements
            placements = self._generate_component_placements(components)
            
            # Assemble complete schematic
            schematic_content = self._assemble_fallback_schematic(
                lib_symbols_section,
                placements,
                components,
                project_info
            )
            
            # Generate library table
            lib_table_content = self._generate_lib_table_from_components(components)
            
            return schematic_content, lib_table_content, warnings
            
        except Exception as e:
            logger.error(f"❌ Fallback conversion failed: {e}")
            raise
    
    def _emergency_fallback(
        self,
        components: List[Dict[str, Any]],
        project_info: Dict[str, str]
    ) -> Tuple[str, str, List[str]]:
        """Emergency fallback with minimal functionality."""
        logger.warning("🚨 Using emergency fallback")
        
        warnings = ["Emergency fallback used - limited functionality"]
        
        # Create minimal schematic
        schematic_uuid = "emergency-" + str(int(time.time()))
        
        schematic_content = f'''(kicad_sch (version 20230121) (generator "PCB Agent Emergency Generator")

  (uuid "{schematic_uuid}")

  (paper "A4")

  (title_block
    (title "{project_info.get('title', 'Emergency Circuit')}")
    (date "{self._get_current_date()}")
    (rev "{project_info.get('revision', '1.0')}")
    (company "{project_info.get('company', 'PCB Agent')}")
    (comment 1 "Emergency generation")
  )

  (lib_symbols
    (symbol "Device:R" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "R" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (symbol "R_0_1"
        (rectangle (start -2.54 1.27) (end 2.54 -1.27)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
    )
  )

  (sheet_instances
    (path "/" (page "1"))
  )

  (symbol_instances
  )
)'''
        
        lib_table_content = '''(sym_lib_table
  (version 7)
  (lib (name "Device") (type "KiCad") (uri "${KICAD7_SYMBOL_DIR}/Device.kicad_sym") (options "") (descr "A KiCad symbol library"))
)'''
        
        return schematic_content, lib_table_content, warnings
    
    def _generate_component_placements(self, components: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate component placements with grid layout."""
        placements = []
        x_start, y_start = 70, 65
        x_spacing, y_spacing = 30, 25
        
        for i, comp in enumerate(components):
            x = x_start + (i % 4) * x_spacing
            y = y_start + (i // 4) * y_spacing
            
            placements.append({
                'reference': comp['reference'],
                'lib_id': f"{comp.get('lib_name', 'Device')}:{comp.get('symbol_name', 'Generic')}",
                'x': x,
                'y': y,
                'rotation': 0,
                'uuid': f"comp-{i:04d}-{int(time.time() * 1000) % 10000:04d}",
                'value': comp.get('value', ''),
                'footprint': comp.get('footprint', ''),
                'datasheet': '~'
            })
        
        return placements
    
    def _assemble_fallback_schematic(
        self,
        lib_symbols_section: str,
        placements: List[Dict[str, Any]],
        components: List[Dict[str, Any]],
        project_info: Dict[str, str]
    ) -> str:
        """Assemble complete schematic from components."""
        schematic_uuid = f"fallback-{int(time.time())}"
        
        sections = [
            f'(kicad_sch (version 20230121) (generator "PCB Agent Fallback Generator")',
            '',
            f'  (uuid "{schematic_uuid}")',
            '',
            '  (paper "A4")',
            '',
            '  (title_block',
            f'    (title "{project_info.get("title", "Fallback Circuit")}")',
            f'    (date "{self._get_current_date()}")',
            f'    (rev "{project_info.get("revision", "1.0")}")',
            f'    (company "{project_info.get("company", "PCB Agent")}")',
            '    (comment 1 "Generated with fallback system")',
            '  )',
            '',
            f'  {lib_symbols_section}',
            ''
        ]
        
        # Add component instances
        for placement in placements:
            component_section = f'''  (symbol (lib_id "{placement['lib_id']}") (at {placement['x']} {placement['y']} {placement['rotation']}) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "{placement['uuid']}")
    (property "Reference" "{placement['reference']}" (at {placement['x'] + 2.54} {placement['y'] - 0.635} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "{placement['value']}" (at {placement['x'] + 2.54} {placement['y'] + 1.905} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "{placement['footprint']}" (at {placement['x']} {placement['y']} 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "{placement['datasheet']}" (at {placement['x']} {placement['y']} 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "{placement['uuid']}-pin1"))
    (pin "2" (uuid "{placement['uuid']}-pin2"))
  )'''
            sections.append(component_section)
            sections.append('')
        
        # Add sheet and symbol instances
        sections.extend([
            '  (sheet_instances',
            '    (path "/" (page "1"))',
            '  )',
            '',
            '  (symbol_instances'
        ])
        
        for placement in placements:
            sections.append(f'    (path "/{placement["uuid"]}" (reference "{placement["reference"]}") (unit 1))')
        
        sections.extend([
            '  )',
            ')'
        ])
        
        return '\n'.join(sections)
    
    def _generate_lib_table_from_components(self, components: List[Dict[str, Any]]) -> str:
        """Generate symbol library table from components."""
        libraries = set()
        for comp in components:
            lib_name = comp.get('lib_name', 'Device')
            libraries.add(lib_name)
        
        table_sections = [
            '(sym_lib_table',
            '  (version 7)'
        ]
        
        for lib_name in sorted(libraries):
            table_sections.append(f'  (lib (name "{lib_name}") (type "KiCad") (uri "${{KICAD7_SYMBOL_DIR}}/{lib_name}.kicad_sym") (options "") (descr "A KiCad symbol library"))')
        
        table_sections.append(')')
        
        return '\n'.join(table_sections)
    
    def _is_llm_available(self) -> bool:
        """Check if LLM is available for generation."""
        return (
            self.ollama_client is not None and 
            self.ollama_client.is_available()
        )
    
    def _get_current_date(self) -> str:
        """Get current date in YYYY-MM-DD format."""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d")
    
    def _update_average_time(self, new_time: float):
        """Update average generation time statistics."""
        current_avg = self.conversion_stats['average_generation_time']
        total_conversions = self.conversion_stats['total_conversions']
        
        if total_conversions == 1:
            self.conversion_stats['average_generation_time'] = new_time
        else:
            # Update running average
            self.conversion_stats['average_generation_time'] = (
                (current_avg * (total_conversions - 1) + new_time) / total_conversions
            )
    
    def get_conversion_stats(self) -> Dict[str, Any]:
        """Get conversion statistics."""
        stats = self.conversion_stats.copy()
        stats['llm_success_rate'] = (
            stats['llm_successful'] / max(stats['total_conversions'], 1) * 100
        )
        stats['llm_available'] = self._is_llm_available()
        stats['model_name'] = self.model
        
        return stats
    
    def get_supported_components(self) -> Dict[str, List[str]]:
        """Get list of supported component types and patterns."""
        return {
            'resistors': ['R1', 'R2', 'R_PULL', 'RES1'],
            'capacitors': ['C1', 'C2', 'CAP1', 'C_DEC'],
            'diodes': ['D1', 'D2', 'DIODE1'],
            'leds': ['LED1', 'LED2', 'D_LED1'],
            'inductors': ['L1', 'L2', 'IND1'],
            'connectors': ['J1', 'J2', 'CONN1', 'P1'],
            'ics': ['U1', 'U2', 'IC1', 'MCU1'],
            'transistors': ['Q1', 'Q2', 'T1', 'TRANS1'],
            'batteries': ['BT1', 'BT2', 'BAT1'],
            'switches': ['SW1', 'SW2', 'S1'],
            'crystals': ['Y1', 'Y2', 'XTAL1']
        }


if __name__ == "__main__":
    # Test the BOM to LLM converter
    converter = BOMToLLMConverter()
    
    # Test components matching the description
    test_bom = [
        {
            'reference': 'BT1',
            'value': '3.3V',
            'description': 'Battery 3.3V lithium',
            'footprint': 'Battery:BatteryHolder_Keystone_1060',
            'manufacturer': 'Keystone',
            'part_number': '1060'
        },
        {
            'reference': 'R1',
            'value': '1K',
            'description': 'Resistor 1K ohm 1%',
            'footprint': 'Resistor_SMD:R_0805_2012Metric',
            'manufacturer': 'Yageo',
            'part_number': 'RC0805FR-071KL'
        },
        {
            'reference': 'D1',
            'value': 'Red LED',
            'description': 'LED red 5mm 20mA',
            'footprint': 'LED_THT:LED_D5.0mm',
            'manufacturer': 'Kingbright',
            'part_number': 'WP7113ID'
        }
    ]
    
    project_info = {
        'title': 'Simple LED Circuit',
        'company': 'PCB Agent Test',
        'revision': '1.0'
    }
    
    print("🧪 Testing Advanced BOM to LLM Converter (gpt-oss:120b)")
    print("=" * 50)
    print(f"Test components: {len(test_bom)}")
    for comp in test_bom:
        print(f"  • {comp['reference']}: {comp['value']}")
    
    try:
        # Test conversion
        schematic, lib_table, warnings, metadata = converter.convert_bom_to_schematic(
            test_bom,
            project_info,
            use_llm=True
        )
        
        print(f"\n✅ Conversion successful!")
        print(f"Method: {metadata.get('conversion_method')}")
        print(f"Time: {metadata.get('generation_time', 0):.2f}s")
        print(f"Schematic: {len(schematic):,} chars")
        print(f"Lib table: {len(lib_table):,} chars")
        print(f"Warnings: {len(warnings)}")
        
        # Show statistics
        stats = converter.get_conversion_stats()
        print(f"\nStatistics:")
        print(f"  Total conversions: {stats['total_conversions']}")
        print(f"  LLM success rate: {stats['llm_success_rate']:.1f}%")
        print(f"  Average time: {stats['average_generation_time']:.2f}s")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
    
    print("\n✅ Advanced BOM to LLM converter ready with gpt-oss:120b optimization")