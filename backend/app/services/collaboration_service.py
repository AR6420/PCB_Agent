"""
Real-time collaboration service for PCB editing.

This module provides WebSocket-based real-time collaboration features:
- Multi-user PCB editing sessions
- Real-time cursor tracking and user presence
- Conflict resolution for simultaneous edits
- Change synchronization and operational transforms
- Session management and user authentication
"""

import asyncio
import json
import time
import uuid
from typing import Dict, List, Optional, Set, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum

import websockets
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from ..core.config import settings


class CollaborationEventType(str, Enum):
    """Types of collaboration events."""
    USER_JOIN = "user_join"
    USER_LEAVE = "user_leave"
    CURSOR_UPDATE = "cursor_update"
    COMPONENT_SELECT = "component_select"
    COMPONENT_MOVE = "component_move"
    COMPONENT_ROTATE = "component_rotate"
    COMPONENT_DELETE = "component_delete"
    COMPONENT_ADD = "component_add"
    ROUTE_START = "route_start"
    ROUTE_UPDATE = "route_update"
    ROUTE_COMPLETE = "route_complete"
    ROUTE_DELETE = "route_delete"
    LAYER_TOGGLE = "layer_toggle"
    VIEW_CHANGE = "view_change"
    CHAT_MESSAGE = "chat_message"
    SYSTEM_MESSAGE = "system_message"
    CONFLICT_DETECTED = "conflict_detected"
    CONFLICT_RESOLVED = "conflict_resolved"
    OPERATION_LOCK = "operation_lock"
    OPERATION_UNLOCK = "operation_unlock"


class UserRole(str, Enum):
    """User roles in collaboration session."""
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"
    GUEST = "guest"


class ConflictResolutionStrategy(str, Enum):
    """Strategies for resolving editing conflicts."""
    LAST_WRITER_WINS = "last_writer_wins"
    OPERATIONAL_TRANSFORM = "operational_transform"
    MANUAL_RESOLUTION = "manual_resolution"
    LOCK_BASED = "lock_based"


@dataclass
class UserCursor:
    """User cursor position and state."""
    x: float
    y: float
    timestamp: float
    layer_id: Optional[int] = None
    tool: Optional[str] = None
    selection: Optional[List[str]] = None


@dataclass
class CollaborationUser:
    """User in a collaboration session."""
    user_id: str
    username: str
    email: str
    role: UserRole
    color: str
    cursor: Optional[UserCursor] = None
    last_seen: float = Field(default_factory=time.time)
    is_active: bool = True
    current_tool: Optional[str] = None
    locked_objects: Set[str] = Field(default_factory=set)


class CollaborationEvent(BaseModel):
    """Base class for collaboration events."""
    event_type: CollaborationEventType
    user_id: str
    session_id: str
    timestamp: float = Field(default_factory=time.time)
    data: Dict[str, Any] = Field(default_factory=dict)
    operation_id: Optional[str] = None


class ComponentOperation(BaseModel):
    """Component manipulation operation."""
    operation_type: str  # move, rotate, delete, add, select
    component_id: str
    previous_state: Optional[Dict[str, Any]] = None
    new_state: Dict[str, Any]
    timestamp: float = Field(default_factory=time.time)
    user_id: str


class OperationalTransform(BaseModel):
    """Operational transform for conflict resolution."""
    original_operation: ComponentOperation
    transformed_operation: ComponentOperation
    context_operations: List[ComponentOperation] = Field(default_factory=list)
    resolution_strategy: ConflictResolutionStrategy


