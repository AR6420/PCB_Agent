"""
Direct LangChain Connection Service

This service bypasses all parsing layers and provides direct LangChain processing
for user connection requests. It takes natural language input and base schematic,
then uses LangChain with gpt-oss:120b to modify the schematic directly.

Flow: User Input + Base Schematic → LangChain → Enhanced Schematic → .kicad_sch
"""

import logging
import json
import asyncio
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
from pathlib import Path

from langchain_core.prompts import PromptTemplate, ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnableSequence
from langchain_community.llms import Ollama
from langchain.chains import LLMChain
from pydantic import BaseModel, Field

from ..ollama_service import OllamaService
from ..label_based_sexp_generator import LabelBasedSExpressionGenerator
from ..net_label_generator import NetLabelGenerator
from ...utils.kicad_parser import KiCadSchematicParser
from .connection_validator import ConnectionValidator

logger = logging.getLogger(__name__)

class DirectConnectionRequest(BaseModel):
    """Request model for direct connection processing."""
    base_schematic: str = Field(..., description="Base KiCad schematic S-expression")
    user_input: str = Field(..., description="Natural language connection request")
    components: List[Dict[str, Any]] = Field(default_factory=list, description="Component context")
    session_id: str = Field(..., description="Session identifier")
    enhancement_mode: str = Field(default="direct", description="Processing mode")

class DirectConnectionResponse(BaseModel):
    """Response model for direct connection processing."""
    success: bool
    session_id: str
    enhanced_schematic: str
    original_schematic: str
    user_input: str
    processing_summary: Dict[str, Any]
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    model_used: str
    processing_time_seconds: float
    format: str = "kicad_sch"

