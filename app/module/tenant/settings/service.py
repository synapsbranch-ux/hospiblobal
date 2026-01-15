"""
HOSPIGLOBAL - Tenant Settings Service
=====================================
Business logic for tenant configuration and branding.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime
import logging

from app.core.config import settings
from app.core.utils.storage import StorageService
from app.module.admin.models import Tenant
from app.module.tenant.settings.schemas import TenantConfigUpdate

logger = logging.getLogger(__name__)


# Default configuration values
DEFAULT_CONFIG = {
    "timezone": "UTC",
    "currency": "USD",
    "date_format": "YYYY-MM-DD",
    "business_hours": {
        "monday": {"open": "08:00", "close": "18:00", "closed": False},
        "tuesday": {"open": "08:00", "close": "18:00", "closed": False},
        "wednesday": {"open": "08:00", "close": "18:00", "closed": False},
        "thursday": {"open": "08:00", "close": "18:00", "closed": False},
        "friday": {"open": "08:00", "close": "18:00", "closed": False},
        "saturday": {"open": "08:00", "close": "12:00", "closed": False},
        "sunday": {"open": "00:00", "close": "00:00", "closed": True},
    }
}


async def get_tenant(db: AsyncSession, tenant_id: UUID) -> Optional[Tenant]:
    """Get tenant by ID."""
    stmt = select(Tenant).where(Tenant.id == tenant_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_settings(db: AsyncSession, tenant_id: UUID) -> Dict[str, Any]:
    """
    Get current tenant settings.
    
    Merges default config with tenant's config_overrides.
    """
    tenant = await get_tenant(db, tenant_id)
    if not tenant:
        return DEFAULT_CONFIG.copy()
    
    # Merge defaults with overrides
    config = DEFAULT_CONFIG.copy()
    
    # Get config_overrides from tenant (if it exists as a JSONB field)
    overrides = getattr(tenant, 'config_overrides', {}) or {}
    
    for key, value in overrides.items():
        if value is not None:
            config[key] = value
    
    # Add tenant info
    config["tenant_id"] = str(tenant.id)
    config["tenant_name"] = tenant.name
    
    return config


async def update_settings(
    db: AsyncSession,
    tenant_id: UUID,
    data: TenantConfigUpdate
) -> Dict[str, Any]:
    """
    Update tenant settings.
    
    Stores updates in config_overrides JSONB field.
    """
    tenant = await get_tenant(db, tenant_id)
    if not tenant:
        raise ValueError("Tenant not found")
    
    # Get current overrides
    current_overrides = getattr(tenant, 'config_overrides', {}) or {}
    
    # Apply updates
    update_data = data.model_dump(exclude_unset=True)
    
    for key, value in update_data.items():
        if key == "business_hours" and value:
            # Convert Pydantic model to dict
            current_overrides[key] = value.model_dump() if hasattr(value, 'model_dump') else value
        elif value is not None:
            current_overrides[key] = value
    
    # Save back to tenant
    tenant.config_overrides = current_overrides
    
    await db.flush()
    await db.refresh(tenant)
    
    logger.info(f"Updated settings for tenant: {tenant_id}")
    
    return await get_settings(db, tenant_id)


async def upload_logo(
    db: AsyncSession,
    tenant_id: UUID,
    file_content: bytes,
    filename: str,
    content_type: str
) -> str:
    """
    Upload tenant logo to S3.
    
    Stores in: {tenant_id}/public/logo.{ext}
    """
    import io
    
    # Validate file type
    allowed_types = ["image/png", "image/jpeg", "image/svg+xml", "image/webp"]
    if content_type not in allowed_types:
        raise ValueError(f"Invalid file type. Allowed: {allowed_types}")
    
    # Get file extension
    ext = filename.split('.')[-1] if '.' in filename else 'png'
    
    # Upload to S3
    storage = StorageService(str(tenant_id))
    file_obj = io.BytesIO(file_content)
    
    key = await storage.upload(
        doc_type="public",
        file=file_obj,
        filename=f"logo.{ext}",
        content_type=content_type
    )
    
    # Generate public URL
    logo_url = f"https://{settings.S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{key}"
    
    # Save URL in tenant settings
    tenant = await get_tenant(db, tenant_id)
    if tenant:
        overrides = getattr(tenant, 'config_overrides', {}) or {}
        overrides['logo_url'] = logo_url
        tenant.config_overrides = overrides
        await db.flush()
    
    logger.info(f"Uploaded logo for tenant: {tenant_id}")
    
    return logo_url
