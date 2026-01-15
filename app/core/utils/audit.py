"""
HOSPIGLOBAL - Audit Logger ("Black Box Recorder")
===================================================
Immutable tracking of: WHO, WHEN, WHAT, ON WHICH DATA, OLD -> NEW VALUE.

Provides:
- AuditLog SQLModel for structured storage
- log_action() async function for programmatic logging
- AuditMiddleware for automatic HTTP request logging

Compliance: HIPAA/HDS audit trail requirements.
"""

import uuid
import logging
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum

from sqlmodel import SQLModel, Field, Column
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB

logger = logging.getLogger(__name__)


from sqlalchemy import Enum as SAEnum

class AuditAction(str, Enum):
    """Types of auditable actions."""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    LOGOUT = "logout"
    ACCESS_DENIED = "access_denied"
    EXPORT = "export"


class AuditLog(SQLModel, table=True):
    """
    Immutable Audit Log Entry.
    
    Designed for partitioning by month (created_at) in production.
    """
    __tablename__ = "audit_logs"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # WHO
    user_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True, index=True)
    )
    user_email: Optional[str] = Field(default=None, max_length=255)
    
    # CONTEXT
    tenant_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True, index=True)
    )
    
    # WHAT
    action: AuditAction = Field(sa_column=Column(SAEnum(AuditAction), nullable=False, index=True))
    resource_type: str = Field(max_length=100, description="e.g., 'Patient', 'Prescription'")
    resource_id: Optional[str] = Field(default=None, max_length=100)
    
    # DETAILS
    description: Optional[str] = Field(default=None, max_length=500)
    old_value: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=Column(JSONB, nullable=True)
    )
    new_value: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=Column(JSONB, nullable=True)
    )
    
    # HTTP Context
    ip_address: Optional[str] = Field(default=None, max_length=45)
    user_agent: Optional[str] = Field(default=None, max_length=500)
    http_method: Optional[str] = Field(default=None, max_length=10)
    http_path: Optional[str] = Field(default=None, max_length=500)
    
    # WHEN (UTC)
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    
    def __repr__(self) -> str:
        return f"<AuditLog {self.action} {self.resource_type} by {self.user_email}>"


# =============================================================================
# LOGGING FUNCTIONS
# =============================================================================

async def log_action(
    db,
    action: AuditAction,
    resource_type: str,
    resource_id: Optional[str] = None,
    user_id: Optional[uuid.UUID] = None,
    user_email: Optional[str] = None,
    tenant_id: Optional[uuid.UUID] = None,
    description: Optional[str] = None,
    old_value: Optional[Dict] = None,
    new_value: Optional[Dict] = None,
    request_context: Optional[Dict] = None
) -> AuditLog:
    """
    Log an auditable action to the database.
    
    Args:
        db: AsyncSession
        action: The type of action performed
        resource_type: The entity type (e.g., "Patient")
        resource_id: The entity ID
        user_id: The user performing the action
        user_email: User email for quick reference
        tenant_id: Tenant context
        description: Human-readable description
        old_value: Previous state (for updates)
        new_value: New state (for creates/updates)
        request_context: HTTP context (ip, user_agent, method, path)
    
    Returns:
        The created AuditLog entry
    """
    entry = AuditLog(
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        user_email=user_email,
        tenant_id=tenant_id,
        description=description,
        old_value=old_value,
        new_value=new_value,
        ip_address=request_context.get("ip") if request_context else None,
        user_agent=request_context.get("user_agent") if request_context else None,
        http_method=request_context.get("method") if request_context else None,
        http_path=request_context.get("path") if request_context else None
    )
    
    db.add(entry)
    await db.flush()
    
    logger.info(f"AUDIT: {action.value} {resource_type}/{resource_id} by {user_email}")
    return entry


def get_request_context(request) -> Dict[str, str]:
    """Extract audit-relevant context from a FastAPI Request."""
    return {
        "ip": request.client.host if request.client else "unknown",
        "user_agent": request.headers.get("user-agent", "unknown")[:500],
        "method": request.method,
        "path": str(request.url.path)
    }
