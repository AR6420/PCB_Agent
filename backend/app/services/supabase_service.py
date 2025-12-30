"""
Supabase Service Layer for PCB Agent v2
Handles all database operations for Connection Wizard persistence.
"""

import os
import json
import asyncio
from typing import Dict, List, Optional, Any, Union, TYPE_CHECKING
from datetime import datetime, timedelta, timezone
from dataclasses import asdict
import logging
import hashlib

from supabase import create_client, Client
from postgrest import APIError
import asyncpg
from dotenv import load_dotenv

# Lazy import to avoid circular dependency
if TYPE_CHECKING:
    from app.services.connection_wizard.connection_models import (
        Connection, ConnectionSet, PinReference, ConnectionCategory
    )

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

class BaseSchematicStorage:
    """
    Supabase storage service for Connection Wizard base schematics.
    Provides persistent storage for complete base schematics during wizard sessions.
    """

    def __init__(self):
        self.supabase = SupabaseService()
        self.table_name = "wizard_base_schematics"

    async def store_base_schematic(
        self,
        session_id: str,
        schematic_content: str,
        component_count: int,
        ttl_hours: int = 24,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Store complete base schematic with automatic expiration.

        Args:
            session_id: Unique wizard session identifier
            schematic_content: Complete KiCad S-expression content
            component_count: Number of components in base schematic
            ttl_hours: Time to live in hours (default 24)
            metadata: Additional session metadata

        Returns:
            Storage confirmation with session details
        """
        if not self.supabase.enabled:
            logger.warning("Supabase not enabled, base schematic storage disabled")
            return {"success": False, "error": "Supabase not configured"}

        try:
            expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)

            data = {
                "session_id": session_id,
                "base_schematic_content": schematic_content,
                "component_count": component_count,
                "expires_at": expires_at.isoformat(),
                "metadata": json.dumps(metadata or {})
            }

            result = self.supabase.client.table(self.table_name).insert(data).execute()

            logger.info(f"✅ Stored base schematic for session {session_id}: {component_count} components, {len(schematic_content)} bytes")

            return {
                "success": True,
                "session_id": session_id,
                "component_count": component_count,
                "size_bytes": len(schematic_content),
                "expires_at": expires_at.isoformat()
            }

        except Exception as e:
            logger.error(f"Failed to store base schematic for session {session_id}: {e}")
            return {"success": False, "error": str(e)}

    async def retrieve_base_schematic(
        self,
        session_id: str
    ) -> Optional[str]:
        """
        Retrieve stored base schematic by session ID.

        Args:
            session_id: Wizard session identifier

        Returns:
            Complete KiCad S-expression content or None if not found
        """
        if not self.supabase.enabled:
            logger.warning("Supabase not enabled, cannot retrieve base schematic")
            return None

        try:
            result = self.supabase.client.table(self.table_name).select("base_schematic_content, component_count, expires_at").eq("session_id", session_id).execute()

            if not result.data or len(result.data) == 0:
                logger.warning(f"No base schematic found for session {session_id}")
                return None

            record = result.data[0]

            # Check if expired
            expires_at_str = record["expires_at"].replace("Z", "+00:00")
            expires_at = datetime.fromisoformat(expires_at_str)

            # Handle both old timezone-naive data and new timezone-aware data
            if expires_at.tzinfo is None:
                # Old data stored without timezone, assume UTC
                expires_at = expires_at.replace(tzinfo=timezone.utc)

            now = datetime.now(timezone.utc)

            logger.info(f"🕐 EXPIRATION CHECK for session {session_id}")
            logger.info(f"  Expires at: {expires_at} (timezone: {expires_at.tzinfo})")
            logger.info(f"  Current time: {now} (timezone: {now.tzinfo})")
            logger.info(f"  Time until expiration: {(expires_at - now).total_seconds()} seconds")

            if now > expires_at:
                logger.warning(f"Base schematic for session {session_id} has expired")
                await self.delete_base_schematic(session_id)  # Clean up expired
                return None

            content = record["base_schematic_content"]
            component_count = record["component_count"]

            logger.info(f"✅ Retrieved base schematic for session {session_id}: {component_count} components, {len(content)} bytes")

            return content

        except Exception as e:
            logger.error(f"Failed to retrieve base schematic for session {session_id}: {e}")
            return None

    async def delete_base_schematic(
        self,
        session_id: str
    ) -> bool:
        """
        Delete stored base schematic after wizard completion or expiration.

        Args:
            session_id: Wizard session identifier

        Returns:
            True if deleted successfully, False otherwise
        """
        if not self.supabase.enabled:
            return False

        try:
            self.supabase.client.table(self.table_name).delete().eq("session_id", session_id).execute()

            logger.info(f"✅ Deleted base schematic for session {session_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete base schematic for session {session_id}: {e}")
            return False

    async def cleanup_expired(self) -> int:
        """
        Clean up all expired base schematics.
        Should be run periodically (e.g., hourly cron job).

        Returns:
            Number of expired records deleted
        """
        if not self.supabase.enabled:
            return 0

        try:
            now = datetime.now().isoformat()

            # Get expired records
            result = self.supabase.client.table(self.table_name).select("session_id").lt("expires_at", now).execute()

            expired_count = len(result.data) if result.data else 0

            if expired_count > 0:
                # Delete expired records
                self.supabase.client.table(self.table_name).delete().lt("expires_at", now).execute()
                logger.info(f"✅ Cleaned up {expired_count} expired base schematics")

            return expired_count

        except Exception as e:
            logger.error(f"Failed to cleanup expired base schematics: {e}")
            return 0

class SupabaseService:
    """
    Supabase service for Connection Wizard persistence.
    Provides async/await interface for database operations.
    """

    def __init__(self):
        self.url = os.getenv("SUPABASE_URL")
        self.key = os.getenv("SUPABASE_KEY")

        if not self.url or not self.key:
            logger.warning("Supabase credentials not configured. Using fallback mode.")
            self.enabled = False
            self.client = None
            self.async_client = None
        else:
            self.enabled = True
            self.client: Client = create_client(self.url, self.key)
            self.async_client = None  # Will be initialized on first async operation
            logger.info("Supabase service initialized successfully")

    async def get_async_client(self):
        """Get async PostgreSQL client for complex operations."""
        if not self.enabled:
            return None

        if self.async_client is None:
            try:
                # Parse Supabase URL to get PostgreSQL connection details
                # Format: https://project-id.supabase.co -> PostgreSQL connection
                project_id = self.url.replace("https://", "").replace(".supabase.co", "")

                # Use direct PostgreSQL connection for async operations
                # This requires service role key for direct DB access
                # For now, we'll use the REST API client
                pass
            except Exception as e:
                logger.warning(f"Could not initialize async client: {e}")

        return self.async_client

    def is_enabled(self) -> bool:
        """Check if Supabase service is available."""
        return self.enabled

    # ========== Session Management ==========

    async def create_session(
        self,
        session_id: str,
        components: List[Dict[str, Any]],
        project_name: Optional[str] = None,
        mode: str = "AI_ASSISTED",
        user_metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Create a new wizard session."""
        if not self.enabled:
            return False

        try:
            session_data = {
                "session_id": session_id,
                "project_name": project_name or f"Project_{session_id[:8]}",
                "mode": mode,
                "status": "active",
                "components": components,
                "created_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + timedelta(hours=24)).isoformat(),
                "user_metadata": user_metadata or {}
            }

            result = self.client.table("wizard_sessions").insert(session_data).execute()

            if result.data:
                logger.info(f"Created session {session_id} in Supabase")
                await self.log_activity(session_id, "session_created", {"mode": mode})
                return True
            else:
                logger.error(f"Failed to create session {session_id}")
                return False

        except Exception as e:
            logger.error(f"Error creating session {session_id}: {e}")
            return False

    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve session information."""
        if not self.enabled:
            return None

        try:
            result = self.client.table("wizard_sessions").select("*").eq("session_id", session_id).execute()

            if result.data and len(result.data) > 0:
                session = result.data[0]

                # Check if session is expired
                expires_at = datetime.fromisoformat(session["expires_at"].replace("Z", "+00:00"))
                if datetime.now(expires_at.tzinfo) > expires_at and session["status"] == "active":
                    await self.expire_session(session_id)
                    return None

                return session
            else:
                return None

        except Exception as e:
            logger.error(f"Error retrieving session {session_id}: {e}")
            return None

    async def update_session_status(self, session_id: str, status: str) -> bool:
        """Update session status."""
        if not self.enabled:
            return False

        try:
            result = self.client.table("wizard_sessions").update({"status": status}).eq("session_id", session_id).execute()

            if result.data:
                logger.info(f"Updated session {session_id} status to {status}")
                await self.log_activity(session_id, "status_changed", {"new_status": status})
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"Error updating session {session_id} status: {e}")
            return False

    async def expire_session(self, session_id: str) -> bool:
        """Mark session as expired."""
        return await self.update_session_status(session_id, "expired")

    async def extend_session(self, session_id: str, hours: int = 24) -> bool:
        """Extend session expiration."""
        if not self.enabled:
            return False

        try:
            new_expires_at = (datetime.utcnow() + timedelta(hours=hours)).isoformat()
            result = self.client.table("wizard_sessions").update({
                "expires_at": new_expires_at
            }).eq("session_id", session_id).execute()

            if result.data:
                logger.info(f"Extended session {session_id} for {hours} hours")
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"Error extending session {session_id}: {e}")
            return False

    # ========== Connection Management ==========

    async def add_connection(self, session_id: str, connection: "Connection") -> bool:
        """Add a connection to the session."""
        if not self.enabled:
            return False

        try:
            # Lazy import to avoid circular dependency
            from app.services.connection_wizard.connection_models import Connection

            # Convert Connection object to database format
            connection_data = {
                "session_id": session_id,
                "connection_id": getattr(connection, 'id', None),
                "net_name": connection.net_name,
                "from_component": connection.from_pin.component_ref,
                "from_pin": connection.from_pin.pin_id,
                "to_components": [
                    {"component_ref": pin.component_ref, "pin_id": pin.pin_id}
                    for pin in connection.to_pins
                ],
                "category": connection.category.value if hasattr(connection.category, 'value') else str(connection.category),
                "voltage_level": float(connection.voltage_level) if connection.voltage_level else None,
                "current_rating": float(connection.current_rating) if connection.current_rating else None,
                "description": connection.description,
                "validation_status": "pending",
                "validation_errors": []
            }

            result = self.client.table("wizard_connections").insert(connection_data).execute()

            if result.data:
                logger.info(f"Added connection {connection.net_name} to session {session_id}")
                await self.log_activity(session_id, "connection_added", {
                    "net_name": connection.net_name,
                    "from": f"{connection.from_pin.component_ref}.{connection.from_pin.pin_id}",
                    "to_count": len(connection.to_pins)
                })
                return True
            else:
                logger.error(f"Failed to add connection {connection.net_name}")
                return False

        except Exception as e:
            logger.error(f"Error adding connection to session {session_id}: {e}")
            return False

    async def get_connections(self, session_id: str) -> List["Connection"]:
        """Get all connections for a session."""
        if not self.enabled:
            return []

        try:
            # Lazy import to avoid circular dependency
            from app.services.connection_wizard.connection_models import (
                Connection, PinReference, ConnectionCategory
            )

            result = self.client.table("wizard_connections").select("*").eq("session_id", session_id).execute()

            connections = []
            if result.data:
                for conn_data in result.data:
                    # Convert database format back to Connection object
                    from_pin = PinReference(
                        component_ref=conn_data["from_component"],
                        pin_id=conn_data["from_pin"]
                    )

                    to_pins = [
                        PinReference(component_ref=pin["component_ref"], pin_id=pin["pin_id"])
                        for pin in conn_data["to_components"]
                    ]

                    connection = Connection(
                        net_name=conn_data["net_name"],
                        from_pin=from_pin,
                        to_pins=to_pins,
                        category=ConnectionCategory(conn_data["category"]) if conn_data["category"] else ConnectionCategory.SIGNAL,
                        voltage_level=conn_data["voltage_level"],
                        current_rating=conn_data["current_rating"],
                        description=conn_data["description"]
                    )

                    connections.append(connection)

            return connections

        except Exception as e:
            logger.error(f"Error getting connections for session {session_id}: {e}")
            return []

    async def update_connection_validation(
        self,
        session_id: str,
        net_name: str,
        status: str,
        errors: List[Dict[str, Any]] = None
    ) -> bool:
        """Update connection validation status."""
        if not self.enabled:
            return False

        try:
            update_data = {
                "validation_status": status,
                "validation_errors": errors or []
            }

            result = self.client.table("wizard_connections").update(update_data).eq("session_id", session_id).eq("net_name", net_name).execute()

            if result.data:
                await self.log_activity(session_id, "connection_validated", {
                    "net_name": net_name,
                    "status": status,
                    "error_count": len(errors) if errors else 0
                })
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"Error updating connection validation: {e}")
            return False

    # ========== Finalized Connections ==========

    async def store_finalized_connections(
        self,
        session_id: str,
        connection_set: "ConnectionSet",
        net_labels: Dict[str, Any]
    ) -> bool:
        """Store finalized connections for schematic generation."""
        if not self.enabled:
            return False

        try:
            # Lazy import to avoid circular dependency
            from app.services.connection_wizard.connection_models import ConnectionSet

            # Convert ConnectionSet to serializable format
            connections_data = []
            for connection in connection_set.connections:
                conn_dict = {
                    "net_name": connection.net_name,
                    "from_pin": {
                        "component_ref": connection.from_pin.component_ref,
                        "pin_id": connection.from_pin.pin_id
                    },
                    "to_pins": [
                        {"component_ref": pin.component_ref, "pin_id": pin.pin_id}
                        for pin in connection.to_pins
                    ],
                    "category": connection.category.value if hasattr(connection.category, 'value') else str(connection.category),
                    "voltage_level": connection.voltage_level,
                    "current_rating": connection.current_rating,
                    "description": connection.description
                }
                connections_data.append(conn_dict)

            finalized_data = {
                "session_id": session_id,
                "connections": connections_data,
                "net_labels": net_labels,
                "validation_summary": {
                    "total_connections": len(connections_data),
                    "finalized_at": datetime.utcnow().isoformat()
                },
                "finalized_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + timedelta(days=7)).isoformat()
            }

            # Use upsert to handle duplicate session_ids
            result = self.client.table("finalized_connections").upsert(finalized_data).execute()

            if result.data:
                logger.info(f"Stored finalized connections for session {session_id}")
                await self.update_session_status(session_id, "finalized")
                await self.log_activity(session_id, "connections_finalized", {
                    "connection_count": len(connections_data),
                    "net_label_count": len(net_labels)
                })
                return True
            else:
                logger.error(f"Failed to store finalized connections for session {session_id}")
                return False

        except Exception as e:
            logger.error(f"Error storing finalized connections for session {session_id}: {e}")
            return False

    async def get_finalized_connections(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve finalized connections for schematic generation."""
        if not self.enabled:
            return None

        try:
            result = self.client.table("finalized_connections").select("*").eq("session_id", session_id).execute()

            if result.data and len(result.data) > 0:
                finalized = result.data[0]

                # Check if finalized data is expired
                expires_at = datetime.fromisoformat(finalized["expires_at"].replace("Z", "+00:00"))
                if datetime.now(expires_at.tzinfo) > expires_at:
                    logger.warning(f"Finalized connections for session {session_id} have expired")
                    return None

                return finalized
            else:
                return None

        except Exception as e:
            logger.error(f"Error retrieving finalized connections for session {session_id}: {e}")
            return None

    # ========== Activity Logging ==========

    async def log_activity(
        self,
        session_id: str,
        activity_type: str,
        activity_data: Dict[str, Any] = None
    ) -> bool:
        """Log session activity for debugging and analytics."""
        if not self.enabled:
            return False

        try:
            activity_record = {
                "session_id": session_id,
                "activity_type": activity_type,
                "activity_data": activity_data or {},
                "timestamp": datetime.utcnow().isoformat()
            }

            # Use insert without waiting for result to avoid blocking
            self.client.table("session_activity").insert(activity_record).execute()
            return True

        except Exception as e:
            logger.warning(f"Error logging activity for session {session_id}: {e}")
            return False

    async def get_session_activity(self, session_id: str) -> List[Dict[str, Any]]:
        """Get activity log for a session."""
        if not self.enabled:
            return []

        try:
            result = self.client.table("session_activity").select("*").eq("session_id", session_id).order("timestamp", desc=False).execute()
            return result.data or []

        except Exception as e:
            logger.error(f"Error getting session activity: {e}")
            return []

    # ========== AI Suggestions Cache ==========

    def _components_hash(self, components: List[Dict[str, Any]]) -> str:
        """Generate hash for components to use as cache key."""
        components_str = json.dumps(components, sort_keys=True)
        return hashlib.sha256(components_str.encode()).hexdigest()

    async def get_cached_suggestions(self, components: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        """Get cached AI suggestions for components."""
        if not self.enabled:
            return None

        try:
            components_hash = self._components_hash(components)
            result = self.client.table("ai_suggestions_cache").select("*").eq("components_hash", components_hash).execute()

            if result.data and len(result.data) > 0:
                cache_entry = result.data[0]

                # Check if cache is expired
                expires_at = datetime.fromisoformat(cache_entry["expires_at"].replace("Z", "+00:00"))
                if datetime.now(expires_at.tzinfo) <= expires_at:
                    logger.info(f"Using cached AI suggestions for components hash {components_hash[:8]}")
                    return cache_entry["suggestions"]

            return None

        except Exception as e:
            logger.warning(f"Error getting cached suggestions: {e}")
            return None

    async def cache_suggestions(
        self,
        components: List[Dict[str, Any]],
        suggestions: List[Dict[str, Any]],
        model_used: str = "gpt-oss:120b"
    ) -> bool:
        """Cache AI suggestions for components."""
        if not self.enabled:
            return False

        try:
            components_hash = self._components_hash(components)
            cache_data = {
                "components_hash": components_hash,
                "suggestions": suggestions,
                "model_used": model_used,
                "created_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + timedelta(hours=1)).isoformat()
            }

            # Use upsert to handle duplicate hashes
            result = self.client.table("ai_suggestions_cache").upsert(cache_data).execute()

            if result.data:
                logger.info(f"Cached AI suggestions for components hash {components_hash[:8]}")
                return True
            else:
                return False

        except Exception as e:
            logger.warning(f"Error caching suggestions: {e}")
            return False

    # ========== Cleanup Operations ==========

    async def cleanup_expired_data(self) -> Dict[str, int]:
        """Clean up expired sessions and data."""
        if not self.enabled:
            return {"error": "Service not enabled"}

        cleanup_stats = {
            "expired_sessions": 0,
            "deleted_sessions": 0,
            "deleted_finalized": 0,
            "deleted_activity": 0,
            "deleted_cache": 0
        }

        try:
            # This would ideally call the stored procedure
            # For now, we'll do basic cleanup through the API

            # Mark expired sessions
            current_time = datetime.utcnow().isoformat()
            expired_result = self.client.table("wizard_sessions").update({"status": "expired"}).lt("expires_at", current_time).eq("status", "active").execute()
            cleanup_stats["expired_sessions"] = len(expired_result.data or [])

            # Note: More complex cleanup operations would require direct DB access
            # For now, rely on the scheduled cleanup function in the database

            logger.info(f"Cleanup completed: {cleanup_stats}")
            return cleanup_stats

        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
            cleanup_stats["error"] = str(e)
            return cleanup_stats

    # ========== Health Check ==========

    async def health_check(self) -> Dict[str, Any]:
        """Check Supabase service health."""
        if not self.enabled:
            return {
                "status": "disabled",
                "message": "Supabase credentials not configured"
            }

        try:
            # Simple test query
            result = self.client.table("wizard_sessions").select("count", count="exact").limit(1).execute()

            return {
                "status": "healthy",
                "url": self.url,
                "session_count": result.count,
                "timestamp": datetime.utcnow().isoformat()
            }

        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }


# Lazy global instance initialization
# Don't instantiate immediately - wait until first use to ensure .env is loaded
_supabase_service_instance = None

def get_supabase_service() -> SupabaseService:
    """
    Get the global Supabase service instance using lazy initialization.
    This ensures environment variables from .env are loaded before instantiation.
    """
    global _supabase_service_instance
    if _supabase_service_instance is None:
        _supabase_service_instance = SupabaseService()
    return _supabase_service_instance

# Provide backward compatibility with old import pattern
# This will trigger lazy initialization on first attribute access
class _LazySupabaseServiceProxy:
    """Proxy that lazily initializes the actual service on first use."""
    def __getattr__(self, name):
        return getattr(get_supabase_service(), name)

    def __bool__(self):
        return get_supabase_service().enabled

    def __repr__(self):
        return repr(get_supabase_service())

supabase_service = _LazySupabaseServiceProxy()