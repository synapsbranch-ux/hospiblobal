from datetime import datetime
from typing import Optional
from uuid import UUID
import uuid
from sqlmodel import SQLModel, Field, Column
from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

class TimestampMixin(SQLModel):
    """Mixin for created_at and updated_at timestamps."""
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime, nullable=False, default=datetime.utcnow)
    )
    updated_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    )

class SoftDeleteMixin(SQLModel):
    """Mixin for soft deletion."""
    deleted_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime, nullable=True)
    )
    is_deleted: bool = Field(default=False)

class TenantMixin(SQLModel):
    """
    Mixin for Tenant Isolation.
    Every major entity MUST inherit from this.
    """
    tenant_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), index=True, nullable=False),
        description="Tenant Isolation ID"
    )

# You can create a composite mixin for common operational tables
class AuditableEntity(TimestampMixin, TenantMixin):
    pass
