"""
Vendor Risk Center — Authentication
=====================================
Single-org, API-key-free JWT auth. Passwords hashed with bcrypt, sessions
are stateless JWTs signed with JWT_SECRET (env var).
"""

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

import bcrypt
from fastapi import HTTPException, Request, status
from jose import JWTError, jwt

JWT_SECRET = os.environ.get("JWT_SECRET")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

COOKIE_NAME = "access_token"


@dataclass
class User:
    id:              str = field(default_factory=lambda: str(uuid.uuid4()))
    email:           str = ""
    hashed_password: str = ""
    name:            str = ""
    is_admin:        bool = False
    created_at:      datetime = field(default_factory=datetime.utcnow)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))


def _require_secret() -> str:
    if not JWT_SECRET:
        raise RuntimeError(
            "JWT_SECRET environment variable is not set — required for auth."
        )
    return JWT_SECRET


def create_access_token(user_id: str, expires_delta: Optional[timedelta] = None) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {"sub": user_id, "exp": expire}
    return jwt.encode(payload, _require_secret(), algorithm=JWT_ALGORITHM)


def verify_token(token: str) -> str:
    """Returns the user_id embedded in the token, or raises HTTPException."""
    try:
        payload = jwt.decode(token, _require_secret(), algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise JWTError("Missing subject claim")
        return user_id
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )


def get_current_user(request: Request) -> User:
    from core import db

    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    user_id = verify_token(token)
    user = db.get_user(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return user
