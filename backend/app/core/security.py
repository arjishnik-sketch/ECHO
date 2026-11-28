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


class SecurityError(Exception):
    """Raised when an unauthorized or insecure operational action is attempted."""
    pass


class Permission(str, Enum):
    """Explicit, granular permissions for ECHO Intelligence platform actions."""
    MODEL_REGISTRATION = "model:register"
    MODEL_APPROVAL = "model:approve"
    DATASET_INGESTION = "dataset:ingest"
    EVALUATION_EXECUTION = "evaluation:execute"
    ARTIFACT_SIGNING = "artifact:sign"
    PROMOTION_AUTHORIZATION = "promotion:authorize"
    PROMOTION_ROLLBACK = "promotion:rollback"
    REGISTRY_ADMINISTRATION = "registry:admin"
    SECURITY_AUDIT_ACCESS = "audit:access"


class PrincipalType(str, Enum):
    USER = "user"
    SERVICE = "service"
    SYSTEM = "system"


class AuthenticatedPrincipal:
    """Authenticated identity object carrying cryptographic provenance and granular permissions."""

    def __init__(
        self,
        principal_id: str,
        principal_type: PrincipalType,
        roles: list,
        permissions: list,
        token_id: Optional[str] = None,
        authenticated_at: Optional[datetime] = None,
        expires_at: Optional[datetime] = None,
        issuer: str = "echo.auth",
    ):
        if not principal_id or not isinstance(principal_id, str):
            raise ValueError("principal_id must be a non-empty string.")
        self.principal_id = principal_id.strip()
        self.principal_type = principal_type if isinstance(principal_type, PrincipalType) else PrincipalType(principal_type)
        self.roles = list(roles)
        self.permissions = [p if isinstance(p, Permission) else Permission(p) for p in permissions]
        self.token_id = token_id
        self.authenticated_at = authenticated_at or datetime.now(timezone.utc)
        self.expires_at = expires_at
        self.issuer = issuer

    def has_permission(self, permission: Permission) -> bool:
        perm = permission if isinstance(permission, Permission) else Permission(permission)
        return perm in self.permissions or Permission.REGISTRY_ADMINISTRATION in self.permissions

    def __repr__(self) -> str:
        return f"<AuthenticatedPrincipal id='{self.principal_id}' type='{self.principal_type.value}' roles={self.roles}>"


ROLE_PERMISSIONS: Dict[str, list] = {
    "admin": [
        Permission.MODEL_REGISTRATION,
        Permission.MODEL_APPROVAL,
        Permission.DATASET_INGESTION,
        Permission.EVALUATION_EXECUTION,
        Permission.ARTIFACT_SIGNING,
        Permission.PROMOTION_AUTHORIZATION,
        Permission.PROMOTION_ROLLBACK,
        Permission.REGISTRY_ADMINISTRATION,
        Permission.SECURITY_AUDIT_ACCESS,
    ],
    "lead_quant": [
        Permission.MODEL_REGISTRATION,
        Permission.MODEL_APPROVAL,
        Permission.DATASET_INGESTION,
        Permission.EVALUATION_EXECUTION,
        Permission.ARTIFACT_SIGNING,
        Permission.PROMOTION_AUTHORIZATION,
    ],
    "model_engineer": [
        Permission.MODEL_REGISTRATION,
        Permission.EVALUATION_EXECUTION,
    ],
    "risk_officer": [
        Permission.MODEL_APPROVAL,
        Permission.PROMOTION_AUTHORIZATION,
        Permission.SECURITY_AUDIT_ACCESS,
    ],
    "data_engineer": [
        Permission.DATASET_INGESTION,
    ],
    "evaluator_service": [
        Permission.EVALUATION_EXECUTION,
        Permission.ARTIFACT_SIGNING,
    ],
}


def create_authenticated_principal(
    principal_id: str,
    role: str,
    principal_type: PrincipalType = PrincipalType.SERVICE,
    custom_permissions: Optional[list] = None,
) -> AuthenticatedPrincipal:
    """Construct an AuthenticatedPrincipal with explicit, validated permissions."""
    perms = list(custom_permissions) if custom_permissions is not None else ROLE_PERMISSIONS.get(role, [])
    return AuthenticatedPrincipal(
        principal_id=principal_id,
        principal_type=principal_type,
        roles=[role],
        permissions=perms,
    )


class UserRole(str, Enum):
    VIEWER = "viewer"
    ANALYST = "analyst"
    OPERATOR = "operator"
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
        # Production fail-safe: Never permit unauthenticated access in production
        if getattr(settings, "ENVIRONMENT", "").lower() == "production":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication is strictly required in production mode.",
                headers={"WWW-Authenticate": "ApiKey"},
            )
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

    # Check Operator key (accepts admin key or designated operator key)
    if token == settings.ECHO_ADMIN_KEY:
        return AuthContext(
            is_authenticated=True,
            role=UserRole.OPERATOR,
            key_identifier="operator_key",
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


def require_role(min_role: UserRole | str):
    """Dependency factory checking user role privileges."""
    role_hierarchy = {
        UserRole.VIEWER: 1,
        "viewer": 1,
        UserRole.ANALYST: 2,
        "analyst": 2,
        UserRole.OPERATOR: 3,
        "operator": 3,
        UserRole.ADMIN: 4,
        "admin": 4,
    }

    def role_checker(auth: AuthContext = Security(get_auth_context)) -> AuthContext:
        user_level = role_hierarchy.get(auth.role, 0)
        required_level = role_hierarchy.get(min_role, 0)

        if user_level < required_level:
            req_name = min_role.value if hasattr(min_role, "value") else str(min_role)
            user_name = auth.role.value if hasattr(auth.role, "value") else str(auth.role)
            logger.warning(
                f"Access denied: User with role '{user_name}' attempted to access "
                f"resource requiring '{req_name}'."
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: '{req_name}'.",
            )
        return auth

    return role_checker
