"""
HOSPIGLOBAL - Support Module Router
====================================
API endpoints for ticket system.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.core.database import get_session
from app.module.auth.dependencies import get_current_user, require_super_admin
from app.module.auth.models import User
from app.core.response import StandardResponse
from app.core.exceptions import ResourceNotFoundException, PermissionDeniedException, ValidationException

from app.module.support import service
from app.module.support.schemas import (
    TicketCreate, TicketUpdate, TicketRead, TicketDetailRead, TicketListResponse,
    TicketMessageCreate, TicketMessageRead,
    TicketStatus, TicketPriority
)

# =============================================================================
# CLIENT ROUTER (Tenant Users)
# =============================================================================

client_router = APIRouter(
    prefix="/support",
    tags=["Support (Help Desk)"],
    responses={404: {"description": "Not found"}}
)

@client_router.post(
    "/tickets",
    response_model=StandardResponse[TicketRead],
    status_code=status.HTTP_201_CREATED,
    summary="Open Ticket",
    description="Create a new support ticket."
)
async def create_ticket(
    payload: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Open a new ticket."""
    try:
        ticket = await service.create_ticket(db, payload, current_user)
        # Convert to Read schema (simplified)
        data = TicketRead.model_validate(ticket) 
        # Note: enrichment works better in get_ticket/list_tickets, here we return basic info
        return StandardResponse.created(data)
    except ValueError as e:
        raise ValidationException(str(e))


@client_router.get(
    "/tickets",
    response_model=StandardResponse[TicketListResponse],
    summary="My Tickets",
    description="List tickets for current tenant."
)
async def list_my_tickets(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """List my tenant's tickets."""
    status_enum = None
    if status:
        try:
            status_enum = TicketStatus(status)
        except ValueError:
            raise ValidationException(f"Invalid status: {status}")
            
    result = await service.list_tickets(
        db, page, per_page, 
        user=current_user, 
        status_filter=status_enum
    )
    return StandardResponse.success(result)


@client_router.get(
    "/tickets/{ticket_id}",
    response_model=StandardResponse[TicketDetailRead],
    summary="Get Ticket Details",
    description="View ticket thread."
)
async def get_ticket_details(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get ticket details."""
    ticket = await service.get_ticket(db, ticket_id, current_user)
    if not ticket:
        raise ResourceNotFoundException(resource="Ticket", id=ticket_id)
    return StandardResponse.success(ticket)


@client_router.post(
    "/tickets/{ticket_id}/reply",
    response_model=StandardResponse[TicketMessageRead],
    summary="Reply to Ticket",
    description="Post a message to the ticket."
)
async def reply_to_ticket(
    ticket_id: str,
    payload: TicketMessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Reply to a ticket."""
    try:
        # Force remove internal flag for clients
        payload.is_internal = False
        
        message = await service.reply_to_ticket(db, ticket_id, payload, current_user)
        
        # Manual mapping for response
        data = TicketMessageRead(
            id=message.id,
            ticket_id=message.ticket_id,
            user_id=message.user_id,
            sender_name=f"{current_user.first_name} {current_user.last_name}",
            sender_role=current_user.role,
            content=message.content,
            is_internal=message.is_internal,
            attachments=message.attachments or [],
            created_at=message.created_at
        )
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


# =============================================================================
# ADMIN ROUTER (SaaS Admin)
# =============================================================================

admin_router = APIRouter(
    prefix="/admin/support",
    tags=["Admin Support"],
    responses={404: {"description": "Not found"}}
)

@admin_router.get(
    "/tickets",
    response_model=StandardResponse[TicketListResponse],
    summary="List All Tickets",
    description="View tickets across all tenants."
)
async def list_all_tickets(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    tenant_id: Optional[str] = Query(None),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all tickets."""
    status_enum = None
    if status:
        try: status_enum = TicketStatus(status)
        except: pass
        
    priority_enum = None
    if priority:
        try: priority_enum = TicketPriority(priority)
        except: pass
        
    result = await service.list_tickets(
        db, page, per_page, 
        user=admin, # Scope is Global
        status_filter=status_enum,
        priority_filter=priority_enum,
        tenant_id=tenant_id
    )
    return StandardResponse.success(result)


@admin_router.get(
    "/tickets/{ticket_id}",
    response_model=StandardResponse[TicketDetailRead],
    summary="Get Ticket (Admin)",
    description="View ticket thread including internal notes."
)
async def get_ticket_admin(
    ticket_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get ticket details (Admin view)."""
    ticket = await service.get_ticket(db, ticket_id, admin)
    if not ticket:
        raise ResourceNotFoundException(resource="Ticket", id=ticket_id)
    return StandardResponse.success(ticket)


@admin_router.post(
    "/tickets/{ticket_id}/reply",
    response_model=StandardResponse[TicketMessageRead],
    summary="Reply (Admin)",
    description="Reply to user or add internal note."
)
async def reply_ticket_admin(
    ticket_id: str,
    payload: TicketMessageCreate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Reply as Admin."""
    try:
        message = await service.reply_to_ticket(db, ticket_id, payload, admin)
        
        data = TicketMessageRead(
            id=message.id,
            ticket_id=message.ticket_id,
            user_id=message.user_id,
            sender_name=f"{admin.first_name} {admin.last_name}",
            sender_role=admin.role,
            content=message.content,
            is_internal=message.is_internal,
            attachments=message.attachments or [],
            created_at=message.created_at
        )
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.patch(
    "/tickets/{ticket_id}",
    response_model=StandardResponse[TicketRead],
    summary="Update Ticket",
    description="Assign, Change Priority, or Close ticket."
)
async def update_ticket_admin(
    ticket_id: str,
    payload: TicketUpdate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update ticket properties."""
    ticket = await service.update_ticket(db, ticket_id, payload, admin)
    if not ticket:
        raise ResourceNotFoundException(resource="Ticket", id=ticket_id)
        
    data = TicketRead.model_validate(ticket)
    return StandardResponse.success(data)
