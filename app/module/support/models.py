"""
HOSPIGLOBAL - Support Module Models
====================================
Database models for the ticket system (Help Desk).

Architecture:
    Tenant (1) -> (*) Ticket
    User (1) -> (*) Ticket (created_by)
    Ticket (1) -> (*) Message
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text, Boolean
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB, ARRAY
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid

# =============================================================================
# ENUMS
# =============================================================================

class TicketStatus(str, Enum):
    """Ticket lifeycle status."""
    OPEN = "open"             # New ticket
    IN_PROGRESS = "in_progress" # Being worked on
    PENDING_CUSTOMER = "pending_customer" # Waiting for customer reply
    RESOLVED = "resolved"     # Solved
    CLOSED = "closed"         # Archived


class TicketPriority(str, Enum):
    """Ticket priority level."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TicketCategory(str, Enum):
    """Support category."""
    TECHNICAL = "technical"
    BILLING = "billing"
    FEATURE_REQUEST = "feature_request"
    ACCESS = "access"
    OTHER = "other"


# =============================================================================
# MODELS
# =============================================================================

class Ticket(SQLModel, table=True):
    """
    Support ticket created by a user/tenant.
    """
    __tablename__ = "support_tickets"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Context
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    user_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True),
        description="Creator of the ticket"
    )
    assigned_to_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True),
        description="Admin assigned to this ticket"
    )
    
    # Metadata
    ticket_number: str = Field(
        max_length=50,
        sa_column=Column(String(50), unique=True, index=True),
        description="TICKET-2025-0001"
    )
    
    subject: str = Field(max_length=200)
    category: TicketCategory = Field(
        default=TicketCategory.OTHER,
        sa_column=Column(String(50), nullable=False)
    )
    priority: TicketPriority = Field(
        default=TicketPriority.MEDIUM,
        sa_column=Column(String(20), nullable=False)
    )
    status: TicketStatus = Field(
        default=TicketStatus.OPEN,
        sa_column=Column(String(20), nullable=False, index=True)
    )
    
    # Stats
    last_reply_at: Optional[datetime] = Field(default=None)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    closed_at: Optional[datetime] = Field(default=None)
    
    # Relationships
    messages: List["TicketMessage"] = Relationship(back_populates="ticket")
    
    def __repr__(self) -> str:
        return f"<Ticket {self.ticket_number} - {self.status}>"


class TicketMessage(SQLModel, table=True):
    """
    Message in a ticket thread.
    Can be from User or Admin.
    """
    __tablename__ = "support_ticket_messages"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    ticket_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("support_tickets.id"), nullable=False, index=True)
    )
    user_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False),
        description="Sender ID"
    )
    
    content: str = Field(sa_column=Column(Text, nullable=False))
    
    # Internal notes (hidden from user)
    is_internal: bool = Field(
        default=False,
        description="If True, only visible to Admins"
    )
    
    # Attachments (S3 URLs)
    attachments: List[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(String), nullable=True)
    )
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Relationship
    ticket: Ticket = Relationship(back_populates="messages")
    
    def __repr__(self) -> str:
        return f"<Message {self.id} on Ticket {self.ticket_id}>"
