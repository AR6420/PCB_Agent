"""
Schematic AI Enhancer Service

AI-powered service that takes user natural language instructions and existing S-expression 
schematic content, then uses LLM (gpt-oss:120b) to enhance and modify the schematic accordingly.
"""

import logging
import time
import uuid
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime

try:
    from .ollama_service import OllamaService
    from .label_based_sexp_generator import LabelBasedSExpressionGenerator
    from ..llm.ultimate_kicad_prompt import UltimateKiCadPrompt
except ImportError:
    from app.services.ollama_service import OllamaService
    from app.services.label_based_sexp_generator import LabelBasedSExpressionGenerator
    from app.llm.ultimate_kicad_prompt import UltimateKiCadPrompt

logger = logging.getLogger(__name__)


class SchematicAIEnhancer:
    """
    AI-powered schematic enhancement service using gpt-oss:120b.
    
    Takes user instructions and existing S-expression content, applies AI reasoning
    to modify the schematic according to user requirements.
    """
    
    def __init__(self):
        """Initialize the AI enhancer with required services."""
        self.ollama_service = None
        self.sexp_generator = LabelBasedSExpressionGenerator()
        self.kicad_prompt = UltimateKiCadPrompt()
        self.warnings = []
        
        # Initialize AI service
        try:
            self.ollama_service = OllamaService()
            logger.info("✅ SchematicAIEnhancer initialized with Ollama service")
        except Exception as e:
            logger.warning(f"⚠️ Could not initialize Ollama service: {e}")
            self.warnings.append(f"AI service unavailable: {str(e)}")
    
    def enhance_schematic_with_llm(
        self,
        user_instruction: str,
        components: List[Dict[str, Any]],
        session_id: str,
        base_schematic_content: Optional[str] = None
    ) -> Tuple[str, str, List[str], bool]:
        """
        Enhance schematic using AI based on user instruction.
        
        Args:
            user_instruction: Natural language instruction from user
            components: BOM component data  
            session_id: Active wizard session ID
            base_schematic_content: Existing S-expression content (optional)
            
        Returns:
            Tuple of (enhanced_schematic_content, ai_reasoning, warnings, enhancement_applied)
        """
        start_time = time.time()
        warnings = self.warnings.copy()
        
        try:
            logger.info(f"🎯 Starting AI enhancement for session {session_id}")
            logger.info(f"📝 User instruction: '{user_instruction[:100]}...'")
            
            # Step 1: Generate base schematic if not provided
            if not base_schematic_content:
                logger.info("🏗️ Generating base schematic from components...")
                base_schematic_content, base_warnings = self.sexp_generator.generate_schematic_with_labels(
                    components,
                    title=f"AI Enhanced Schematic - Session {session_id[:8]}",
                    company="PCB Agent AI",
                    revision="1.0-AI"
                )
                warnings.extend(base_warnings)
                logger.info(f"✅ Base schematic generated ({len(base_schematic_content)} chars)")
            
            # Step 2: Check AI availability
            if not self.ollama_service or not self._is_ai_available():
                logger.warning("⚠️ AI service unavailable, returning base schematic")
                return (
                    base_schematic_content,
                    "AI service unavailable - returned base schematic without enhancement",
                    warnings + ["AI enhancement skipped - service unavailable"],
                    False
                )
            
            # Step 3: Create enhancement prompt
            enhancement_prompt = self._create_enhancement_prompt(
                user_instruction,
                base_schematic_content,
                components
            )
            
            logger.info(f"🤖 Sending enhancement request to gpt-oss:120b...")
            
            # Step 4: Send to LLM for enhancement
            enhanced_content, ai_reasoning = self._process_with_llm(
                enhancement_prompt,
                user_instruction
            )
            
            # Step 5: Validate enhanced content
            if self._validate_enhanced_schematic(enhanced_content):
                processing_time = time.time() - start_time
                logger.info(f"✅ AI enhancement completed successfully in {processing_time:.2f}s")
                
                return (
                    enhanced_content,
                    ai_reasoning,
                    warnings,
                    True
                )
            else:
                logger.warning("⚠️ Enhanced content failed validation, returning base schematic")
                return (
                    base_schematic_content,
                    f"AI enhancement attempted but failed validation. Reason: {ai_reasoning}",
                    warnings + ["Enhanced schematic failed validation"],
                    False
                )
                
        except Exception as e:
            error_msg = f"AI enhancement failed: {str(e)}"
            logger.error(f"❌ {error_msg}")
            
            # Return base schematic on error
            if not base_schematic_content:
                base_schematic_content, base_warnings = self.sexp_generator.generate_schematic_with_labels(
                    components,
                    title="Fallback Schematic",
                    company="PCB Agent",
                    revision="1.0"
                )
                warnings.extend(base_warnings)
            
            return (
                base_schematic_content,
                error_msg,
                warnings + [error_msg],
                False
            )
    
    def _is_ai_available(self) -> bool:
        """Check if AI service is available and responsive."""
        try:
            if not self.ollama_service:
                return False
            
            # Quick availability check
            status = self.ollama_service.get_status()
            return status.get('service_available', False)
            
        except Exception as e:
            logger.warning(f"AI availability check failed: {e}")
            return False
    
    def _create_enhancement_prompt(
        self,
        user_instruction: str,
        base_schematic_content: str,
        components: List[Dict[str, Any]]
    ) -> str:
        """Create comprehensive prompt for LLM enhancement."""
        
        # Extract component info for context
        component_summary = []
        for comp in components[:10]:  # Limit to first 10 for prompt size
            ref = comp.get('reference', 'Unknown')
            comp_type = comp.get('detected_type', comp.get('type', 'unknown'))
            value = comp.get('value', '')
            component_summary.append(f"- {ref}: {comp_type} ({value})")
        
        component_context = "\n".join(component_summary)
        if len(components) > 10:
            component_context += f"\n... and {len(components) - 10} more components"
        
        prompt = f"""You are a KiCad schematic expert with deep knowledge of S-expression format and professional PCB design.

TASK: Enhance the provided KiCad schematic based on the user's natural language instruction.

USER INSTRUCTION: "{user_instruction}"

AVAILABLE COMPONENTS:
{component_context}

CURRENT SCHEMATIC S-EXPRESSION:
{base_schematic_content[:8000]}{"..." if len(base_schematic_content) > 8000 else ""}

REQUIREMENTS:
1. Analyze the user instruction and identify what changes are needed
2. Modify the S-expression to implement the requested changes
3. Ensure all connections are properly implemented using net labels
4. Maintain professional schematic layout and component positioning
5. Follow KiCad S-expression format exactly
6. Return the complete modified schematic

SPECIFIC INSTRUCTIONS:
- For "Connect X to Y": Create appropriate net labels linking the components
- For component placement: Adjust coordinates while maintaining readability
- For circuit patterns: Implement standard electrical engineering practices
- Preserve all existing components unless explicitly told to remove them
- Use meaningful net names (VCC, GND, LED_DRIVE_1, etc.)

RESPONSE FORMAT:
Return the complete enhanced S-expression schematic followed by a brief explanation of changes made.

ENHANCED SCHEMATIC:"""

        return prompt
    
    def _process_with_llm(
        self,
        prompt: str,
        user_instruction: str
    ) -> Tuple[str, str]:
        """Process prompt with LLM and extract enhanced content."""
        
        try:
            # Use gpt-oss:120b as primary model
            model_name = "gpt-oss:120b"
            
            response = self.ollama_service.generate_response(
                prompt=prompt,
                model=model_name,
                temperature=0.3,  # Low temperature for precision
                max_tokens=8000,  # Allow for large S-expression output
                timeout=120  # 2 minute timeout
            )
            
            if not response or 'response' not in response:
                raise ValueError("Empty or invalid LLM response")
            
            llm_output = response['response']
            
            # Extract S-expression content and reasoning
            enhanced_content, reasoning = self._parse_llm_response(llm_output)
            
            return enhanced_content, reasoning
            
        except Exception as e:
            logger.error(f"LLM processing failed: {e}")
            raise
    
    def _parse_llm_response(self, llm_output: str) -> Tuple[str, str]:
        """Parse LLM response to extract S-expression and reasoning."""
        
        # Look for S-expression markers
        sexp_start_markers = ["(kicad_sch", "(version", "ENHANCED SCHEMATIC:"]
        sexp_end_markers = [")", "\n\n", "EXPLANATION:", "CHANGES MADE:"]
        
        # Find the start of S-expression
        sexp_start = -1
        for marker in sexp_start_markers:
            pos = llm_output.find(marker)
            if pos != -1:
                if marker == "ENHANCED SCHEMATIC:":
                    sexp_start = pos + len(marker)
                else:
                    sexp_start = pos
                break
        
        if sexp_start == -1:
            # Fallback: assume entire response is S-expression
            sexp_start = 0
        
        # Extract potential S-expression content
        sexp_content = llm_output[sexp_start:].strip()
        
        # Look for reasoning/explanation after the S-expression
        reasoning_markers = ["EXPLANATION:", "CHANGES MADE:", "REASONING:", "MODIFICATIONS:"]
        reasoning = ""
        
        for marker in reasoning_markers:
            marker_pos = sexp_content.find(marker)
            if marker_pos != -1:
                reasoning = sexp_content[marker_pos + len(marker):].strip()
                sexp_content = sexp_content[:marker_pos].strip()
                break
        
        # If no reasoning found, extract from end if it looks like explanation
        if not reasoning:
            lines = sexp_content.split('\n')
            # Look for lines that don't look like S-expression
            reasoning_lines = []
            sexp_lines = []
            
            for line in reversed(lines):
                line = line.strip()
                if line and not line.startswith('(') and not line.startswith(')') and not line.endswith(')'):
                    reasoning_lines.insert(0, line)
                else:
                    sexp_lines = lines[:len(lines) - len(reasoning_lines)]
                    break
            
            if reasoning_lines:
                reasoning = ' '.join(reasoning_lines)
                sexp_content = '\n'.join(sexp_lines)
        
        # Default reasoning if none found
        if not reasoning:
            reasoning = f"Applied user instruction: '{user_instruction[:100]}...'"
        
        logger.info(f"📊 Extracted S-expression: {len(sexp_content)} chars")
        logger.info(f"🧠 AI reasoning: {reasoning[:200]}...")
        
        return sexp_content.strip(), reasoning.strip()
    
    def _validate_enhanced_schematic(self, content: str) -> bool:
        """Validate that enhanced content is valid KiCad S-expression."""
        
        try:
            # Basic S-expression structure checks
            if not content.strip():
                return False
            
            # Must start with (kicad_sch
            if not content.strip().startswith('(kicad_sch'):
                logger.warning("Enhanced content doesn't start with (kicad_sch")
                return False
            
            # Check parentheses balance
            open_count = content.count('(')
            close_count = content.count(')')
            
            if open_count != close_count:
                logger.warning(f"Parentheses mismatch: {open_count} open, {close_count} close")
                return False
            
            # Check for required sections
            required_sections = ['(version', '(generator', '(lib_symbols', '(symbol_instances']
            missing_sections = []
            
            for section in required_sections:
                if section not in content:
                    missing_sections.append(section)
            
            if missing_sections:
                logger.warning(f"Missing required sections: {missing_sections}")
                return False
            
            logger.info("✅ Enhanced schematic validation passed")
            return True
            
        except Exception as e:
            logger.error(f"Validation error: {e}")
            return False
    
    def generate_download_filename(self, session_id: str, user_instruction: str) -> str:
        """Generate appropriate filename for download."""
        
        # Clean user instruction for filename
        clean_instruction = "".join(c for c in user_instruction if c.isalnum() or c in (' ', '-', '_')).strip()
        clean_instruction = clean_instruction.replace(' ', '_')[:30]
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_short = session_id[:8] if session_id else "unknown"
        
        filename = f"ai_enhanced_{clean_instruction}_{session_short}_{timestamp}.kicad_sch"
        
        return filename
    
    def get_enhancement_statistics(self) -> Dict[str, Any]:
        """Get statistics about AI enhancement operations."""
        
        return {
            "service_available": self._is_ai_available(),
            "warnings_count": len(self.warnings),
            "warnings": self.warnings,
            "primary_model": "gpt-oss:120b",
            "fallback_available": True,
            "last_check": datetime.now().isoformat()
        }