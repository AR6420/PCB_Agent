"""
LLM-powered S-expression generator using gpt-oss:120b model.
Generates KiCad schematic files with proper circuit graphics using advanced AI assistance.
Optimized for the high-performance gpt-oss:120b model (120 billion parameters).
"""

import logging
import uuid
import time
from typing import List, Dict, Any, Tuple, Optional, Callable
from pathlib import Path
import sys
import json
from datetime import datetime, timedelta

# Add parent directories to path for imports
parent_path = Path(__file__).parent.parent
sys.path.insert(0, str(parent_path))

try:
    from services.ollama_client import OllamaClient
    from llm.kicad_expert_prompts import KiCadExpertPrompts
    from utils.complete_symbol_library import CompleteSymbolLibraryGenerator
    from mapping.component_to_symbol_complete import ComponentToSymbolMapper
except ImportError as e:
    logging.warning(f"Import error in LLM generator: {e}")
    # Fallback imports will be handled in class initialization

logger = logging.getLogger(__name__)

class LLMSExpressionGenerator:
    """
    LLM-powered S-expression generator using gpt-oss:120b for intelligent KiCad schematic generation.
    Includes extended timeout support and progress tracking for slow model generation.
    """
    
    def __init__(self, 
                 timeout: int = 300,  # 5 minutes default timeout
                 progress_callback: Optional[Callable[[str, float], None]] = None):
        """
        Initialize the LLM-powered generator with extended timeout support.
        
        Args:
            timeout: Generation timeout in seconds (default 5 minutes)
            progress_callback: Optional callback for progress updates (message, progress_percent)
        """
        self.ollama_client = None
        self.expert_prompts = None
        self.symbol_library = None
        self.component_mapper = None
        self.warnings = []
        self.model_name = "gpt-oss:120b"
        self.timeout = timeout
        self.progress_callback = progress_callback
        
        # Generation statistics
        self.stats = {
            'total_generations': 0,
            'successful_generations': 0,
            'timeout_failures': 0,
            'error_failures': 0,
            'average_generation_time': 0.0,
            'last_generation_time': 0.0
        }
        
        # Initialize components
        self._initialize_components()
    
    def _initialize_components(self):
        """Initialize all required components with error handling."""
        try:
            # Initialize Ollama client with extended timeout
            from services.ollama_client import OllamaClient
            self.ollama_client = OllamaClient(model=self.model_name, timeout=self.timeout)
            logger.info(f"✅ Ollama client initialized with {self.timeout}s timeout")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize Ollama client: {e}")
            self.warnings.append(f"Ollama client unavailable: {str(e)}")
        
        try:
            # Initialize expert prompts
            from llm.kicad_expert_prompts import KiCadExpertPrompts
            self.expert_prompts = KiCadExpertPrompts()
            logger.info("✅ Expert prompts initialized")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize expert prompts: {e}")
            self.warnings.append(f"Expert prompts unavailable: {str(e)}")
        
        try:
            # Initialize symbol library and mapper as fallbacks
            from utils.complete_symbol_library import CompleteSymbolLibraryGenerator
            from mapping.component_to_symbol_complete import ComponentToSymbolMapper
            self.symbol_library = CompleteSymbolLibraryGenerator()
            self.component_mapper = ComponentToSymbolMapper()
            logger.info("✅ Fallback generators initialized")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize fallback generators: {e}")
            self.warnings.append(f"Fallback generators unavailable: {str(e)}")
    
    def _update_progress(self, message: str, progress: float):
        """Update progress if callback is provided."""
        if self.progress_callback:
            try:
                self.progress_callback(message, progress)
            except Exception as e:
                logger.warning(f"Progress callback error: {e}")
    
    def _component_to_dict(self, comp) -> Dict[str, Any]:
        """Convert component to dictionary, handling both dict and Pydantic models."""
        if isinstance(comp, dict):
            return comp
        elif hasattr(comp, 'dict'):
            # Pydantic model
            return comp.dict()
        elif hasattr(comp, '__dict__'):
            # Regular object
            return comp.__dict__
        else:
            # Try to convert to dict manually
            return {
                'reference': getattr(comp, 'reference', 'Unknown'),
                'value': getattr(comp, 'value', ''),
                'footprint': getattr(comp, 'footprint', ''),
                'description': getattr(comp, 'description', ''),
                'manufacturer': getattr(comp, 'manufacturer', ''),
                'part_number': getattr(comp, 'part_number', ''),
                'datasheet': getattr(comp, 'datasheet', ''),
                'quantity': getattr(comp, 'quantity', 1)
            }
    
    def _get_component_reference(self, comp) -> str:
        """Get component reference, handling both dict and Pydantic models."""
        if isinstance(comp, dict):
            return comp.get('reference', 'Unknown')
        else:
            return getattr(comp, 'reference', 'Unknown')
    
    def generate_schematic_with_llm(
        self, 
        components: List[Dict[str, Any]], 
        title: str = "LLM Generated Schematic",
        company: str = "PCB Agent",
        revision: str = "1.0",
        use_llm: bool = True
    ) -> Tuple[str, str, List[str]]:
        """
        Generate complete KiCad schematic using LLM assistance with extended timeout support.
        
        Args:
            components: List of component dictionaries with reference, value, etc.
            title: Schematic title
            company: Company name
            revision: Revision string
            use_llm: Whether to use LLM or fallback to traditional generation
            
        Returns:
            Tuple of (schematic_content, lib_table_content, warnings)
        """
        start_time = time.time()
        self.stats['total_generations'] += 1
        
        logger.info(f"🤖 Generating LLM-powered schematic for {len(components)} components")
        self._update_progress("🤖 Starting LLM-powered schematic generation...", 0.0)
        
        # Copy warnings from initialization
        all_warnings = self.warnings.copy()
        
        try:
            # Decide generation method
            if use_llm and self._can_use_llm():
                self._update_progress(f"🤖 Using AI assistance with {self.model_name} (up to {self.timeout//60} minutes)...", 0.1)
                try:
                    result = self._generate_with_llm_assistance_timeout(components, title, company, revision)
                    
                    # Record successful generation
                    generation_time = time.time() - start_time
                    self.stats['successful_generations'] += 1
                    self.stats['last_generation_time'] = generation_time
                    self.stats['average_generation_time'] = (
                        (self.stats['average_generation_time'] * (self.stats['successful_generations'] - 1) + generation_time) 
                        / self.stats['successful_generations']
                    )
                    
                    self._update_progress("✅ LLM schematic generation completed successfully!", 1.0)
                    return result
                    
                except Exception as e:
                    logger.error(f"❌ LLM generation failed: {e}")
                    
                    # Check if it was a timeout
                    if time.time() - start_time >= self.timeout:
                        self.stats['timeout_failures'] += 1
                        all_warnings.append(f"LLM generation timed out after {self.timeout} seconds, using fallback")
                    else:
                        self.stats['error_failures'] += 1
                        all_warnings.append(f"LLM generation failed, using fallback: {str(e)}")
                    
                    self._update_progress("⚠️ AI generation failed, using traditional fallback...", 0.8)
                    return self._generate_with_fallback(components, title, company, revision, all_warnings)
            else:
                logger.info("📚 Using fallback generation (LLM not available)")
                self._update_progress("📚 Using traditional generation (LLM not available)...", 0.1)
                return self._generate_with_fallback(components, title, company, revision, all_warnings)
                
        except Exception as e:
            generation_time = time.time() - start_time
            self.stats['error_failures'] += 1
            
            error_msg = f"Schematic generation failed: {str(e)}"
            logger.error(error_msg)
            all_warnings.append(error_msg)
            
            # Return minimal schematic as ultimate fallback
            return self._create_minimal_schematic(components, title, company, revision), "", all_warnings
    
    def _can_use_llm(self) -> bool:
        """Check if LLM components are available."""
        return (
            self.ollama_client is not None and 
            self.expert_prompts is not None and
            self.ollama_client.is_available()
        )
    
    def _generate_with_llm_assistance_timeout(
        self, 
        components: List[Dict[str, Any]], 
        title: str, 
        company: str, 
        revision: str
    ) -> Tuple[str, str, List[str]]:
        """
        Generate schematic with LLM assistance for intelligent symbol selection and placement with timeout handling.
        """
        logger.info("🤖 Using LLM-assisted generation with extended timeout")
        warnings = []
        
        # Step 1: Use LLM for component analysis and symbol mapping
        self._update_progress("🔍 Analyzing components with AI...", 0.2)
        enhanced_components = self._enhance_components_with_llm_timeout(components)
        
        # Step 2: Generate lib_symbols section with LLM guidance
        self._update_progress("📚 Generating symbol library with AI...", 0.4)
        lib_symbols_section = self._generate_lib_symbols_with_llm_timeout(enhanced_components)
        
        # Step 3: Generate component placement with LLM optimization
        self._update_progress("📍 Optimizing component placement with AI...", 0.6)
        component_placements = self._generate_placements_with_llm_timeout(enhanced_components)
        
        # Step 4: Assemble complete schematic
        self._update_progress("🔧 Assembling final schematic...", 0.8)
        schematic_content = self._assemble_schematic(
            lib_symbols_section, 
            component_placements, 
            enhanced_components,
            title, 
            company, 
            revision
        )
        
        # Step 5: Generate symbol library table
        self._update_progress("📋 Generating library table...", 0.9)
        lib_table_content = self._generate_lib_table(enhanced_components)
        
        logger.info(f"✅ LLM-assisted schematic generated: {len(schematic_content)} characters")
        return schematic_content, lib_table_content, warnings
    
    def _enhance_components_with_llm_timeout(self, components: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Use LLM to enhance component analysis and symbol mapping."""
        logger.info("🎯 Enhancing components with LLM analysis")
        
        enhanced_components = []
        
        for comp in components:
            try:
                # Convert component to dict if it's a Pydantic model
                comp_dict = self._component_to_dict(comp)
                
                # Create LLM prompt for component analysis
                analysis_prompt = self.expert_prompts.create_component_analysis_prompt(comp_dict)
                
                # Get LLM analysis (remove timeout parameter as it's not supported)
                llm_response = self.ollama_client.generate_response(
                    analysis_prompt, 
                    temperature=0.3, 
                    max_tokens=500
                )
                analysis_result = self._parse_component_analysis(llm_response)
                
                # Enhance component with LLM insights
                enhanced_comp = comp_dict.copy()
                enhanced_comp.update(analysis_result)
                
                # Ensure required fields
                if 'lib_name' not in enhanced_comp or 'symbol_name' not in enhanced_comp:
                    # Fallback to traditional mapping
                    lib_name, symbol_name, graphics_type = self.component_mapper.map_component_to_symbol(comp_dict)
                    enhanced_comp['lib_name'] = lib_name
                    enhanced_comp['symbol_name'] = symbol_name
                    enhanced_comp['graphics_type'] = graphics_type
                
                enhanced_components.append(enhanced_comp)
                logger.debug(f"📊 Enhanced {comp_dict.get('reference', 'Unknown')}: {enhanced_comp.get('lib_name')}:{enhanced_comp.get('symbol_name')}")
                
            except Exception as e:
                comp_ref = self._get_component_reference(comp)
                logger.warning(f"⚠️ LLM enhancement failed for {comp_ref}: {e}")
                
                # Fallback to traditional mapping
                comp_dict = self._component_to_dict(comp)
                lib_name, symbol_name, graphics_type = self.component_mapper.map_component_to_symbol(comp_dict)
                enhanced_comp = comp_dict.copy()
                enhanced_comp.update({
                    'lib_name': lib_name,
                    'symbol_name': symbol_name,
                    'graphics_type': graphics_type
                })
                enhanced_components.append(enhanced_comp)
        
        return enhanced_components
    
    def _generate_lib_symbols_with_llm_timeout(self, components: List[Dict[str, Any]]) -> str:
        """Generate lib_symbols section with LLM guidance for optimal graphics."""
        logger.info("📚 Generating lib_symbols with LLM guidance")
        
        try:
            # Create prompt for lib_symbols generation
            symbols_prompt = self.expert_prompts.create_lib_symbols_prompt(components)
            
            # Get LLM guidance (remove timeout parameter)
            llm_response = self.ollama_client.generate_response(
                symbols_prompt,
                temperature=0.2,
                max_tokens=4000
            )
            
            # Parse LLM response for symbol definitions
            llm_symbols = self._parse_lib_symbols_response(llm_response)
            
            if llm_symbols:
                logger.info("✅ Using LLM-generated lib_symbols")
                return llm_symbols
            else:
                raise ValueError("LLM did not provide valid lib_symbols")
                
        except Exception as e:
            logger.warning(f"⚠️ LLM lib_symbols generation failed: {e}")
            # Fallback to traditional generation
            return self.symbol_library.generate_complete_lib_symbols(components)
    
    def _generate_placements_with_llm_timeout(self, components: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate component placements with LLM optimization."""
        logger.info("📍 Generating component placements with LLM optimization")
        
        try:
            # Create prompt for placement optimization
            placement_prompt = self.expert_prompts.create_placement_prompt(components)
            
            # Get LLM guidance (remove timeout parameter)
            llm_response = self.ollama_client.generate_response(
                placement_prompt,
                temperature=0.4,
                max_tokens=2000
            )
            
            # Parse placement suggestions
            placement_data = self._parse_placement_response(llm_response)
            
            if placement_data:
                return placement_data
            else:
                raise ValueError("LLM did not provide valid placement data")
                
        except Exception as e:
            logger.warning(f"⚠️ LLM placement optimization failed: {e}")
            # Fallback to grid-based placement
            return self._generate_grid_placements(components)
    
    def _parse_component_analysis(self, llm_response: str) -> Dict[str, Any]:
        """Parse LLM response for component analysis."""
        try:
            # Try to parse JSON response
            if '{' in llm_response and '}' in llm_response:
                start_idx = llm_response.find('{')
                end_idx = llm_response.rfind('}') + 1
                json_str = llm_response[start_idx:end_idx]
                return json.loads(json_str)
            
            # Fallback: parse structured text
            analysis = {}
            lines = llm_response.strip().split('\n')
            for line in lines:
                if ':' in line:
                    key, value = line.split(':', 1)
                    analysis[key.strip().lower().replace(' ', '_')] = value.strip()
            
            return analysis
            
        except Exception as e:
            logger.warning(f"Failed to parse component analysis: {e}")
            return {}
    
    def _parse_lib_symbols_response(self, llm_response: str) -> Optional[str]:
        """Parse LLM response for lib_symbols section."""
        try:
            # Look for lib_symbols section in response
            if '(lib_symbols' in llm_response:
                start_idx = llm_response.find('(lib_symbols')
                
                # Find matching closing parenthesis
                depth = 0
                for i, char in enumerate(llm_response[start_idx:], start_idx):
                    if char == '(':
                        depth += 1
                    elif char == ')':
                        depth -= 1
                        if depth == 0:
                            return llm_response[start_idx:i+1]
            
            return None
            
        except Exception as e:
            logger.warning(f"Failed to parse lib_symbols response: {e}")
            return None
    
    def _parse_placement_response(self, llm_response: str) -> Optional[List[Dict[str, Any]]]:
        """Parse LLM response for component placement data."""
        try:
            placements = []
            
            # Try JSON parsing first
            if '[' in llm_response and ']' in llm_response:
                start_idx = llm_response.find('[')
                end_idx = llm_response.rfind(']') + 1
                json_str = llm_response[start_idx:end_idx]
                placements = json.loads(json_str)
                return placements
            
            # Fallback: parse structured text for coordinates
            lines = llm_response.strip().split('\n')
            for line in lines:
                if any(ref in line for ref in ['R1', 'R2', 'D1', 'C1', 'BT1', 'J1']):
                    # Extract placement data from text
                    placement = self._extract_placement_from_text(line)
                    if placement:
                        placements.append(placement)
            
            return placements if placements else None
            
        except Exception as e:
            logger.warning(f"Failed to parse placement response: {e}")
            return None
    
    def _extract_placement_from_text(self, line: str) -> Optional[Dict[str, Any]]:
        """Extract placement coordinates from text line."""
        try:
            import re
            
            # Look for patterns like "R1 at (70, 65)" or "R1: x=70, y=65"
            coord_patterns = [
                r'(\w+)\s+at\s*\((\d+),\s*(\d+)\)',
                r'(\w+):\s*x=(\d+),\s*y=(\d+)',
                r'(\w+)\s+(\d+)\s+(\d+)'
            ]
            
            for pattern in coord_patterns:
                match = re.search(pattern, line)
                if match:
                    ref, x, y = match.groups()
                    return {
                        'reference': ref,
                        'x': int(x),
                        'y': int(y),
                        'rotation': 0,
                        'uuid': str(uuid.uuid4())
                    }
            
            return None
            
        except Exception as e:
            logger.warning(f"Failed to extract placement from text: {e}")
            return None
    
    def _generate_grid_placements(self, components: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate grid-based component placements as fallback."""
        placements = []
        x_start, y_start = 70, 65
        x_spacing, y_spacing = 30, 25
        
        for i, comp in enumerate(components):
            x = x_start + (i % 3) * x_spacing
            y = y_start + (i // 3) * y_spacing
            
            placements.append({
                'reference': comp['reference'],
                'lib_id': f"{comp.get('lib_name', 'Device')}:{comp.get('symbol_name', 'Generic')}",
                'x': x,
                'y': y,
                'rotation': 0,
                'uuid': str(uuid.uuid4()),
                'value': comp.get('value', ''),
                'footprint': comp.get('footprint', ''),
                'datasheet': '~'
            })
        
        return placements
    
    def _assemble_schematic(
        self, 
        lib_symbols_section: str, 
        component_placements: List[Dict[str, Any]], 
        components: List[Dict[str, Any]],
        title: str, 
        company: str, 
        revision: str
    ) -> str:
        """Assemble the complete schematic file."""
        
        # Generate UUID for schematic
        schematic_uuid = str(uuid.uuid4())
        
        # Build schematic sections
        sections = [
            f'(kicad_sch (version 20230121) (generator "PCB Agent LLM S-Expression Generator")',
            '',
            f'  (uuid "{schematic_uuid}")',
            '',
            '  (paper "A4")',
            '',
            '  (title_block',
            f'    (title "{title}")',
            f'    (date "{self._get_current_date()}")',
            f'    (rev "{revision}")',
            f'    (company "{company}")',
            '    (comment 1 "Generated with gpt-oss:120b AI assistance")',
            '    (comment 2 "PCB Agent - AI-powered PCB routing with 120B model")',
            '  )',
            '',
            f'  {lib_symbols_section}',
            ''
        ]
        
        # Add component instances
        for placement in component_placements:
            component_section = self._generate_component_instance(placement)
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
        
        # Add symbol instance references
        for placement in component_placements:
            sections.append(f'    (path "/{placement["uuid"]}" (reference "{placement["reference"]}") (unit 1))')
        
        sections.extend([
            '  )',
            ')'
        ])
        
        return '\n'.join(sections)
    
    def _generate_component_instance(self, placement: Dict[str, Any]) -> str:
        """Generate component instance section."""
        return f'''  (symbol (lib_id "{placement['lib_id']}") (at {placement['x']} {placement['y']} {placement['rotation']}) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "{placement['uuid']}")
    (property "Reference" "{placement['reference']}" (at {placement['x'] + 2.54} {placement['y'] - 0.635} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "{placement['value']}" (at {placement['x'] + 2.54} {placement['y'] + 1.905} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "{placement.get('footprint', '')}" (at {placement['x']} {placement['y']} 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "{placement.get('datasheet', '~')}" (at {placement['x']} {placement['y']} 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "{str(uuid.uuid4())}"))
    (pin "2" (uuid "{str(uuid.uuid4())}"))
  )'''
    
    def _generate_lib_table(self, components: List[Dict[str, Any]]) -> str:
        """Generate symbol library table."""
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
    
    def _get_current_date(self) -> str:
        """Get current date in YYYY-MM-DD format."""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d")
    
    def _generate_with_fallback(
        self, 
        components: List[Dict[str, Any]], 
        title: str, 
        company: str, 
        revision: str, 
        warnings: List[str]
    ) -> Tuple[str, str, List[str]]:
        """Generate schematic using traditional methods as fallback."""
        logger.info("📚 Using traditional fallback generation")
        
        if not self.symbol_library or not self.component_mapper:
            # Ultimate fallback - create minimal functionality
            warnings.append("No generators available, creating minimal schematic")
            return self._create_minimal_schematic(components, title, company, revision), "", warnings
        
        # Map components to symbols - convert each component to dict first
        dict_components = []
        for comp in components:
            comp_dict = self._component_to_dict(comp)
            lib_name, symbol_name, graphics_type = self.component_mapper.map_component_to_symbol(comp_dict)
            comp_dict['lib_name'] = lib_name
            comp_dict['symbol_name'] = symbol_name
            comp_dict['graphics_type'] = graphics_type
            dict_components.append(comp_dict)
        
        # Generate using traditional methods with dict components
        lib_symbols_section = self.symbol_library.generate_complete_lib_symbols(dict_components)
        placements = self._generate_grid_placements(dict_components)
        schematic_content = self._assemble_schematic(lib_symbols_section, placements, dict_components, title, company, revision)
        lib_table_content = self._generate_lib_table(dict_components)
        
        return schematic_content, lib_table_content, warnings
    
    def _create_minimal_schematic(
        self, 
        components: List[Dict[str, Any]], 
        title: str, 
        company: str, 
        revision: str
    ) -> str:
        """Create minimal schematic when all generators fail."""
        return f'''(kicad_sch (version 20230121) (generator "PCB Agent Minimal Generator")

  (uuid "{str(uuid.uuid4())}")

  (paper "A4")

  (title_block
    (title "{title}")
    (date "{self._get_current_date()}")
    (rev "{revision}")
    (company "{company}")
    (comment 1 "Minimal fallback schematic")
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

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the LLM model being used."""
        info = {
            'model_name': self.model_name,
            'timeout_seconds': self.timeout,
            'ollama_available': self.ollama_client is not None,
            'ollama_connected': False,
            'expert_prompts_available': self.expert_prompts is not None,
            'fallback_available': self.symbol_library is not None,
            'statistics': self.get_statistics()
        }
        
        if self.ollama_client:
            info['ollama_connected'] = self.ollama_client.is_available()
        
        return info
    
    def generate_sexpression(
        self,
        components: List[Dict[str, Any]],
        project_info: Dict[str, Any],
        temperature: float = 0.3,
        max_tokens: int = 4000
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Generate S-expression - API compatibility method.
        
        This method provides the interface expected by the API route.
        
        Args:
            components: List of component dictionaries
            project_info: Project information including title, company, etc.
            temperature: LLM temperature setting
            max_tokens: Maximum tokens for LLM response
            
        Returns:
            Tuple of (success, schematic_content, metadata)
        """
        try:
            # Extract project information
            title = project_info.get('title', 'Generated Schematic')
            company = project_info.get('company', 'PCB Agent')
            revision = project_info.get('revision', '1.0')
            use_llm = project_info.get('use_llm', True)
            
            logger.info(f"🎯 API generate_sexpression called for {len(components)} components")
            
            # Update LLM settings temporarily
            old_timeout = self.timeout
            if 'timeout' in project_info:
                self.timeout = int(project_info['timeout'])
            
            try:
                # Call the main generation method
                schematic_content, lib_table_content, warnings = self.generate_schematic_with_llm(
                    components=components,
                    title=title,
                    company=company,
                    revision=revision,
                    use_llm=use_llm
                )
                
                # Prepare metadata response
                metadata = {
                    'success': True,
                    'generation_method': 'llm_assisted' if use_llm and self._can_use_llm() else 'traditional',
                    'components_processed': len(components),
                    'schematic_size': len(schematic_content),
                    'lib_table_size': len(lib_table_content),
                    'warnings': warnings,
                    'model_info': self.get_model_info(),
                    'statistics': self.get_statistics(),
                    'temperature': temperature,
                    'max_tokens': max_tokens,
                    'lib_table_content': lib_table_content
                }
                
                logger.info(f"✅ API generation successful: {len(schematic_content)} chars")
                return True, schematic_content, metadata
                
            finally:
                # Restore original timeout
                self.timeout = old_timeout
                
        except Exception as e:
            logger.error(f"❌ API generate_sexpression failed: {e}")
            
            # Return failure with error details
            metadata = {
                'success': False,
                'error': str(e),
                'error_type': type(e).__name__,
                'generation_method': 'failed',
                'components_processed': 0,
                'schematic_size': 0,
                'warnings': [f"Generation failed: {str(e)}"],
                'model_info': self.get_model_info(),
                'statistics': self.get_statistics()
            }
            
            return False, str(e), metadata

    def get_statistics(self) -> Dict[str, Any]:
        """Get generation statistics."""
        success_rate = (
            (self.stats['successful_generations'] / self.stats['total_generations'] * 100)
            if self.stats['total_generations'] > 0 else 0
        )
        
        timeout_rate = (
            (self.stats['timeout_failures'] / self.stats['total_generations'] * 100)
            if self.stats['total_generations'] > 0 else 0
        )
        
        return {
            **self.stats,
            'success_rate_percent': round(success_rate, 2),
            'timeout_rate_percent': round(timeout_rate, 2),
            'model': self.model_name,
            'timeout_seconds': self.timeout
        }
    
    def reset_statistics(self):
        """Reset generation statistics."""
        self.stats = {
            'total_generations': 0,
            'successful_generations': 0,
            'timeout_failures': 0,
            'error_failures': 0,
            'average_generation_time': 0.0,
            'last_generation_time': 0.0
        }


if __name__ == "__main__":
    # Test the LLM generator
    generator = LLMSExpressionGenerator()
    
    test_components = [
        {
            'reference': 'R1',
            'value': '10K',
            'description': 'Resistor 10K ohm',
            'footprint': 'Resistor_SMD:R_0805_2012Metric'
        },
        {
            'reference': 'D1',
            'value': '1N4148',
            'description': 'Diode switching',
            'footprint': 'Diode_SMD:D_SOD-123'
        }
    ]
    
    # Test generation
    schematic, lib_table, warnings = generator.generate_schematic_with_llm(
        test_components,
        title="LLM Test Schematic",
        use_llm=True
    )
    
    print(f"Generated schematic: {len(schematic)} characters")
    print(f"Generated lib table: {len(lib_table)} characters")
    print(f"Warnings: {len(warnings)}")
    print(f"Model info: {generator.get_model_info()}")