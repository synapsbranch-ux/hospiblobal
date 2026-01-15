"""
HOSPIGLOBAL - Inventory Router
===============================
API endpoints for inventory management.
Requires Inventory add-on to be active.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from uuid import UUID
from datetime import date

from app.core.database import get_session
from app.module.auth.models import User, UserRole
from app.module.auth.dependencies import (
    get_current_user, 
    RoleChecker,
    require_role
)
from app.module.inventory.models import ProductType, MovementReason
from app.module.inventory.schemas import (
    ProductCreate, ProductUpdate, ProductRead, ProductSummary, ProductListResponse,
    StockLotCreate, StockLotUpdate, StockLotRead, StockLotListResponse,
    StockMovementRead, StockMovementListResponse,
    StockAdjustment, StockTransfer,
    StockSummary, LowStockAlert, ExpiryAlert
)
from app.module.inventory import service


router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"],
    responses={404: {"description": "Not found"}}
)


# Role checkers
require_pharmacy = RoleChecker([UserRole.PHARMACIST])
require_pharmacy_or_admin = RoleChecker([UserRole.PHARMACIST, UserRole.TENANT_ADMIN])


# =============================================================================
# PRODUCTS
# =============================================================================

@router.get("/products", response_model=ProductListResponse)
async def list_products(
    search: Optional[str] = Query(None, description="Search by name, SKU, or generic name"),
    product_type: Optional[ProductType] = None,
    category: Optional[str] = None,
    low_stock_only: bool = False,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    user: User = Depends(require_pharmacy_or_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all products in the catalog."""
    skip = (page - 1) * per_page
    products, total = await service.list_products(
        db,
        tenant_id=user.tenant_id,
        search=search,
        product_type=product_type,
        category=category,
        low_stock_only=low_stock_only,
        skip=skip,
        limit=per_page
    )
    
    # Enrich with stock info
    items = []
    for p in products:
        on_hand, reserved = await service.get_product_total_stock(db, user.tenant_id, p.id)
        items.append(ProductSummary(
            id=p.id,
            name=p.name,
            sku=p.sku,
            product_type=p.product_type,
            unit=p.unit,
            price_sell_cents=p.price_sell_cents,
            total_stock=on_hand,
            is_low_stock=on_hand < p.min_stock_level
        ))
    
    return ProductListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(
    data: ProductCreate,
    user: User = Depends(require_pharmacy_or_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create a new product in the catalog."""
    # Check for duplicate SKU
    existing = await service.get_product_by_sku(db, user.tenant_id, data.sku)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Product with SKU '{data.sku}' already exists"
        )
    
    product = await service.create_product(db, user.tenant_id, data)
    return ProductRead.model_validate(product)


@router.get("/products/{product_id}", response_model=ProductRead)
async def get_product(
    product_id: UUID,
    user: User = Depends(require_pharmacy_or_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get product details with stock info."""
    product = await service.get_product(db, user.tenant_id, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    on_hand, reserved = await service.get_product_total_stock(db, user.tenant_id, product_id)
    
    return ProductRead(
        **product.__dict__,
        total_stock=on_hand,
        available_stock=on_hand - reserved,
        is_low_stock=on_hand < product.min_stock_level
    )


@router.patch("/products/{product_id}", response_model=ProductRead)
async def update_product(
    product_id: UUID,
    data: ProductUpdate,
    user: User = Depends(require_pharmacy_or_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update product details."""
    product = await service.get_product(db, user.tenant_id, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    updated = await service.update_product(db, product, data)
    return ProductRead.model_validate(updated)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: UUID,
    user: User = Depends(require_role(UserRole.TENANT_ADMIN)),
    db: AsyncSession = Depends(get_session)
):
    """Deactivate a product (soft delete)."""
    product = await service.get_product(db, user.tenant_id, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    await service.delete_product(db, product)


# =============================================================================
# STOCK LOTS
# =============================================================================

@router.get("/lots", response_model=StockLotListResponse)
async def list_stock_lots(
    product_id: Optional[UUID] = None,
    location_id: Optional[UUID] = None,
    expiring_within_days: Optional[int] = Query(None, description="Filter expiring within N days"),
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """List stock lots with filtering."""
    lots = await service.list_stock_lots(
        db,
        tenant_id=user.tenant_id,
        product_id=product_id,
        location_id=location_id,
        expiring_within_days=expiring_within_days
    )
    
    return StockLotListResponse(
        items=[StockLotRead.model_validate(lot) for lot in lots],
        total=len(lots)
    )


@router.post("/lots", response_model=StockLotRead, status_code=status.HTTP_201_CREATED)
async def receive_stock(
    data: StockLotCreate,
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """Receive new stock (create a lot)."""
    # Verify product exists
    product = await service.get_product(db, user.tenant_id, data.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    lot = await service.create_stock_lot(db, user.tenant_id, user.id, data)
    return StockLotRead.model_validate(lot)


@router.get("/lots/{lot_id}", response_model=StockLotRead)
async def get_stock_lot(
    lot_id: UUID,
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """Get stock lot details."""
    lot = await service.get_stock_lot(db, user.tenant_id, lot_id)
    if not lot:
        raise HTTPException(status_code=404, detail="Stock lot not found")
    
    return StockLotRead.model_validate(lot)


# =============================================================================
# STOCK OPERATIONS
# =============================================================================

@router.post("/adjust", response_model=StockMovementRead)
async def adjust_stock(
    data: StockAdjustment,
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """Adjust stock quantity (inventory count correction)."""
    try:
        movement = await service.adjust_stock(db, user.tenant_id, user.id, data)
        return StockMovementRead.model_validate(movement)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/transfer", response_model=StockMovementRead)
async def transfer_stock(
    data: StockTransfer,
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """Transfer stock between locations."""
    try:
        movement = await service.transfer_stock(db, user.tenant_id, user.id, data)
        return StockMovementRead.model_validate(movement)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/dispense")
async def dispense_stock(
    product_id: UUID,
    quantity: int = Query(..., ge=1),
    prescription_id: Optional[UUID] = None,
    notes: Optional[str] = None,
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """Dispense stock using FEFO (First Expiry First Out)."""
    try:
        movements = await service.dispense_stock(
            db, user.tenant_id, user.id,
            product_id, quantity, prescription_id, notes
        )
        return {
            "message": f"Dispensed {quantity} units",
            "movements_count": len(movements)
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# MOVEMENTS HISTORY
# =============================================================================

@router.get("/movements", response_model=StockMovementListResponse)
async def list_movements(
    product_id: Optional[UUID] = None,
    lot_id: Optional[UUID] = None,
    reason: Optional[MovementReason] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """List stock movement history."""
    skip = (page - 1) * per_page
    movements, total = await service.list_movements(
        db,
        tenant_id=user.tenant_id,
        product_id=product_id,
        lot_id=lot_id,
        reason=reason,
        from_date=from_date,
        to_date=to_date,
        skip=skip,
        limit=per_page
    )
    
    return StockMovementListResponse(
        items=[StockMovementRead.model_validate(m) for m in movements],
        total=total,
        page=page,
        per_page=per_page
    )


# =============================================================================
# DASHBOARD & REPORTS
# =============================================================================

@router.get("/dashboard", response_model=StockSummary)
async def get_inventory_dashboard(
    user: User = Depends(require_pharmacy_or_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get inventory summary for dashboard."""
    return await service.get_stock_summary(db, user.tenant_id)


@router.get("/alerts/low-stock", response_model=List[LowStockAlert])
async def get_low_stock_alerts(
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """Get products below minimum stock level."""
    return await service.get_low_stock_alerts(db, user.tenant_id)


@router.get("/alerts/expiry", response_model=List[ExpiryAlert])
async def get_expiry_alerts(
    within_days: int = Query(30, ge=1, le=365),
    user: User = Depends(require_pharmacy),
    db: AsyncSession = Depends(get_session)
):
    """Get lots expiring soon."""
    return await service.get_expiry_alerts(db, user.tenant_id, within_days)
