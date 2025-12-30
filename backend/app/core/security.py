# backend/app/core/security.py
from datetime import datetime, timedelta
from typing import Optional
import hashlib
import secrets
from passlib.context import CryptContext
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create simple access token (without JWT for now)"""
    # For demo purposes, create a simple token
    # In production, use proper JWT
    token_data = f"{data}_{datetime.utcnow().isoformat()}_{secrets.token_hex(16)}"
    return hashlib.sha256(token_data.encode()).hexdigest()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Get password hash"""
    return pwd_context.hash(password)