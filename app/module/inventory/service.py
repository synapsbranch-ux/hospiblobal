"""
HOSPIGLOBAL - Inventory Service
================================
Business logic for inventory management.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload
from typing import Optional, List
from datetime import date, datetime, timedelta
from uuid import UUID

from app.module.inventory.models import (
    Product, ProductType, StockLot, StockMovement, MovementReason
)
from app.module.inventory.schemas import (
    ProductCreate, ProductUpdate, ProductRead, ProductSummary,
    StockLotCreate, StockLotUpdate, StockLotRead,
    StockMovementCreate, StockAdjustment, StockTransfer, StockMovementRead,
    StockSummary, LowStockAlert, ExpiryAlert
)


# =============================================================================
# PRODUCT SERVICE
# =============================================================================

async def create_product(
    db: AsyncSession,
    tenant_id: UUID,
    data: ProductCreate
) -> Product:
    """Create a new product in the catalog."""
    product = Product(
        tenant_id=tenant_id,
        **data.model_dump()
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


async def get_product(
    db: AsyncSession,
    tenant_id: UUID,
    product_id: UUID
) -> Optional[Product]:
    """Get a product by ID."""
    result = await db.execute(
        select(Product).where(
            Product.id == product_id,
            Product.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def get_product_by_sku(
    db: AsyncSession,
    tenant_id: UUID,
    sku: str
) -> Optional[Product]:
    """Get a product by SKU."""
    result = await db.execute(
        select(Product).where(
            Product.sku == sku,
            Product.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def list_products(
    db: AsyncSession,
    tenant_id: UUID,
    search: Optional[str] = None,
    product_type: Optional[ProductType] = None,
    category: Optional[str] = None,
    low_stock_only: bool = False,
    active_only: bool = True,
    skip: int = 0,
    limit: int = 50
) -> tuple[List[Product], int]:
    """List products with filtering and pagination."""
    query = select(Product).where(Product.tenant_id == tenant_id)
    count_query = select(func.count(Product.id)).where(Product.tenant_id == tenant_id)
    
    if active_only:
        query = query.where(Product.is_active == True)
        count_query = count_query.where(Product.is_active == True)
    
    if search:
        search_filter = or_(
            Product.name.ilike(f"%{search}%"),
            Product.sku.ilike(f"%{search}%"),
            Product.generic_name.ilike(f"%{search}%")
        )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)
    
    if product_type:
        query = query.where(Product.product_type == product_type)
        count_query = count_query.where(Product.product_type == product_type)
    
    if category:
        query = query.where(Product.category == category)
        count_query = count_query.where(Product.category == category)
    
    # Get total count
    total = (await db.execute(count_query)).scalar() or 0
    
    # Get products
    query = query.order_by(Product.name).offset(skip).limit(limit)
    result = await db.execute(query)
    products = result.scalars().all()
    
    return list(products), total


async def update_product(
    db: AsyncSession,
    product: Product,
    data: ProductUpdate
) -> Product:
    """Update a product."""
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(product, field, value)
    
    product.updated_at = datetime.utcnow()
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


async def delete_product(
    db: AsyncSession,
    product: Product
) -> None:
    """Soft delete a product (deactivate)."""
    product.is_active = False
    product.updated_at = datetime.utcnow()
    db.add(product)
    await db.commit()


# =============================================================================
# STOCK LOT SERVICE
# =============================================================================

async def create_stock_lot(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    data: StockLotCreate
) -> StockLot:
    """Create a new stock lot (receive inventory)."""
    lot = StockLot(
        tenant_id=tenant_id,
        product_id=data.product_id,
        batch_number=data.batch_number,
        expiry_date=data.expiry_date,
        location_id=data.location_id,
        quantity_on_hand=data.quantity,
        quantity_reserved=0,
        unit_cost_cents=data.unit_cost_cents,
        received_date=date.today(),
        received_by_id=user_id,
        purchase_order=data.purchase_order,
        notes=data.notes,
    )
    db.add(lot)
    await db.flush()
    
    # Create movement record
    movement = StockMovement(
        tenant_id=tenant_id,
        product_id=data.product_id,
        lot_id=lot.id,
        qty_change=data.quantity,
        reason=MovementReason.RECEIVED,
        reference_type="purchase_order",
        unit_cost_cents=data.unit_cost_cents,
        total_cost_cents=(data.unit_cost_cents or 0) * data.quantity,
        performed_by_id=user_id,
        notes=f"Initial receipt: {data.purchase_order or 'N/A'}"
    )
    db.add(movement)
    
    await db.commit()
    await db.refresh(lot)
    return lot


async def get_stock_lot(
    db: AsyncSession,
    tenant_id: UUID,
    lot_id: UUID
) -> Optional[StockLot]:
    """Get a stock lot by ID."""
    result = await db.execute(
        select(StockLot).where(
            StockLot.id == lot_id,
            StockLot.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def list_stock_lots(
    db: AsyncSession,
    tenant_id: UUID,
    product_id: Optional[UUID] = None,
    location_id: Optional[UUID] = None,
    expiring_within_days: Optional[int] = None,
    active_only: bool = True
) -> List[StockLot]:
    """List stock lots with filtering."""
    query = select(StockLot).where(StockLot.tenant_id == tenant_id)
    
    if active_only:
        query = query.where(StockLot.is_active == True)
        query = query.where(StockLot.quantity_on_hand > 0)
    
    if product_id:
        query = query.where(StockLot.product_id == product_id)
    
    if location_id:
        query = query.where(StockLot.location_id == location_id)
    
    if expiring_within_days:
        expiry_threshold = date.today() + timedelta(days=expiring_within_days)
        query = query.where(StockLot.expiry_date <= expiry_threshold)
        query = query.where(StockLot.expiry_date >= date.today())
    
    query = query.order_by(StockLot.expiry_date.asc().nullslast())
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_product_total_stock(
    db: AsyncSession,
    tenant_id: UUID,
    product_id: UUID
) -> tuple[int, int]:
    """Get total stock on hand and reserved for a product."""
    result = await db.execute(
        select(
            func.coalesce(func.sum(StockLot.quantity_on_hand), 0),
            func.coalesce(func.sum(StockLot.quantity_reserved), 0)
        ).where(
            StockLot.tenant_id == tenant_id,
            StockLot.product_id == product_id,
            StockLot.is_active == True
        )
    )
    row = result.one()
    return int(row[0]), int(row[1])


# =============================================================================
# STOCK MOVEMENT SERVICE
# =============================================================================

async def adjust_stock(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    data: StockAdjustment
) -> StockMovement:
    """Adjust stock quantity (inventory count)."""
    lot = await get_stock_lot(db, tenant_id, data.lot_id)
    if not lot:
        raise ValueError("Stock lot not found")
    
    qty_change = data.new_quantity - lot.quantity_on_hand
    
    movement = StockMovement(
        tenant_id=tenant_id,
        product_id=lot.product_id,
        lot_id=lot.id,
        qty_change=qty_change,
        reason=MovementReason.ADJUSTMENT,
        performed_by_id=user_id,
        notes=data.reason
    )
    db.add(movement)
    
    lot.quantity_on_hand = data.new_quantity
    lot.updated_at = datetime.utcnow()
    db.add(lot)
    
    await db.commit()
    await db.refresh(movement)
    return movement


async def transfer_stock(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    data: StockTransfer
) -> StockMovement:
    """Transfer stock between locations."""
    lot = await get_stock_lot(db, tenant_id, data.lot_id)
    if not lot:
        raise ValueError("Stock lot not found")
    
    if lot.quantity_on_hand - lot.quantity_reserved < data.quantity:
        raise ValueError("Insufficient available stock")
    
    movement = StockMovement(
        tenant_id=tenant_id,
        product_id=lot.product_id,
        lot_id=lot.id,
        qty_change=0,  # Net zero for transfer
        reason=MovementReason.TRANSFER,
        from_location_id=lot.location_id,
        to_location_id=data.to_location_id,
        performed_by_id=user_id,
        notes=data.notes
    )
    db.add(movement)
    
    # Update lot location (simplified - in reality might split lot)
    lot.location_id = data.to_location_id
    lot.updated_at = datetime.utcnow()
    db.add(lot)
    
    await db.commit()
    await db.refresh(movement)
    return movement


async def dispense_stock(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    product_id: UUID,
    quantity: int,
    prescription_id: Optional[UUID] = None,
    notes: Optional[str] = None
) -> List[StockMovement]:
    """Dispense stock using FEFO (First Expiry First Out)."""
    # Get available lots ordered by expiry date
    lots = await list_stock_lots(
        db, tenant_id, product_id=product_id, active_only=True
    )
    
    remaining = quantity
    movements = []
    
    for lot in lots:
        if remaining <= 0:
            break
        
        available = lot.quantity_on_hand - lot.quantity_reserved
        if available <= 0:
            continue
        
        dispense_qty = min(available, remaining)
        
        movement = StockMovement(
            tenant_id=tenant_id,
            product_id=product_id,
            lot_id=lot.id,
            qty_change=-dispense_qty,
            reason=MovementReason.DISPENSED,
            reference_type="prescription" if prescription_id else None,
            reference_id=prescription_id,
            unit_cost_cents=lot.unit_cost_cents,
            total_cost_cents=(lot.unit_cost_cents or 0) * dispense_qty,
            performed_by_id=user_id,
            notes=notes
        )
        db.add(movement)
        movements.append(movement)
        
        lot.quantity_on_hand -= dispense_qty
        lot.updated_at = datetime.utcnow()
        db.add(lot)
        
        remaining -= dispense_qty
    
    if remaining > 0:
        raise ValueError(f"Insufficient stock. Short by {remaining} units.")
    
    await db.commit()
    return movements


async def list_movements(
    db: AsyncSession,
    tenant_id: UUID,
    product_id: Optional[UUID] = None,
    lot_id: Optional[UUID] = None,
    reason: Optional[MovementReason] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    skip: int = 0,
    limit: int = 50
) -> tuple[List[StockMovement], int]:
    """List stock movements with filtering."""
    query = select(StockMovement).where(StockMovement.tenant_id == tenant_id)
    count_query = select(func.count(StockMovement.id)).where(StockMovement.tenant_id == tenant_id)
    
    if product_id:
        query = query.where(StockMovement.product_id == product_id)
        count_query = count_query.where(StockMovement.product_id == product_id)
    
    if lot_id:
        query = query.where(StockMovement.lot_id == lot_id)
        count_query = count_query.where(StockMovement.lot_id == lot_id)
    
    if reason:
        query = query.where(StockMovement.reason == reason)
        count_query = count_query.where(StockMovement.reason == reason)
    
    if from_date:
        query = query.where(func.date(StockMovement.created_at) >= from_date)
        count_query = count_query.where(func.date(StockMovement.created_at) >= from_date)
    
    if to_date:
        query = query.where(func.date(StockMovement.created_at) <= to_date)
        count_query = count_query.where(func.date(StockMovement.created_at) <= to_date)
    
    total = (await db.execute(count_query)).scalar() or 0
    
    query = query.order_by(StockMovement.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    
    return list(result.scalars().all()), total


# =============================================================================
# REPORTS & ALERTS
# =============================================================================

async def get_stock_summary(
    db: AsyncSession,
    tenant_id: UUID
) -> StockSummary:
    """Get inventory summary for dashboard."""
    # Total products
    total_products = (await db.execute(
        select(func.count(Product.id)).where(
            Product.tenant_id == tenant_id,
            Product.is_active == True
        )
    )).scalar() or 0
    
    # Total value
    total_value = (await db.execute(
        select(func.sum(StockLot.quantity_on_hand * func.coalesce(StockLot.unit_cost_cents, 0))).where(
            StockLot.tenant_id == tenant_id,
            StockLot.is_active == True
        )
    )).scalar() or 0
    
    # Low stock count
    low_stock_subq = (
        select(Product.id)
        .join(StockLot, StockLot.product_id == Product.id)
        .where(
            Product.tenant_id == tenant_id,
            Product.is_active == True,
            StockLot.is_active == True
        )
        .group_by(Product.id, Product.min_stock_level)
        .having(func.sum(StockLot.quantity_on_hand) < Product.min_stock_level)
    )
    low_stock_count = (await db.execute(
        select(func.count()).select_from(low_stock_subq.subquery())
    )).scalar() or 0
    
    # Expiring soon (30 days)
    expiry_threshold = date.today() + timedelta(days=30)
    expiring_soon = (await db.execute(
        select(func.count(StockLot.id)).where(
            StockLot.tenant_id == tenant_id,
            StockLot.is_active == True,
            StockLot.expiry_date <= expiry_threshold,
            StockLot.expiry_date >= date.today(),
            StockLot.quantity_on_hand > 0
        )
    )).scalar() or 0
    
    # Expired
    expired_count = (await db.execute(
        select(func.count(StockLot.id)).where(
            StockLot.tenant_id == tenant_id,
            StockLot.is_active == True,
            StockLot.expiry_date < date.today(),
            StockLot.quantity_on_hand > 0
        )
    )).scalar() or 0
    
    return StockSummary(
        total_products=total_products,
        total_value_cents=int(total_value),
        low_stock_count=low_stock_count,
        expiring_soon_count=expiring_soon,
        expired_count=expired_count
    )


async def get_low_stock_alerts(
    db: AsyncSession,
    tenant_id: UUID
) -> List[LowStockAlert]:
    """Get list of products below minimum stock level."""
    query = (
        select(
            Product.id,
            Product.name,
            Product.sku,
            Product.min_stock_level,
            func.coalesce(func.sum(StockLot.quantity_on_hand), 0).label("current_stock")
        )
        .outerjoin(StockLot, and_(
            StockLot.product_id == Product.id,
            StockLot.is_active == True
        ))
        .where(
            Product.tenant_id == tenant_id,
            Product.is_active == True
        )
        .group_by(Product.id, Product.name, Product.sku, Product.min_stock_level)
        .having(func.coalesce(func.sum(StockLot.quantity_on_hand), 0) < Product.min_stock_level)
        .order_by((Product.min_stock_level - func.coalesce(func.sum(StockLot.quantity_on_hand), 0)).desc())
    )
    
    result = await db.execute(query)
    rows = result.all()
    
    return [
        LowStockAlert(
            product_id=row.id,
            product_name=row.name,
            sku=row.sku,
            current_stock=int(row.current_stock),
            min_stock_level=row.min_stock_level,
            deficit=row.min_stock_level - int(row.current_stock)
        )
        for row in rows
    ]


async def get_expiry_alerts(
    db: AsyncSession,
    tenant_id: UUID,
    within_days: int = 30
) -> List[ExpiryAlert]:
    """Get list of lots expiring soon."""
    expiry_threshold = date.today() + timedelta(days=within_days)
    
    query = (
        select(StockLot, Product.name)
        .join(Product, Product.id == StockLot.product_id)
        .where(
            StockLot.tenant_id == tenant_id,
            StockLot.is_active == True,
            StockLot.quantity_on_hand > 0,
            StockLot.expiry_date <= expiry_threshold,
            StockLot.expiry_date >= date.today()
        )
        .order_by(StockLot.expiry_date.asc())
    )
    
    result = await db.execute(query)
    rows = result.all()
    
    return [
        ExpiryAlert(
            lot_id=row.StockLot.id,
            product_id=row.StockLot.product_id,
            product_name=row.name,
            batch_number=row.StockLot.batch_number,
            expiry_date=row.StockLot.expiry_date,
            days_until_expiry=(row.StockLot.expiry_date - date.today()).days,
            quantity_on_hand=row.StockLot.quantity_on_hand
        )
        for row in rows
    ]
