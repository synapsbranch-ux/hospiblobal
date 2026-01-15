"""
HOSPIGLOBAL - Support Module Schemas
=====================================
Pydantic DTOs for ticket system.
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from app.module.support.models import (
    TicketStatus, TicketPriority, TicketCategory
)

# =============================================================================
# MESSAGE SCHEMAS
# =============================================================================

class TicketMessageCreate(BaseModel):
    """Post a reply to a ticket."""
    content: str = Field(min_length=1, max_length=5000)
    attachments: Optional[List[str]] = Field(default_factory=list)
    is_internal: bool = False # Only admins can set this to True via endpoint logic


class TicketMessageRead(BaseModel):
    """Message details."""
    id: UUID
    ticket_id: UUID
    user_id: UUID
    sender_name: Optional[str] = None # Enriched
    sender_role: Optional[str] = None # Enriched
    content: str
    is_internal: bool
    attachments: List[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# TICKET SCHEMAS
# =============================================================================

class TicketCreate(BaseModel):
    """Open a new support ticket."""
    subject: str = Field(min_length=5, max_length=200)
    category: TicketCategory = TicketCategory.OTHER
    priority: TicketPriority = TicketPriority.MEDIUM # Users can suggest priority
    initial_message: str = Field(min_length=10, description="Description of the issue")
    attachments: Optional[List[str]] = Field(default_factory=list)


class TicketUpdate(BaseModel):
    """Update ticket status/priority/assignee (Admin only usually)."""
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    category: Optional[TicketCategory] = None
    assigned_to_id: Optional[UUID] = None


class TicketRead(BaseModel):
    """Ticket summary."""
    id: UUID
    ticket_number: str
    tenant_id: UUID
    user_id: UUID
    creator_name: Optional[str] = None # Enriched
    assigned_to_id: Optional[UUID] = None
    assigned_to_name: Optional[str] = None # Enriched
    
    subject: str
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus
    
    last_reply_at: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class TicketDetailRead(TicketRead):
    """Ticket with messages."""
    messages: List[TicketMessageRead]


class TicketListResponse(BaseModel):
    """Paginated ticket list."""
    items: List[TicketRead]
    total: int
    page: int
    per_page: int
    stats: Dict[str, int] # e.g. {"open": 5, "resolved": 10}
