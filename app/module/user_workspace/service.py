"""
HOSPIGLOBAL - User Workspace Service
====================================
Business logic for user profile, dashboard, and global search.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
import io
import logging

from app.core.config import settings
from app.core.utils.storage import StorageService
from app.module.auth.models import User
from app.module.user_workspace.schemas import (
    SearchResult, SearchResultType, DashboardWidget, WidgetType
)

logger = logging.getLogger(__name__)


# =============================================================================
# DEFAULT DASHBOARD CONFIG
# =============================================================================

DEFAULT_WIDGETS = [
    DashboardWidget(
        id="appointments",
        type=WidgetType.APPOINTMENTS,
        title="Mes Rendez-vous",
        position=1,
        visible=True
    ),
    DashboardWidget(
        id="tasks",
        type=WidgetType.TASKS,
        title="Tâches en attente",
        position=2,
        visible=True
    ),
    DashboardWidget(
        id="announcements",
        type=WidgetType.ANNOUNCEMENTS,
        title="Annonces",
        position=3,
        visible=True
    ),
    DashboardWidget(
        id="quick_actions",
        type=WidgetType.QUICK_ACTIONS,
        title="Actions rapides",
        position=4,
        visible=True
    ),
]


# =============================================================================
# PROFILE SERVICE
# =============================================================================

async def get_my_profile(db: AsyncSession, user: User) -> Dict[str, Any]:
    """Get current user's profile."""
    # Get department name if set
    department_name = None
    department_id = None
    
    if user.permissions and user.permissions.get("department_id"):
        department_id = user.permissions.get("department_id")
        # TODO: fetch department name from structure module
    
    return {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role.value if hasattr(user.role, 'value') else user.role,
        "avatar_url": user.permissions.get("avatar_url") if user.permissions else None,
        "signature_url": user.permissions.get("signature_url") if user.permissions else None,
        "department_id": department_id,
        "department_name": department_name,
        "preferences": user.permissions.get("preferences", {}) if user.permissions else {},
        "created_at": user.created_at,
        "last_login": user.last_login
    }


async def update_my_profile(
    db: AsyncSession,
    user: User,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    preferences: Optional[Dict[str, Any]] = None
) -> User:
    """Update current user's profile."""
    if first_name:
        user.first_name = first_name
    if last_name:
        user.last_name = last_name
    
    # Update preferences in JSONB
    if preferences:
        if not user.permissions:
            user.permissions = {}
        user.permissions["preferences"] = preferences
    
    await db.flush()
    await db.refresh(user)
    
    logger.info(f"Updated profile for user: {user.id}")
    return user


async def upload_avatar(
    db: AsyncSession,
    user: User,
    file_content: bytes,
    filename: str,
    content_type: str
) -> str:
    """Upload user avatar to S3."""
    # Validate file type
    allowed_types = ["image/png", "image/jpeg", "image/webp"]
    if content_type not in allowed_types:
        raise ValueError(f"Invalid file type. Allowed: {allowed_types}")
    
    ext = filename.split('.')[-1] if '.' in filename else 'png'
    
    storage = StorageService(str(user.tenant_id))
    file_obj = io.BytesIO(file_content)
    
    key = await storage.upload(
        doc_type="private/avatars",
        file=file_obj,
        filename=f"{user.id}.{ext}",
        content_type=content_type
    )
    
    # Generate presigned URL (private access)
    avatar_url = await storage.get_presigned_url(key, expiration=86400 * 7)  # 7 days
    
    # Save in user preferences
    if not user.permissions:
        user.permissions = {}
    user.permissions["avatar_url"] = avatar_url
    user.permissions["avatar_key"] = key
    
    await db.flush()
    
    logger.info(f"Uploaded avatar for user: {user.id}")
    return avatar_url


async def upload_signature(
    db: AsyncSession,
    user: User,
    file_content: bytes,
    filename: str,
    content_type: str
) -> str:
    """
    Upload electronic signature to S3.
    
    CRITICAL: Signatures are used on legal documents (prescriptions).
    Stored in private/ with strict access control.
    """
    allowed_types = ["image/png", "image/jpeg", "image/svg+xml"]
    if content_type not in allowed_types:
        raise ValueError(f"Invalid file type. Allowed: {allowed_types}")
    
    ext = filename.split('.')[-1] if '.' in filename else 'png'
    
    storage = StorageService(str(user.tenant_id))
    file_obj = io.BytesIO(file_content)
    
    key = await storage.upload(
        doc_type="private/signatures",
        file=file_obj,
        filename=f"{user.id}.{ext}",
        content_type=content_type
    )
    
    # Generate presigned URL (private access)
    signature_url = await storage.get_presigned_url(key, expiration=3600)  # 1 hour
    
    # Save in user preferences
    if not user.permissions:
        user.permissions = {}
    user.permissions["signature_url"] = signature_url
    user.permissions["signature_key"] = key
    
    await db.flush()
    
    logger.info(f"Uploaded signature for user: {user.id}")
    return signature_url


# =============================================================================
# GLOBAL SEARCH SERVICE
# =============================================================================

async def global_search(
    db: AsyncSession,
    tenant_id: UUID,
    query: str,
    limit: int = 20
) -> List[SearchResult]:
    """
    Global search across multiple entities.
    
    Currently searches:
    - Users (colleagues)
    - (Future: Patients, Documents, etc.)
    """
    if not query or len(query) < 2:
        return []
    
    results = []
    search_term = f"%{query.lower()}%"
    
    # Search users
    user_stmt = select(User).where(
        User.tenant_id == tenant_id,
        User.is_active == True,
        or_(
            User.email.ilike(search_term),
            User.first_name.ilike(search_term),
            User.last_name.ilike(search_term)
        )
    ).limit(limit // 2)
    
    user_result = await db.execute(user_stmt)
    users = user_result.scalars().all()
    
    for user in users:
        results.append(SearchResult(
            type=SearchResultType.USER,
            id=str(user.id),
            title=f"{user.first_name} {user.last_name}",
            subtitle=f"{user.role.value if hasattr(user.role, 'value') else user.role} • {user.email}",
            url=f"/staff/{user.id}",
            metadata={"role": user.role.value if hasattr(user.role, 'value') else user.role}
        ))
    
    # TODO: Search patients when patient module is implemented
    # TODO: Search departments and locations from structure module
    
    return results[:limit]


# =============================================================================
# DASHBOARD SERVICE
# =============================================================================

async def get_dashboard_config(
    db: AsyncSession,
    user: User
) -> List[DashboardWidget]:
    """
    Get user's dashboard widget configuration.
    
    Returns default widgets if user hasn't customized.
    """
    # Check user preferences for custom widget config
    if user.permissions and user.permissions.get("dashboard_widgets"):
        # Parse saved config
        saved_widgets = user.permissions["dashboard_widgets"]
        widgets = [DashboardWidget(**w) for w in saved_widgets]
        return widgets
    
    # Return default widgets
    return DEFAULT_WIDGETS


async def update_dashboard_config(
    db: AsyncSession,
    user: User,
    widgets: List[DashboardWidget]
) -> List[DashboardWidget]:
    """Save user's dashboard widget configuration."""
    if not user.permissions:
        user.permissions = {}
    
    user.permissions["dashboard_widgets"] = [w.model_dump() for w in widgets]
    await db.flush()
    
    return widgets
