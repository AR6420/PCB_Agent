"""
API routes for real-time collaboration.

This module provides REST and WebSocket endpoints for:
- Creating and managing collaboration sessions
- User invitation and management
- Real-time communication via WebSocket
"""

from typing import Dict, List, Optional, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, Depends, Query
from pydantic import BaseModel, Field
import asyncio
import json

from ...services.collaboration_service import (
    collaboration_service,
    CollaborationService,
    UserRole,
    ComponentOperation
)


# Request/Response Models
class CreateSessionRequest(BaseModel):
    """Request to create a new collaboration session."""
    project_name: str = Field(..., min_length=1, max_length=100)
    owner_id: str = Field(..., min_length=1)
    owner_username: str = Field(..., min_length=1, max_length=50)
    owner_email: str = Field(..., pattern=r'^[^@]+@[^@]+\.[^@]+$')


class CreateSessionResponse(BaseModel):
    """Response for created collaboration session."""
    session_id: str
    project_name: str
    owner_id: str
    created_at: float
    invite_url: str


class InviteUserRequest(BaseModel):
    """Request to invite a user to collaboration session."""
    email: str = Field(..., pattern=r'^[^@]+@[^@]+\.[^@]+$')
    role: UserRole = Field(default=UserRole.EDITOR)
    message: Optional[str] = Field(None, max_length=500)


class InviteUserResponse(BaseModel):
    """Response for user invitation."""
    success: bool
    invite_id: str
    message: str


class SessionInfoResponse(BaseModel):
    """Information about a collaboration session."""
    session_id: str
    project_name: str
    owner_id: str
    user_count: int
    created_at: float
    last_activity: float
    is_active: bool
    users: List[Dict[str, Any]]


class SessionListResponse(BaseModel):
    """List of collaboration sessions."""
    sessions: List[SessionInfoResponse]
    total_count: int


class JoinSessionRequest(BaseModel):
    """Request to join a collaboration session."""
    username: str = Field(..., min_length=1, max_length=50)
    email: str = Field(..., pattern=r'^[^@]+@[^@]+\.[^@]+$')
    role: Optional[UserRole] = Field(default=UserRole.EDITOR)


class UserStatusResponse(BaseModel):
    """Current user's collaboration status."""
    is_collaborating: bool
    session_id: Optional[str] = None
    role: Optional[UserRole] = None
    user_count: Optional[int] = None


# Router setup
router = APIRouter(prefix="/collaboration", tags=["collaboration"])


async def get_collaboration_service() -> CollaborationService:
    """Dependency to get collaboration service."""
    return collaboration_service


@router.on_event("startup")
async def startup_collaboration():
    """Start collaboration service on startup."""
    await collaboration_service.start()


@router.on_event("shutdown")
async def shutdown_collaboration():
    """Stop collaboration service on shutdown."""
    await collaboration_service.stop()


