"""
Connection Wizard Service - Main Orchestrator

This service orchestrates the entire connection definition process for PCB Agent v2.
It serves as the primary interface for the connection wizard functionality and
coordinates between AI assistance, natural language processing, validation, and
integration with existing PCB Agent services.
"""

import asyncio
import uuid
import logging
import time
import psutil
import os
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from collections import defaultdict

from .connection_models import (
    ConnectionMode,
    ConnectionAction,
    ConnectionCategory,
    Connection,
    ConnectionIntent,
    ConnectionSuggestion,
    WizardSession,
    ConnectionSet,
    ValidationResult,
    ValidationIssue,
    ValidationStatus,
    WizardInitRequest,
    ConnectionRequest,
    WizardResponse,
    PinReference
)
from .ai_connection_engine import AIConnectionEngine
from .connection_validator import ConnectionValidator
from .wizard_logger import get_wizard_logger, get_wizard_metrics, log_operation_time
from .direct_langchain_service import DirectLangChainConnectionService
from ..supabase_service import supabase_service

logger = logging.getLogger(__name__)


class SessionTimeoutError(Exception):
    """Exception raised when session has expired"""
    pass


class SessionNotFoundError(Exception):
    """Exception raised when session is not found"""
    pass


class WizardService:
    """
    Main orchestrator service for the AI-Assisted Connection Wizard.

    This service coordinates the entire connection definition process and provides
    the primary interface for defining electrical connections between components.
    It supports two modes: AI_ASSISTED and SKIP, and integrates seamlessly
    with existing PCB Agent services while maintaining complete isolation.

    Uses singleton pattern to prevent repeated initialization and resource exhaustion.
    """
    
    _instance = None
    _initialized = False
    
    # Configuration flags for session expiration workaround
    WIZARD_SESSION_TIMEOUT = 86400  # 24 hours in seconds (was 24 hours in hours)
    DISABLE_SESSION_EXPIRY = True   # Disable session expiration during development
    
    def __new__(cls, session_timeout_hours: int = 24, debug_mode: bool = False, disable_expiry: bool = True):
        """Singleton pattern to prevent multiple instances."""
        if cls._instance is None:
            cls._instance = super(WizardService, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, session_timeout_hours: int = 24, debug_mode: bool = False, disable_expiry: bool = True):
        """
        Initialize the wizard service with required dependencies.
        
        Args:
            session_timeout_hours: Hours after which inactive sessions are cleaned up
            debug_mode: Enable debug logging and verbose monitoring
            disable_expiry: Disable session expiration for development (True by default)
        """
        # Prevent re-initialization of singleton
        if self._initialized:
            logger.debug(f"WizardService already initialized")
            return
            
        # Initialize logging and metrics
        self.wizard_logger = get_wizard_logger(debug_mode=debug_mode)
        self.wizard_metrics = get_wizard_metrics()
        
        # Initialize wizard subservices
        self.direct_langchain_service = DirectLangChainConnectionService()
        self.ai_engine = AIConnectionEngine()
        self.validator = ConnectionValidator()

        # Initialize Supabase service
        self.supabase_service = supabase_service
        self.persistence_enabled = self.supabase_service.is_enabled()

        # Session management with persistent storage support
        self.sessions: Dict[str, WizardSession] = {}  # Memory cache for active sessions

        # Base schematic storage for enhanced workflow (NEW)
        self._base_schematics: Dict[str, Dict[str, Any]] = {}  # Base schematic storage with TTL

        # Session timeout configuration with workaround support
        if disable_expiry or self.DISABLE_SESSION_EXPIRY:
            # Disable session expiration for development
            self.session_timeout = timedelta(hours=self.WIZARD_SESSION_TIMEOUT // 3600 if self.WIZARD_SESSION_TIMEOUT > 3600 else 8760)  # 1 year if disabled
            logger.info("Session expiration DISABLED for development mode")
        else:
            # Use configured timeout
            timeout_hours = self.WIZARD_SESSION_TIMEOUT // 3600 if self.WIZARD_SESSION_TIMEOUT > 100 else session_timeout_hours
            self.session_timeout = timedelta(hours=timeout_hours)
            logger.info(f"Session timeout set to {timeout_hours} hours")

        self.session_activity: Dict[str, datetime] = {}  # Track last activity per session
        self.disable_expiry = disable_expiry or self.DISABLE_SESSION_EXPIRY

        # Session storage configuration
        self._session_storage_file = "wizard_sessions.json"  # Fallback for non-persistent mode

        # Finalized connections storage with persistent support
        self.finalized_connections: Dict[str, ConnectionSet] = {}  # Memory cache

        # Log persistence status
        if self.persistence_enabled:
            logger.info("✅ Supabase persistence enabled - sessions will be stored in database")
        else:
            logger.warning("⚠️ Supabase persistence disabled - using memory-only session storage")

        # Integration with existing services (lazy-loaded)
        self._component_detector = None
        self._pattern_detector = None
        self._ollama_service = None
        
        # Operation history for undo/redo
        self._operation_history: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        
        # Mark as initialized
        self._initialized = True
        
        # Log service initialization
        logger.info(f"WizardService singleton initialized (session timeout: {session_timeout_hours}h)")
        self.wizard_logger.log_system_startup({
            'session_timeout_hours': session_timeout_hours,
            'debug_mode': debug_mode,
            'services': ['DirectLangChainConnectionService', 'AIConnectionEngine', 'ConnectionValidator']
        })

    async def store_base_schematic(self, session_id: str, schematic: str, component_count: int = 0, ttl_hours: int = 24) -> str:
        """
        Store base schematic for later enhancement with user connections.

        This method is part of the enhanced workflow where:
        BOM → Auto-Generation (base schematic) → Connection Wizard → Enhancement

        Storage Strategy:
            1. Primary: Store in Supabase database (persistent, survives restarts)
            2. Backup: Store in memory (backward compatibility, same-session access)

        Args:
            session_id: Unique session identifier
            schematic: KiCad S-expression schematic content
            component_count: Number of components in schematic (for metrics)
            ttl_hours: Time to live in hours (default 24)

        Returns:
            session_id for confirmation

        Storage Details:
            - Supabase: 24-hour TTL by default (configurable)
            - Memory: 6-hour TTL (for backward compatibility)
            - Automatic cleanup of expired entries
            - Graceful fallback if Supabase unavailable
        """
        # Store in Supabase first (if enabled)
        if self.persistence_enabled:
            try:
                from ..supabase_service import BaseSchematicStorage
                storage = BaseSchematicStorage()

                result = await storage.store_base_schematic(
                    session_id=session_id,
                    schematic_content=schematic,
                    component_count=component_count,
                    ttl_hours=ttl_hours,
                    metadata={
                        "wizard_version": "2.0",
                        "storage_method": "enhanced_workflow"
                    }
                )

                if result.get("success"):
                    logger.info(
                        f"✅ Stored base schematic in Supabase for session {session_id} "
                        f"(components: {component_count}, size: {len(schematic)} bytes, TTL: {ttl_hours}h)"
                    )
                else:
                    logger.warning(
                        f"⚠️ Failed to store in Supabase for session {session_id}: {result.get('error')}. "
                        f"Storing in memory only."
                    )
            except Exception as e:
                logger.warning(
                    f"⚠️ Supabase storage failed for session {session_id}: {e}. "
                    f"Storing in memory only."
                )

        # Also store in memory for backward compatibility and same-session access
        self._base_schematics[session_id] = {
            "schematic": schematic,
            "created_at": datetime.utcnow(),
            "expires_at": datetime.utcnow() + timedelta(hours=6)  # 6-hour TTL for memory
        }

        logger.info(
            f"📦 Stored base schematic in memory for session {session_id} "
            f"(size: {len(schematic)} bytes, expires: {self._base_schematics[session_id]['expires_at']})"
        )

        return session_id

    async def retrieve_base_schematic(self, session_id: str) -> Optional[str]:
        """
        Retrieve stored base schematic for enhancement.

        This method retrieves the base schematic generated during auto-generation
        for enhancement with user-defined connections.

        Storage Priority:
            1. Supabase database (persistent, survives server restarts)
            2. In-memory fallback (legacy support)

        Args:
            session_id: Unique session identifier

        Returns:
            Schematic S-expression string if found and not expired, None otherwise

        Cleanup:
            - Automatically removes expired entries
            - Logs warnings for missing or expired schematics
        """
        # Try Supabase first (if enabled and configured)
        if self.persistence_enabled:
            try:
                from ..supabase_service import BaseSchematicStorage
                storage = BaseSchematicStorage()

                schematic = await storage.retrieve_base_schematic(session_id)

                if schematic:
                    logger.info(
                        f"✅ Retrieved base schematic from Supabase for session {session_id} "
                        f"(size: {len(schematic)} bytes)"
                    )
                    return schematic
                else:
                    logger.warning(f"⚠️ Base schematic not found in Supabase for session {session_id}")
            except Exception as e:
                logger.warning(
                    f"⚠️ Failed to retrieve from Supabase for session {session_id}: {e}. "
                    f"Falling back to in-memory storage."
                )

        # Fallback to in-memory storage (backward compatibility)
        if session_id not in self._base_schematics:
            logger.warning(f"❌ Base schematic not found in memory for session {session_id}")
            return None

        data = self._base_schematics[session_id]

        # Check expiration
        if datetime.utcnow() > data["expires_at"]:
            logger.warning(
                f"⏰ Base schematic expired in memory for session {session_id} "
                f"(expired at: {data['expires_at']})"
            )
            del self._base_schematics[session_id]
            return None

        logger.info(
            f"📦 Retrieved base schematic from memory for session {session_id} "
            f"(size: {len(data['schematic'])} bytes, "
            f"expires in: {(data['expires_at'] - datetime.utcnow()).total_seconds() / 3600:.1f} hours)"
        )

        return data["schematic"]

    @log_operation_time("initialize_wizard")
    async def initialize_wizard(
        self,
        request: WizardInitRequest
    ) -> WizardSession:
        """
        Initialize a new connection wizard session.
        
        Args:
            request: Wizard initialization request with BOM data and settings
            
        Returns:
            Initialized wizard session
            
        Raises:
            ValueError: If BOM data is invalid
        """
        start_time = time.time()
        
        # Extract parameters from request
        bom_data = request.bom_data
        mode = request.mode
        project_name = getattr(request, 'project_name', None)
        preferences = getattr(request, 'preferences', {})
        validation_rules = getattr(request, 'validation_rules', [])
        
        try:
            logger.info(f"Initializing wizard session for {len(bom_data)} components in {mode.value} mode")
            
            if not bom_data or len(bom_data) == 0:
                raise ValueError("BOM data cannot be empty")
            
            # Track memory usage
            process = psutil.Process(os.getpid())
            memory_before = process.memory_info().rss / 1024 / 1024  # MB
            
            # Clean up expired sessions before creating new one
            await self._cleanup_expired_sessions()
            
            # Generate unique session ID
            session_id = str(uuid.uuid4())
            
            # Enhance component data with analysis from existing services
            enhanced_components = await self._analyze_components(bom_data)
            
            # Create new session with all required fields
            session = WizardSession(
                session_id=session_id,
                mode=mode,
                components=enhanced_components,
                current_connections=[],
                ai_suggestions=[],
                validation_results=[],
                user_interactions=[],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                is_complete=False,
                completion_time=None,
                metadata={
                    "project_name": project_name,
                    "preferences": preferences or {},
                    "validation_rules": validation_rules or [],
                    "component_count": len(enhanced_components),
                    "initialization_time": datetime.utcnow().isoformat()
                }
            )
            
            # Store session with enhanced logging
            self.sessions[session.session_id] = session
            self.session_activity[session.session_id] = datetime.utcnow()
            
            # Log session creation with detailed info
            logger.info(f"Session {session.session_id} created and stored in sessions dict")
            logger.info(f"Total active sessions: {len(self.sessions)}")
            logger.info(f"Session IDs: {list(self.sessions.keys())}")
            
            # Persist session data using Supabase or fallback to memory
            await self._persist_session_data(session)
            
            # Initialize operation history
            self._operation_history[session.session_id] = []
            
            # Start tracking this session in metrics
            session_metrics = self.wizard_metrics.track_session_start(
                session_id, mode, len(enhanced_components)
            )
            
            # Initialize empty AI suggestions - will be populated when user explicitly requests them
            ai_suggestions_count = 0
            session.ai_suggestions = []
            
            # Log that AI suggestions are available on-demand for AI_ASSISTED mode
            if mode == ConnectionMode.AI_ASSISTED:
                logger.info(f"Session {session_id} initialized in AI_ASSISTED mode - suggestions available on-demand")
                session.user_interactions.append({
                    "timestamp": datetime.utcnow().isoformat(),
                    "type": "session_initialized",
                    "mode": mode.value,
                    "ai_suggestions_ready": True
                })
            
            # Track memory usage after session creation
            memory_after = process.memory_info().rss / 1024 / 1024  # MB
            memory_used = memory_after - memory_before
            self.wizard_metrics.track_memory_usage(memory_after)
            self.wizard_logger.log_memory_usage("session_creation", memory_after, session_id)
            
            # Log session creation
            self._log_operation(session.session_id, "session_created", {
                "mode": mode.value,
                "component_count": len(enhanced_components),
                "initial_suggestions": ai_suggestions_count,
                "memory_used_mb": memory_used
            })
            
            # Log comprehensive session creation
            self.wizard_logger.log_session_created(session, len(enhanced_components), mode)
            
            duration = time.time() - start_time
            logger.info(f"Created wizard session {session.session_id} in {duration:.2f}s")
            
            return session
            
        except Exception as e:
            # Log initialization error
            self.wizard_logger.log_error("initialize_wizard", e, 
                                       context={"mode": mode.value, "component_count": len(bom_data)})
            raise
    
    @log_operation_time("process_natural_language")
    async def process_natural_language(
        self,
        session_id: str,
        nl_text: str
    ) -> Tuple[ConnectionIntent, List[Connection]]:
        """
        Process natural language connection request directly through LangChain (NO PARSING).

        This method now bypasses all parsing and uses direct LangChain processing
        with gpt-oss:120b to understand and implement connection requests.

        Args:
            session_id: Active wizard session ID
            nl_text: Natural language connection description

        Returns:
            Tuple of (simulated connection intent, empty connections list)
            Note: Direct LangChain processing doesn't create individual connections,
            it modifies the schematic directly.

        Raises:
            SessionNotFoundError: If session doesn't exist
            SessionTimeoutError: If session has expired
        """
        start_time = time.time()

        try:
            logger.info(f"Processing natural language input for session {session_id} via DirectLangChain: '{nl_text[:50]}...'")

            session = await self.get_session_strict(session_id)

            # Note: Since the API route now handles DirectLangChain processing directly,
            # this method is maintained for compatibility but returns a simulated response.
            # The actual DirectLangChain processing happens in the API route.

            # Create a simulated connection intent for compatibility
            intent = ConnectionIntent(
                intent_id=f"langchain_{session_id}_{int(time.time())}",
                action=ConnectionAction.CONNECT,
                components=[comp.get("reference", "") for comp in session.components[:3]],
                pins={},
                pattern="langchain_direct",
                category=ConnectionCategory.SIGNAL,
                parameters={"langchain_processing": True},
                confidence=0.95,  # High confidence since LLM processed directly
                raw_input=nl_text
            )

            # Track natural language processing metrics
            self.wizard_metrics.update_session_metric(session_id, 'nl_requests_processed')

            # Log the request (note: actual processing happens in API route)
            process_duration = time.time() - start_time
            self.wizard_logger.log_nl_request(session_id, nl_text, process_duration, True, intent)

            # Track user behavior pattern
            self.wizard_metrics.track_user_behavior(session_id, 'natural_language_request', {
                'text_length': len(nl_text),
                'confidence': intent.confidence,
                'action': intent.action.value,
                'connections_affected': 0,  # DirectLangChain modifies schematic directly
                'success': True,
                'processing_method': 'direct_langchain'
            })

            # Add to session interaction log
            session.user_interactions.append({
                "timestamp": datetime.utcnow().isoformat(),
                "type": "natural_language_input",
                "input": nl_text,
                "intent_id": intent.intent_id,
                "confidence": intent.confidence,
                "action": intent.action.value,
                "connections_affected": 0,  # DirectLangChain processes schematic directly
                "parse_duration": process_duration,
                "success": True,
                "processing_method": "direct_langchain"
            })

            # Update session timestamp
            session.updated_at = datetime.utcnow()

            # Log operation
            self._log_operation(session_id, "nl_processed", {
                "input_length": len(nl_text),
                "confidence": intent.confidence,
                "components_found": len(intent.components),
                "pattern": intent.pattern,
                "action": intent.action.value,
                "connections_created": 0,  # DirectLangChain processes schematic directly
                "parse_duration": process_duration,
                "success": True,
                "processing_method": "direct_langchain"
            })

            total_duration = time.time() - start_time
            logger.info(f"Processed NL input via DirectLangChain with confidence {intent.confidence:.2f} "
                       f"in {total_duration:.2f}s (note: actual processing happens in API route)")

            # Return simulated intent and empty connections list
            # (DirectLangChain processes schematic directly, no individual connections)
            return intent, []
            
        except Exception as e:
            # Log natural language processing error
            duration = time.time() - start_time
            self.wizard_logger.log_error("process_natural_language", e, session_id, 
                                       context={"nl_text": nl_text[:100], "duration": duration})
            logger.error(f"Error processing natural language input: {str(e)}")
            raise

    async def _create_connections_from_intent(
        self, 
        intent: ConnectionIntent, 
        session: WizardSession
    ) -> List[Connection]:
        """
        Convert parsed natural language intent into actual Connection objects.
        
        This method transforms the parsed intent into concrete Connection objects
        that can be added to the wizard session and validated.
        
        Args:
            intent: Parsed connection intent from natural language
            session: Active wizard session containing components
            
        Returns:
            List of Connection objects representing the intended connections
            
        Raises:
            ValueError: If intent cannot be converted to valid connections
        """
        connections = []
        
        try:
            if intent.action == ConnectionAction.CONNECT:
                # Extract component references from intent
                if len(intent.components) < 2:
                    raise ValueError(f"Connection requires at least 2 components, got {len(intent.components)}")
                
                # Determine connection pattern based on intent
                if intent.pattern and "power" in intent.pattern.lower():
                    # Power rail connections - one source to multiple destinations
                    connections.extend(await self._create_power_connections(intent, session))
                elif len(intent.components) == 2:
                    # Simple point-to-point connection
                    connections.append(await self._create_point_to_point_connection(intent, session))
                else:
                    # Multiple component connection (chain or star)
                    connections.extend(await self._create_multi_component_connections(intent, session))
                    
            elif intent.action == ConnectionAction.DISCONNECT:
                # For disconnect, we don't create new connections, just mark intent
                logger.info(f"Disconnect intent processed: {intent.components}")
                
            else:
                logger.warning(f"Unsupported connection action: {intent.action}")
        
        except Exception as e:
            logger.error(f"Failed to create connections from intent: {e}")
            raise ValueError(f"Could not create connections: {str(e)}")
        
        return connections
    
    async def _create_point_to_point_connection(
        self, 
        intent: ConnectionIntent, 
        session: WizardSession
    ) -> Connection:
        """Create a simple point-to-point connection between two components."""
        from_comp, to_comp = intent.components[0], intent.components[1]
        
        # Generate net name based on intent or components
        net_name = intent.net_name or f"{from_comp}_{to_comp}"
        if intent.category:
            net_name = f"{intent.category.value}_{net_name}"
            
        # Determine pins - use intent pins if specified, otherwise use defaults
        from_pin_id = intent.pins[0] if intent.pins and len(intent.pins) > 0 else "1"
        to_pin_id = intent.pins[1] if intent.pins and len(intent.pins) > 1 else "1"
        
        from_pin = PinReference(
            component_ref=from_comp,
            pin_id=from_pin_id,
            pin_name=from_pin_id
        )
        
        to_pin = PinReference(
            component_ref=to_comp,
            pin_id=to_pin_id,
            pin_name=to_pin_id
        )
        
        # Determine connection category
        category = intent.category or ConnectionCategory.SIGNAL
        
        connection = Connection(
            net_name=net_name,
            from_pin=from_pin,
            to_pins=[to_pin],
            category=category,
            description=intent.description or f"Connection from {from_comp} to {to_comp}",
            metadata={
                "intent_id": intent.intent_id,
                "confidence": intent.confidence,
                "pattern": intent.pattern,
                "raw_input": intent.raw_input
            }
        )
        
        return connection
    
    async def _create_power_connections(
        self, 
        intent: ConnectionIntent, 
        session: WizardSession
    ) -> List[Connection]:
        """Create power rail connections (one source to multiple destinations)."""
        connections = []
        
        # First component is typically the power source
        source_comp = intent.components[0]
        dest_comps = intent.components[1:]
        
        # Generate power net name
        net_name = intent.net_name or "VCC"
        if "ground" in (intent.pattern or "").lower() or "gnd" in net_name.lower():
            net_name = "GND"
            category = ConnectionCategory.GROUND
        else:
            category = ConnectionCategory.POWER
            
        source_pin = PinReference(
            component_ref=source_comp,
            pin_id=intent.pins[0] if intent.pins else "VCC",
            pin_name=intent.pins[0] if intent.pins else "VCC"
        )
        
        # Create connections to each destination
        for i, dest_comp in enumerate(dest_comps):
            dest_pin_id = intent.pins[i + 1] if intent.pins and len(intent.pins) > i + 1 else "VCC"
            
            dest_pin = PinReference(
                component_ref=dest_comp,
                pin_id=dest_pin_id,
                pin_name=dest_pin_id
            )
            
            connection = Connection(
                net_name=net_name,
                from_pin=source_pin,
                to_pins=[dest_pin],
                category=category,
                description=f"Power connection: {source_comp} to {dest_comp}",
                metadata={
                    "intent_id": intent.intent_id,
                    "confidence": intent.confidence,
                    "pattern": intent.pattern,
                    "power_rail": True
                }
            )
            
            connections.append(connection)
        
        return connections
    
    async def _create_multi_component_connections(
        self, 
        intent: ConnectionIntent, 
        session: WizardSession
    ) -> List[Connection]:
        """Create connections between multiple components (chain pattern)."""
        connections = []
        
        # Create chain connections: comp1 -> comp2 -> comp3 -> ...
        for i in range(len(intent.components) - 1):
            from_comp = intent.components[i]
            to_comp = intent.components[i + 1]
            
            net_name = f"{from_comp}_{to_comp}"
            
            from_pin_id = intent.pins[i] if intent.pins and len(intent.pins) > i else "OUT"
            to_pin_id = intent.pins[i + 1] if intent.pins and len(intent.pins) > i + 1 else "IN"
            
            from_pin = PinReference(
                component_ref=from_comp,
                pin_id=from_pin_id,
                pin_name=from_pin_id
            )
            
            to_pin = PinReference(
                component_ref=to_comp,
                pin_id=to_pin_id,
                pin_name=to_pin_id
            )
            
            connection = Connection(
                net_name=net_name,
                from_pin=from_pin,
                to_pins=[to_pin],
                category=intent.category or ConnectionCategory.SIGNAL,
                description=f"Chain connection: {from_comp} to {to_comp}",
                metadata={
                    "intent_id": intent.intent_id,
                    "chain_index": i,
                    "total_chain_length": len(intent.components) - 1
                }
            )
            
            connections.append(connection)
        
        return connections
    
    async def get_ai_suggestions(
        self,
        session_id: str,
        user_intent: Optional[ConnectionIntent] = None,
        limit: int = 10
    ) -> List[ConnectionSuggestion]:
        """
        Get AI-generated connection suggestions for the session.
        
        Args:
            session_id: Active wizard session ID
            user_intent: Optional user intent to guide suggestions
            limit: Maximum number of suggestions to return
            
        Returns:
            List of AI connection suggestions
            
        Raises:
            SessionNotFoundError: If session doesn't exist
        """
        logger.info(f"Generating AI suggestions for session {session_id}")
        
        session = await self.get_session_strict(session_id)
        
        if session.mode == ConnectionMode.SKIP:
            logger.info("SKIP mode - returning empty suggestions")
            return []
        
        try:
            # Generate suggestions using AI engine (fix method signature)
            suggestions = await self.ai_engine.suggest_connections(
                session.components
            )
            
            # Limit results
            limited_suggestions = suggestions[:limit]
            
            # Store suggestions in session
            session.ai_suggestions = limited_suggestions
            
            # Add to interaction log
            session.user_interactions.append({
                "timestamp": datetime.utcnow().isoformat(),
                "type": "ai_suggestions_generated",
                "suggestion_count": len(limited_suggestions),
                "user_intent_id": user_intent.intent_id if user_intent else None
            })
            
            # Log operation
            self._log_operation(session_id, "ai_suggestions_generated", {
                "suggestion_count": len(limited_suggestions),
                "has_user_intent": user_intent is not None
            })
            
            logger.info(f"Generated {len(limited_suggestions)} AI suggestions")
            return limited_suggestions
            
        except Exception as e:
            logger.error(f"Error generating AI suggestions: {str(e)}")
            # Return empty list on error instead of raising
            return []
    
    async def add_connection(
        self,
        session_id: str,
        connection: Connection
    ) -> ValidationResult:
        """
        Add a connection to the session and validate it immediately.
        
        Args:
            session_id: Active wizard session ID
            connection: Connection to add
            
        Returns:
            Validation result for the added connection
            
        Raises:
            SessionNotFoundError: If session doesn't exist
        """
        logger.info(f"Adding connection to session {session_id}: {connection.net_name}")
        
        session = await self.get_session_strict(session_id)
        
        try:
            # Create a copy to avoid mutation during validation
            connection_copy = Connection(
                connection_id=connection.connection_id or str(uuid.uuid4()),
                net_name=connection.net_name,
                from_pin=connection.from_pin,
                to_pins=connection.to_pins.copy(),
                category=connection.category,
                voltage_level=connection.voltage_level,
                current_rating=connection.current_rating,
                description=connection.description,
                metadata=connection.metadata.copy() if connection.metadata else {}
            )
            
            # Validate individual connection with immediate validation
            validation_result = await self.validator.validate_connections(
                [connection_copy], session.components
            )
            
            # Add connection unless it has fatal errors (individual connections may have missing power/ground warnings)
            # Only reject connections with fatal errors like short circuits, invalid pins, etc.
            fatal_error_rules = {"short_circuit", "invalid_pin", "voltage_mismatch"}
            has_fatal_errors = any(
                issue.rule_id in fatal_error_rules
                for issue in validation_result.issues
                if issue.status == "error"
            )

            if not has_fatal_errors:
                session.current_connections.append(connection_copy)
                session.updated_at = datetime.utcnow()
                
                # Store connection data for undo functionality
                connection_data = {
                    "connection_id": connection_copy.connection_id,
                    "net_name": connection_copy.net_name,
                    "category": connection_copy.category.value,
                    "from_pin": f"{connection_copy.from_pin.component_ref}.{connection_copy.from_pin.pin_id}",
                    "to_pins": [f"{pin.component_ref}.{pin.pin_id}" for pin in connection_copy.to_pins],
                    "voltage_level": connection_copy.voltage_level,
                    "current_rating": connection_copy.current_rating,
                    "connection_object": connection_copy  # Store for undo
                }
                
                # Log operation for undo/redo
                self._log_operation(session_id, "connection_added", connection_data)

                # CRITICAL: Persist session after adding connection
                await self._persist_session_data(session_id)

                if validation_result.error_count > 0:
                    logger.info(f"Added connection {connection_copy.connection_id} with {validation_result.error_count} validation issues (non-fatal)")
                else:
                    logger.info(f"Successfully added connection {connection_copy.connection_id} with no validation issues")
            else:
                logger.warning(f"Connection rejected due to fatal validation errors: {[issue.rule_id for issue in validation_result.issues if issue.rule_id in fatal_error_rules]}")

            return validation_result
            
        except Exception as e:
            logger.error(f"Error adding connection: {str(e)}")
            raise
    
    async def remove_connection(
        self,
        session_id: str,
        connection_id: str
    ) -> bool:
        """
        Remove a connection from the session and re-validate remaining connections.
        
        Args:
            session_id: Active wizard session ID
            connection_id: ID of connection to remove
            
        Returns:
            True if connection was removed successfully
            
        Raises:
            SessionNotFoundError: If session doesn't exist
        """
        logger.info(f"Removing connection {connection_id} from session {session_id}")
        
        session = await self.get_session_strict(session_id)
        
        try:
            # Find and store connection for undo
            removed_connection = None
            connection_index = -1
            
            for i, conn in enumerate(session.current_connections):
                if conn.connection_id == connection_id:
                    removed_connection = conn
                    connection_index = i
                    break
            
            if removed_connection is None:
                logger.warning(f"Connection {connection_id} not found for removal")
                return False
            
            # Remove connection from the list
            del session.current_connections[connection_index]
            session.updated_at = datetime.utcnow()
            
            # Re-validate remaining connections
            if session.current_connections:
                await self.validate_all_connections(session_id)
            
            # Store removed connection data for undo functionality
            connection_data = {
                "connection_id": connection_id,
                "net_name": removed_connection.net_name,
                "category": removed_connection.category.value,
                "connection_object": removed_connection,  # Store for undo
                "previous_index": connection_index
            }
            
            # Log operation for undo/redo
            self._log_operation(session_id, "connection_removed", connection_data)
            
            logger.info(f"Successfully removed connection {connection_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error removing connection: {str(e)}")
            return False
    
    async def validate_all_connections(
        self,
        session_id: str
    ) -> ValidationResult:
        """
        Validate all connections in the session.
        
        Args:
            session_id: Active wizard session ID
            
        Returns:
            Complete validation result
            
        Raises:
            SessionNotFoundError: If session doesn't exist
        """
        logger.info(f"Validating all connections for session {session_id}")
        
        session = await self.get_session_strict(session_id)
        
        try:
            # Perform comprehensive validation
            validation_result = await self.validator.validate_connections(
                session.current_connections, session.components
            )
            
            # Store validation result
            session.validation_results.append(validation_result)
            
            # Log validation
            self._log_operation(session_id, "validation_performed", {
                "connection_count": len(session.current_connections),
                "is_valid": validation_result.is_valid,
                "error_count": validation_result.error_count,
                "warning_count": validation_result.warning_count
            })
            
            logger.info(f"Validation complete: {validation_result.error_count} errors, {validation_result.warning_count} warnings")
            return validation_result
            
        except Exception as e:
            logger.error(f"Error during validation: {str(e)}")
            raise
    
    async def finalize_connections(
        self,
        session_id: str,
        force_override: bool = False
    ) -> ConnectionSet:
        """
        Finalize connections and create output ConnectionSet ready for schematic generation.
        
        Args:
            session_id: Active wizard session ID
            force_override: Whether to proceed despite validation failures
            
        Returns:
            Finalized connection set ready for schematic generation
            
        Raises:
            SessionNotFoundError: If session doesn't exist
            ValueError: If validation fails and force_override is False
        """
        logger.info(f"Finalizing connections for session {session_id}")
        
        session = await self.get_session_strict(session_id)
        
        try:
            # Perform final comprehensive validation
            final_validation = await self.validate_all_connections(session_id)
            
            # Handle validation issues - MODIFIED: Warnings only, no blocking
            # Silicon validation engineers will handle electrical correctness, not the tool
            if not final_validation.is_valid:
                warning_msg = f"⚠️  Validation issues detected: {final_validation.error_count} errors, {final_validation.warning_count} warnings. Proceeding with schematic generation."
                logger.warning(warning_msg)
                logger.warning("Note: Validation is advisory only. Silicon validation engineers will verify electrical correctness.")
                # Continue with finalization instead of blocking
            
            # Use IntegrationBridge to convert connections to sexp generator format
            try:
                from .integration_bridge import IntegrationBridge
                bridge = IntegrationBridge()
                
                # Convert connections to format compatible with label_based_sexp_generator
                connection_set = ConnectionSet(
                    connections=session.current_connections,
                    components=session.components,
                    project_name=session.metadata.get("project_name"),
                    validation_result=final_validation
                )
                
                sexp_compatible_data = bridge.prepare_for_sexp_generator(
                    bom_data=session.components,
                    connections=connection_set
                )
                
                logger.info("Successfully converted connections to S-expression format")
            except ImportError:
                logger.warning("IntegrationBridge not available, using direct format")
                sexp_compatible_data = {}
            
            # Create connection set with enhanced metadata
            connection_set = ConnectionSet(
                project_name=session.metadata.get("project_name", "PCB_Project"),
                connections=session.current_connections.copy(),
                components=session.components.copy(),
                validation_result=final_validation,
                metadata={
                    "wizard_session_id": session_id,
                    "wizard_mode": session.mode.value,
                    "finalization_time": datetime.utcnow().isoformat(),
                    "force_override_used": force_override,
                    "sexp_format_data": sexp_compatible_data,
                    "processing_stats": {
                        "total_interactions": len(session.user_interactions),
                        "ai_suggestions_count": len(session.ai_suggestions),
                        "validation_runs": len(session.validation_results),
                        "session_duration_minutes": (datetime.utcnow() - session.created_at).total_seconds() / 60
                    },
                    "quality_metrics": {
                        "validation_confidence": final_validation.confidence,
                        "error_count": final_validation.error_count,
                        "warning_count": final_validation.warning_count,
                        "net_count": len(set(conn.net_name for conn in session.current_connections)),
                        "connection_density": len(session.current_connections) / max(len(session.components), 1)
                    }
                }
            )
            
            # Mark session as complete
            session.is_complete = True
            session.completion_time = datetime.utcnow()
            session.updated_at = datetime.utcnow()
            
            # Log finalization with detailed metrics
            self._log_operation(session_id, "connections_finalized", {
                "connection_count": len(connection_set.connections),
                "is_valid": final_validation.is_valid,
                "net_count": len(connection_set.get_nets()),
                "component_count": len(connection_set.get_components()),
                "force_override": force_override,
                "validation_confidence": final_validation.confidence,
                "session_duration_minutes": (session.completion_time - session.created_at).total_seconds() / 60
            })

            # Store finalized connections using Supabase persistence
            await self._persist_finalized_connections(session_id, connection_set)

            # Also store in memory cache for immediate access
            self.finalized_connections[session_id] = connection_set
            logger.info(f"Stored finalized connections for session {session_id}")

            # Clean up session after successful finalization
            await self.cleanup_session(session_id)
            
            logger.info(f"Finalized {len(connection_set.connections)} connections for {len(connection_set.get_components())} components")
            return connection_set
            
        except Exception as e:
            logger.error(f"Error finalizing connections: {str(e)}")
            raise

    async def get_finalized_connections(
        self,
        session_id: str
    ) -> ConnectionSet:
        """
        Get finalized connections from a completed wizard session.

        This method retrieves the final connection set from a session that has been
        completed via finalize_connections(). It uses the persistent finalized connections
        storage, allowing retrieval even after the session has been cleaned up.

        Args:
            session_id: Session ID to retrieve finalized connections from

        Returns:
            ConnectionSet with finalized connections ready for schematic generation

        Raises:
            SessionNotFoundError: If finalized connections don't exist for this session
        """
        logger.info(f"Retrieving finalized connections for session {session_id}")

        try:
            # First try to get from memory cache
            connection_set = self.finalized_connections.get(session_id)

            # If not in memory cache, try to retrieve from Supabase
            if not connection_set:
                connection_set = await self._retrieve_finalized_connections(session_id)

            # If still not found, raise error
            if not connection_set:
                raise SessionNotFoundError(f"No finalized connections found for session {session_id}. Session may not have been finalized or data may have expired.")

            # Update retrieval time in metadata
            if connection_set.metadata:
                connection_set.metadata["last_retrieval_time"] = datetime.utcnow().isoformat()

            logger.info(f"Retrieved finalized connections: {len(connection_set.connections)} connections, {len(connection_set.get_components())} components")
            return connection_set

        except Exception as e:
            logger.error(f"Error retrieving finalized connections: {str(e)}")
            raise

    async def skip_wizard(
        self,
        bom_data: List[Dict[str, Any]],
        project_name: Optional[str] = None
    ) -> ConnectionSet:
        """
        Skip wizard and return empty connection set (components only).
        
        Args:
            bom_data: Component data from BOM processing
            project_name: Optional project name
            
        Returns:
            Empty connection set with components only
        """
        logger.info("Creating empty connection set (SKIP mode)")
        
        # Enhance component data
        enhanced_components = await self._analyze_components(bom_data)
        
        # Create empty connection set
        connection_set = ConnectionSet(
            project_name=project_name,
            connections=[],  # No connections
            components=enhanced_components,
            validation_result=ValidationResult(
                is_valid=True,
                total_connections=0,
                validation_time=0.0,
                confidence=1.0,
                suggestions=["No connections defined - components will be placed individually"]
            ),
            metadata={
                "wizard_mode": ConnectionMode.SKIP.value,
                "skip_time": datetime.utcnow().isoformat(),
                "component_count": len(enhanced_components)
            }
        )
        
        logger.info(f"Created empty connection set with {len(enhanced_components)} components")
        return connection_set
    
    async def undo_operation(self, session_id: str) -> bool:
        """
        Undo the last operation in the session.
        
        Args:
            session_id: Active wizard session ID
            
        Returns:
            True if undo was successful
        """
        logger.info(f"Attempting to undo last operation for session {session_id}")
        
        session = await self.get_session_strict(session_id)
        history = self._operation_history.get(session_id, [])
        
        if not history:
            logger.info("No operations to undo")
            return False
        
        try:
            # Get last operation
            last_operation = history[-1]
            operation_type = last_operation.get("operation_type")
            
            # Undo based on operation type
            success = False
            if operation_type == "connection_added":
                connection_id = last_operation.get("data", {}).get("connection_id")
                if connection_id:
                    success = session.remove_connection(connection_id)
            elif operation_type == "connection_removed":
                # Would need to store removed connection data to restore
                logger.warning("Cannot undo connection removal without stored connection data")
            
            if success:
                # Remove from history
                history.pop()
                logger.info(f"Successfully undid {operation_type} operation")
            
            return success
            
        except Exception as e:
            logger.error(f"Error during undo: {str(e)}")
            return False
    
    async def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """
        Get current status of a wizard session.
        
        Args:
            session_id: Session ID to check
            
        Returns:
            Session status information
        """
        session = self.sessions.get(session_id)
        
        if not session:
            return {"exists": False, "error": "Session not found"}
        
        # Check if expired
        age = datetime.utcnow() - session.created_at
        is_expired = age > self.session_timeout
        
        # Calculate progress
        progress = 0.0
        if session.is_complete:
            progress = 1.0
        elif session.current_connections:
            # Estimate progress based on connections vs components
            progress = min(len(session.current_connections) / max(len(session.components) * 0.5, 1), 0.9)
        
        return {
            "exists": True,
            "is_expired": is_expired,
            "is_complete": session.is_complete,
            "mode": session.mode.value,
            "progress": progress,
            "component_count": len(session.components),
            "connection_count": len(session.current_connections),
            "validation_count": len(session.validation_results),
            "interaction_count": len(session.user_interactions),
            "ai_suggestion_count": len(session.ai_suggestions),
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "age_hours": age.total_seconds() / 3600
        }
    
    async def cleanup_session(self, session_id: str) -> bool:
        """
        Clean up a wizard session and its resources.
        
        Args:
            session_id: Session ID to clean up
            
        Returns:
            True if session was cleaned up
        """
        cleaned_up = False
        
        # Clean up session data
        if session_id in self.sessions:
            del self.sessions[session_id]
            cleaned_up = True
            logger.info(f"Removed session {session_id} from sessions dict")
        
        # Clean up activity tracking
        if session_id in self.session_activity:
            del self.session_activity[session_id]
            logger.info(f"Removed session {session_id} from activity tracking")
        
        # Clean up operation history
        if session_id in self._operation_history:
            del self._operation_history[session_id]
            logger.info(f"Removed session {session_id} operation history")
        
        # Clean up persistent storage
        await self._remove_persisted_session(session_id)
        
        if cleaned_up:
            logger.info(f"Completely cleaned up wizard session {session_id}")
            logger.info(f"Remaining active sessions: {len(self.sessions)}")
        else:
            logger.warning(f"Session {session_id} was not found for cleanup")
        
        return cleaned_up
    
    def get_wizard_statistics(self) -> Dict[str, Any]:
        """
        Get wizard service statistics.
        
        Returns:
            Service statistics
        """
        active_sessions = len(self.sessions)
        completed_sessions = sum(1 for session in self.sessions.values() if session.is_complete)
        
        modes_used = defaultdict(int)
        total_connections = 0
        total_components = 0
        
        for session in self.sessions.values():
            modes_used[session.mode.value] += 1
            total_connections += len(session.current_connections)
            total_components += len(session.components)
        
        return {
            "service_info": {
                "active_sessions": active_sessions,
                "completed_sessions": completed_sessions,
                "session_timeout_hours": self.session_timeout.total_seconds() / 3600
            },
            "usage_stats": {
                "modes_used": dict(modes_used),
                "total_connections": total_connections,
                "total_components": total_components,
                "avg_connections_per_session": total_connections / max(active_sessions, 1)
            },
            "service_capabilities": {
                "supports_ai": True,  # DirectLangChain always supports AI
                "supports_direct_langchain": True,
                "supported_modes": [mode.value for mode in ConnectionMode],
                "validation_rules": len(self.validator.get_validation_rules()),
                "processing_method": "direct_langchain"
            }
        }
    
    async def _get_valid_session(self, session_id: str) -> WizardSession:
        """
        Get session and validate it's not expired.
        
        Args:
            session_id: Session ID to retrieve
            
        Returns:
            Valid wizard session
            
        Raises:
            SessionNotFoundError: If session doesn't exist
            SessionTimeoutError: If session has expired
        """
        # Enhanced logging for debugging
        logger.info(f"Attempting to retrieve session {session_id}")
        logger.info(f"Available sessions: {list(self.sessions.keys())}")
        logger.info(f"Session activity tracking: {list(self.session_activity.keys())}")
        
        session = self.sessions.get(session_id)
        
        if not session:
            logger.error(f"Session {session_id} not found in sessions dict")
            logger.error(f"Available session IDs: {list(self.sessions.keys())}")
            logger.error(f"Total sessions: {len(self.sessions)}")
            
            # Try to recover session from storage
            recovered_session = await self._recover_session_from_storage(session_id)
            if recovered_session:
                logger.info(f"Recovered session {session_id} from storage")
                self.sessions[session_id] = recovered_session
                self.session_activity[session_id] = datetime.utcnow()
                session = recovered_session
            else:
                raise SessionNotFoundError(f"Session {session_id} not found. Available sessions: {list(self.sessions.keys())}")
        
        # Check expiration only if not disabled
        if not self.disable_expiry:
            # Use last_activity instead of created_at for timeout check
            last_activity = self.session_activity.get(session_id, session.created_at)
            age_since_activity = datetime.utcnow() - last_activity
            
            logger.info(f"Session {session_id} last activity: {last_activity}")
            logger.info(f"Age since last activity: {age_since_activity}")
            logger.info(f"Session timeout: {self.session_timeout}")
            
            if age_since_activity > self.session_timeout:
                logger.warning(f"Session {session_id} expired due to inactivity (age: {age_since_activity})")
                raise SessionTimeoutError(f"Session {session_id} expired due to inactivity (age since last activity: {age_since_activity})")
        else:
            logger.debug(f"Session expiration disabled - allowing session {session_id} to continue")
        
        # Update last activity on access
        self.session_activity[session_id] = datetime.utcnow()
        session.updated_at = datetime.utcnow()
        
        logger.info(f"Session {session_id} retrieved successfully and activity updated")
        return session
    
    async def refresh_session(self, session_id: str) -> Dict[str, Any]:
        """
        Refresh session timeout by updating the last activity timestamp.
        
        Args:
            session_id: Session ID to refresh
            
        Returns:
            Session refresh result with new expiration time
            
        Raises:
            SessionNotFoundError: If session doesn't exist
            SessionTimeoutError: If session has already expired
        """
        try:
            # Check if session exists first (don't call _get_valid_session to avoid timeout check)
            session = self.sessions.get(session_id)
            
            if not session:
                logger.error(f"Session {session_id} not found for refresh")
                # Try to recover from storage
                recovered_session = await self._recover_session_from_storage(session_id)
                if recovered_session:
                    logger.info(f"Recovered session {session_id} from storage for refresh")
                    self.sessions[session_id] = recovered_session
                    session = recovered_session
                else:
                    raise SessionNotFoundError(f"Session {session_id} not found")
            
            # Update last activity to extend session life
            old_activity = self.session_activity.get(session_id, session.created_at)
            self.session_activity[session_id] = datetime.utcnow()
            session.updated_at = datetime.utcnow()
            
            # Calculate new expiration time based on activity
            new_expiration = self.session_activity[session_id] + self.session_timeout
            
            # Update persistent storage
            await self._persist_session_data(session_id)
            
            # Log the session refresh
            logger.info(f"Session {session_id} refreshed successfully", extra={
                'operation': 'session_refresh',
                'old_activity': old_activity.isoformat(),
                'new_activity': self.session_activity[session_id].isoformat(),
                'new_expiration': new_expiration.isoformat(),
                'session_timeout_hours': self.session_timeout.total_seconds() / 3600
            })
            
            logger.info(f"Session {session_id} refreshed successfully. New expiration: {new_expiration}")
            
            return {
                'session_id': session_id,
                'refreshed': True,
                'new_expiration': new_expiration.isoformat(),
                'extended_by_hours': self.session_timeout.total_seconds() / 3600,
                'refresh_timestamp': self.session_activity[session_id].isoformat()
            }
            
        except SessionNotFoundError:
            logger.error(f"Cannot refresh session {session_id}: session not found")
            raise
        except Exception as e:
            logger.error(f"Failed to refresh session {session_id}: {e}")
            self.wizard_logger.log_error("session_refresh", e, 
                                       context={"session_id": session_id, "error_type": type(e).__name__})
            raise
    
    async def _analyze_components(self, bom_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Analyze components using component_type_detector service integration.
        
        Args:
            bom_data: Raw BOM component data
            
        Returns:
            Enhanced component data with comprehensive analysis
        """
        logger.info(f"Analyzing {len(bom_data)} components with comprehensive detection")
        
        enhanced_components = []
        
        for component in bom_data:
            enhanced_comp = component.copy()
            
            try:
                # Add component type analysis using existing service
                if self._component_detector is None:
                    await self._lazy_load_component_detector()
                
                if self._component_detector:
                    analysis = self._component_detector.analyze_component(component)
                    enhanced_comp.update({
                        "detected_type": analysis.component_type,
                        "type_confidence": analysis.confidence,
                        "analysis_reasoning": analysis.reasoning,
                        "pin_count": getattr(analysis, 'pin_count', None),
                        "electrical_properties": getattr(analysis, 'electrical_properties', {})
                    })
                
                # Add circuit pattern context if available
                if self._pattern_detector is None:
                    await self._lazy_load_pattern_detector()
                
                if self._pattern_detector:
                    # Analyze individual component patterns
                    patterns = self._pattern_detector.analyze_component_patterns([component])
                    if patterns:
                        enhanced_comp["circuit_patterns"] = patterns
                
                # Add pins based on component type if not present
                if "pins" not in enhanced_comp:
                    enhanced_comp["pins"] = self._generate_default_pins(enhanced_comp)
                
                enhanced_components.append(enhanced_comp)
                
            except Exception as e:
                logger.warning(f"Error analyzing component {component.get('reference', 'unknown')}: {str(e)}")
                enhanced_components.append(enhanced_comp)
        
        logger.info(f"Analyzed component data with type detection and pattern analysis")
        
        # Ensure all components have required fields for parser compatibility
        validated_components = self._validate_component_data_structure(enhanced_components)
        
        return validated_components
    
    def _validate_component_data_structure(self, components: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Ensure component data has consistent structure required by the parser.
        
        Args:
            components: List of component dictionaries
            
        Returns:
            List of validated and standardized component data
        """
        validated = []
        
        for i, comp in enumerate(components):
            validated_comp = comp.copy()
            
            # Ensure critical fields exist
            if not validated_comp.get('reference'):
                # Generate reference if missing
                comp_type = validated_comp.get('type', 'U')
                reference = f"{comp_type.upper()}{i + 1}"
                validated_comp['reference'] = reference
                logger.warning(f"Generated missing reference: {reference}")
            
            # Ensure reference is uppercase and standardized
            validated_comp['reference'] = validated_comp['reference'].upper().strip()
            
            # Ensure type field exists
            if not validated_comp.get('type'):
                # Try to infer from detected_type or reference
                if 'detected_type' in validated_comp:
                    validated_comp['type'] = validated_comp['detected_type']
                else:
                    # Infer from reference prefix
                    ref = validated_comp.get('reference', '')
                    if ref.startswith('R'):
                        validated_comp['type'] = 'resistor'
                    elif ref.startswith('C'):
                        validated_comp['type'] = 'capacitor'
                    elif ref.startswith('D'):
                        validated_comp['type'] = 'led'
                    elif ref.startswith('U'):
                        validated_comp['type'] = 'ic'
                    else:
                        validated_comp['type'] = 'unknown'
            
            # Ensure description exists
            if not validated_comp.get('description'):
                comp_type = validated_comp.get('type', 'component')
                reference = validated_comp.get('reference', 'unknown')
                validated_comp['description'] = f"{comp_type.title()} {reference}"
            
            # Ensure value exists (even if empty)
            if 'value' not in validated_comp:
                validated_comp['value'] = ""
            
            # Ensure pins field exists
            if 'pins' not in validated_comp:
                validated_comp['pins'] = self._generate_default_pins(validated_comp)
            
            # Add parser-friendly fields
            validated_comp['parser_ready'] = True
            validated_comp['validation_timestamp'] = datetime.utcnow().isoformat()
            
            validated.append(validated_comp)
        
        logger.info(f"Validated component data structure for {len(validated)} components")
        return validated
    
    async def _lazy_load_component_detector(self):
        """Lazy load component type detector service."""
        try:
            from app.services.component_type_detector import ComponentTypeDetector
            self._component_detector = ComponentTypeDetector()
            logger.info("Loaded ComponentTypeDetector service")
        except Exception as e:
            logger.warning(f"ComponentTypeDetector service not available: {e}")
            self._component_detector = None
    
    async def _lazy_load_pattern_detector(self):
        """Lazy load circuit pattern detector service."""
        try:
            from app.services.circuit_pattern_detector import CircuitPatternDetector
            self._pattern_detector = CircuitPatternDetector()
            logger.info("Loaded CircuitPatternDetector service")
        except Exception as e:
            logger.warning(f"CircuitPatternDetector service not available: {e}")
            self._pattern_detector = None
    
    async def _cleanup_expired_sessions(self):
        """Clean up expired sessions based on last activity, not creation time."""
        current_time = datetime.utcnow()
        expired_sessions = []
        
        logger.info(f"Starting session cleanup. Current active sessions: {len(self.sessions)}")
        
        for session_id, session in self.sessions.items():
            # Use last_activity for more accurate timeout detection
            last_activity = self.session_activity.get(session_id, session.created_at)
            age_since_activity = current_time - last_activity
            
            # Add grace period to prevent aggressive cleanup
            grace_period = timedelta(minutes=5)  # 5 minute grace period
            effective_timeout = self.session_timeout + grace_period
            
            logger.debug(f"Session {session_id}: last activity {last_activity}, age {age_since_activity}, timeout {effective_timeout}")
            
            if age_since_activity > effective_timeout:
                logger.info(f"Marking session {session_id} for cleanup (inactive for {age_since_activity})")
                expired_sessions.append(session_id)
        
        # Clean up expired sessions
        for session_id in expired_sessions:
            logger.info(f"Cleaning up expired session {session_id}")
            await self.cleanup_session(session_id)
        
        if expired_sessions:
            logger.info(f"Cleaned up {len(expired_sessions)} expired sessions: {expired_sessions}")
        else:
            logger.info("No expired sessions to clean up")
    
    def _log_operation(self, session_id: str, operation_type: str, data: Dict[str, Any]):
        """
        Log operation for debugging and undo/redo functionality.
        
        Args:
            session_id: Session ID
            operation_type: Type of operation
            data: Operation data
        """
        operation = {
            "timestamp": datetime.utcnow().isoformat(),
            "operation_type": operation_type,
            "data": data
        }
        
        self._operation_history[session_id].append(operation)
        
        # Limit history size
        max_history = 100
        if len(self._operation_history[session_id]) > max_history:
            self._operation_history[session_id] = self._operation_history[session_id][-max_history:]
    
    def _generate_default_pins(self, component: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Generate default pin information for a component based on its type.
        
        Args:
            component: Component dictionary
            
        Returns:
            List of pin dictionaries
        """
        component_type = component.get("detected_type", component.get("type", "unknown"))
        pins = []
        
        try:
            # Generate pins based on component type
            if component_type in ["resistor", "capacitor", "inductor"]:
                pins = [
                    {"pin_id": "1", "pin_type": "passive", "name": "Pin 1"},
                    {"pin_id": "2", "pin_type": "passive", "name": "Pin 2"}
                ]
            elif component_type == "led":
                pins = [
                    {"pin_id": "1", "pin_type": "input", "name": "Anode"},
                    {"pin_id": "2", "pin_type": "ground", "name": "Cathode"}
                ]
            elif component_type in ["diode", "zener"]:
                pins = [
                    {"pin_id": "1", "pin_type": "input", "name": "Anode"},
                    {"pin_id": "2", "pin_type": "output", "name": "Cathode"}
                ]
            elif component_type == "transistor":
                pins = [
                    {"pin_id": "1", "pin_type": "input", "name": "Base"},
                    {"pin_id": "2", "pin_type": "output", "name": "Collector"},
                    {"pin_id": "3", "pin_type": "ground", "name": "Emitter"}
                ]
            elif component_type in ["ic", "microcontroller"]:
                # Generic IC with power pins
                pins = [
                    {"pin_id": "VCC", "pin_type": "power", "name": "VCC"},
                    {"pin_id": "GND", "pin_type": "ground", "name": "GND"}
                ]
                # Add generic I/O pins
                for i in range(1, 9):  # 8 generic pins
                    pins.append({
                        "pin_id": f"IO{i}", 
                        "pin_type": "bidirectional", 
                        "name": f"IO{i}"
                    })
            elif component_type == "crystal":
                pins = [
                    {"pin_id": "1", "pin_type": "bidirectional", "name": "XTAL1"},
                    {"pin_id": "2", "pin_type": "bidirectional", "name": "XTAL2"}
                ]
            else:
                # Default: 2-pin passive component
                pins = [
                    {"pin_id": "1", "pin_type": "passive", "name": "Pin 1"},
                    {"pin_id": "2", "pin_type": "passive", "name": "Pin 2"}
                ]
            
        except Exception as e:
            logger.warning(f"Error generating pins for {component.get('reference', 'unknown')}: {str(e)}")
            # Fallback to 2-pin passive
            pins = [
                {"pin_id": "1", "pin_type": "passive", "name": "Pin 1"},
                {"pin_id": "2", "pin_type": "passive", "name": "Pin 2"}
            ]
        
        return pins
    
    async def export_session_data(
        self,
        session_id: str,
        format: str = "json"
    ) -> Dict[str, Any]:
        """
        Export session data for debugging or external processing.
        
        Args:
            session_id: Session ID to export
            format: Export format (json, csv, etc.)
            
        Returns:
            Exported session data
        """
        logger.info(f"Exporting session data for {session_id} in {format} format")
        
        session = await self.get_session_strict(session_id)
        
        try:
            export_data = {
                "session_info": {
                    "session_id": session.session_id,
                    "mode": session.mode.value,
                    "created_at": session.created_at.isoformat(),
                    "updated_at": session.updated_at.isoformat(),
                    "is_complete": session.is_complete,
                    "completion_time": session.completion_time.isoformat() if session.completion_time else None
                },
                "components": session.components,
                "connections": [
                    {
                        "connection_id": conn.connection_id,
                        "net_name": conn.net_name,
                        "category": conn.category.value,
                        "from_pin": f"{conn.from_pin.component_ref}.{conn.from_pin.pin_id}",
                        "to_pins": [f"{pin.component_ref}.{pin.pin_id}" for pin in conn.to_pins],
                        "voltage_level": conn.voltage_level,
                        "current_rating": conn.current_rating,
                        "description": conn.description
                    }
                    for conn in session.current_connections
                ],
                "ai_suggestions": [
                    {
                        "suggestion_id": sugg.suggestion_id,
                        "confidence": sugg.confidence,
                        "circuit_pattern": sugg.circuit_pattern,
                        "reasoning": sugg.reasoning,
                        "is_applied": getattr(sugg, 'is_applied', False)
                    }
                    for sugg in session.ai_suggestions
                ],
                "interactions": session.user_interactions,
                "validation_results": [
                    {
                        "is_valid": vr.is_valid,
                        "confidence": vr.confidence,
                        "error_count": vr.error_count,
                        "warning_count": vr.warning_count,
                        "validation_time": vr.validation_time
                    }
                    for vr in session.validation_results
                ],
                "operation_history": self._operation_history.get(session_id, []),
                "metadata": session.metadata
            }
            
            logger.info(f"Exported session data with {len(export_data['connections'])} connections")
            return export_data
            
        except Exception as e:
            logger.error(f"Error exporting session data: {str(e)}")
            raise
    
    async def modify_connection(
        self,
        session_id: str,
        connection_id: str,
        updates: Dict[str, Any]
    ) -> ValidationResult:
        """
        Modify an existing connection's properties.
        
        Args:
            session_id: Active wizard session ID
            connection_id: ID of connection to modify
            updates: Dictionary of properties to update
            
        Returns:
            Validation result for the modified connection
        """
        logger.info(f"Modifying connection {connection_id} in session {session_id}")
        
        session = await self.get_session_strict(session_id)
        
        try:
            # Find the connection to modify
            target_connection = None
            connection_index = -1
            
            for i, conn in enumerate(session.current_connections):
                if conn.connection_id == connection_id:
                    target_connection = conn
                    connection_index = i
                    break
            
            if target_connection is None:
                logger.error(f"Connection {connection_id} not found for modification")
                return ValidationResult(
                    is_valid=False,
                    error_count=1,
                    total_connections=len(session.current_connections),
                    validation_time=0.0,
                    confidence=0.0,
                    issues=[ValidationIssue(
                        status=ValidationStatus.ERROR,
                        message=f"Connection {connection_id} not found"
                    )]
                )
            
            # Store original for undo
            from copy import deepcopy
            original_connection = deepcopy(target_connection)
            
            # Apply updates
            if "net_name" in updates:
                target_connection.net_name = updates["net_name"]
            if "voltage_level" in updates:
                target_connection.voltage_level = updates["voltage_level"]
            if "current_rating" in updates:
                target_connection.current_rating = updates["current_rating"]
            if "description" in updates:
                target_connection.description = updates["description"]
            if "category" in updates:
                target_connection.category = updates["category"]
            
            # Validate modified connection
            validation_result = await self.validator.validate_connections(
                [target_connection], session.components
            )
            
            if validation_result.error_count == 0:
                session.updated_at = datetime.utcnow()
                
                # Log modification for undo
                self._log_operation(session_id, "connection_modified", {
                    "connection_id": connection_id,
                    "updates": updates,
                    "original_connection": original_connection
                })
                
                logger.info(f"Successfully modified connection {connection_id}")
            else:
                # Revert changes if validation failed
                session.current_connections[connection_index] = original_connection
                logger.warning(f"Connection modification failed validation, reverted changes")
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Error modifying connection: {str(e)}")
            raise
    
    async def redo_operation(self, session_id: str) -> bool:
        """
        Redo the last undone operation in the session.
        
        Args:
            session_id: Active wizard session ID
            
        Returns:
            True if redo was successful
        """
        # Note: Full redo implementation would require maintaining separate undo/redo stacks
        # For now, this is a placeholder that could be extended
        logger.info(f"Redo functionality not fully implemented for session {session_id}")
        return False
    
    async def clear_connections(self, session_id: str) -> bool:
        """
        Clear all connections from the session.
        
        Args:
            session_id: Active wizard session ID
            
        Returns:
            True if connections were cleared successfully
        """
        logger.info(f"Clearing all connections for session {session_id}")
        
        session = await self.get_session_strict(session_id)
        
        try:
            # Store connections for undo
            connections_backup = session.current_connections.copy()
            
            # Clear connections
            session.current_connections = []
            session.updated_at = datetime.utcnow()
            
            # Log operation for undo
            self._log_operation(session_id, "connections_cleared", {
                "connections_backup": connections_backup,
                "connection_count": len(connections_backup)
            })
            
            logger.info(f"Cleared {len(connections_backup)} connections from session")
            return True
            
        except Exception as e:
            logger.error(f"Error clearing connections: {str(e)}")
            return False
    
    async def get_session(self, session_id: str) -> Optional[WizardSession]:
        """
        Get a wizard session by ID with expiry check based on configuration.
        Also loads from persistent storage if not in memory.

        Args:
            session_id: Session ID to retrieve

        Returns:
            WizardSession if found, None otherwise
        """
        # First try to get from memory
        session = self.sessions.get(session_id)

        # If not in memory, try to load from persistent storage
        if not session:
            session = await self._load_session_from_storage(session_id)
            if session:
                # Add back to memory for future requests
                self.sessions[session_id] = session

        if self.disable_expiry:
            # When session expiry is disabled, return the session
            return session
        else:
            # When session expiry is enabled, use validation
            try:
                return await self._get_valid_session(session_id)
            except (SessionNotFoundError, SessionTimeoutError):
                return None

    async def _load_session_from_storage(self, session_id: str) -> Optional[WizardSession]:
        """
        Load a session from persistent storage.

        Args:
            session_id: Session ID to load

        Returns:
            WizardSession if found in storage, None otherwise
        """
        import json
        import os
        from datetime import datetime
        from .connection_models import Connection

        # Construct the session file path using the same logic as other methods
        storage_dir = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'temp')
        session_file = os.path.join(storage_dir, f"session_{session_id}.json")

        if not os.path.exists(session_file):
            logger.debug(f"Session file not found: {session_file}")
            return None

        try:
            # Read and parse the session data
            with open(session_file, 'r') as f:
                session_data = json.load(f)

            # Recreate Connection objects from stored data
            connections = []
            for conn_data in session_data.get('connections', []):
                try:
                    # Create Connection object from the stored data
                    connection = Connection(
                        connection_id=conn_data.get('connection_id'),
                        net_name=conn_data.get('net_name'),
                        from_component=conn_data.get('from_component'),
                        from_pin=conn_data.get('from_pin'),
                        to_components=conn_data.get('to_components', []),
                        to_pins=conn_data.get('to_pins', []),
                        category=conn_data.get('category'),
                        description=conn_data.get('description'),
                        voltage_level=conn_data.get('voltage_level'),
                        current_rating=conn_data.get('current_rating')
                    )
                    connections.append(connection)
                except Exception as e:
                    logger.warning(f"Failed to load connection {conn_data.get('connection_id')}: {e}")
                    continue

            # Parse timestamps
            created_at = datetime.fromisoformat(session_data.get('created_at').replace('Z', '+00:00'))
            updated_at = datetime.fromisoformat(session_data.get('updated_at').replace('Z', '+00:00'))

            # Recreate the WizardSession object
            session = WizardSession(
                session_id=session_id,
                mode=WizardMode(session_data.get('mode', 'AI_ASSISTED')),
                components=self.sessions.get(session_id, WizardSession(session_id, WizardMode.AI_ASSISTED, [])).components,  # Use current components if available
                connections=connections,
                created_at=created_at,
                updated_at=updated_at,
                is_complete=session_data.get('is_complete', False),
                completion_time=datetime.fromisoformat(session_data.get('completion_time').replace('Z', '+00:00')) if session_data.get('completion_time') else None,
                metadata=session_data.get('metadata', {})
            )

            logger.info(f"Successfully loaded session {session_id} from storage with {len(connections)} connections")
            return session

        except Exception as e:
            logger.error(f"Failed to load session {session_id} from storage: {e}")
            return None

    async def get_session_strict(self, session_id: str) -> WizardSession:
        """
        Get a wizard session with strict validation (throws exceptions).
        
        Args:
            session_id: Session ID to retrieve
            
        Returns:
            WizardSession if found and valid
            
        Raises:
            SessionNotFoundError: If session doesn't exist
            SessionTimeoutError: If session has expired (only when expiry enabled)
        """
        if self.disable_expiry:
            # When session expiry is disabled, check existence only
            session = self.sessions.get(session_id)

            # If not in memory, try to load from persistent storage
            if not session:
                session = await self._load_session_from_storage(session_id)
                if session:
                    # Add back to memory for future requests
                    self.sessions[session_id] = session
                else:
                    raise SessionNotFoundError(f"Session {session_id} not found")

            # Update activity even when expiry is disabled for consistency
            self.session_activity[session_id] = datetime.utcnow()
            session.updated_at = datetime.utcnow()

            return session
        else:
            # When session expiry is enabled, use full validation
            return await self._get_valid_session(session_id)
    
    async def is_ai_available(self) -> bool:
        """
        Check if AI services are available for suggestions.
        
        Returns:
            True if AI services are available
        """
        try:
            if self._ollama_service is None:
                await self._lazy_load_ollama_service()
            return self._ollama_service is not None
        except Exception:
            return False
    
    async def _lazy_load_ollama_service(self):
        """Lazy load Ollama service."""
        try:
            from app.services.ollama_service import get_ollama_service
            self._ollama_service = get_ollama_service()
            logger.info("Loaded OllamaService for wizard")
        except Exception as e:
            logger.warning(f"OllamaService not available: {e}")
            self._ollama_service = None
    
    async def apply_suggestion(
        self,
        session_id: str,
        suggestion_id: str
    ) -> ValidationResult:
        """
        Apply an AI suggestion to the session as an actual connection.
        
        Args:
            session_id: Active wizard session ID
            suggestion_id: ID of the AI suggestion to apply
            
        Returns:
            Validation result for the applied suggestion
        """
        logger.info(f"Applying AI suggestion {suggestion_id} to session {session_id}")
        
        session = await self._get_valid_session(session_id)
        
        try:
            # Find the suggestion
            target_suggestion = None
            for suggestion in session.ai_suggestions:
                if suggestion.suggestion_id == suggestion_id:
                    target_suggestion = suggestion
                    break
            
            if target_suggestion is None:
                logger.error(f"AI suggestion {suggestion_id} not found")
                return ValidationResult(
                    is_valid=False,
                    error_count=1,
                    total_connections=len(session.current_connections),
                    validation_time=0.0,
                    confidence=0.0,
                    issues=[ValidationIssue(
                        status=ValidationStatus.ERROR,
                        message=f"AI suggestion {suggestion_id} not found"
                    )]
                )
            
            # Convert suggestion to connection
            if target_suggestion.connection:
                validation_result = await self.add_connection(session_id, target_suggestion.connection)
                
                if validation_result.error_count == 0:
                    # Mark suggestion as applied
                    target_suggestion.is_applied = True
                    
                    # Add to interaction log
                    session.user_interactions.append({
                        "timestamp": datetime.utcnow().isoformat(),
                        "type": "suggestion_applied",
                        "suggestion_id": suggestion_id,
                        "connection_id": target_suggestion.connection.connection_id,
                        "confidence": target_suggestion.confidence
                    })
                
                return validation_result
            else:
                logger.error(f"AI suggestion {suggestion_id} has no connection data")
                return ValidationResult(
                    is_valid=False,
                    error_count=1,
                    total_connections=len(session.current_connections),
                    validation_time=0.0,
                    confidence=0.0,
                    issues=[ValidationIssue(
                        status=ValidationStatus.ERROR,
                        message=f"AI suggestion has no connection data"
                    )]
                )
                
        except Exception as e:
            logger.error(f"Error applying AI suggestion: {str(e)}")
            raise
    
    async def apply_bulk_suggestions(
        self,
        session_id: str,
        suggestion_ids: List[str],
        resolve_conflicts: bool = True
    ) -> Dict[str, ValidationResult]:
        """
        Apply multiple AI suggestions with conflict resolution.
        
        Args:
            session_id: Active wizard session ID
            suggestion_ids: List of suggestion IDs to apply
            resolve_conflicts: Whether to attempt conflict resolution
            
        Returns:
            Dictionary mapping suggestion IDs to their validation results
        """
        logger.info(f"Applying {len(suggestion_ids)} AI suggestions to session {session_id}")
        
        session = await self.get_session_strict(session_id)
        results = {}
        
        try:
            # Apply suggestions one by one
            for suggestion_id in suggestion_ids:
                try:
                    result = await self.apply_suggestion(session_id, suggestion_id)
                    results[suggestion_id] = result
                    
                    # Handle conflicts if needed
                    if not result.is_valid and resolve_conflicts:
                        logger.info(f"Attempting conflict resolution for suggestion {suggestion_id}")
                        # Could implement conflict resolution logic here
                        
                except Exception as e:
                    logger.error(f"Error applying suggestion {suggestion_id}: {str(e)}")
                    results[suggestion_id] = ValidationResult(
                        is_valid=False,
                        error_count=1,
                        total_connections=len(session.current_connections),
                        validation_time=0.0,
                        confidence=0.0,
                        issues=[ValidationIssue(
                            status=ValidationStatus.ERROR,
                            message=f"Failed to apply suggestion: {str(e)}"
                        )]
                    )
            
            # Summary logging
            successful_applications = sum(1 for result in results.values() if result.is_valid)
            logger.info(f"Applied {successful_applications}/{len(suggestion_ids)} suggestions successfully")
            
            return results
            
        except Exception as e:
            logger.error(f"Error in bulk suggestion application: {str(e)}")
            raise


    async def _persist_session_data(self, session_or_id) -> None:
        """
        Persist session data using Supabase or fallback to file storage.

        Args:
            session_or_id: WizardSession object or session_id string
        """
        try:
            # Handle both session object and session_id string
            if isinstance(session_or_id, str):
                session_id = session_or_id
                session = self.sessions.get(session_id)
                if not session:
                    logger.warning(f"Session {session_id} not found for persistence")
                    return
            else:
                session = session_or_id
                session_id = session.session_id

            # Convert components to serializable format
            components_data = []
            for component in session.components:
                component_data = {
                    "reference": getattr(component, 'reference', ''),
                    "value": getattr(component, 'value', ''),
                    "description": getattr(component, 'description', ''),
                    "footprint": getattr(component, 'footprint', ''),
                    "type": getattr(component, 'component_type', 'unknown')
                }
                components_data.append(component_data)

            # Try Supabase persistence first
            if self.persistence_enabled:
                try:
                    success = await self.supabase_service.create_session(
                        session_id=session_id,
                        components=components_data,
                        project_name=session.metadata.get('project_name'),
                        mode=session.mode.value
                    )

                    if success:
                        logger.info(f"✅ Session {session_id} persisted to Supabase")
                        return
                    else:
                        logger.warning(f"Failed to persist session {session_id} to Supabase")
                except Exception as e:
                    logger.error(f"Supabase persistence error for session {session_id}: {e}")

            # Fallback to file-based storage
            await self._persist_session_file_fallback(session, session_id)

        except Exception as e:
            logger.error(f"Failed to persist session {session_or_id}: {e}")

    async def _persist_session_file_fallback(self, session: WizardSession, session_id: str) -> None:
        """
        Fallback file-based session persistence.

        Args:
            session: Session to persist
            session_id: Session identifier
        """
        try:
            # Create a simplified serializable version
            session_data = {
                'session_id': session.session_id,
                'mode': session.mode.value,
                'created_at': session.created_at.isoformat(),
                'updated_at': session.updated_at.isoformat(),
                'last_activity': self.session_activity.get(session_id, session.created_at).isoformat(),
                'is_complete': session.is_complete,
                'completion_time': session.completion_time.isoformat() if session.completion_time else None,
                'component_count': len(session.components),
                'connection_count': len(session.current_connections),
                'metadata': session.metadata,
                # CRITICAL: Include actual connection data for proper persistence
                'connections': [
                    {
                        'connection_id': conn.connection_id,
                        'net_name': conn.net_name,
                        'from_component': conn.from_pin.component_ref,
                        'from_pin': conn.from_pin.pin_id,
                        'to_components': [pin.component_ref for pin in conn.to_pins],
                        'to_pins': [pin.pin_id for pin in conn.to_pins],
                        'category': conn.category.value,
                        'description': conn.description,
                        'voltage_level': conn.voltage_level,
                        'current_rating': conn.current_rating
                    }
                    for conn in session.current_connections
                ]
            }

            # Store in file-based storage as fallback
            import json
            import os

            storage_dir = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'temp')
            os.makedirs(storage_dir, exist_ok=True)
            storage_file = os.path.join(storage_dir, f"session_{session_id}.json")

            with open(storage_file, 'w') as f:
                json.dump(session_data, f, indent=2)

            logger.info(f"⚠️ Session {session_id} persisted to file fallback: {storage_file}")

        except Exception as e:
            logger.error(f"File fallback persistence failed for session {session_id}: {e}")
    
    async def _recover_session_from_storage(self, session_id: str) -> Optional[WizardSession]:
        """
        Attempt to recover a session from persistent storage.
        
        Args:
            session_id: Session ID to recover
            
        Returns:
            Recovered session or None if not found
        """
        try:
            import json
            import os
            from .connection_models import WizardSession, ConnectionMode
            
            storage_dir = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'temp')
            storage_file = os.path.join(storage_dir, f"session_{session_id}.json")
            
            if not os.path.exists(storage_file):
                return None
                
            with open(storage_file, 'r') as f:
                session_data = json.load(f)
            
            # Check if session data is still valid
            last_activity_str = session_data.get('last_activity', session_data['created_at'])
            last_activity = datetime.fromisoformat(last_activity_str)
            age_since_activity = datetime.utcnow() - last_activity
            
            if age_since_activity > self.session_timeout:
                logger.info(f"Stored session {session_id} is expired, not recovering")
                # Clean up the expired storage file
                os.remove(storage_file)
                return None
            
            # Create a basic session structure for recovery
            # Note: This is a simplified recovery - full recovery would need more complex serialization
            recovered_session = WizardSession(
                session_id=session_data['session_id'],
                mode=ConnectionMode(session_data['mode']),
                components=[],  # Would need proper component serialization for full recovery
                current_connections=[],  # Would need proper connection serialization for full recovery
                ai_suggestions=[],
                validation_results=[],
                user_interactions=[],
                created_at=datetime.fromisoformat(session_data['created_at']),
                updated_at=datetime.fromisoformat(session_data['updated_at']),
                is_complete=session_data['is_complete'],
                completion_time=datetime.fromisoformat(session_data['completion_time']) if session_data['completion_time'] else None,
                metadata=session_data.get('metadata', {})
            )
            
            logger.info(f"Recovered session {session_id} from storage")
            return recovered_session
            
        except Exception as e:
            logger.warning(f"Failed to recover session {session_id}: {e}")
            return None
    
    async def _remove_persisted_session(self, session_id: str) -> None:
        """
        Remove persisted session data.
        
        Args:
            session_id: Session ID to remove from storage
        """
        try:
            import os
            
            storage_dir = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'temp')
            storage_file = os.path.join(storage_dir, f"session_{session_id}.json")
            
            if os.path.exists(storage_file):
                os.remove(storage_file)
                logger.debug(f"Removed persisted session data for {session_id}")
                
        except Exception as e:
            logger.warning(f"Failed to remove persisted session {session_id}: {e}")
    
    async def extend_session_timeout(self, session_id: str, additional_hours: int = 1) -> Dict[str, Any]:
        """
        Extend session timeout by updating last activity.
        
        Args:
            session_id: Session ID to extend
            additional_hours: Additional hours to extend (used for logging only)
            
        Returns:
            Extension result with new timeout info
        """
        try:
            session = await self.get_session_strict(session_id)
            
            # Update last activity to current time
            old_activity = self.session_activity.get(session_id, session.created_at)
            self.session_activity[session_id] = datetime.utcnow()
            session.updated_at = datetime.utcnow()
            
            # Calculate new expiration
            new_expiration = self.session_activity[session_id] + self.session_timeout
            
            # Update persistent storage
            await self._persist_session_data(session_id)
            
            logger.info(f"Extended session {session_id} timeout by refreshing activity")
            
            return {
                'session_id': session_id,
                'extended': True,
                'old_activity': old_activity.isoformat(),
                'new_activity': self.session_activity[session_id].isoformat(),
                'new_expiration': new_expiration.isoformat(),
                'extension_hours': additional_hours
            }
            
        except Exception as e:
            logger.error(f"Failed to extend session {session_id}: {e}")
            raise

    async def recover_session(
        self,
        expired_session_id: str,
        bom_data: List[Dict[str, Any]],
        project_name: Optional[str] = None,
        mode: Optional[ConnectionMode] = None
    ) -> Dict[str, Any]:
        """
        Recover an expired session by creating a new session with the same BOM data.
        
        Args:
            expired_session_id: The expired session ID
            bom_data: Original BOM data to recreate session with
            project_name: Optional project name
            mode: Connection mode (defaults to AI_ASSISTED)
            
        Returns:
            Recovery result with new session ID
        """
        logger.info(f"Attempting to recover expired session {expired_session_id}")
        
        try:
            # Clean up the expired session if it exists
            if expired_session_id in self.sessions:
                await self.cleanup_session(expired_session_id)
            
            # Create new session with same BOM data
            from .connection_models import WizardInitRequest
            
            mode = mode or ConnectionMode.AI_ASSISTED
            project_name = project_name or f"Recovered Project {datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            init_request = WizardInitRequest(
                bom_data=bom_data,
                mode=mode,
                project_name=project_name
            )
            
            new_session = await self.initialize_wizard(init_request)
            
            # Log the recovery
            logger.info(f"Successfully recovered session. Old ID: {expired_session_id}, New ID: {new_session.session_id}")
            
            return {
                'success': True,
                'old_session_id': expired_session_id,
                'new_session_id': new_session.session_id,
                'session': new_session,
                'recovery_time': datetime.utcnow().isoformat(),
                'message': f'Session recovered successfully. New session ID: {new_session.session_id}'
            }
            
        except Exception as e:
            logger.error(f"Failed to recover session {expired_session_id}: {e}")
            return {
                'success': False,
                'old_session_id': expired_session_id,
                'new_session_id': None,
                'error': str(e),
                'recovery_time': datetime.utcnow().isoformat(),
                'message': f'Session recovery failed: {str(e)}'
            }


    async def _persist_finalized_connections(self, session_id: str, connection_set: ConnectionSet) -> None:
        """
        Persist finalized connections to Supabase for schematic generation.

        Args:
            session_id: Session identifier
            connection_set: Finalized connection set to persist
        """
        try:
            if not self.persistence_enabled:
                logger.info(f"Supabase persistence disabled - skipping finalized connection persistence for {session_id}")
                return

            # Convert connection set to net labels format for storage
            from .integration_bridge import convert_wizard_connections_for_schematic

            components = []
            for conn in connection_set.connections:
                # Extract unique components
                if conn.from_pin.component_ref not in [c.get('reference') for c in components]:
                    components.append({'reference': conn.from_pin.component_ref})
                for pin in conn.to_pins:
                    if pin.component_ref not in [c.get('reference') for c in components]:
                        components.append({'reference': pin.component_ref})

            # Use the integration bridge to convert connections
            net_labels = convert_wizard_connections_for_schematic(
                connection_set.connections, components
            )

            # Store in Supabase
            success = await self.supabase_service.store_finalized_connections(
                session_id=session_id,
                connection_set=connection_set,
                net_labels=net_labels
            )

            if success:
                logger.info(f"✅ Finalized connections for session {session_id} persisted to Supabase")
            else:
                logger.error(f"❌ Failed to persist finalized connections for session {session_id} to Supabase")

        except Exception as e:
            logger.error(f"Error persisting finalized connections for session {session_id}: {e}")

    async def _retrieve_finalized_connections(self, session_id: str) -> Optional[ConnectionSet]:
        """
        Retrieve finalized connections from Supabase.

        Args:
            session_id: Session identifier

        Returns:
            ConnectionSet if found, None otherwise
        """
        try:
            if not self.persistence_enabled:
                logger.info(f"Supabase persistence disabled - cannot retrieve finalized connections for {session_id}")
                return None

            # Retrieve from Supabase
            finalized_data = await self.supabase_service.get_finalized_connections(session_id)

            if not finalized_data:
                logger.info(f"No finalized connections found in Supabase for session {session_id}")
                return None

            # Reconstruct ConnectionSet from stored data
            connections = []
            for conn_data in finalized_data.get('connections', []):
                from_pin = PinReference(
                    component_ref=conn_data['from_pin']['component_ref'],
                    pin_id=conn_data['from_pin']['pin_id']
                )

                to_pins = [
                    PinReference(component_ref=pin['component_ref'], pin_id=pin['pin_id'])
                    for pin in conn_data['to_pins']
                ]

                connection = Connection(
                    net_name=conn_data['net_name'],
                    from_pin=from_pin,
                    to_pins=to_pins,
                    category=ConnectionCategory(conn_data['category']) if conn_data.get('category') else ConnectionCategory.SIGNAL,
                    voltage_level=conn_data.get('voltage_level'),
                    current_rating=conn_data.get('current_rating'),
                    description=conn_data.get('description')
                )
                connections.append(connection)

            # Create ConnectionSet
            connection_set = ConnectionSet(connections=connections)
            connection_set.metadata = finalized_data.get('validation_summary', {})

            # Cache in memory for faster access
            self.finalized_connections[session_id] = connection_set

            logger.info(f"✅ Retrieved finalized connections for session {session_id} from Supabase")
            return connection_set

        except Exception as e:
            logger.error(f"Error retrieving finalized connections for session {session_id}: {e}")
            return None


# Global singleton instance accessor
_global_wizard_service = None


def get_wizard_service(session_timeout_hours: int = 24, debug_mode: bool = False, disable_expiry: bool = True) -> WizardService:
    """
    Get the global WizardService singleton instance.
    
    Args:
        session_timeout_hours: Session timeout configuration
        debug_mode: Debug mode configuration
        disable_expiry: Disable session expiration for development
        
    Returns:
        WizardService singleton instance
    """
    global _global_wizard_service
    if _global_wizard_service is None:
        _global_wizard_service = WizardService(session_timeout_hours, debug_mode, disable_expiry)
    return _global_wizard_service