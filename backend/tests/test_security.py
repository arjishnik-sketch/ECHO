"""Automated tests for Team Security, Authentication, and Readiness."""

from backend.app.core.security import UserRole, get_auth_context, require_role, AuthContext
from fastapi import HTTPException
import pytest


def test_readiness_probe_endpoint(client):
    """Test GET /api/v1/ready returns operational readiness."""
    res = client.get("/api/v1/ready")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ready"
    assert data["database"] == "connected"
    assert data["provider"] == "operational"


def test_auth_context_development_mode():
    """Verify local development mode permits unauthenticated access with role admin."""
    ctx = get_auth_context(x_api_key=None, authorization=None)
    assert ctx.is_authenticated is True
    assert ctx.role == UserRole.ADMIN
    assert ctx.mode == "development_unauthenticated"


def test_role_hierarchy_authorization():
    """Verify require_role enforces permission levels."""
    admin_checker = require_role(UserRole.ADMIN)
    analyst_checker = require_role(UserRole.ANALYST)

    admin_ctx = AuthContext(is_authenticated=True, role=UserRole.ADMIN, key_identifier="k", mode="api")
    viewer_ctx = AuthContext(is_authenticated=True, role=UserRole.VIEWER, key_identifier="k", mode="api")

    # Admin passes both
    assert admin_checker(admin_ctx) == admin_ctx
    assert analyst_checker(admin_ctx) == admin_ctx

    # Viewer fails admin check
    with pytest.raises(HTTPException) as exc:
        admin_checker(viewer_ctx)
    assert exc.value.status_code == 403
