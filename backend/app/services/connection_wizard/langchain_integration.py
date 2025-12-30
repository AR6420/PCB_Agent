"""
LangChain integration for Connection Wizard system.

Extends the Connection Wizard with AI-assisted schematic modification capabilities
by integrating LangChain processing chains with the existing wizard workflow.
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
from enum import Enum

from ...models.langchain_models import (
    SchematicModificationSession,
    ProcessingStatus,
    ModificationRequest,
    ModificationResult
)
from ...services.langchain_schematic_service import LangChainSchematicService
from ...utils.kicad_parser import KiCadSchematicParser

from .wizard_service import ConnectionWizardService
from .connection_validator import ConnectionValidator
from .integration_bridge import IntegrationBridge
from ..net_label_generator import NetLabelGenerator
from ..label_based_sexp_generator import LabelBasedSExpGenerator

logger = logging.getLogger(__name__)

class WizardMode(str, Enum):
    """Enhanced wizard modes with LangChain support."""
    AI_ASSISTED = "AI_ASSISTED"                    # Original AI-assisted mode
    MANUAL = "MANUAL"                              # Original manual mode
    SKIP = "SKIP"                                  # Original skip mode
    AI_SCHEMATIC_MODIFICATION = "AI_SCHEMATIC_MODIFICATION"  # NEW: Full schematic modification

class LangChainWizardIntegration:
    """
    Integration layer between Connection Wizard and LangChain schematic modification.
    
    This service extends the existing Connection Wizard with advanced AI capabilities:
    - Base schematic analysis and understanding
    - User requirement interpretation and processing
    - Intelligent schematic modifications
    - Quality validation and electrical rule checking
    - Integration with existing net label system
    """
    
    def __init__(self):
        # Initialize services
        self.langchain_service = LangChainSchematicService()
        self.wizard_service = ConnectionWizardService()
        self.connection_validator = ConnectionValidator()
        self.integration_bridge = IntegrationBridge()
        self.net_label_generator = NetLabelGenerator()
        self.sexp_generator = LabelBasedSExpGenerator()
        self.kicad_parser = KiCadSchematicParser()
        
        # Session tracking
        self.active_langchain_sessions: Dict[str, SchematicModificationSession] = {}
        
        logger.info("LangChain Wizard Integration initialized")
    
    async def initialize_schematic_modification_session(
        self,
        base_schematic_content: str,
        user_requirements: str,
        bom_data: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Initialize a new AI schematic modification session.
        
        Args:
            base_schematic_content: Original KiCad schematic S-expression
            user_requirements: Natural language modification requirements
            bom_data: Optional BOM data for component context
            session_id: Optional session ID for tracking
            
        Returns:
            Session initialization result with session ID and status
        """
        try:
            logger.info("Initializing AI schematic modification session")
            
            # Generate session ID if not provided
            if not session_id:
                session_id = f"langchain_wizard_{int(datetime.now().timestamp())}"
            
            # Validate base schematic
            validation_result = self.kicad_parser.validate_sexp_syntax(base_schematic_content)
            if not validation_result["valid"]:
                return {
                    "success": False,
                    "error": f"Invalid base schematic: {validation_result['error']}",
                    "session_id": None
                }
            
            # Create LangChain session
            langchain_session = SchematicModificationSession(
                session_id=session_id,
                original_schematic=base_schematic_content,
                user_requirements=user_requirements,
                status=ProcessingStatus.PENDING,
                created_at=datetime.now()
            )
            
            # Store session
            self.active_langchain_sessions[session_id] = langchain_session
            
            # Initialize corresponding wizard session for integration
            wizard_init_result = await self.wizard_service.initialize_session(
                components=[],  # Will be populated from schematic analysis
                mode=WizardMode.AI_SCHEMATIC_MODIFICATION,
                session_id=f"wizard_{session_id}"
            )
            
            return {
                "success": True,
                "session_id": session_id,
                "wizard_session_id": wizard_init_result.get("session_id"),
                "status": "initialized",
                "mode": WizardMode.AI_SCHEMATIC_MODIFICATION,
                "base_schematic_size": len(base_schematic_content),
                "created_at": langchain_session.created_at.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error initializing LangChain session: {e}")
            return {
                "success": False,
                "error": str(e),
                "session_id": None
            }
    
    async def process_schematic_modification(
        self,
        session_id: str,
        enable_validation: bool = True,
        integration_mode: str = "full"
    ) -> Dict[str, Any]:
        """
        Process schematic modification through LangChain with wizard integration.
        
        Args:
            session_id: LangChain session ID
            enable_validation: Whether to perform comprehensive validation
            integration_mode: Level of integration (full, analysis_only, modification_only)
            
        Returns:
            Processing result with modified schematic and integration data
        """
        try:
            if session_id not in self.active_langchain_sessions:
                raise ValueError(f"Session {session_id} not found")
            
            session = self.active_langchain_sessions[session_id]
            session.status = ProcessingStatus.PROCESSING
            
            logger.info(f"Processing schematic modification for session: {session_id}")
            
            # Step 1: Analyze base schematic
            analysis_result = await self.langchain_service.analyze_schematic_only(
                session.original_schematic
            )
            session.analysis_result = analysis_result
            
            # Step 2: Extract components for wizard integration
            components_data = self._extract_components_for_wizard(analysis_result)
            
            # Step 3: Process through LangChain modification
            modification_session = await self.langchain_service.process_schematic_modification(
                schematic_content=session.original_schematic,
                user_requirements=session.user_requirements,
                session_id=session_id
            )
            
            # Update session with LangChain results
            session.modification_result = modification_session.modification_result
            session.validation_result = modification_session.validation_result
            
            # Step 4: Integration with wizard system (if requested)
            integration_result = None
            if integration_mode in ["full", "integration"]:
                integration_result = await self._integrate_with_wizard_system(
                    session_id=session_id,
                    langchain_result=modification_session,
                    components_data=components_data
                )
            
            # Step 5: Generate final output
            final_result = await self._generate_final_output(
                session=session,
                integration_result=integration_result,
                enable_validation=enable_validation
            )
            
            # Update session status
            session.status = ProcessingStatus.COMPLETED if final_result["success"] else ProcessingStatus.FAILED
            session.completed_at = datetime.now()
            session.processing_time_seconds = (session.completed_at - session.created_at).total_seconds()
            
            return final_result
            
        except Exception as e:
            logger.error(f"Error processing schematic modification: {e}")
            
            # Update session with error
            if session_id in self.active_langchain_sessions:
                session = self.active_langchain_sessions[session_id]
                session.status = ProcessingStatus.ERROR
                session.error_message = str(e)
                session.completed_at = datetime.now()
            
            return {
                "success": False,
                "error": str(e),
                "session_id": session_id
            }
    
    async def _integrate_with_wizard_system(
        self,
        session_id: str,
        langchain_result: SchematicModificationSession,
        components_data: List[Dict]
    ) -> Dict[str, Any]:
        """Integrate LangChain results with existing wizard system."""
        try:
            logger.info(f"Integrating LangChain results with wizard system: {session_id}")
            
            # Create wizard session with extracted components
            wizard_session_id = f"wizard_{session_id}"
            wizard_session = await self.wizard_service.initialize_session(
                components=components_data,
                mode=WizardMode.AI_ASSISTED,
                session_id=wizard_session_id
            )
            
            # Convert LangChain modifications to wizard connections
            if langchain_result.modification_result and langchain_result.modification_result.modifications_applied:
                for modification in langchain_result.modification_result.modifications_applied:
                    if modification.get("type") == "connection":
                        # Convert to wizard connection format
                        wizard_connection = self._convert_langchain_to_wizard_connection(modification)
                        
                        # Add connection to wizard
                        await self.wizard_service.add_connection(
                            session_id=wizard_session_id,
                            connection=wizard_connection
                        )
            
            # Validate connections using wizard system
            wizard_validation = await self.wizard_service.validate_connections(wizard_session_id)
            
            # Generate net labels using wizard integration bridge
            bridge_result = await self.integration_bridge.convert_to_net_labels(wizard_session_id)
            
            return {
                "success": True,
                "wizard_session_id": wizard_session_id,
                "wizard_validation": wizard_validation,
                "net_labels": bridge_result.get("net_labels", []),
                "integration_quality": "high"
            }
            
        except Exception as e:
            logger.error(f"Error in wizard integration: {e}")
            return {
                "success": False,
                "error": str(e),
                "integration_quality": "failed"
            }
    
    def _extract_components_for_wizard(self, analysis_result) -> List[Dict]:
        """Extract component data from LangChain analysis for wizard use."""
        components_data = []
        
        for component in analysis_result.components:
            wizard_component = {
                "reference": component.reference,
                "value": component.value or "",
                "footprint": component.footprint or "",
                "type": self._map_component_type_for_wizard(component.properties.get("type", "")),
                "properties": component.properties,
                "position": component.position
            }
            components_data.append(wizard_component)
        
        return components_data
    
    def _map_component_type_for_wizard(self, langchain_type: str) -> str:
        """Map LangChain component type to wizard component type."""
        type_mapping = {
            "integrated_circuit": "IC",
            "resistor": "resistor",
            "capacitor": "capacitor",
            "led": "LED",
            "diode": "diode",
            "transistor": "transistor",
            "inductor": "inductor"
        }
        return type_mapping.get(langchain_type, "unknown")
    
    def _convert_langchain_to_wizard_connection(self, langchain_modification: Dict) -> Dict:
        """Convert LangChain modification to wizard connection format."""
        return {
            "from_component": langchain_modification.get("from_component"),
            "from_pin": langchain_modification.get("from_pin"),
            "to_component": langchain_modification.get("to_component"),
            "to_pin": langchain_modification.get("to_pin"),
            "net_name": langchain_modification.get("net_name"),
            "connection_type": "direct",
            "confidence": langchain_modification.get("confidence", 0.8)
        }
    
    async def _generate_final_output(
        self,
        session: SchematicModificationSession,
        integration_result: Optional[Dict],
        enable_validation: bool
    ) -> Dict[str, Any]:
        """Generate final output combining LangChain and wizard results."""
        try:
            # Primary output: LangChain modified schematic
            final_schematic = session.modification_result.modified_schematic
            
            # If wizard integration was successful, enhance with net labels
            if integration_result and integration_result.get("success"):
                net_labels = integration_result.get("net_labels", [])
                
                # Generate enhanced schematic with wizard net labels
                if net_labels:
                    enhanced_schematic = await self._enhance_schematic_with_net_labels(
                        final_schematic,
                        net_labels
                    )
                    if enhanced_schematic:
                        final_schematic = enhanced_schematic
            
            # Perform final validation if requested
            final_validation = None
            if enable_validation:
                final_validation = await self._perform_final_validation(
                    original_schematic=session.original_schematic,
                    modified_schematic=final_schematic,
                    session=session
                )
            
            return {
                "success": True,
                "session_id": session.session_id,
                "modified_schematic": final_schematic,
                "original_size": len(session.original_schematic),
                "modified_size": len(final_schematic),
                "processing_time": session.processing_time_seconds,
                "langchain_analysis": {
                    "components_analyzed": len(session.analysis_result.components) if session.analysis_result else 0,
                    "patterns_identified": len(session.analysis_result.patterns) if session.analysis_result else 0,
                    "complexity_score": session.analysis_result.complexity_score if session.analysis_result else 0.0
                },
                "wizard_integration": integration_result,
                "final_validation": final_validation,
                "quality_metrics": self._calculate_quality_metrics(session, integration_result, final_validation)
            }
            
        except Exception as e:
            logger.error(f"Error generating final output: {e}")
            return {
                "success": False,
                "error": str(e),
                "session_id": session.session_id
            }
    
    async def _enhance_schematic_with_net_labels(
        self,
        base_schematic: str,
        net_labels: List[Dict]
    ) -> Optional[str]:
        """Enhance schematic with wizard-generated net labels."""
        try:
            # Use existing net label generator
            enhanced_data = self.net_label_generator.enhance_schematic_with_labels(
                base_schematic,
                net_labels
            )
            
            # Generate final S-expression
            enhanced_schematic = self.sexp_generator.generate_from_enhanced_data(enhanced_data)
            
            return enhanced_schematic
            
        except Exception as e:
            logger.error(f"Error enhancing schematic with net labels: {e}")
            return None
    
    async def _perform_final_validation(
        self,
        original_schematic: str,
        modified_schematic: str,
        session: SchematicModificationSession
    ) -> Dict[str, Any]:
        """Perform comprehensive final validation."""
        try:
            # Use existing validation systems
            langchain_validation = session.validation_result
            
            # Additional wizard validation
            wizard_validation = await self.connection_validator.validate_schematic_connections(
                modified_schematic
            )
            
            # Combine validation results
            return {
                "syntax_valid": langchain_validation.syntax_valid if langchain_validation else True,
                "electrical_issues": len(langchain_validation.electrical_issues) if langchain_validation else 0,
                "wizard_validation": wizard_validation,
                "overall_quality": self._determine_overall_quality(langchain_validation, wizard_validation),
                "validation_timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in final validation: {e}")
            return {
                "syntax_valid": False,
                "error": str(e)
            }
    
    def _calculate_quality_metrics(
        self,
        session: SchematicModificationSession,
        integration_result: Optional[Dict],
        validation_result: Optional[Dict]
    ) -> Dict[str, Any]:
        """Calculate comprehensive quality metrics."""
        return {
            "modification_success": session.status == ProcessingStatus.COMPLETED,
            "wizard_integration_success": integration_result.get("success", False) if integration_result else False,
            "validation_score": validation_result.get("overall_quality", 0.0) if validation_result else 0.0,
            "processing_efficiency": min(1.0, 300.0 / max(1.0, session.processing_time_seconds or 1.0)),  # Target: 5 minutes
            "complexity_handled": session.analysis_result.complexity_score if session.analysis_result else 0.0,
            "overall_quality": 0.8  # Placeholder - would calculate from above metrics
        }
    
    def _determine_overall_quality(self, langchain_validation, wizard_validation) -> float:
        """Determine overall quality score from validation results."""
        quality_score = 0.5  # Base score
        
        if langchain_validation and langchain_validation.syntax_valid:
            quality_score += 0.2
        
        if wizard_validation and wizard_validation.get("success", False):
            quality_score += 0.2
        
        # Additional quality factors would be calculated here
        
        return min(1.0, quality_score)
    
    def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get current status of LangChain modification session."""
        if session_id not in self.active_langchain_sessions:
            return {
                "found": False,
                "error": "Session not found"
            }
        
        session = self.active_langchain_sessions[session_id]
        
        return {
            "found": True,
            "session_id": session_id,
            "status": session.status,
            "created_at": session.created_at.isoformat(),
            "completed_at": session.completed_at.isoformat() if session.completed_at else None,
            "processing_time": session.processing_time_seconds,
            "error_message": session.error_message
        }
    
    def cleanup_session(self, session_id: str) -> bool:
        """Clean up completed session to free memory."""
        if session_id in self.active_langchain_sessions:
            session = self.active_langchain_sessions[session_id]
            
            # Only cleanup completed/failed sessions
            if session.status in [ProcessingStatus.COMPLETED, ProcessingStatus.FAILED, ProcessingStatus.ERROR]:
                del self.active_langchain_sessions[session_id]
                logger.info(f"Cleaned up LangChain session: {session_id}")
                return True
        
        return False
    
    def get_active_sessions_count(self) -> int:
        """Get count of active LangChain sessions."""
        return len(self.active_langchain_sessions)