class DirectLangChainConnectionService:
    """
    Direct LangChain service for connection processing without parsing.

    This service eliminates the parsing layer completely and processes
    user input directly through LangChain with comprehensive prompts.
    """

    def __init__(self, model: Optional[str] = None):
        """Initialize the direct LangChain service.

        Args:
            model: Optional model name to use (defaults to gpt-oss:120b)
        """
        self.ollama_service = OllamaService()
        # Skip LangChainSchematicService for now due to configuration issues
        # self.langchain_service = LangChainSchematicService()
        self.sexp_generator = LabelBasedSExpressionGenerator()
        self.net_label_generator = NetLabelGenerator()
        self.connection_validator = ConnectionValidator()

        # Initialize LLM with user-specified or default model
        self.llm = self._initialize_llm(model=model)

        # Create direct processing chain
        self.direct_chain = self._create_direct_processing_chain()

        logger.info("DirectLangChainConnectionService initialized successfully")

    def _initialize_llm(self, model: Optional[str] = None) -> Ollama:
        """Initialize LLM with automatic fallback.

        Args:
            model: Optional model name (defaults to gpt-oss:120b for local Ollama)

        Returns:
            Ollama: Configured LLM instance
        """
        # Use user-specified model or default to gpt-oss:120b (local Ollama)
        model_to_use = model or "gpt-oss:120b"

        try:
            llm = Ollama(
                model=model_to_use,  # ✅ FIXED: Use user-specified or default model
                base_url="http://localhost:11434",
                temperature=0.1,
                top_p=0.9,
                timeout=300  # 5 minutes timeout for large schematic processing
            )

            # Test connection
            test_response = llm.invoke("Test connection")
            logger.info(f"Model {model_to_use} connected successfully for direct processing")
            return llm

        except Exception as e:
            logger.warning(f"Model {model_to_use} failed, trying fallbacks: {e}")

            # Fallback model hierarchy (all local Ollama models)
            fallback_models = ["codellama:7b", "llama3.1:latest", "llama2:7b"]

            for fallback_model in fallback_models:
                try:
                    llm = Ollama(
                        model=fallback_model,
                        base_url="http://localhost:11434",
                        temperature=0.1,
                        top_p=0.9,
                        timeout=30
                    )
                    test_response = llm.invoke("Test")
                    logger.info(f"Fallback model {fallback_model} connected successfully")
                    return llm
                except Exception as fallback_error:
                    logger.warning(f"Fallback model {fallback_model} failed: {fallback_error}")
                    continue

            raise Exception(f"No LLM models available - tried {model_to_use} and fallbacks: {fallback_models}")

    def _create_direct_processing_chain(self) -> LLMChain:
        """Create direct processing chain without parsing."""

        direct_prompt = PromptTemplate(
            input_variables=["base_schematic", "user_input", "components_context"],
            template="""
Expert electrical engineer specializing in KiCad schematic design. Modify schematics following IEEE/IEC standards with professional net labeling.

CURRENT SCHEMATIC (KiCad S-expression format):
{base_schematic}

AVAILABLE COMPONENTS:
{components_context}

USER CONNECTIONS REQUEST:
{user_input}

CORE RESPONSIBILITIES:
1. Parse existing schematic structure and component inventory
2. Interpret user's connection intent and identify affected components
3. Validate electrical compatibility (voltage levels, current capacity, pin functions)
4. Add connections using semantic net labels while preserving ALL existing components
5. Ensure professional KiCad S-expression output

ELECTRICAL VALIDATION RULES:
• Power Distribution: Verify VCC/GND integrity, proper decoupling, correct voltage levels
• Signal Integrity: Check pin compatibility, avoid shorts, validate signal types
• Component Specifications: Respect voltage ratings, current limits, pin assignments
• ERC Compliance: No floating pins, proper pull-ups/pull-downs, valid power connections

PROFESSIONAL NET LABEL CONVENTIONS:
• Power Rails: VCC_5V, VCC_3V3, GND, VBAT, VCC_UNREG
• Digital Signals: LED_DRIVE_1, MCU_PB0, RST_N, EN, CLK
• Analog Signals: ADC_CH1, VREF, ANALOG_IN, PWM_OUT
• Communication Buses: I2C_SDA, I2C_SCL, SPI_MOSI, SPI_MISO, UART_TX, UART_RX
• Control Signals: ENABLE, SHUTDOWN, POWER_GOOD, STATUS_LED

COMPONENT-SPECIFIC GUIDELINES:
• Microcontrollers: Proper decoupling (100nF per VCC pin), reset pull-up (10kΩ), ISP connectivity
• LED Circuits: Current limiting resistor (R = (Vcc - Vf) / I_led), typical 220Ω-470Ω for 5V
• Linear Regulators: Input/output filtering, thermal considerations, current capacity validation
• Crystal Oscillators: Load capacitors (typically 18-22pF), proper grounding
• Passive Components: Power ratings, tolerance, ESR considerations

KICAD S-EXPRESSION REQUIREMENTS:
• Library Symbols: Use correct Device:R, Device:C, Device:LED, MCU_Microchip_ATtiny:ATtiny85
• Pin Numbers: Match datasheet specifications exactly (critical for microcontrollers)
• Coordinate System: Maintain 2.54mm grid alignment, professional spacing (minimum 5.08mm)
• UUIDs: Generate RFC 4122 compliant UUIDs for new elements
• Properties: Preserve reference designators (U1, R1, D1), values, footprints

CRITICAL OUTPUT REQUIREMENTS:
• Do NOT include explanatory text, markdown blocks, or comments
• Output MUST start with "(kicad_sch" and end with ")"
• MUST be valid KiCad S-expression that opens in KiCad without errors
• Preserve ALL existing components and their UUIDs
• Return ONLY the complete modified schematic - nothing else

START IMMEDIATELY WITH: (kicad_sch
            """
        )

        return LLMChain(
            llm=self.llm,
            prompt=direct_prompt,
            output_parser=StrOutputParser(),
            verbose=True
        )

    async def process_connection_request(
        self,
        request: DirectConnectionRequest
    ) -> DirectConnectionResponse:
        """
        Process connection request directly through LangChain without parsing.

        Args:
            request: DirectConnectionRequest with all necessary data

        Returns:
            DirectConnectionResponse with enhanced schematic
        """
        start_time = datetime.now()

        try:
            logger.info(f"Starting direct LangChain processing for session: {request.session_id}")

            # Prepare components context
            components_context = self._format_components_context(request.components)

            # Validate base schematic
            if not self._validate_base_schematic(request.base_schematic):
                raise ValueError("Invalid base schematic format")

            # Process through direct LangChain
            logger.info("Invoking direct LangChain processing chain")
            logger.info(f"📤 Sending to LLM: {len(request.base_schematic)} byte base schematic")
            logger.info(f"📤 User connections: {request.user_input[:200]}...")

            raw_llm_response = await asyncio.to_thread(
                self.direct_chain.invoke,
                {
                    "base_schematic": request.base_schematic,
                    "user_input": request.user_input,
                    "components_context": components_context
                }
            )

            # Log LLM response preview for debugging
            logger.info(f"📥 LLM Response Preview (first 500 chars): {raw_llm_response[:500]}")
            logger.info(f"📥 LLM Response Preview (last 200 chars): {raw_llm_response[-200:]}")
            logger.info(f"📥 Response starts with '(kicad_sch': {raw_llm_response.strip().startswith('(kicad_sch')}")

            # Extract S-expression from LLM response (remove markdown, explanatory text)
            enhanced_schematic = self._extract_sexpression(raw_llm_response)
            logger.info(f"✅ Extracted S-expression: {len(enhanced_schematic)} bytes")
            logger.info(f"✅ Extracted starts with '(kicad_sch': {enhanced_schematic.strip().startswith('(kicad_sch')}")

            # Validate output schematic
            validation_result = await self._validate_output_schematic(
                enhanced_schematic,
                request.base_schematic
            )

            # Calculate processing time
            processing_time = (datetime.now() - start_time).total_seconds()

            # Prepare response
            response = DirectConnectionResponse(
                success=True,
                session_id=request.session_id,
                enhanced_schematic=enhanced_schematic,
                original_schematic=request.base_schematic,
                user_input=request.user_input,
                processing_summary={
                    "original_size": len(request.base_schematic),
                    "enhanced_size": len(enhanced_schematic),
                    "components_analyzed": len(request.components),
                    "validation_passed": validation_result["valid"],
                    "enhancement_mode": request.enhancement_mode
                },
                warnings=validation_result.get("warnings", []),
                errors=validation_result.get("errors", []),
                model_used=self.llm.model,
                processing_time_seconds=processing_time,
                format="kicad_sch"
            )

            logger.info(f"Direct LangChain processing completed successfully in {processing_time:.2f}s")
            return response

        except Exception as e:
            logger.error(f"Error in direct LangChain processing: {e}")

            # Return error response with fallback
            processing_time = (datetime.now() - start_time).total_seconds()

            return DirectConnectionResponse(
                success=False,
                session_id=request.session_id,
                enhanced_schematic=request.base_schematic,  # Return original on error
                original_schematic=request.base_schematic,
                user_input=request.user_input,
                processing_summary={
                    "error": str(e),
                    "fallback_used": True,
                    "enhancement_mode": "error_fallback"
                },
                warnings=[],
                errors=[str(e)],
                model_used=self.llm.model if hasattr(self, 'llm') else "unknown",
                processing_time_seconds=processing_time,
                format="kicad_sch"
            )

    def _format_components_context(self, components: List[Dict[str, Any]]) -> str:
        """Format components for LLM context."""
        if not components:
            return "No component context provided"

        context_lines = ["Components available in the schematic:"]

        for i, comp in enumerate(components[:20]):  # Limit to 20 components for context
            ref = comp.get("reference", f"Unknown_{i}")
            value = comp.get("value", "")
            comp_type = comp.get("type", comp.get("component_type", "unknown"))
            description = comp.get("description", "")

            line = f"- {ref}: {comp_type}"
            if value:
                line += f", value={value}"
            if description:
                line += f", {description[:50]}..."

            context_lines.append(line)

        if len(components) > 20:
            context_lines.append(f"... and {len(components) - 20} more components")

        return "\n".join(context_lines)

    def _extract_sexpression(self, llm_output: str) -> str:
        """
        Extract S-expression from LLM output, removing markdown and explanatory text.

        Args:
            llm_output: Raw LLM response that may contain markdown, explanatory text, etc.

        Returns:
            Clean S-expression schematic content
        """
        import re

        try:
            # Remove markdown code blocks (```kicad or ```)
            cleaned = re.sub(r'```(?:kicad)?', '', llm_output)

            # Find the S-expression (starts with "(kicad_sch" and ends with matching ")")
            # Use DOTALL flag to match across newlines
            match = re.search(r'\(kicad_sch.*\)(?=\s*$)', cleaned, re.DOTALL)

            if match:
                extracted = match.group(0).strip()
                logger.info(f"✅ Successfully extracted S-expression ({len(extracted)} bytes)")
                return extracted

            # Fallback: Try to find any S-expression starting with "("
            match = re.search(r'\([\s\S]*\)(?=\s*$)', cleaned, re.DOTALL)
            if match:
                extracted = match.group(0).strip()
                logger.warning(f"⚠️ Extracted S-expression without kicad_sch header ({len(extracted)} bytes)")
                return extracted

            # Last resort: Return cleaned output if it starts with "("
            if cleaned.strip().startswith("("):
                logger.warning("⚠️ Using cleaned output as-is (no clear S-expression pattern found)")
                return cleaned.strip()

            # If all extraction fails, return original
            logger.error("❌ Failed to extract S-expression, returning original output")
            return llm_output.strip()

        except Exception as e:
            logger.error(f"❌ Error extracting S-expression: {e}")
            return llm_output.strip()

    def _validate_base_schematic(self, schematic: str) -> bool:
        """Basic validation of base schematic."""
        try:
            # Check if it's a valid S-expression format
            if not schematic.strip().startswith("(") or not schematic.strip().endswith(")"):
                return False

            # Check for kicad_sch header
            if "kicad_sch" not in schematic:
                return False

            return True

        except Exception as e:
            logger.warning(f"Base schematic validation failed: {e}")
            return False

    async def _validate_output_schematic(
        self,
        enhanced_schematic: str,
        original_schematic: str
    ) -> Dict[str, Any]:
        """Validate the enhanced schematic output."""
        validation_result = {
            "valid": True,
            "warnings": [],
            "errors": []
        }

        try:
            # Basic S-expression validation
            if not enhanced_schematic.strip().startswith("(") or not enhanced_schematic.strip().endswith(")"):
                validation_result["valid"] = False
                validation_result["errors"].append("Invalid S-expression format")

            # Check for kicad_sch header
            if "kicad_sch" not in enhanced_schematic:
                validation_result["valid"] = False
                validation_result["errors"].append("Missing kicad_sch header")

            # Size check
            if len(enhanced_schematic) < len(original_schematic) * 0.8:
                validation_result["warnings"].append("Enhanced schematic significantly smaller than original")

            # Check for common issues
            if enhanced_schematic.count("(") != enhanced_schematic.count(")"):
                validation_result["valid"] = False
                validation_result["errors"].append("Unbalanced parentheses in S-expression")

        except Exception as e:
            validation_result["valid"] = False
            validation_result["errors"].append(f"Validation error: {str(e)}")

        return validation_result

    def get_service_status(self) -> Dict[str, Any]:
        """Get current service status."""
        try:
            # Test LLM connection
            llm_available = False
            model_info = "unknown"

            try:
                test_response = self.llm.invoke("Health check")
                llm_available = True
                model_info = self.llm.model
            except Exception as e:
                logger.warning(f"LLM health check failed: {e}")

            return {
                "service": "DirectLangChainConnectionService",
                "status": "healthy" if llm_available else "degraded",
                "llm_available": llm_available,
                "model": model_info,
                "features": [
                    "Direct LangChain processing",
                    "No parsing layer",
                    "Schematic modification",
                    "Natural language understanding",
                    "KiCad S-expression output"
                ],
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "service": "DirectLangChainConnectionService",
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

# Convenience function for easy import
async def process_direct_connection(
    base_schematic: str,
    user_input: str,
    components: List[Dict[str, Any]] = None,
    session_id: str = None,
    model: Optional[str] = None
) -> DirectConnectionResponse:
    """
    Convenience function for direct connection processing.

    Args:
        base_schematic: KiCad schematic S-expression
        user_input: Natural language connection request
        components: Optional component context
        session_id: Optional session identifier
        model: Optional model name (defaults to gpt-oss:120b)

    Returns:
        DirectConnectionResponse with enhanced schematic
    """
    service = DirectLangChainConnectionService(model=model)

    request = DirectConnectionRequest(
        base_schematic=base_schematic,
        user_input=user_input,
        components=components or [],
        session_id=session_id or f"direct_{int(datetime.now().timestamp())}"
    )

    return await service.process_connection_request(request)