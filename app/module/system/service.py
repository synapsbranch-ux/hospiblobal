"""
HOSPIGLOBAL - System Module Service
===================================
Business logic for system-level features:
- Audit Logs
- Sequences
- Clinical Templates
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from typing import List, Tuple, Optional
from uuid import UUID

from app.module.system.models import AuditLog, AuditAction


async def get_audit_logs(
    db: AsyncSession,
    tenant_id: UUID,
    page: int = 1,
    per_page: int = 20,
    action: Optional[AuditAction] = None,
    user_id: Optional[UUID] = None,
    target_table: Optional[str] = None
) -> Tuple[List[AuditLog], int]:
    """
    Get paginated audit logs for a tenant.
    
    Returns:
        Tuple[List[AuditLog], int]: (items, total_count)
    """
    # Base query
    base_query = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
    
    # Filters
    if action:
        base_query = base_query.where(AuditLog.action == action)
    
    if user_id:
        base_query = base_query.where(AuditLog.user_id == user_id)
        
    if target_table:
        base_query = base_query.where(AuditLog.target_table == target_table)
        
    # Count total
    count_stmt = select(func.count()).select_from(base_query.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0
    
    # Paginate and Sort (Newest first)
    stmt = (
        base_query
        .order_by(desc(AuditLog.created_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    
    result = await db.execute(stmt)
    items = result.scalars().all()
    
    return list(items), total
