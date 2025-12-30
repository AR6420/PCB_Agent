"""
Progressive Initialization Service - Graceful Wizard Startup with Multiple Fallback Levels

This service implements progressive initialization with graceful degradation,
ensuring the Connection Wizard can always start, even with imperfect data.
"""

import logging
import asyncio
import time
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass
from enum import Enum

from .data_repair_service import DataRepairService, RepairResult
from .connection_models import ConnectionMode, WizardSession, ComponentData
from .wizard_service import WizardService

logger = logging.getLogger(__name__)

class InitializationLevel(Enum):
    """Progressive initialization levels."""
    FULL = "full"                    # Full AI-assisted with all features
    STANDARD = "standard"            # Standard wizard without advanced AI
    MANUAL = "manual"               # Manual mode with basic validation
    MINIMAL = "minimal"             # Minimal session with basic functionality
    EMERGENCY = "emergency"         # Emergency mode with synthetic data

class InitializationStatus(Enum):
    """Initialization status indicators."""
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    DEGRADED = "degraded"
    FALLBACK = "fallback"
    EMERGENCY = "emergency"
    FAILED = "failed"

@dataclass
class InitializationAttempt:
    """Single initialization attempt result."""
    level: InitializationLevel
    status: InitializationStatus
    session_id: Optional[str]
    mode_used: ConnectionMode
    success: bool
    error_message: Optional[str]
    components_processed: int
    features_available: List[str]
    features_unavailable: List[str]
    duration_ms: float
    repair_info: Optional[RepairResult]

@dataclass
class ProgressiveInitResult:
    """Final result of progressive initialization."""
    success: bool
    session_id: Optional[str]
    final_level: InitializationLevel
    final_status: InitializationStatus
    mode_used: ConnectionMode
    attempts: List[InitializationAttempt]
    components_count: int
    features_available: List[str]
    features_unavailable: List[str]
    quality_score: float
    diagnostic_info: Dict[str, Any]
    fallback_options: List[Dict[str, Any]]
    user_message: str
    recovery_suggestions: List[str]

