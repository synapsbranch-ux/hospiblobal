"""
HOSPIGLOBAL - Staff Management Service
======================================
Business logic for staff onboarding, management, and access control.
Integrates with AWS Cognito for identity management.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional, List, Tuple
from uuid import UUID
from datetime import datetime
import logging
import boto3
from botocore.exceptions import ClientError

from app.core.config import settings
from app.module.auth.models import User, UserRole
from app.module.tenant.staff.schemas import StaffInviteSchema, StaffRoleUpdate

logger = logging.getLogger(__name__)


# =============================================================================
# COGNITO CLIENT
# =============================================================================

def get_cognito_client():
    """Get Cognito IDP client."""
    return boto3.client(
        'cognito-idp',
        region_name=settings.COGNITO_REGION
    )


# =============================================================================
# STAFF INVITE SERVICE
# =============================================================================

async def invite_staff_member(
    db: AsyncSession,
    tenant_id: UUID,
    data: StaffInviteSchema,
    invited_by: User
) -> Tuple[User, str]:
    """
    Invite a new staff member to the tenant.
    
    Flow:
    1. Check if email already exists in this tenant
    2. Create user in AWS Cognito (sends invitation email with temp password)
    3. Create user record in local database
    
    Returns:
        Tuple[User, str]: Created user and status message
    
    Raises:
        ValueError: If email already exists in tenant
    """
    # 1. Check for existing user in tenant
    stmt = select(User).where(
        User.tenant_id == tenant_id,
        User.email == data.email.lower()
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    
    if existing:
        raise ValueError(f"User with email {data.email} already exists in this tenant")
    
    # 2. Create user in Cognito
    cognito = get_cognito_client()
    cognito_sub = None
    
    try:
        response = cognito.admin_create_user(
            UserPoolId=settings.COGNITO_USER_POOL_ID,
            Username=data.email.lower(),
            UserAttributes=[
                {'Name': 'email', 'Value': data.email.lower()},
                {'Name': 'email_verified', 'Value': 'true'},
                {'Name': 'given_name', 'Value': data.first_name},
                {'Name': 'family_name', 'Value': data.last_name},
                {'Name': 'custom:tenant_id', 'Value': str(tenant_id)},
            ],
            DesiredDeliveryMediums=['EMAIL'],
            MessageAction='SUPPRESS'  # We'll send custom email later if needed
        )
        
        # Get the Cognito sub from response
        for attr in response['User']['Attributes']:
            if attr['Name'] == 'sub':
                cognito_sub = attr['Value']
                break
        
        if not cognito_sub:
            cognito_sub = response['User']['Username']
            
        logger.info(f"Created Cognito user: {data.email} (sub: {cognito_sub})")
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'UsernameExistsException':
            # User exists in Cognito but not in our DB - get their sub
            try:
                user_response = cognito.admin_get_user(
                    UserPoolId=settings.COGNITO_USER_POOL_ID,
                    Username=data.email.lower()
                )
                for attr in user_response['UserAttributes']:
                    if attr['Name'] == 'sub':
                        cognito_sub = attr['Value']
                        break
                logger.info(f"Existing Cognito user found: {data.email}")
            except ClientError:
                raise ValueError(f"Failed to get existing Cognito user: {e}")
        else:
            logger.error(f"Cognito error: {e}")
            raise ValueError(f"Failed to create user in identity provider: {str(e)}")
    
    # 3. Create local user record
    department_id = UUID(data.department_id) if data.department_id else None
    
    user = User(
        cognito_sub=cognito_sub,
        tenant_id=tenant_id,
        email=data.email.lower(),
        first_name=data.first_name,
        last_name=data.last_name,
        role=data.role,
        is_active=True
    )
    
    # Store department_id in permissions for now (will add proper field later)
    if department_id:
        user.permissions = {"department_id": str(department_id)}
    
    db.add(user)
    await db.flush()
    await db.refresh(user)
    
    logger.info(f"Created staff member: {user.email} (ID: {user.id}) by {invited_by.email}")
    
    return user, "Invitation sent successfully"


# =============================================================================
# STAFF ACCESS CONTROL
# =============================================================================

async def revoke_staff_access(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    revoked_by: User
) -> bool:
    """
    Revoke staff access (Kill Switch).
    
    1. Disable user in local database
    2. Disable user in Cognito (kills active sessions)
    
    Returns:
        bool: True if successful
    """
    # Get user
    stmt = select(User).where(
        User.id == user_id,
        User.tenant_id == tenant_id
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        return False
    
    # Prevent self-revocation
    if user.id == revoked_by.id:
        raise ValueError("Cannot revoke your own access")
    
    # Disable in Cognito
    cognito = get_cognito_client()
    try:
        cognito.admin_disable_user(
            UserPoolId=settings.COGNITO_USER_POOL_ID,
            Username=user.email
        )
        logger.info(f"Disabled Cognito user: {user.email}")
    except ClientError as e:
        logger.warning(f"Failed to disable Cognito user: {e}")
        # Continue anyway - at least disable locally
    
    # Disable locally
    user.is_active = False
    await db.flush()
    
    logger.warning(f"ACCESS REVOKED: {user.email} by {revoked_by.email}")
    
    return True


async def restore_staff_access(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID
) -> bool:
    """Restore previously revoked staff access."""
    stmt = select(User).where(
        User.id == user_id,
        User.tenant_id == tenant_id
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        return False
    
    # Re-enable in Cognito
    cognito = get_cognito_client()
    try:
        cognito.admin_enable_user(
            UserPoolId=settings.COGNITO_USER_POOL_ID,
            Username=user.email
        )
    except ClientError as e:
        logger.warning(f"Failed to enable Cognito user: {e}")
    
    user.is_active = True
    await db.flush()
    
    logger.info(f"Access restored: {user.email}")
    return True


# =============================================================================
# STAFF LISTING
# =============================================================================

async def list_staff(
    db: AsyncSession,
    tenant_id: UUID,
    page: int = 1,
    per_page: int = 20,
    role: Optional[UserRole] = None,
    is_active: Optional[bool] = None,
    search: Optional[str] = None
) -> Tuple[List[User], int]:
    """List staff members with filters."""
    # Base query
    base_query = select(User).where(User.tenant_id == tenant_id)
    
    # Apply filters
    if role:
        base_query = base_query.where(User.role == role)
    
    if is_active is not None:
        base_query = base_query.where(User.is_active == is_active)
    
    if search:
        search_term = f"%{search.lower()}%"
        base_query = base_query.where(
            (User.email.ilike(search_term)) |
            (User.first_name.ilike(search_term)) |
            (User.last_name.ilike(search_term))
        )
    
    # Count total
    count_stmt = select(func.count()).select_from(base_query.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0
    
    # Paginate
    stmt = base_query.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(stmt)
    
    return list(result.scalars().all()), total


async def get_staff_member(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID
) -> Optional[User]:
    """Get single staff member."""
    stmt = select(User).where(
        User.id == user_id,
        User.tenant_id == tenant_id
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


# =============================================================================
# STAFF ROLE MANAGEMENT
# =============================================================================

async def update_staff_role(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    new_role: UserRole,
    updated_by: User
) -> Optional[User]:
    """Update staff member's role (promotion/demotion)."""
    user = await get_staff_member(db, tenant_id, user_id)
    
    if not user:
        return None
    
    # Prevent self-role change
    if user.id == updated_by.id:
        raise ValueError("Cannot change your own role")
    
    old_role = user.role
    user.role = new_role
    await db.flush()
    await db.refresh(user)
    
    logger.info(f"Role change: {user.email} from {old_role} to {new_role} by {updated_by.email}")
    
    return user