class CollaborationSession:
    """Manages a real-time collaboration session."""
    
    def __init__(self, session_id: str, project_name: str, owner_id: str):
        self.session_id = session_id
        self.project_name = project_name
        self.owner_id = owner_id
        self.created_at = time.time()
        self.last_activity = time.time()
        
        # User management
        self.users: Dict[str, CollaborationUser] = {}
        self.connections: Dict[str, WebSocket] = {}
        self.user_colors = self._generate_user_colors()
        
        # State management
        self.operation_history: List[ComponentOperation] = []
        self.pending_operations: Dict[str, ComponentOperation] = {}
        self.locked_objects: Dict[str, str] = {}  # object_id -> user_id
        
        # Conflict resolution
        self.conflict_resolution_strategy = ConflictResolutionStrategy.OPERATIONAL_TRANSFORM
        self.operation_queue: asyncio.Queue = asyncio.Queue()
        
        # Session settings
        self.max_users = settings.COLLABORATION_MAX_USERS
        self.auto_save_interval = settings.COLLABORATION_AUTOSAVE_INTERVAL
        self.cursor_update_throttle = 0.1  # seconds
        
    def _generate_user_colors(self) -> List[str]:
        """Generate distinct colors for users."""
        return [
            "#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4",
            "#FECA57", "#FF9FF3", "#54A0FF", "#5F27CD",
            "#00D2D3", "#FF9F43", "#EE5A24", "#0984E3",
            "#6C5CE7", "#A29BFE", "#FD79A8", "#E17055"
        ]
    
    async def add_user(self, user_id: str, username: str, email: str, 
                      websocket: WebSocket, role: UserRole = UserRole.EDITOR) -> bool:
        """Add a user to the collaboration session."""
        if len(self.users) >= self.max_users:
            return False
            
        # Assign color
        color = self.user_colors[len(self.users) % len(self.user_colors)]
        
        user = CollaborationUser(
            user_id=user_id,
            username=username,
            email=email,
            role=role,
            color=color,
            last_seen=time.time(),
            is_active=True
        )
        
        self.users[user_id] = user
        self.connections[user_id] = websocket
        self.last_activity = time.time()
        
        # Notify other users
        await self._broadcast_user_event(CollaborationEventType.USER_JOIN, user_id, {
            "username": username,
            "role": role.value,
            "color": color,
            "user_count": len(self.users)
        })
        
        # Send current session state to new user
        await self._send_session_state(user_id)
        
        return True
    
    async def remove_user(self, user_id: str) -> None:
        """Remove a user from the collaboration session."""
        if user_id not in self.users:
            return
            
        user = self.users[user_id]
        
        # Release any locked objects
        for obj_id in list(user.locked_objects):
            await self._unlock_object(obj_id, user_id)
        
        # Remove user
        del self.users[user_id]
        if user_id in self.connections:
            del self.connections[user_id]
        
        self.last_activity = time.time()
        
        # Notify other users
        await self._broadcast_user_event(CollaborationEventType.USER_LEAVE, user_id, {
            "username": user.username,
            "user_count": len(self.users)
        })
    
    async def update_cursor(self, user_id: str, x: float, y: float, 
                           layer_id: Optional[int] = None, tool: Optional[str] = None) -> None:
        """Update user cursor position."""
        if user_id not in self.users:
            return
            
        user = self.users[user_id]
        current_time = time.time()
        
        # Throttle cursor updates
        if (user.cursor and 
            current_time - user.cursor.timestamp < self.cursor_update_throttle):
            return
        
        user.cursor = UserCursor(
            x=x, y=y, 
            timestamp=current_time,
            layer_id=layer_id,
            tool=tool
        )
        user.last_seen = current_time
        
        # Broadcast cursor update
        await self._broadcast_user_event(CollaborationEventType.CURSOR_UPDATE, user_id, {
            "x": x, "y": y,
            "layer_id": layer_id,
            "tool": tool,
            "color": user.color
        }, exclude_user=user_id)
    
    async def handle_component_operation(self, user_id: str, operation: ComponentOperation) -> bool:
        """Handle component manipulation operation with conflict resolution."""
        if user_id not in self.users:
            return False
        
        user = self.users[user_id]
        operation.user_id = user_id
        operation.operation_id = str(uuid.uuid4())
        
        # Check if object is locked by another user
        if (operation.component_id in self.locked_objects and 
            self.locked_objects[operation.component_id] != user_id):
            await self._send_conflict_notification(user_id, operation, "object_locked")
            return False
        
        # Check for conflicts with pending operations
        conflicts = self._detect_conflicts(operation)
        
        if conflicts:
            if self.conflict_resolution_strategy == ConflictResolutionStrategy.OPERATIONAL_TRANSFORM:
                resolved_operation = await self._apply_operational_transform(operation, conflicts)
                if resolved_operation:
                    operation = resolved_operation
                else:
                    await self._send_conflict_notification(user_id, operation, "transform_failed")
                    return False
            elif self.conflict_resolution_strategy == ConflictResolutionStrategy.LOCK_BASED:
                await self._send_conflict_notification(user_id, operation, "lock_required")
                return False
            elif self.conflict_resolution_strategy == ConflictResolutionStrategy.LAST_WRITER_WINS:
                # Simply proceed with the operation
                pass
        
        # Apply operation
        await self._apply_operation(operation)
        
        # Broadcast to other users
        await self._broadcast_operation(operation, exclude_user=user_id)
        
        # Add to history
        self.operation_history.append(operation)
        self.last_activity = time.time()
        
        return True
    
    async def lock_object(self, user_id: str, object_id: str) -> bool:
        """Lock an object for exclusive editing."""
        if object_id in self.locked_objects:
            return False
        
        if user_id not in self.users:
            return False
        
        self.locked_objects[object_id] = user_id
        self.users[user_id].locked_objects.add(object_id)
        
        await self._broadcast_user_event(CollaborationEventType.OPERATION_LOCK, user_id, {
            "object_id": object_id,
            "username": self.users[user_id].username
        })
        
        return True
    
    async def unlock_object(self, user_id: str, object_id: str) -> bool:
        """Unlock an object."""
        return await self._unlock_object(object_id, user_id)
    
    async def _unlock_object(self, object_id: str, user_id: str) -> bool:
        """Internal method to unlock an object."""
        if (object_id not in self.locked_objects or 
            self.locked_objects[object_id] != user_id):
            return False
        
        del self.locked_objects[object_id]
        if user_id in self.users:
            self.users[user_id].locked_objects.discard(object_id)
        
        await self._broadcast_user_event(CollaborationEventType.OPERATION_UNLOCK, user_id, {
            "object_id": object_id,
            "username": self.users[user_id].username if user_id in self.users else "Unknown"
        })
        
        return True
    
    def _detect_conflicts(self, operation: ComponentOperation) -> List[ComponentOperation]:
        """Detect conflicts with pending operations."""
        conflicts = []
        
        for pending_op in self.pending_operations.values():
            if (pending_op.component_id == operation.component_id and
                pending_op.user_id != operation.user_id):
                
                # Check for temporal overlap
                time_diff = abs(pending_op.timestamp - operation.timestamp)
                if time_diff < 1.0:  # 1 second conflict window
                    conflicts.append(pending_op)
        
        return conflicts
    
    async def _apply_operational_transform(self, operation: ComponentOperation, 
                                         conflicts: List[ComponentOperation]) -> Optional[ComponentOperation]:
        """Apply operational transform to resolve conflicts."""
        try:
            # Simple transform: adjust position for move operations
            if operation.operation_type == "move" and conflicts:
                conflict = conflicts[0]
                if conflict.operation_type == "move":
                    # Apply delta to avoid overlap
                    new_x = operation.new_state.get("x", 0) + 10
                    new_y = operation.new_state.get("y", 0) + 10
                    
                    transformed_operation = operation.copy()
                    transformed_operation.new_state["x"] = new_x
                    transformed_operation.new_state["y"] = new_y
                    
                    return transformed_operation
            
            return operation
            
        except Exception:
            return None
    
    async def _apply_operation(self, operation: ComponentOperation) -> None:
        """Apply operation to session state."""
        # This would integrate with the actual PCB data model
        # For now, we just store it
        self.pending_operations[operation.operation_id] = operation
        
        # Remove from pending after a delay
        asyncio.create_task(self._cleanup_pending_operation(operation.operation_id))
    
    async def _cleanup_pending_operation(self, operation_id: str) -> None:
        """Remove operation from pending list after delay."""
        await asyncio.sleep(5.0)  # 5 second cleanup delay
        self.pending_operations.pop(operation_id, None)
    
    async def _broadcast_operation(self, operation: ComponentOperation, exclude_user: Optional[str] = None) -> None:
        """Broadcast operation to all users except excluded."""
        event = CollaborationEvent(
            event_type=getattr(CollaborationEventType, f"COMPONENT_{operation.operation_type.upper()}", 
                              CollaborationEventType.SYSTEM_MESSAGE),
            user_id=operation.user_id,
            session_id=self.session_id,
            operation_id=operation.operation_id,
            data={
                "operation": operation.dict(),
                "username": self.users[operation.user_id].username
            }
        )
        
        await self._broadcast_event(event, exclude_user)
    
    async def _broadcast_user_event(self, event_type: CollaborationEventType, 
                                   user_id: str, data: Dict[str, Any], 
                                   exclude_user: Optional[str] = None) -> None:
        """Broadcast user-related event."""
        event = CollaborationEvent(
            event_type=event_type,
            user_id=user_id,
            session_id=self.session_id,
            data=data
        )
        
        await self._broadcast_event(event, exclude_user)
    
    async def _broadcast_event(self, event: CollaborationEvent, exclude_user: Optional[str] = None) -> None:
        """Broadcast event to all connected users."""
        message = event.json()
        
        disconnected_users = []
        
        for user_id, websocket in self.connections.items():
            if exclude_user and user_id == exclude_user:
                continue
                
            try:
                await websocket.send_text(message)
            except WebSocketDisconnect:
                disconnected_users.append(user_id)
            except Exception:
                disconnected_users.append(user_id)
        
        # Clean up disconnected users
        for user_id in disconnected_users:
            await self.remove_user(user_id)
    
    async def _send_session_state(self, user_id: str) -> None:
        """Send current session state to a user."""
        if user_id not in self.connections:
            return
        
        # Get other users' cursors and info
        users_info = []
        for uid, user in self.users.items():
            if uid != user_id:
                user_info = {
                    "user_id": uid,
                    "username": user.username,
                    "role": user.role.value,
                    "color": user.color,
                    "is_active": user.is_active,
                    "current_tool": user.current_tool
                }
                
                if user.cursor:
                    user_info["cursor"] = {
                        "x": user.cursor.x,
                        "y": user.cursor.y,
                        "layer_id": user.cursor.layer_id,
                        "tool": user.cursor.tool
                    }
                
                users_info.append(user_info)
        
        # Get locked objects
        locked_objects = []
        for obj_id, lock_user_id in self.locked_objects.items():
            if lock_user_id in self.users:
                locked_objects.append({
                    "object_id": obj_id,
                    "user_id": lock_user_id,
                    "username": self.users[lock_user_id].username
                })
        
        state_event = CollaborationEvent(
            event_type=CollaborationEventType.SYSTEM_MESSAGE,
            user_id="system",
            session_id=self.session_id,
            data={
                "type": "session_state",
                "users": users_info,
                "locked_objects": locked_objects,
                "operation_history": [op.dict() for op in self.operation_history[-10:]],  # Last 10 operations
                "your_user_id": user_id,
                "your_color": self.users[user_id].color,
                "session_info": {
                    "project_name": self.project_name,
                    "created_at": self.created_at,
                    "user_count": len(self.users)
                }
            }
        )
        
        try:
            await self.connections[user_id].send_text(state_event.json())
        except Exception:
            await self.remove_user(user_id)
    
    async def _send_conflict_notification(self, user_id: str, operation: ComponentOperation, 
                                        conflict_type: str) -> None:
        """Send conflict notification to user."""
        if user_id not in self.connections:
            return
        
        event = CollaborationEvent(
            event_type=CollaborationEventType.CONFLICT_DETECTED,
            user_id=user_id,
            session_id=self.session_id,
            data={
                "conflict_type": conflict_type,
                "operation": operation.dict(),
                "message": f"Conflict detected: {conflict_type}",
                "suggested_action": self._get_conflict_suggestion(conflict_type)
            }
        )
        
        try:
            await self.connections[user_id].send_text(event.json())
        except Exception:
            await self.remove_user(user_id)
    
    def _get_conflict_suggestion(self, conflict_type: str) -> str:
        """Get suggestion for resolving conflict."""
        suggestions = {
            "object_locked": "Please wait for the other user to finish editing this component.",
            "transform_failed": "Unable to merge changes automatically. Please try again.",
            "lock_required": "This object requires exclusive access. Request a lock to edit."
        }
        return suggestions.get(conflict_type, "Please try your operation again.")
    
    def is_empty(self) -> bool:
        """Check if session has no active users."""
        return len(self.users) == 0
    
    def is_expired(self, timeout_hours: int = 24) -> bool:
        """Check if session is expired."""
        return time.time() - self.last_activity > (timeout_hours * 3600)