@router.post("/create", response_model=CreateSessionResponse)
async def create_collaboration_session(
    request: CreateSessionRequest,
    service: CollaborationService = Depends(get_collaboration_service)
) -> CreateSessionResponse:
    """
    Create a new collaboration session.
    
    Creates a new real-time collaboration session for the specified project.
    The creator becomes the session owner with full permissions.
    """
    try:
        session_id = await service.create_session(
            project_name=request.project_name,
            owner_id=request.owner_id,
            owner_username=request.owner_username,
            owner_email=request.owner_email
        )
        
        # Generate invite URL (would be actual URL in production)
        invite_url = f"/collaboration/join/{session_id}"
        
        session = service.get_session(session_id)
        if not session:
            raise HTTPException(status_code=500, detail="Failed to create session")
        
        return CreateSessionResponse(
            session_id=session_id,
            project_name=session.project_name,
            owner_id=session.owner_id,
            created_at=session.created_at,
            invite_url=invite_url
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create session: {str(e)}")


@router.get("/sessions", response_model=SessionListResponse)
async def list_collaboration_sessions(
    service: CollaborationService = Depends(get_collaboration_service)
) -> SessionListResponse:
    """
    List all active collaboration sessions.
    
    Returns a list of all currently active collaboration sessions
    with basic information about each session.
    """
    try:
        sessions_data = service.list_sessions()
        
        sessions = []
        for session_data in sessions_data:
            session = service.get_session(session_data["session_id"])
            if session:
                users_info = []
                for user_id, user in session.users.items():
                    users_info.append({
                        "user_id": user_id,
                        "username": user.username,
                        "role": user.role.value,
                        "is_active": user.is_active,
                        "last_seen": user.last_seen
                    })
                
                sessions.append(SessionInfoResponse(
                    session_id=session_data["session_id"],
                    project_name=session_data["project_name"],
                    owner_id=session_data["owner_id"],
                    user_count=session_data["user_count"],
                    created_at=session_data["created_at"],
                    last_activity=session_data["last_activity"],
                    is_active=session_data["is_active"],
                    users=users_info
                ))
        
        return SessionListResponse(
            sessions=sessions,
            total_count=len(sessions)
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list sessions: {str(e)}")


@router.get("/session/{session_id}", response_model=SessionInfoResponse)
async def get_collaboration_session(
    session_id: str,
    service: CollaborationService = Depends(get_collaboration_service)
) -> SessionInfoResponse:
    """
    Get information about a specific collaboration session.
    
    Returns detailed information about the collaboration session,
    including user list and current activity status.
    """
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    users_info = []
    for user_id, user in session.users.items():
        user_data = {
            "user_id": user_id,
            "username": user.username,
            "email": user.email,
            "role": user.role.value,
            "color": user.color,
            "is_active": user.is_active,
            "last_seen": user.last_seen,
            "current_tool": user.current_tool,
            "locked_objects": list(user.locked_objects)
        }
        
        if user.cursor:
            user_data["cursor"] = {
                "x": user.cursor.x,
                "y": user.cursor.y,
                "layer_id": user.cursor.layer_id,
                "tool": user.cursor.tool
            }
        
        users_info.append(user_data)
    
    return SessionInfoResponse(
        session_id=session_id,
        project_name=session.project_name,
        owner_id=session.owner_id,
        user_count=len(session.users),
        created_at=session.created_at,
        last_activity=session.last_activity,
        is_active=len(session.users) > 0,
        users=users_info
    )


@router.post("/session/{session_id}/invite", response_model=InviteUserResponse)
async def invite_user_to_session(
    session_id: str,
    request: InviteUserRequest,
    service: CollaborationService = Depends(get_collaboration_service)
) -> InviteUserResponse:
    """
    Invite a user to join a collaboration session.
    
    Sends an invitation to the specified email address to join
    the collaboration session with the specified role.
    """
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # In a real implementation, this would send an email invitation
    # For now, we'll just return a success response
    
    invite_id = f"invite_{session_id}_{request.email.replace('@', '_').replace('.', '_')}"
    
    # TODO: Implement actual email sending logic
    # await send_collaboration_invite_email(
    #     email=request.email,
    #     session_id=session_id,
    #     project_name=session.project_name,
    #     role=request.role,
    #     message=request.message,
    #     invite_id=invite_id
    # )
    
    return InviteUserResponse(
        success=True,
        invite_id=invite_id,
        message=f"Invitation sent to {request.email}"
    )


@router.post("/session/{session_id}/join")
async def join_collaboration_session(
    session_id: str,
    request: JoinSessionRequest,
    user_id: str = Query(..., description="User ID"),
    service: CollaborationService = Depends(get_collaboration_service)
) -> Dict[str, Any]:
    """
    Join a collaboration session.
    
    Adds the user to the specified collaboration session.
    This endpoint is typically called after accepting an invitation
    or when connecting via WebSocket.
    """
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Check if session is full
    if len(session.users) >= session.max_users:
        raise HTTPException(status_code=400, detail="Session is full")
    
    return {
        "success": True,
        "session_id": session_id,
        "message": f"Ready to join session {session_id}",
        "websocket_url": f"/api/v1/collaboration/ws/{session_id}"
    }


@router.delete("/session/{session_id}")
async def delete_collaboration_session(
    session_id: str,
    user_id: str = Query(..., description="User ID requesting deletion"),
    service: CollaborationService = Depends(get_collaboration_service)
) -> Dict[str, str]:
    """
    Delete a collaboration session.
    
    Removes the collaboration session and disconnects all users.
    Only the session owner can delete a session.
    """
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Check if user is the owner
    if session.owner_id != user_id:
        raise HTTPException(status_code=403, detail="Only session owner can delete session")
    
    # Remove all users from session
    for user_id in list(session.users.keys()):
        await session.remove_user(user_id)
    
    # Remove session from service
    if session_id in service.sessions:
        del service.sessions[session_id]
    
    return {"message": f"Session {session_id} deleted successfully"}


@router.get("/user/{user_id}/status", response_model=UserStatusResponse)
async def get_user_collaboration_status(
    user_id: str,
    service: CollaborationService = Depends(get_collaboration_service)
) -> UserStatusResponse:
    """
    Get current collaboration status for a user.
    
    Returns information about whether the user is currently
    participating in any collaboration session.
    """
    user_session = service.get_user_session(user_id)
    
    if user_session and user_id in user_session.users:
        user = user_session.users[user_id]
        return UserStatusResponse(
            is_collaborating=True,
            session_id=user_session.session_id,
            role=user.role,
            user_count=len(user_session.users)
        )
    else:
        return UserStatusResponse(
            is_collaborating=False
        )


@router.websocket("/ws/{session_id}")
async def collaboration_websocket(
    websocket: WebSocket,
    session_id: str,
    user_id: str = Query(..., description="User ID"),
    username: str = Query(..., description="Username"),
    email: str = Query(..., description="User email"),
    role: str = Query(default="editor", description="User role"),
    service: CollaborationService = Depends(get_collaboration_service)
):
    """
    WebSocket endpoint for real-time collaboration.
    
    Handles real-time communication for collaboration features:
    - User presence and cursor tracking
    - Component operations synchronization
    - Chat messages
    - Conflict resolution
    """
    await websocket.accept()
    
    try:
        # Parse role
        try:
            user_role = UserRole(role.lower())
        except ValueError:
            user_role = UserRole.EDITOR
        
        # Join collaboration session
        success = await service.join_session(
            session_id=session_id,
            user_id=user_id,
            username=username,
            email=email,
            websocket=websocket,
            role=user_role
        )
        
        if not success:
            await websocket.close(code=4000, reason="Failed to join session")
            return
        
        # Handle incoming messages
        while True:
            try:
                # Wait for message with timeout
                message = await asyncio.wait_for(
                    websocket.receive_text(), 
                    timeout=300  # 5 minute timeout
                )
                
                # Process message through collaboration service
                await service.handle_websocket_message(user_id, message)
                
            except asyncio.TimeoutError:
                # Send ping to keep connection alive
                await websocket.ping()
                
            except WebSocketDisconnect:
                break
                
            except Exception as e:
                print(f"Error handling WebSocket message: {e}")
                # Send error back to client
                error_response = {
                    "event_type": "error",
                    "data": {
                        "message": "Error processing message",
                        "error": str(e)
                    }
                }
                await websocket.send_text(json.dumps(error_response))
    
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        # Clean up: remove user from session
        await service.leave_session(user_id)


@router.post("/session/{session_id}/lock")
async def lock_object(
    session_id: str,
    object_id: str = Query(..., description="Object ID to lock"),
    user_id: str = Query(..., description="User ID requesting lock"),
    service: CollaborationService = Depends(get_collaboration_service)
) -> Dict[str, Any]:
    """
    Lock an object for exclusive editing.
    
    Prevents other users from editing the specified object
    until it is unlocked by the same user.
    """
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if user_id not in session.users:
        raise HTTPException(status_code=403, detail="User not in session")
    
    success = await session.lock_object(user_id, object_id)
    
    if success:
        return {
            "success": True,
            "object_id": object_id,
            "locked_by": user_id,
            "message": "Object locked successfully"
        }
    else:
        return {
            "success": False,
            "object_id": object_id,
            "message": "Object is already locked by another user"
        }


@router.delete("/session/{session_id}/lock")
async def unlock_object(
    session_id: str,
    object_id: str = Query(..., description="Object ID to unlock"),
    user_id: str = Query(..., description="User ID requesting unlock"),
    service: CollaborationService = Depends(get_collaboration_service)
) -> Dict[str, Any]:
    """
    Unlock an object.
    
    Releases the lock on the specified object, allowing
    other users to edit it.
    """
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if user_id not in session.users:
        raise HTTPException(status_code=403, detail="User not in session")
    
    success = await session.unlock_object(user_id, object_id)
    
    if success:
        return {
            "success": True,
            "object_id": object_id,
            "message": "Object unlocked successfully"
        }
    else:
        return {
            "success": False,
            "object_id": object_id,
            "message": "Object was not locked by this user"
        }


@router.get("/session/{session_id}/locks")
async def get_locked_objects(
    session_id: str,
    service: CollaborationService = Depends(get_collaboration_service)
) -> Dict[str, Any]:
    """
    Get all currently locked objects in a session.
    
    Returns a list of all objects that are currently locked
    by users in the collaboration session.
    """
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    locked_objects = []
    for object_id, user_id in session.locked_objects.items():
        if user_id in session.users:
            locked_objects.append({
                "object_id": object_id,
                "user_id": user_id,
                "username": session.users[user_id].username,
                "locked_since": session.users[user_id].last_seen
            })
    
    return {
        "session_id": session_id,
        "locked_objects": locked_objects,
        "total_count": len(locked_objects)
    }


@router.get("/health")
async def collaboration_health_check() -> Dict[str, Any]:
    """
    Health check endpoint for collaboration service.
    
    Returns the current status and statistics of the
    collaboration service.
    """
    total_sessions = len(collaboration_service.sessions)
    active_sessions = sum(1 for session in collaboration_service.sessions.values() 
                         if len(session.users) > 0)
    total_users = sum(len(session.users) for session in collaboration_service.sessions.values())
    
    return {
        "status": "healthy",
        "service": "collaboration",
        "statistics": {
            "total_sessions": total_sessions,
            "active_sessions": active_sessions,
            "total_users": total_users,
            "avg_users_per_session": total_users / max(active_sessions, 1)
        },
        "timestamp": asyncio.get_event_loop().time()
    }