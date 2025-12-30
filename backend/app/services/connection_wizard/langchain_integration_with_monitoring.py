"""
Enhanced LangChain Integration with LangSmith Monitoring

This is an example of how to integrate LangSmith monitoring into the existing
Connection Wizard LangChain integration.

Key Features:
- Automatic trace capture for all LangChain operations
- Component preservation tracking
- Natural language parsing observability
- Error tracking and debugging
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum

# LangSmith integration
from langsmith import traceable
from app.utils.langsmith_integration import (
    trace_connection_parsing,
    trace_schematic_enhancement,
    trace_ai_suggestions,
    trace_validation,
    get_langsmith_manager
)

from app.models.langchain_models import (
    SchematicModificationSession,
    ProcessingStatus,
    ModificationRequest,
    ModificationResult
)
from app.services.langchain_schematic_service_fixed import get_fixed_langchain_service
from app.utils.kicad_parser import KiCadSchematicParser

from .wizard_service import ConnectionWizardService
from .connection_validator import ConnectionValidator
from .integration_bridge import IntegrationBridge
from ..net_label_generator import NetLabelGenerator
from ..label_based_sexp_generator import LabelBasedSExpGenerator

logger = logging.getLogger(__name__)


class WizardMode(str, Enum):
    """Enhanced wizard modes with LangChain support."""
    AI_ASSISTED = "AI_ASSISTED"
    MANUAL = "MANUAL"
    SKIP = "SKIP"
    AI_SCHEMATIC_MODIFICATION = "AI_SCHEMATIC_MODIFICATION"


class MonitoredLangChainWizardIntegration:
    """
    Enhanced Connection Wizard with LangSmith monitoring.

    This class wraps the existing wizard functionality with comprehensive
    observability and debugging capabilities through LangSmith.

    Example usage:
        wizard = MonitoredLangChainWizardIntegration()
        result = await wizard.process_with_monitoring(
            base_schematic=base_sch,
            user_connections="Connect LED D1 to MCU U1 pin 5",
            session_id="test123"
        )
        # Check LangSmith UI for traces, metrics, and debugging info
    """

    def __init__(self):
        # Initialize services
        self.langchain_service = get_fixed_langchain_service()
        self.wizard_service = ConnectionWizardService()
        self.connection_validator = ConnectionValidator()
        self.integration_bridge = IntegrationBridge()
        self.net_label_generator = NetLabelGenerator()
        self.sexp_generator = LabelBasedSExpGenerator()
        self.kicad_parser = KiCadSchematicParser()

        # LangSmith manager
        self.langsmith = get_langsmith_manager()

        # Session tracking
        self.active_sessions: Dict[str, SchematicModificationSession] = {}

        logger.info("Monitored LangChain Wizard Integration initialized")
        if self.langsmith.enabled:
            logger.info(f"📊 LangSmith monitoring active - Project: {self.langsmith.client}")

    @traceable(name="wizard-enhance-schematic", tags=["connection-wizard", "enhancement"])
    async def process_with_monitoring(
        self,
        base_schematic: str,
        user_connections: str,
        session_id: Optional[str] = None,
        model: str = "gpt-oss:120b"
    ) -> Dict[str, Any]:
        """
        Process schematic enhancement with full LangSmith monitoring.

        This method automatically traces:
        - Base schematic analysis
        - User connection parsing
        - LLM enhancement process
        - Component preservation validation
        - Final output generation

        Args:
            base_schematic: Original KiCad schematic S-expression
            user_connections: Natural language connection instructions
            session_id: Optional session ID for tracking
            model: LLM model to use (default: gpt-oss:120b)

        Returns:
            Enhanced schematic with monitoring metadata
        """
        # Generate session ID
        if not session_id:
            session_id = f"wizard_monitored_{int(datetime.now().timestamp())}"

        try:
            # Track operation metadata
            with self.langsmith.trace_operation(
                "wizard-enhancement-workflow",
                metadata={
                    "session_id": session_id,
                    "base_schematic_size": len(base_schematic),
                    "user_connections": user_connections[:200],  # First 200 chars
                    "model": model,
                    "component_preservation_check": "enabled"
                }
            ):
                # Step 1: Validate base schematic
                logger.info(f"Step 1: Validating base schematic for session {session_id}")
                validation_result = await self._validate_base_schematic(base_schematic)

                if not validation_result["valid"]:
                    return {
                        "success": False,
                        "error": f"Invalid base schematic: {validation_result['error']}",
                        "session_id": session_id,
                        "langsmith_trace_url": self._get_trace_url(session_id)
                    }

                # Step 2: Parse user connections (TRACED)
                logger.info(f"Step 2: Parsing user connections")
                parsed_connections = await self._parse_user_connections_traced(
                    user_connections,
                    session_id
                )

                # Step 3: Enhance with LangChain service (TRACED)
                logger.info(f"Step 3: Enhancing schematic with LLM")
                enhancement_result = await self._enhance_schematic_traced(
                    base_schematic=base_schematic,
                    user_connections=user_connections,
                    model=model,
                    session_id=session_id
                )

                # Step 4: Validate component preservation (TRACED)
                logger.info(f"Step 4: Validating component preservation")
                preservation_result = await self._validate_component_preservation_traced(
                    original=base_schematic,
                    enhanced=enhancement_result.get("enhanced_schematic"),
                    session_id=session_id
                )

                # Step 5: Generate final output with monitoring metadata
                final_result = {
                    "success": True,
                    "session_id": session_id,
                    "enhanced_schematic": enhancement_result.get("enhanced_schematic"),
                    "original_size": len(base_schematic),
                    "enhanced_size": len(enhancement_result.get("enhanced_schematic", "")),
                    "user_connections": user_connections,
                    "model_used": model,
                    "component_preservation": preservation_result,
                    "parsed_connections": parsed_connections,
                    "monitoring": {
                        "langsmith_enabled": self.langsmith.enabled,
                        "trace_url": self._get_trace_url(session_id),
                        "project": "pcb-agent-connection-wizard"
                    }
                }

                logger.info(f"✅ Enhancement completed successfully - Session: {session_id}")
                return final_result

        except Exception as e:
            logger.error(f"Error in monitored wizard enhancement: {e}")
            return {
                "success": False,
                "error": str(e),
                "session_id": session_id,
                "langsmith_trace_url": self._get_trace_url(session_id)
            }

    @trace_connection_parsing
    async def _parse_user_connections_traced(
        self,
        text: str,
        session_id: str
    ) -> Dict[str, Any]:
        """Parse natural language connections with LangSmith tracing."""
        # Your existing natural language parsing logic
        # LangSmith will automatically capture:
        # - Input text
        # - Parsing steps
        # - Extracted connections
        # - Confidence scores
        return {
            "raw_text": text,
            "parsed_connections": [],  # Parse logic here
            "confidence": 0.85,
            "session_id": session_id
        }

    @trace_schematic_enhancement
    async def _enhance_schematic_traced(
        self,
        base_schematic: str,
        user_connections: str,
        model: str,
        session_id: str
    ) -> Dict[str, Any]:
        """Enhance schematic with LangSmith tracing."""
        # Call the FIXED LangChain service
        result = await asyncio.to_thread(
            self.langchain_service.enhance_base_schematic_with_connections,
            base_schematic=base_schematic,
            user_connections=user_connections,
            model=model
        )

        # LangSmith automatically captures:
        # - Prompt sent to LLM
        # - Model response
        # - Token usage
        # - Latency
        # - Any errors

        return result

    @trace_validation
    async def _validate_component_preservation_traced(
        self,
        original: str,
        enhanced: str,
        session_id: str
    ) -> Dict[str, Any]:
        """Validate component preservation with tracing."""
        # Extract components from both schematics
        original_components = self._extract_components(original)
        enhanced_components = self._extract_components(enhanced)

        preservation_check = {
            "original_count": len(original_components),
            "enhanced_count": len(enhanced_components),
            "preserved": len(original_components) == len(enhanced_components),
            "missing_components": [],
            "duplicate_components": []
        }

        # Check for missing components
        for comp in original_components:
            if comp not in enhanced_components:
                preservation_check["missing_components"].append(comp)

        # LangSmith captures this validation data
        return preservation_check

    async def _validate_base_schematic(self, schematic: str) -> Dict[str, Any]:
        """Validate base schematic syntax."""
        return self.kicad_parser.validate_sexp_syntax(schematic)

    def _extract_components(self, schematic: str) -> List[str]:
        """Extract component references from schematic."""
        # Simple extraction - improve as needed
        import re
        components = re.findall(r'\(property "Reference" "([A-Z]+\d+)"', schematic)
        return components

    def _get_trace_url(self, session_id: str) -> str:
        """Generate LangSmith trace URL for debugging."""
        if self.langsmith.enabled:
            return f"https://smith.langchain.com/o/{session_id}"
        return "LangSmith not enabled"


# Example usage and testing
async def test_monitored_wizard():
    """Test the monitored wizard integration."""
    wizard = MonitoredLangChainWizardIntegration()

    # Example base schematic (simplified)
    base_schematic = """(kicad_sch (version 20230121) (generator eeschema)
    (symbol (lib_id "Device:R") (at 100 100 0) (property "Reference" "R1"))
    (symbol (lib_id "Device:LED") (at 150 100 0) (property "Reference" "D1"))
    )"""

    # User connections
    user_connections = "Connect LED D1 cathode to resistor R1"

    # Process with monitoring
    result = await wizard.process_with_monitoring(
        base_schematic=base_schematic,
        user_connections=user_connections,
        model="gpt-oss:120b"
    )

    if result["success"]:
        print(f"✅ Enhancement successful!")
        print(f"📊 View trace: {result['monitoring']['trace_url']}")
        print(f"🔍 Component preservation: {result['component_preservation']['preserved']}")
    else:
        print(f"❌ Enhancement failed: {result['error']}")
        print(f"📊 Debug trace: {result.get('langsmith_trace_url')}")


if __name__ == "__main__":
    # Run test
    asyncio.run(test_monitored_wizard())
