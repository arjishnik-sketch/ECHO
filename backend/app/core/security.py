"""Security, Authentication, and Audit Logging Layer for ECHO Intelligence."""

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, Any
from fastapi import Header, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from backend.app.core.config import settings

logger = logging.getLogger("echo.security")
audit_logger = logging.getLogger("echo.audit")

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


class UserRole(str, Enum):
    VIEWER = "viewer"
    ANALYST = "analyst"
    ADMIN = "admin"


class AuthContext:
    """Authentication and authorization context for the current request."""

    def __init__(self, is_authenticated: bool, role: UserRole, key_identifier: str, mode: str):
        self.is_authenticated = is_authenticated
        self.role = role
        self.key_identifier = key_identifier
        self.mode = mode


def audit_log(action: str, actor: str, resource: str, details: Optional[Dict[str, Any]] = None) -> None:
    """Record an audit trail event for administrative or state-altering operations."""
    if not settings.AUDIT_LOG_ENABLED:
        return
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "actor": actor,
        "resource": resource,
        "details": details or {},
    }
    audit_logger.info(f"[AUDIT] {action} by {actor} on {resource} | {details}")


def get_auth_context(
    x_api_key: Optional[str] = Security(API_KEY_HEADER),
    authorization: Optional[str] = Header(None),
) -> AuthContext:
    """Resolve authentication state based on headers and environment configuration."""
    # Extract token from X-API-Key or Bearer Authorization header
    token = x_api_key
    if not token and authorization:
        if authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        else:
            token = authorization.strip()

    # 1. If auth is strictly required
    auth_required = settings.ECHO_AUTH_ENABLED or (settings.ECHO_API_KEY is not None)

    if not auth_required:
        # Development / Private local access mode
        return AuthContext(
            is_authenticated=True,
            role=UserRole.ADMIN,
            key_identifier="local_dev",
            mode="development_unauthenticated",
        )

    # 2. Check token against configured keys
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing required authentication key. Provide 'X-API-Key' header or 'Bearer' token.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Check Admin key
    if settings.ECHO_ADMIN_KEY and token == settings.ECHO_ADMIN_KEY:
        return AuthContext(
            is_authenticated=True,
            role=UserRole.ADMIN,
            key_identifier="admin_key",
            mode="api_key",
        )

    # Check standard API key
    if settings.ECHO_API_KEY and token == settings.ECHO_API_KEY:
        return AuthContext(
            is_authenticated=True,
            role=UserRole.ANALYST,
            key_identifier="standard_key",
            mode="api_key",
        )

    logger.warning("Authentication failed: invalid API key provided.")
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Invalid authentication key.",
    )


def require_role(min_role: UserRole):
    """Dependency factory checking user role privileges."""
    role_hierarchy = {
        UserRole.VIEWER: 1,
        UserRole.ANALYST: 2,
        UserRole.ADMIN: 3,
    }

    def role_checker(auth: AuthContext = Security(get_auth_context)) -> AuthContext:
        user_level = role_hierarchy.get(auth.role, 0)
        required_level = role_hierarchy.get(min_role, 0)

        if user_level < required_level:
            logger.warning(
                f"Access denied: User with role '{auth.role.value}' attempted to access "
                f"resource requiring '{min_role.value}'."
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: '{min_role.value}'.",
            )
        return auth

    return role_checker