class ProgressiveInitializer:
    """Progressive initialization with comprehensive fallback mechanisms."""
    
    def __init__(self, wizard_service: WizardService):
        self.wizard_service = wizard_service
        self.data_repair_service = DataRepairService()
        
    async def initialize_with_fallbacks(
        self,
        bom_data: List[Dict[str, Any]],
        preferred_mode: ConnectionMode = ConnectionMode.AI_ASSISTED,
        project_name: Optional[str] = None,
        allow_degraded: bool = True,
        timeout_seconds: int = 30
    ) -> ProgressiveInitResult:
        """
        Initialize wizard with progressive fallback strategy.
        
        Args:
            bom_data: Raw BOM component data
            preferred_mode: User's preferred operating mode
            project_name: Optional project name
            allow_degraded: Whether to allow degraded functionality
            timeout_seconds: Maximum time to spend on initialization
            
        Returns:
            ProgressiveInitResult with session or fallback information
        """
        start_time = time.time()
        attempts = []
        
        logger.info(f"Starting progressive initialization for {len(bom_data) if bom_data else 0} components")
        
        # Define initialization strategy based on preferred mode and data quality
        strategies = self._plan_initialization_strategy(bom_data, preferred_mode, allow_degraded)
        
        # Try each strategy until one succeeds or we run out of options
        for level, strategy_func in strategies:
            try:
                attempt_start = time.time()
                
                # Check timeout
                if time.time() - start_time > timeout_seconds:
                    logger.warning(f"Initialization timeout after {timeout_seconds}s")
                    break
                
                logger.info(f"Attempting initialization at level: {level.value}")
                attempt = await strategy_func(bom_data, project_name)
                attempt.duration_ms = (time.time() - attempt_start) * 1000
                attempts.append(attempt)
                
                # If successful, we're done
                if attempt.success:
                    logger.info(f"Initialization successful at level {level.value}")
                    return self._create_success_result(attempts, attempt)
                
                logger.info(f"Level {level.value} failed: {attempt.error_message}")
                
            except asyncio.TimeoutError:
                logger.warning(f"Level {level.value} timed out")
                attempts.append(self._create_timeout_attempt(level))
                
            except Exception as e:
                logger.error(f"Level {level.value} crashed: {e}")
                attempts.append(self._create_error_attempt(level, str(e)))
        
        # All strategies failed - create emergency fallback
        logger.warning("All initialization strategies failed, creating emergency fallback")
        emergency_attempt = await self._create_emergency_session(project_name)
        attempts.append(emergency_attempt)
        
        return self._create_fallback_result(attempts, emergency_attempt)
    
    def _plan_initialization_strategy(
        self, 
        bom_data: List[Dict[str, Any]], 
        preferred_mode: ConnectionMode,
        allow_degraded: bool
    ) -> List[Tuple[InitializationLevel, callable]]:
        """Plan initialization strategy based on data quality and preferences."""
        
        # Quick data quality assessment
        data_quality = self._assess_data_quality(bom_data)
        
        strategies = []
        
        # Strategy 1: Full initialization (if data quality is good)
        if data_quality >= 0.7 and preferred_mode == ConnectionMode.AI_ASSISTED:
            strategies.append((InitializationLevel.FULL, self._attempt_full_initialization))
        
        # Strategy 2: Standard initialization
        if data_quality >= 0.5:
            strategies.append((InitializationLevel.STANDARD, self._attempt_standard_initialization))
        
        # Strategy 3: Manual mode (always try this)
        strategies.append((InitializationLevel.MANUAL, self._attempt_manual_initialization))
        
        # Strategy 4: Minimal initialization (if degraded mode allowed)
        if allow_degraded:
            strategies.append((InitializationLevel.MINIMAL, self._attempt_minimal_initialization))
        
        # Strategy 5: Emergency fallback (always available)
        strategies.append((InitializationLevel.EMERGENCY, self._attempt_emergency_initialization))
        
        logger.info(f"Planned {len(strategies)} initialization strategies (data quality: {data_quality:.2f})")
        return strategies
    
    async def _attempt_full_initialization(
        self, 
        bom_data: List[Dict[str, Any]], 
        project_name: Optional[str]
    ) -> InitializationAttempt:
        """Attempt full AI-assisted initialization."""
        try:
            # Repair data first
            repair_result = self.data_repair_service.repair_bom_data(bom_data, target_quality=0.8)
            
            if not repair_result.success:
                return InitializationAttempt(
                    level=InitializationLevel.FULL,
                    status=InitializationStatus.FAILED,
                    session_id=None,
                    mode_used=ConnectionMode.AI_ASSISTED,
                    success=False,
                    error_message="Data repair failed for full initialization",
                    components_processed=0,
                    features_available=[],
                    features_unavailable=["ai_assistance", "pattern_detection", "validation"],
                    duration_ms=0,
                    repair_info=repair_result
                )
            
            # Try full wizard initialization
            session = await self.wizard_service.initialize_wizard(
                bom_data=repair_result.repaired_data,
                mode=ConnectionMode.AI_ASSISTED,
                project_name=project_name,
                preferences={
                    "auto_apply_high_confidence": True,
                    "minimum_confidence": 0.8,
                    "enable_pattern_detection": True,
                    "create_power_rails": True
                }
            )
            
            return InitializationAttempt(
                level=InitializationLevel.FULL,
                status=InitializationStatus.SUCCESS,
                session_id=session.session_id,
                mode_used=ConnectionMode.AI_ASSISTED,
                success=True,
                error_message=None,
                components_processed=len(repair_result.repaired_data),
                features_available=["ai_assistance", "pattern_detection", "validation", "suggestions"],
                features_unavailable=[],
                duration_ms=0,
                repair_info=repair_result
            )
            
        except Exception as e:
            return InitializationAttempt(
                level=InitializationLevel.FULL,
                status=InitializationStatus.FAILED,
                session_id=None,
                mode_used=ConnectionMode.AI_ASSISTED,
                success=False,
                error_message=f"Full initialization failed: {str(e)}",
                components_processed=0,
                features_available=[],
                features_unavailable=["ai_assistance", "pattern_detection", "validation"],
                duration_ms=0,
                repair_info=None
            )
    
    async def _attempt_standard_initialization(
        self, 
        bom_data: List[Dict[str, Any]], 
        project_name: Optional[str]
    ) -> InitializationAttempt:
        """Attempt standard initialization without advanced AI features."""
        try:
            # Moderate data repair
            repair_result = self.data_repair_service.repair_bom_data(
                bom_data, 
                target_quality=0.6, 
                allow_major_repairs=False
            )
            
            # Try manual mode with repaired data
            session = await self.wizard_service.initialize_wizard(
                bom_data=repair_result.repaired_data,
                mode=ConnectionMode.MANUAL,
                project_name=project_name,
                preferences={
                    "auto_apply_high_confidence": False,
                    "minimum_confidence": 0.6,
                    "enable_pattern_detection": False
                }
            )
            
            return InitializationAttempt(
                level=InitializationLevel.STANDARD,
                status=InitializationStatus.SUCCESS,
                session_id=session.session_id,
                mode_used=ConnectionMode.MANUAL,
                success=True,
                error_message=None,
                components_processed=len(repair_result.repaired_data),
                features_available=["validation", "manual_connections"],
                features_unavailable=["ai_assistance", "pattern_detection"],
                duration_ms=0,
                repair_info=repair_result
            )
            
        except Exception as e:
            return InitializationAttempt(
                level=InitializationLevel.STANDARD,
                status=InitializationStatus.FAILED,
                session_id=None,
                mode_used=ConnectionMode.MANUAL,
                success=False,
                error_message=f"Standard initialization failed: {str(e)}",
                components_processed=0,
                features_available=[],
                features_unavailable=["validation", "manual_connections"],
                duration_ms=0,
                repair_info=None
            )
    
    async def _attempt_manual_initialization(
        self, 
        bom_data: List[Dict[str, Any]], 
        project_name: Optional[str]
    ) -> InitializationAttempt:
        """Attempt manual initialization with minimal validation."""
        try:
            # Basic data repair only
            repair_result = self.data_repair_service.repair_bom_data(
                bom_data, 
                target_quality=0.4, 
                allow_major_repairs=True
            )
            
            # Create simplified session manually
            session_id = f"manual_{int(time.time() * 1000)}"
            
            # Create basic wizard session
            session = await self.wizard_service.initialize_wizard(
                bom_data=repair_result.repaired_data,
                mode=ConnectionMode.MANUAL,
                project_name=project_name or "Manual Project",
                preferences={
                    "auto_apply_high_confidence": False,
                    "minimum_confidence": 0.3,
                    "enable_pattern_detection": False,
                    "skip_validation": True
                }
            )
            
            return InitializationAttempt(
                level=InitializationLevel.MANUAL,
                status=InitializationStatus.SUCCESS,
                session_id=session.session_id,
                mode_used=ConnectionMode.MANUAL,
                success=True,
                error_message=None,
                components_processed=len(repair_result.repaired_data),
                features_available=["manual_connections"],
                features_unavailable=["ai_assistance", "pattern_detection", "validation"],
                duration_ms=0,
                repair_info=repair_result
            )
            
        except Exception as e:
            return InitializationAttempt(
                level=InitializationLevel.MANUAL,
                status=InitializationStatus.FAILED,
                session_id=None,
                mode_used=ConnectionMode.MANUAL,
                success=False,
                error_message=f"Manual initialization failed: {str(e)}",
                components_processed=0,
                features_available=[],
                features_unavailable=["manual_connections"],
                duration_ms=0,
                repair_info=None
            )
    
    async def _attempt_minimal_initialization(
        self, 
        bom_data: List[Dict[str, Any]], 
        project_name: Optional[str]
    ) -> InitializationAttempt:
        """Attempt minimal initialization with basic session."""
        try:
            # Emergency data repair
            repair_result = self.data_repair_service.repair_bom_data(
                bom_data, 
                target_quality=0.2, 
                allow_major_repairs=True
            )
            
            # Create in-memory minimal session
            session_id = f"minimal_{int(time.time() * 1000)}"
            
            # Just return basic session info without full wizard
            return InitializationAttempt(
                level=InitializationLevel.MINIMAL,
                status=InitializationStatus.PARTIAL_SUCCESS,
                session_id=session_id,
                mode_used=ConnectionMode.SKIP,
                success=True,
                error_message=None,
                components_processed=len(repair_result.repaired_data),
                features_available=["component_list", "basic_connections"],
                features_unavailable=["ai_assistance", "pattern_detection", "validation", "suggestions"],
                duration_ms=0,
                repair_info=repair_result
            )
            
        except Exception as e:
            return InitializationAttempt(
                level=InitializationLevel.MINIMAL,
                status=InitializationStatus.FAILED,
                session_id=None,
                mode_used=ConnectionMode.SKIP,
                success=False,
                error_message=f"Minimal initialization failed: {str(e)}",
                components_processed=0,
                features_available=[],
                features_unavailable=["component_list"],
                duration_ms=0,
                repair_info=None
            )
    
    async def _attempt_emergency_initialization(
        self, 
        bom_data: List[Dict[str, Any]], 
        project_name: Optional[str]
    ) -> InitializationAttempt:
        """Emergency initialization - always succeeds with synthetic data."""
        try:
            # Create emergency session with minimal synthetic data
            session_id = f"emergency_{int(time.time() * 1000)}"
            
            # Create synthetic component if no data
            if not bom_data:
                synthetic_data = [{
                    'reference': 'COMP_1',
                    'value': 'Unknown',
                    'description': 'Emergency component',
                    'type': 'unknown',
                    'footprint': 'Unknown'
                }]
            else:
                # Try emergency repair
                repair_result = self.data_repair_service.repair_bom_data(
                    bom_data, 
                    target_quality=0.1, 
                    allow_major_repairs=True
                )
                synthetic_data = repair_result.repaired_data
            
            return InitializationAttempt(
                level=InitializationLevel.EMERGENCY,
                status=InitializationStatus.EMERGENCY,
                session_id=session_id,
                mode_used=ConnectionMode.SKIP,
                success=True,
                error_message=None,
                components_processed=len(synthetic_data),
                features_available=["emergency_mode"],
                features_unavailable=["ai_assistance", "pattern_detection", "validation", "suggestions"],
                duration_ms=0,
                repair_info=None
            )
            
        except Exception as e:
            # This should never fail, but just in case
            return InitializationAttempt(
                level=InitializationLevel.EMERGENCY,
                status=InitializationStatus.FAILED,
                session_id=None,
                mode_used=ConnectionMode.SKIP,
                success=False,
                error_message=f"Emergency initialization failed: {str(e)}",
                components_processed=0,
                features_available=[],
                features_unavailable=["emergency_mode"],
                duration_ms=0,
                repair_info=None
            )
    
    async def _create_emergency_session(self, project_name: Optional[str]) -> InitializationAttempt:
        """Create absolute last resort emergency session."""
        session_id = f"emergency_fallback_{int(time.time() * 1000)}"
        
        return InitializationAttempt(
            level=InitializationLevel.EMERGENCY,
            status=InitializationStatus.EMERGENCY,
            session_id=session_id,
            mode_used=ConnectionMode.SKIP,
            success=True,
            error_message=None,
            components_processed=1,
            features_available=["emergency_fallback"],
            features_unavailable=["all_features"],
            duration_ms=0,
            repair_info=None
        )
    
    def _assess_data_quality(self, data: List[Dict[str, Any]]) -> float:
        """Quick assessment of data quality (0.0 - 1.0)."""
        if not data:
            return 0.0
        
        total_score = 0.0
        required_fields = ['reference', 'value', 'description']
        
        for component in data:
            if not isinstance(component, dict):
                continue
                
            component_score = 0.0
            for field in required_fields:
                value = component.get(field) or component.get(field.capitalize())
                if value and str(value).strip():
                    component_score += 1.0
            
            total_score += component_score / len(required_fields)
        
        return total_score / len(data)
    
    def _create_success_result(
        self, 
        attempts: List[InitializationAttempt], 
        final_attempt: InitializationAttempt
    ) -> ProgressiveInitResult:
        """Create successful initialization result."""
        return ProgressiveInitResult(
            success=True,
            session_id=final_attempt.session_id,
            final_level=final_attempt.level,
            final_status=final_attempt.status,
            mode_used=final_attempt.mode_used,
            attempts=attempts,
            components_count=final_attempt.components_processed,
            features_available=final_attempt.features_available,
            features_unavailable=final_attempt.features_unavailable,
            quality_score=final_attempt.repair_info.quality_score if final_attempt.repair_info else 0.5,
            diagnostic_info=self._create_diagnostic_info(attempts, final_attempt),
            fallback_options=self._create_fallback_options(final_attempt),
            user_message=self._create_success_message(final_attempt),
            recovery_suggestions=self._create_recovery_suggestions(final_attempt)
        )
    
    def _create_fallback_result(
        self, 
        attempts: List[InitializationAttempt], 
        final_attempt: InitializationAttempt
    ) -> ProgressiveInitResult:
        """Create fallback initialization result."""
        return ProgressiveInitResult(
            success=final_attempt.success,
            session_id=final_attempt.session_id,
            final_level=final_attempt.level,
            final_status=final_attempt.status,
            mode_used=final_attempt.mode_used,
            attempts=attempts,
            components_count=final_attempt.components_processed,
            features_available=final_attempt.features_available,
            features_unavailable=final_attempt.features_unavailable,
            quality_score=0.1,
            diagnostic_info=self._create_diagnostic_info(attempts, final_attempt),
            fallback_options=self._create_comprehensive_fallback_options(),
            user_message=self._create_fallback_message(attempts),
            recovery_suggestions=self._create_comprehensive_recovery_suggestions(attempts)
        )
    
    def _create_timeout_attempt(self, level: InitializationLevel) -> InitializationAttempt:
        """Create timeout attempt record."""
        return InitializationAttempt(
            level=level,
            status=InitializationStatus.FAILED,
            session_id=None,
            mode_used=ConnectionMode.SKIP,
            success=False,
            error_message="Initialization timed out",
            components_processed=0,
            features_available=[],
            features_unavailable=["all"],
            duration_ms=0,
            repair_info=None
        )
    
    def _create_error_attempt(self, level: InitializationLevel, error: str) -> InitializationAttempt:
        """Create error attempt record."""
        return InitializationAttempt(
            level=level,
            status=InitializationStatus.FAILED,
            session_id=None,
            mode_used=ConnectionMode.SKIP,
            success=False,
            error_message=error,
            components_processed=0,
            features_available=[],
            features_unavailable=["all"],
            duration_ms=0,
            repair_info=None
        )
    
    def _create_diagnostic_info(
        self, 
        attempts: List[InitializationAttempt], 
        final_attempt: InitializationAttempt
    ) -> Dict[str, Any]:
        """Create diagnostic information."""
        return {
            "total_attempts": len(attempts),
            "successful_attempts": sum(1 for a in attempts if a.success),
            "final_level": final_attempt.level.value,
            "final_status": final_attempt.status.value,
            "attempt_sequence": [a.level.value for a in attempts],
            "total_duration_ms": sum(a.duration_ms for a in attempts),
            "repair_applied": final_attempt.repair_info is not None,
            "components_processed": final_attempt.components_processed
        }
    
    def _create_fallback_options(self, attempt: InitializationAttempt) -> List[Dict[str, Any]]:
        """Create fallback options based on current state."""
        options = []
        
        if attempt.level != InitializationLevel.MANUAL:
            options.append({
                "title": "Switch to Manual Mode",
                "description": "Continue without AI assistance",
                "action": "manual_mode",
                "available": True
            })
        
        if attempt.level != InitializationLevel.MINIMAL:
            options.append({
                "title": "Use Basic Functionality",
                "description": "Proceed with limited features",
                "action": "minimal_mode",
                "available": True
            })
        
        options.append({
            "title": "Skip Connection Wizard",
            "description": "Go directly to schematic generation",
            "action": "skip_wizard",
            "available": True
        })
        
        return options
    
    def _create_comprehensive_fallback_options(self) -> List[Dict[str, Any]]:
        """Create comprehensive fallback options when all else fails."""
        return [
            {
                "title": "Manual Connection Entry",
                "description": "Define connections using simple forms",
                "action": "manual_entry",
                "available": True
            },
            {
                "title": "Use Component Templates",
                "description": "Start with pre-defined connection patterns",
                "action": "use_templates",
                "available": True
            },
            {
                "title": "Skip to Schematic Generation",
                "description": "Generate schematic without connections",
                "action": "skip_to_schematic",
                "available": True
            },
            {
                "title": "Edit Component Data",
                "description": "Fix data issues and retry",
                "action": "edit_data",
                "available": True
            }
        ]
    
    def _create_success_message(self, attempt: InitializationAttempt) -> str:
        """Create user-friendly success message."""
        if attempt.level == InitializationLevel.FULL:
            return "Connection Wizard initialized successfully with full AI assistance!"
        elif attempt.level == InitializationLevel.STANDARD:
            return "Connection Wizard initialized in standard mode."
        elif attempt.level == InitializationLevel.MANUAL:
            return "Connection Wizard initialized in manual mode."
        elif attempt.level == InitializationLevel.MINIMAL:
            return "Connection Wizard initialized with basic functionality."
        else:
            return "Emergency mode activated - limited functionality available."
    
    def _create_fallback_message(self, attempts: List[InitializationAttempt]) -> str:
        """Create user-friendly fallback message."""
        failed_levels = [a.level.value for a in attempts if not a.success]
        
        if len(failed_levels) > 2:
            return "Multiple initialization attempts failed. Using emergency fallback mode."
        else:
            return f"Standard initialization failed. Using fallback mode with reduced functionality."
    
    def _create_recovery_suggestions(self, attempt: InitializationAttempt) -> List[str]:
        """Create recovery suggestions based on attempt result."""
        suggestions = []
        
        if "ai_assistance" in attempt.features_unavailable:
            suggestions.append("For full features, ensure Ollama AI service is running")
        
        if "validation" in attempt.features_unavailable:
            suggestions.append("Component validation is disabled - review connections carefully")
        
        if attempt.components_processed == 0:
            suggestions.append("No components could be processed - check BOM file format")
        
        return suggestions
    
    def _create_comprehensive_recovery_suggestions(self, attempts: List[InitializationAttempt]) -> List[str]:
        """Create comprehensive recovery suggestions when everything fails."""
        return [
            "Check that your BOM file contains component references (R1, C1, U1, etc.)",
            "Ensure component values are specified (1K, 100nF, ATmega328P, etc.)",
            "Try uploading a different BOM file format (CSV, Excel)",
            "Use the manual connection entry option to define connections",
            "Contact support if issues persist"
        ]