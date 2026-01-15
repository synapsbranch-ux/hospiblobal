"""
HOSPIGLOBAL - Inventory Schemas (Pydantic DTOs)
================================================
Request/Response schemas for inventory operations.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date
from uuid import UUID

from app.module.inventory.models import ProductType, MovementReason


# =============================================================================
# PRODUCT SCHEMAS
# =============================================================================

class ProductCreate(BaseModel):
    """Create a new product."""
    name: str = Field(..., max_length=200)
    generic_name: Optional[str] = Field(None, max_length=200)
    sku: str = Field(..., max_length=50)
    product_type: ProductType = ProductType.DRUG
    category: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    unit: str = Field(default="unit", max_length=30)
    packaging: Optional[str] = Field(None, max_length=100)
    min_stock_level: int = Field(default=10, ge=0)
    max_stock_level: Optional[int] = Field(None, ge=0)
    reorder_quantity: Optional[int] = Field(None, ge=0)
    price_cost_cents: int = Field(default=0, ge=0)
    price_sell_cents: int = Field(default=0, ge=0)
    tax_rate: float = Field(default=0.0, ge=0, le=1)
    requires_prescription: bool = True
    is_controlled: bool = False
    supplier: Optional[str] = Field(None, max_length=200)
    manufacturer: Optional[str] = Field(None, max_length=200)


class ProductUpdate(BaseModel):
    """Update a product."""
    name: Optional[str] = Field(None, max_length=200)
    generic_name: Optional[str] = Field(None, max_length=200)
    category: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=30)
    packaging: Optional[str] = Field(None, max_length=100)
    min_stock_level: Optional[int] = Field(None, ge=0)
    max_stock_level: Optional[int] = Field(None, ge=0)
    reorder_quantity: Optional[int] = Field(None, ge=0)
    price_cost_cents: Optional[int] = Field(None, ge=0)
    price_sell_cents: Optional[int] = Field(None, ge=0)
    tax_rate: Optional[float] = Field(None, ge=0, le=1)
    requires_prescription: Optional[bool] = None
    is_controlled: Optional[bool] = None
    supplier: Optional[str] = Field(None, max_length=200)
    manufacturer: Optional[str] = Field(None, max_length=200)
    is_active: Optional[bool] = None


class ProductRead(BaseModel):
    """Read a product."""
    id: UUID
    tenant_id: UUID
    name: str
    generic_name: Optional[str] = None
    sku: str
    product_type: ProductType
    category: Optional[str] = None
    description: Optional[str] = None
    unit: str
    packaging: Optional[str] = None
    min_stock_level: int
    max_stock_level: Optional[int] = None
    reorder_quantity: Optional[int] = None
    price_cost_cents: int
    price_sell_cents: int
    tax_rate: float
    requires_prescription: bool
    is_controlled: bool
    supplier: Optional[str] = None
    manufacturer: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Computed fields
    total_stock: int = 0  # Sum of all lots
    available_stock: int = 0  # Minus reserved
    is_low_stock: bool = False  # Below min level
    
    class Config:
        from_attributes = True


class ProductSummary(BaseModel):
    """Minimal product info for lists."""
    id: UUID
    name: str
    sku: str
    product_type: ProductType
    unit: str
    price_sell_cents: int
    total_stock: int
    is_low_stock: bool


class ProductListResponse(BaseModel):
    """Paginated product list."""
    items: List[ProductSummary]
    total: int
    page: int
    per_page: int


# =============================================================================
# STOCK LOT SCHEMAS
# =============================================================================

class StockLotCreate(BaseModel):
    """Create a stock lot (receive inventory)."""
    product_id: UUID
    batch_number: str = Field(..., max_length=100)
    expiry_date: Optional[date] = None
    location_id: Optional[UUID] = None
    quantity: int = Field(..., ge=1)
    unit_cost_cents: Optional[int] = Field(None, ge=0)
    purchase_order: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None


class StockLotUpdate(BaseModel):
    """Update a stock lot."""
    location_id: Optional[UUID] = None
    notes: Optional[str] = None


class StockLotRead(BaseModel):
    """Read a stock lot."""
    id: UUID
    tenant_id: UUID
    product_id: UUID
    batch_number: str
    expiry_date: Optional[date] = None
    location_id: Optional[UUID] = None
    quantity_on_hand: int
    quantity_reserved: int
    available_quantity: int
    unit_cost_cents: Optional[int] = None
    received_date: date
    received_by_id: Optional[UUID] = None
    purchase_order: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool
    is_expired: bool
    days_until_expiry: Optional[int] = None
    created_at: datetime
    
    # Enriched
    product_name: Optional[str] = None
    location_name: Optional[str] = None
    
    class Config:
        from_attributes = True


class StockLotListResponse(BaseModel):
    """Paginated lot list."""
    items: List[StockLotRead]
    total: int


# =============================================================================
# STOCK MOVEMENT SCHEMAS
# =============================================================================

class StockMovementCreate(BaseModel):
    """Create a stock movement."""
    product_id: UUID
    lot_id: Optional[UUID] = None
    qty_change: int  # Positive or negative
    reason: MovementReason
    reference_type: Optional[str] = Field(None, max_length=50)
    reference_id: Optional[UUID] = None
    from_location_id: Optional[UUID] = None
    to_location_id: Optional[UUID] = None
    notes: Optional[str] = None


class StockAdjustment(BaseModel):
    """Quick stock adjustment."""
    lot_id: UUID
    new_quantity: int = Field(..., ge=0)
    reason: str = Field(..., max_length=500)


class StockTransfer(BaseModel):
    """Transfer stock between locations."""
    lot_id: UUID
    to_location_id: UUID
    quantity: int = Field(..., ge=1)
    notes: Optional[str] = None


class StockMovementRead(BaseModel):
    """Read a stock movement."""
    id: UUID
    tenant_id: UUID
    product_id: UUID
    lot_id: Optional[UUID] = None
    qty_change: int
    reason: MovementReason
    reference_type: Optional[str] = None
    reference_id: Optional[UUID] = None
    from_location_id: Optional[UUID] = None
    to_location_id: Optional[UUID] = None
    unit_cost_cents: Optional[int] = None
    total_cost_cents: Optional[int] = None
    performed_by_id: UUID
    notes: Optional[str] = None
    created_at: datetime
    
    # Enriched
    product_name: Optional[str] = None
    performed_by_name: Optional[str] = None
    
    class Config:
        from_attributes = True


class StockMovementListResponse(BaseModel):
    """Paginated movement list."""
    items: List[StockMovementRead]
    total: int
    page: int
    per_page: int


# =============================================================================
# INVENTORY REPORTS
# =============================================================================

class StockSummary(BaseModel):
    """Inventory summary for dashboard."""
    total_products: int
    total_value_cents: int
    low_stock_count: int
    expiring_soon_count: int  # Within 30 days
    expired_count: int


class LowStockAlert(BaseModel):
    """Low stock alert item."""
    product_id: UUID
    product_name: str
    sku: str
    current_stock: int
    min_stock_level: int
    deficit: int


class ExpiryAlert(BaseModel):
    """Expiry alert item."""
    lot_id: UUID
    product_id: UUID
    product_name: str
    batch_number: str
    expiry_date: date
    days_until_expiry: int
    quantity_on_hand: int