class CollaborationService:
    """Service for managing real-time collaboration sessions."""
    
    def __init__(self):
        self.sessions: Dict[str, CollaborationSession] = {}
        self.user_sessions: Dict[str, str] = {}  # user_id -> session_id
        self.cleanup_task: Optional[asyncio.Task] = None
        
    async def start(self) -> None:
        """Start the collaboration service."""
        self.cleanup_task = asyncio.create_task(self._cleanup_sessions())
    
    async def stop(self) -> None:
        """Stop the collaboration service."""
        if self.cleanup_task:
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
    
    async def create_session(self, project_name: str, owner_id: str, 
                           owner_username: str, owner_email: str) -> str:
        """Create a new collaboration session."""
        session_id = f"session_{uuid.uuid4().hex[:8]}"
        
        session = CollaborationSession(session_id, project_name, owner_id)
        self.sessions[session_id] = session
        
        return session_id
    
    async def join_session(self, session_id: str, user_id: str, username: str, 
                          email: str, websocket: WebSocket, 
                          role: UserRole = UserRole.EDITOR) -> bool:
        """Join an existing collaboration session."""
        if session_id not in self.sessions:
            return False
        
        session = self.sessions[session_id]
        
        # Remove user from previous session if any
        if user_id in self.user_sessions:
            await self.leave_session(user_id)
        
        success = await session.add_user(user_id, username, email, websocket, role)
        if success:
            self.user_sessions[user_id] = session_id
        
        return success
    
    async def leave_session(self, user_id: str) -> None:
        """Leave current collaboration session."""
        if user_id not in self.user_sessions:
            return
        
        session_id = self.user_sessions[user_id]
        if session_id in self.sessions:
            await self.sessions[session_id].remove_user(user_id)
        
        del self.user_sessions[user_id]
    
    async def handle_websocket_message(self, user_id: str, message: str) -> None:
        """Handle incoming WebSocket message."""
        if user_id not in self.user_sessions:
            return
        
        session_id = self.user_sessions[user_id]
        if session_id not in self.sessions:
            return
        
        session = self.sessions[session_id]
        
        try:
            data = json.loads(message)
            event_type = data.get("event_type")
            event_data = data.get("data", {})
            
            if event_type == "cursor_update":
                await session.update_cursor(
                    user_id,
                    event_data.get("x", 0),
                    event_data.get("y", 0),
                    event_data.get("layer_id"),
                    event_data.get("tool")
                )
            
            elif event_type == "component_operation":
                operation = ComponentOperation(**event_data)
                await session.handle_component_operation(user_id, operation)
            
            elif event_type == "lock_object":
                object_id = event_data.get("object_id")
                if object_id:
                    await session.lock_object(user_id, object_id)
            
            elif event_type == "unlock_object":
                object_id = event_data.get("object_id")
                if object_id:
                    await session.unlock_object(user_id, object_id)
            
            elif event_type == "chat_message":
                # Handle chat messages
                await session._broadcast_user_event(
                    CollaborationEventType.CHAT_MESSAGE,
                    user_id,
                    {
                        "message": event_data.get("message", ""),
                        "username": session.users[user_id].username,
                        "timestamp": time.time()
                    }
                )
                
        except Exception as e:
            # Send error message back to user
            error_event = CollaborationEvent(
                event_type=CollaborationEventType.SYSTEM_MESSAGE,
                user_id="system",
                session_id=session_id,
                data={
                    "type": "error",
                    "message": f"Error processing message: {str(e)}"
                }
            )
            
            try:
                await session.connections[user_id].send_text(error_event.json())
            except Exception:
                await self.leave_session(user_id)
    
    def get_session(self, session_id: str) -> Optional[CollaborationSession]:
        """Get collaboration session by ID."""
        return self.sessions.get(session_id)
    
    def get_user_session(self, user_id: str) -> Optional[CollaborationSession]:
        """Get user's current collaboration session."""
        if user_id not in self.user_sessions:
            return None
        
        session_id = self.user_sessions[user_id]
        return self.sessions.get(session_id)
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all active collaboration sessions."""
        sessions_info = []
        
        for session_id, session in self.sessions.items():
            sessions_info.append({
                "session_id": session_id,
                "project_name": session.project_name,
                "owner_id": session.owner_id,
                "user_count": len(session.users),
                "created_at": session.created_at,
                "last_activity": session.last_activity,
                "is_active": len(session.users) > 0
            })
        
        return sessions_info
    
    async def _cleanup_sessions(self) -> None:
        """Periodic cleanup of empty and expired sessions."""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                expired_sessions = []
                
                for session_id, session in self.sessions.items():
                    if session.is_empty() or session.is_expired():
                        expired_sessions.append(session_id)
                
                for session_id in expired_sessions:
                    session = self.sessions[session_id]
                    
                    # Remove all users
                    for user_id in list(session.users.keys()):
                        await session.remove_user(user_id)
                        if user_id in self.user_sessions:
                            del self.user_sessions[user_id]
                    
                    # Remove session
                    del self.sessions[session_id]
                
            except asyncio.CancelledError:
                break
            except Exception:
                # Log error but continue cleanup
                continue


# Global collaboration service instance
collaboration_service = CollaborationService()


async def get_collaboration_service() -> CollaborationService:
    """Get the global collaboration service instance."""
    return collaboration_service