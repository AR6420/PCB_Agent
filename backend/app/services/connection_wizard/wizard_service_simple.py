"""
Simplified Connection Wizard Service - Robust Session Management

A much simpler and more reliable session management implementation that:
- Uses simple dictionary storage with session_id as key
- Removes aggressive timeout checking 
- Supports debug mode that disables expiration
- Stores component data with each session
- Provides comprehensive debugging endpoints
"""

import uuid
import logging
import time
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta

from .connection_models import (
    ConnectionMode,
    Connection,
    WizardSession,
    ValidationResult,
    WizardInitRequest
)
from .direct_langchain_service import DirectLangChainConnectionService
from .ai_connection_engine import AIConnectionEngine
from .connection_validator import ConnectionValidator

logger = logging.getLogger(__name__)

# Debug mode flag - set to True during development
DEBUG_MODE = True  # Disable session expiration in development


class SimpleWizardService:
    """
    Simplified connection wizard service with robust session management.
    
    Key improvements:
    - Simple dictionary-based session storage
    - Optional session expiration (disabled in debug mode)  
    - Component data stored with session
    - Comprehensive debug endpoints
    - Simpler validation logic
    """
    
    def __init__(self, session_timeout_hours: int = 24, debug_mode: bool = True):
        """Initialize the simplified wizard service."""
        
        # Simple session storage - session_id as key
        self.sessions: Dict[str, WizardSession] = {}
        
        # Session timeout (ignored in debug mode)
        self.session_timeout_hours = session_timeout_hours
        
        # Debug mode setting
        global DEBUG_MODE
        DEBUG_MODE = debug_mode
        
        # Initialize wizard components
        self.direct_langchain_service = DirectLangChainConnectionService()
        self.ai_engine = AIConnectionEngine()
        self.validator = ConnectionValidator()
        
        logger.info(f"SimpleWizardService initialized (debug_mode={debug_mode}, timeout={session_timeout_hours}h)")
        
    def _get_session(self, session_id: str) -> WizardSession:
        """
        Get session by ID with simplified validation.
        
        Args:
            session_id: Session ID to retrieve
            
        Returns:
            WizardSession object
            
        Raises:
            ValueError: If session not found or expired
        """
        # Check if session exists
        if session_id not in self.sessions:
            available = list(self.sessions.keys())
            logger.error(f"Session {session_id} not found. Available sessions: {available}")
            raise ValueError(f"Session {session_id} not found. Available: {available}")
        
        session = self.sessions[session_id]
        
        # In debug mode, don't expire sessions
        if not DEBUG_MODE:
            if self._is_expired(session):
                logger.warning(f"Session {session_id} expired at {session.created_at}")
                raise ValueError(f"Session {session_id} expired")
        
        # Update activity timestamp in metadata
        session.metadata["last_activity"] = datetime.now()
        session.updated_at = datetime.now()
        
        logger.info(f"Retrieved session {session_id}, last_activity updated")
        return session
    
    def _is_expired(self, session: WizardSession) -> bool:
        """Check if session is expired (only used when DEBUG_MODE is False)."""
        if DEBUG_MODE:
            return False  # Never expire in debug mode
            
        if "last_activity" not in session.metadata:
            # Use created_at if last_activity not set
            last_activity = session.created_at
        else:
            last_activity = session.metadata["last_activity"]
            
        age = datetime.now() - last_activity
        return age.total_seconds() > (self.session_timeout_hours * 3600)
    
    async def initialize_wizard(self, request: WizardInitRequest) -> dict:
        """
        Initialize a new wizard session with simplified logic.
        
        Args:
            request: Wizard initialization request
            
        Returns:
            Dictionary with session info
        """
        try:
            # Generate session ID
            session_id = str(uuid.uuid4())
            
            # Extract data from request
            bom_data = request.bom_data
            mode = request.mode
            project_name = getattr(request, 'project_name', 'Untitled Project')
            
            logger.info(f"Initializing wizard session {session_id[:8]}... with {len(bom_data)} components")
            
            # Create session with all component data stored
            session = WizardSession(
                session_id=session_id,
                mode=mode,
                components=bom_data,  # Store original BOM data
                current_connections=[],
                ai_suggestions=[],
                validation_results=[],
                user_interactions=[],
                created_at=datetime.now(),
                updated_at=datetime.now(),
                # last_activity stored in metadata
                is_complete=False,
                completion_time=None,
                metadata={
                    "project_name": project_name,
                    "component_count": len(bom_data),
                    "debug_mode": DEBUG_MODE,
                    "timeout_disabled": DEBUG_MODE,
                    "last_activity": datetime.now()
                }
            )
            
            # Store session
            self.sessions[session_id] = session
            
            logger.info(f"Session {session_id[:8]}... created successfully")
            logger.info(f"Total sessions: {len(self.sessions)}")
            
            return {
                "success": True,
                "session_id": session_id,
                "mode": mode.value,
                "component_count": len(bom_data),
                "project_name": project_name,
                "debug_mode": DEBUG_MODE,
                "message": f"Wizard session initialized with {len(bom_data)} components"
            }
            
        except Exception as e:
            logger.error(f"Failed to initialize wizard session: {e}")
            raise ValueError(f"Failed to initialize wizard: {str(e)}")
    
    async def get_session_status(self, session_id: str) -> dict:
        """Get status of a specific session."""
        try:
            session = self._get_session(session_id)
            
            return {
                "session_id": session_id,
                "mode": session.mode.value,
                "is_expired": False if DEBUG_MODE else self._is_expired(session),
                "component_count": len(session.components),
                "connection_count": len(session.current_connections),
                "is_complete": session.is_complete,
                "created_at": session.created_at.isoformat(),
                "last_activity": session.metadata.get("last_activity", session.created_at).isoformat(),
                "project_name": session.metadata.get("project_name", "Unknown"),
                "debug_mode": DEBUG_MODE
            }
            
        except ValueError as e:
            logger.error(f"Failed to get session status: {e}")
            return {
                "session_id": session_id,
                "error": str(e),
                "is_expired": True,
                "debug_mode": DEBUG_MODE
            }
    
    async def refresh_session(self, session_id: str) -> dict:
        """Refresh session to extend timeout."""
        try:
            session = self._get_session(session_id)
            
            # Update activity timestamp
            old_activity = session.metadata.get("last_activity", session.created_at)
            session.metadata["last_activity"] = datetime.now()
            session.updated_at = datetime.now()
            
            logger.info(f"Session {session_id[:8]}... refreshed")
            
            return {
                "success": True,
                "session_id": session_id,
                "refreshed_at": session.metadata["last_activity"].isoformat(),
                "old_activity": old_activity.isoformat() if old_activity else None,
                "debug_mode": DEBUG_MODE,
                "expiration_disabled": DEBUG_MODE
            }
            
        except ValueError as e:
            logger.error(f"Failed to refresh session: {e}")
            return {
                "success": False,
                "session_id": session_id,
                "error": str(e)
            }
    
    def list_all_sessions(self) -> dict:
        """
        List all sessions for debugging.
        
        Returns:
            Dictionary with session information
        """
        session_info = []
        
        for session_id, session in self.sessions.items():
            info = {
                "session_id": session_id,
                "session_id_short": session_id[:8] + "...",
                "mode": session.mode.value,
                "component_count": len(session.components),
                "connection_count": len(session.current_connections),
                "created_at": session.created_at.isoformat(),
                "last_activity": session.metadata.get("last_activity", session.created_at).isoformat(),
                "is_complete": session.is_complete,
                "project_name": session.metadata.get("project_name", "Unknown"),
                "is_expired": False if DEBUG_MODE else self._is_expired(session)
            }
            session_info.append(info)
        
        return {
            "total_sessions": len(self.sessions),
            "debug_mode": DEBUG_MODE,
            "timeout_hours": self.session_timeout_hours,
            "sessions": session_info
        }
    
    async def cleanup_expired_sessions(self) -> dict:
        """
        Manual cleanup of expired sessions.
        In debug mode, this just logs but doesn't delete.
        """
        if DEBUG_MODE:
            logger.info("Cleanup requested but DEBUG_MODE is enabled - no sessions will be deleted")
            return {
                "debug_mode": True,
                "message": "Cleanup skipped - DEBUG_MODE enabled",
                "total_sessions": len(self.sessions)
            }
        
        expired_sessions = []
        for session_id, session in list(self.sessions.items()):
            if self._is_expired(session):
                expired_sessions.append(session_id)
                del self.sessions[session_id]
                logger.info(f"Cleaned up expired session {session_id[:8]}...")
        
        return {
            "debug_mode": False,
            "expired_sessions_removed": len(expired_sessions),
            "removed_session_ids": [sid[:8] + "..." for sid in expired_sessions],
            "remaining_sessions": len(self.sessions)
        }
    
    async def add_connection(self, session_id: str, connection: Connection) -> dict:
        """Add a connection to the session."""
        try:
            session = self._get_session(session_id)
            
            # Add connection
            session.current_connections.append(connection)
            session.updated_at = datetime.now()
            
            logger.info(f"Added connection to session {session_id[:8]}... (total: {len(session.current_connections)})")
            
            return {
                "success": True,
                "session_id": session_id,
                "connection_count": len(session.current_connections),
                "message": "Connection added successfully"
            }
            
        except ValueError as e:
            logger.error(f"Failed to add connection: {e}")
            return {
                "success": False,
                "session_id": session_id,
                "error": str(e)
            }
    
    async def validate_connections(self, session_id: str) -> ValidationResult:
        """Validate all connections in the session."""
        try:
            session = self._get_session(session_id)
            
            # Use the connection validator
            result = await self.validator.validate_connections(session.current_connections)
            
            # Store validation results
            session.validation_results.append(result)
            session.updated_at = datetime.now()
            
            logger.info(f"Validated {len(session.current_connections)} connections for session {session_id[:8]}...")
            
            return result
            
        except ValueError as e:
            logger.error(f"Failed to validate connections: {e}")
            # Return a basic validation result with error
            return ValidationResult(
                is_valid=False,
                error_count=1,
                warning_count=0,
                issues=[],
                summary=f"Validation failed: {str(e)}"
            )
    
    async def finalize_session(self, session_id: str) -> dict:
        """Mark session as complete and return final results."""
        try:
            session = self._get_session(session_id)
            
            # Mark as complete
            session.is_complete = True
            session.completion_time = datetime.now()
            session.updated_at = datetime.now()
            
            logger.info(f"Finalized session {session_id[:8]}... with {len(session.current_connections)} connections")
            
            return {
                "success": True,
                "session_id": session_id,
                "connections": session.current_connections,
                "components": session.components,
                "validation_results": session.validation_results,
                "completion_time": session.completion_time.isoformat(),
                "total_connections": len(session.current_connections)
            }
            
        except ValueError as e:
            logger.error(f"Failed to finalize session: {e}")
            return {
                "success": False,
                "session_id": session_id,
                "error": str(e)
            }


# Global service instance
_wizard_service_instance = None


def get_simple_wizard_service(session_timeout_hours: int = 24, debug_mode: bool = True) -> SimpleWizardService:
    """Get the global simple wizard service instance."""
    global _wizard_service_instance
    
    if _wizard_service_instance is None:
        _wizard_service_instance = SimpleWizardService(
            session_timeout_hours=session_timeout_hours,
            debug_mode=debug_mode
        )
    
    return _wizard_service_instance