"""
HOSPIGLOBAL - Auth Module Router
=================================
API endpoints for authentication profile.

NOTE: Login and Registration are handled by AWS Cognito directly.
This router provides access to the user's profile within the SaaS.

Endpoints:
    GET /auth/me - Get current user profile (Secured by Cognito + Isolation)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.middleware import get_current_tenant
from app.module.auth.dependencies import get_current_user
from app.module.auth.models import User, UserResponse

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


# =============================================================================
# ENDPOINTS
# =============================================================================

@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
    description="""
    Retrieve the current authenticated user's information from the SaaS database.
    
    **Security:**
    - Requires valid AWS Cognito Access Token.
    - Enforces Strict Tenant Isolation (403 if token tenant != host tenant).
    """
)
async def get_me(
    current_user: User = Depends(get_current_user)
):
    """Get current authenticated user."""
    return current_user
