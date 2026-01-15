"""
HOSPIGLOBAL - Support Module Service
=====================================
Business logic for ticket system.
"""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc
from sqlalchemy.orm import selectinload

from app.module.support.models import (
    Ticket, TicketMessage, TicketStatus, TicketPriority, TicketCategory
)
from app.module.support.schemas import (
    TicketCreate, TicketUpdate, TicketRead, TicketDetailRead,
    TicketMessageCreate, TicketMessageRead, TicketListResponse
)
from app.module.auth.models import User, UserRole
from app.module.admin.models import Tenant

logger = logging.getLogger(__name__)


# =============================================================================
# UTILS
# =============================================================================

async def generate_ticket_number(db: AsyncSession) -> str:
    """Generate unique ticket number: TICKET-YYYY-NNNN"""
    year = datetime.utcnow().year
    count = await db.scalar(
        select(func.count(Ticket.id)).where(
            Ticket.ticket_number.like(f"TICKET-{year}-%")
        )
    )
    next_num = (count or 0) + 1
    return f"TICKET-{year}-{next_num:04d}"


# =============================================================================
# CRUD
# =============================================================================

async def create_ticket(
    db: AsyncSession,
    payload: TicketCreate,
    user: User
) -> Ticket:
    """Create a new ticket."""
    ticket_number = await generate_ticket_number(db)
    
    # Create Ticket
    ticket = Ticket(
        tenant_id=user.tenant_id,
        user_id=user.id,
        ticket_number=ticket_number,
        subject=payload.subject,
        category=payload.category,
        priority=payload.priority,
        status=TicketStatus.OPEN,
        last_reply_at=datetime.utcnow()
    )
    db.add(ticket)
    await db.flush() # Get ID
    
    # Create Initial Message
    message = TicketMessage(
        ticket_id=ticket.id,
        user_id=user.id,
        content=payload.initial_message,
        attachments=payload.attachments,
        is_internal=False
    )
    db.add(message)
    
    await db.commit()
    await db.refresh(ticket)
    
    logger.info(f"🎫 Ticket {ticket_number} created by {user.email}")
    return ticket


async def reply_to_ticket(
    db: AsyncSession,
    ticket_id: str,
    payload: TicketMessageCreate,
    user: User
) -> TicketMessage:
    """Add a reply to a ticket."""
    ticket = await db.get(Ticket, ticket_id)
    if not ticket:
        raise ValueError("Ticket not found")
    
    # Security check: User must belong to tenant unless Super Admin
    if user.role != UserRole.SUPER_ADMIN and str(user.tenant_id) != str(ticket.tenant_id):
        raise ValueError("Access denied")
    
    # Create Message
    message = TicketMessage(
        ticket_id=ticket.id,
        user_id=user.id,
        content=payload.content,
        attachments=payload.attachments,
        is_internal=payload.is_internal
    )
    
    # Auto-update status based on who replied
    if user.role == UserRole.SUPER_ADMIN:
        if not payload.is_internal:
            ticket.status = TicketStatus.PENDING_CUSTOMER
            # Auto-assign if not assigned
            if not ticket.assigned_to_id:
                ticket.assigned_to_id = user.id
    else:
        # Customer replied
        ticket.status = TicketStatus.IN_PROGRESS # or OPEN
        
    ticket.last_reply_at = datetime.utcnow()
    ticket.updated_at = datetime.utcnow()
    
    db.add(message)
    db.add(ticket)
    await db.commit()
    await db.refresh(message)
    
    # Return message with enriched sender info
    # We can fake it for now since we have the user object
    # But ideally valid pydantic
    return message


