import pytest
from unittest.mock import patch, MagicMock
from fastapi import Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4

from app.module.auth.dependencies import get_current_user, require_role
from app.module.auth.models import User, UserRole
from app.core.exceptions import TenantIsolationException, PermissionDeniedException, AuthenticationFailedException

# Mock Data
MOCK_COGNITO_SUB = "mock-cognito-sub-123"
MOCK_EMAIL = "doctor@hospital-a.com"

@pytest.fixture
def mock_verify_token():
    with patch("app.module.auth.dependencies.verify_cognito_token") as mock:
        mock.return_value = {"sub": MOCK_COGNITO_SUB}
        yield mock

@pytest.mark.asyncio
async def test_tenant_isolation_success(db_session: AsyncSession, mock_verify_token):
    """
    Verify that a user belonging to Tenant A can access Tenant A context.
    """
    # 1. Setup Data
    tenant_id = uuid4()
    user = User(
        cognito_sub=MOCK_COGNITO_SUB,
        tenant_id=tenant_id,
        email=MOCK_EMAIL,
        first_name="John",
        last_name="Doe",
        role=UserRole.DOCTOR,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # 2. Mock Request Context (Tenant A)
    request = MagicMock(spec=Request)
    request.state.tenant = {"id": str(tenant_id)}

    # 3. Call Dependency
    auth_user = await get_current_user(request, "valid-token", db_session)

    # 4. Assert
    assert auth_user.id == user.id
    assert auth_user.email == MOCK_EMAIL

@pytest.mark.asyncio
async def test_tenant_isolation_failure(db_session: AsyncSession, mock_verify_token):
    """
    Verify that a user belonging to Tenant A CANNOT access Tenant B context.
    """
    # 1. Setup Data (User in Tenant A)
    tenant_a_id = uuid4()
    tenant_b_id = uuid4() # Different Tenant
    
    user = User(
        cognito_sub=MOCK_COGNITO_SUB,
        tenant_id=tenant_a_id,
        email=MOCK_EMAIL,
        first_name="John",
        last_name="Doe",
        role=UserRole.DOCTOR,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()

    # 2. Mock Request Context (Tenant B)
    request = MagicMock(spec=Request)
    request.state.tenant = {"id": str(tenant_b_id)}

    # 3. Assert Exception
    with pytest.raises(TenantIsolationException):
        await get_current_user(request, "valid-token", db_session)

@pytest.mark.asyncio
async def test_rbac_check(db_session: AsyncSession, mock_verify_token):
    """
    Verify Role-Based Access Control logic.
    """
    # 1. Setup User as NURSE
    tenant_id = uuid4()
    user = User(
        cognito_sub=MOCK_COGNITO_SUB,
        tenant_id=tenant_id,
        email="nurse@hospital.com",
        first_name="Jane",
        last_name="Doe",
        role=UserRole.NURSE, # <--- NURSE ROLE
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()

    # 2. Mock Request
    request = MagicMock(spec=Request)
    request.state.tenant = {"id": str(tenant_id)}

    # 3. Get User
    current_user = await get_current_user(request, "valid-token", db_session)

    # 4. Test Role Checker (Require DOCTOR) -> Should Fail
    doctor_checker = require_role(UserRole.DOCTOR)
    with pytest.raises(PermissionDeniedException):
        await doctor_checker(current_user)

    # 5. Test Role Checker (Require NURSE) -> Should Pass
    nurse_checker = require_role(UserRole.NURSE)
    result = await nurse_checker(current_user)
    assert result.id == user.id
