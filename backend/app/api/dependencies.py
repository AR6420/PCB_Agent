# backend/app/api/dependencies.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer
from typing import Optional

# For now, we'll disable JWT authentication to get the app running
# You can enable it later when needed

security = HTTPBearer(auto_error=False)

async def get_current_user(token: Optional[str] = Depends(security)):
    """Get current user - simplified version without JWT for now"""
    # For development/demo purposes, we'll allow all requests
    # In production, you would implement proper JWT validation here
    return "demo_user"

# Alternative: If you want to keep JWT but make it optional
async def get_current_user_optional(token: Optional[str] = Depends(security)):
    """Optional authentication - returns None if no token provided"""
    if not token:
        return None
    
    # For now, just return a demo user
    # Later you can implement proper JWT validation
    return "demo_user"