async def get_ticket(
    db: AsyncSession, 
    ticket_id: str,
    user: User
) -> Optional[TicketDetailRead]:
    """Get ticket details with messages."""
    # Ensure eager loading of messages
    query = select(Ticket).where(Ticket.id == ticket_id).options(
        selectinload(Ticket.messages)
    )
    result = await db.execute(query)
    ticket = result.scalar_one_or_none()
    
    if not ticket:
        return None
        
    # Security check
    if user.role != UserRole.SUPER_ADMIN and str(user.tenant_id) != str(ticket.tenant_id):
        return None

    # Load user details for enrichment
    # Collect all user IDs from messages + creator + assignee
    user_ids = {m.user_id for m in ticket.messages}
    user_ids.add(ticket.user_id)
    if ticket.assigned_to_id:
        user_ids.add(ticket.assigned_to_id)
        
    users_result = await db.execute(select(User).where(User.id.in_(user_ids)))
    users_map = {u.id: u for u in users_result.scalars().all()}
    
    # Map Messages
    messages_read = []
    for m in ticket.messages:
        # Filter internal messages for non-admins
        if m.is_internal and user.role != UserRole.SUPER_ADMIN:
            continue
            
        sender = users_map.get(m.user_id)
        messages_read.append(TicketMessageRead(
            id=m.id,
            ticket_id=m.ticket_id,
            user_id=m.user_id,
            sender_name=f"{sender.first_name} {sender.last_name}" if sender else "Unknown",
            sender_role=sender.role if sender else "unknown",
            content=m.content,
            is_internal=m.is_internal,
            attachments=m.attachments or [],
            created_at=m.created_at
        ))
    
    # Sort messages
    messages_read.sort(key=lambda x: x.created_at)
    
    creator = users_map.get(ticket.user_id)
    assignee = users_map.get(ticket.assigned_to_id)
    
    return TicketDetailRead(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        tenant_id=ticket.tenant_id,
        user_id=ticket.user_id,
        creator_name=f"{creator.first_name} {creator.last_name}" if creator else "Unknown",
        assigned_to_id=ticket.assigned_to_id,
        assigned_to_name=f"{assignee.first_name} {assignee.last_name}" if assignee else None,
        subject=ticket.subject,
        category=ticket.category,
        priority=ticket.priority,
        status=ticket.status,
        last_reply_at=ticket.last_reply_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        messages=messages_read
    )


async def list_tickets(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    user: Optional[User] = None, # If provided, filter by scope
    status_filter: Optional[TicketStatus] = None,
    priority_filter: Optional[TicketPriority] = None,
    tenant_id: Optional[str] = None
) -> TicketListResponse:
    """List tickets with filters."""
    query = select(Ticket)
    conditions = []
    
    # Scope filter
    if user and user.role != UserRole.SUPER_ADMIN:
        conditions.append(Ticket.tenant_id == user.tenant_id)
        # Maybe show only own tickets? For now show all tenant tickets
        
    if tenant_id and (not user or user.role == UserRole.SUPER_ADMIN):
        conditions.append(Ticket.tenant_id == tenant_id)
        
    if status_filter:
        conditions.append(Ticket.status == status_filter)
        
    if priority_filter:
        conditions.append(Ticket.priority == priority_filter)
        
    if conditions:
        query = query.where(and_(*conditions))
        
    # Count stats
    # TODO: Optimize this, maybe separate query or aggregation
    
    # Total count
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    
    # Paginate
    query = query.order_by(Ticket.last_reply_at.desc().nulls_last(), Ticket.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    tickets = result.scalars().all()
    
    # Enrich creator names for list view (optional but good)
    user_ids = {t.user_id for t in tickets}
    users_map = {}
    if user_ids:
        u_res = await db.execute(select(User).where(User.id.in_(user_ids)))
        users_map = {u.id: u for u in u_res.scalars().all()}
    
    items = []
    for t in tickets:
        creator = users_map.get(t.user_id)
        items.append(TicketRead(
            id=t.id,
            ticket_number=t.ticket_number,
            tenant_id=t.tenant_id,
            user_id=t.user_id,
            creator_name=f"{creator.first_name} {creator.last_name}" if creator else "Unknown",
            assigned_to_id=t.assigned_to_id,
            subject=t.subject,
            category=t.category,
            priority=t.priority,
            status=t.status,
            last_reply_at=t.last_reply_at,
            created_at=t.created_at,
            updated_at=t.updated_at
        ))
        
    return TicketListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page,
        stats={} # TODO: Implement stats aggregation
    )


async def update_ticket(
    db: AsyncSession,
    ticket_id: str,
    payload: TicketUpdate,
    user: User
) -> Optional[Ticket]:
    """Update ticket properties."""
    ticket = await db.get(Ticket, ticket_id)
    if not ticket:
        return None
        
    # Permission check
    if user.role != UserRole.SUPER_ADMIN and str(user.tenant_id) != str(ticket.tenant_id):
        return None
        
    if payload.status:
        ticket.status = payload.status
        if payload.status == TicketStatus.CLOSED:
            ticket.closed_at = datetime.utcnow()
            
    if payload.priority:
        ticket.priority = payload.priority
        
    if payload.assigned_to_id and user.role == UserRole.SUPER_ADMIN:
        ticket.assigned_to_id = payload.assigned_to_id
        
    ticket.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(ticket)
    return ticket
