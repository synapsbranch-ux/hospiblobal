"""
HOSPIGLOBAL - Inventory Models (Add-on)
========================================
Database models for pharmacy and stock management.

Tables:
    - stk_products: Product catalog (drugs, consumables, assets)
    - stk_lots: Physical stock with batch numbers and expiry
    - stk_movements: Stock movement audit trail

All tables include tenant_id for multi-tenant isolation.
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text, Integer, Float, Date
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from typing import Optional, List, TYPE_CHECKING
from datetime import datetime, date
from enum import Enum
import uuid

if TYPE_CHECKING:
    from app.module.auth.models import User


# =============================================================================
# ENUMS
# =============================================================================

class ProductType(str, Enum):
    """Types of products."""
    DRUG = "drug"               # Medication
    CONSUMABLE = "consumable"   # Medical consumables (syringes, gauze)
    EQUIPMENT = "equipment"     # Medical equipment
    REAGENT = "reagent"         # Lab reagents
    SUPPLY = "supply"           # General supplies
    ASSET = "asset"             # Fixed assets


class MovementReason(str, Enum):
    """Reasons for stock movements."""
    PURCHASE = "purchase"       # Bought from supplier
    DISPENSE = "dispense"       # Given to patient
    TRANSFER_IN = "transfer_in"   # Transferred from another location
    TRANSFER_OUT = "transfer_out" # Transferred to another location
    ADJUSTMENT = "adjustment"   # Inventory adjustment (correction)
    EXPIRED = "expired"         # Removed due to expiry
    DAMAGED = "damaged"         # Removed due to damage
    RETURNED = "returned"       # Returned from patient
    LOST = "lost"               # Lost/stolen


# =============================================================================
# PRODUCT (Catalog)
# =============================================================================

class Product(SQLModel, table=True):
    """
    Product catalog entry.
    
    Represents an item that can be stocked and sold/dispensed.
    Includes drugs, medical supplies, and equipment.
    
    Pricing is stored in cents for precision.
    """
    __tablename__ = "stk_products"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Product info
    name: str = Field(
        max_length=200,
        description="Product name"
    )
    
    generic_name: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Generic/scientific name (for drugs)"
    )
    
    sku: str = Field(
        max_length=50,
        description="Stock Keeping Unit (barcode)"
    )
    
    # Type
    product_type: ProductType = Field(
        default=ProductType.DRUG,
        sa_column=Column(String(20), nullable=False, default=ProductType.DRUG)
    )
    
    # Category (tenant-defined)
    category: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Product category (e.g., 'Antibiotics', 'Analgesics')"
    )
    
    # Description
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Unit and packaging
    unit: str = Field(
        max_length=30,
        default="unit",
        description="Base unit (tablet, ml, box)"
    )
    
    packaging: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Packaging info (e.g., 'Box of 30 tablets')"
    )
    
    # Stock management
    min_stock_level: int = Field(
        default=10,
        description="Minimum stock level before alert"
    )
    
    max_stock_level: Optional[int] = Field(
        default=None,
        description="Maximum stock level"
    )
    
    reorder_quantity: Optional[int] = Field(
        default=None,
        description="Default quantity to reorder"
    )
    
    # Pricing (in cents)
    price_cost_cents: int = Field(
        default=0,
        description="Cost price in cents"
    )
    
    price_sell_cents: int = Field(
        default=0,
        description="Selling price in cents"
    )
    
    # Tax
    tax_rate: float = Field(
        default=0.0,
        description="Tax rate (e.g., 0.18 for 18%)"
    )
    
    # Drug-specific fields
    requires_prescription: bool = Field(
        default=True,
        description="Requires doctor prescription"
    )
    
    is_controlled: bool = Field(
        default=False,
        description="Controlled substance"
    )
    
    # Supplier info
    supplier: Optional[str] = Field(
        default=None,
        max_length=200
    )
    
    manufacturer: Optional[str] = Field(
        default=None,
        max_length=200
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    # Relationships
    lots: List["StockLot"] = Relationship(back_populates="product")
    
    def __repr__(self) -> str:
        return f"<Product {self.sku}: {self.name}>"


# =============================================================================
# STOCK LOT (Physical Inventory)
# =============================================================================

class StockLot(SQLModel, table=True):
    """
    Physical stock with batch tracking.
    
    Each lot represents inventory with a specific:
        - Batch number (from manufacturer)
        - Expiry date
        - Storage location
    
    This enables FIFO (First In, First Out) dispensing
    and expiry tracking.
    """
    __tablename__ = "stk_lots"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Product
    product_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("stk_products.id"), nullable=False, index=True)
    )
    product: Product = Relationship(back_populates="lots")
    
    # Batch info
    batch_number: str = Field(
        max_length=100,
        description="Manufacturer batch number"
    )
    
    expiry_date: Optional[date] = Field(
        default=None,
        sa_column=Column(Date, nullable=True),
        description="Expiration date"
    )
    
    # Location
    location_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("locations.id"), nullable=True),
        description="Storage location"
    )
    
    # Quantity
    quantity_on_hand: int = Field(
        default=0,
        description="Current quantity"
    )
    
    quantity_reserved: int = Field(
        default=0,
        description="Reserved for orders (not available)"
    )
    
    # Cost for this lot (may differ from catalog)
    unit_cost_cents: Optional[int] = Field(
        default=None,
        description="Actual cost for this lot"
    )
    
    # Receiving info
    received_date: date = Field(
        default_factory=date.today,
        sa_column=Column(Date, nullable=False)
    )
    
    received_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    
    # Supplier reference
    purchase_order: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Purchase order reference"
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    @property
    def available_quantity(self) -> int:
        """Quantity available for dispensing."""
        return self.quantity_on_hand - self.quantity_reserved
    
    @property
    def is_expired(self) -> bool:
        """Check if lot is expired."""
        if self.expiry_date:
            return self.expiry_date < date.today()
        return False
    
    @property
    def days_until_expiry(self) -> Optional[int]:
        """Days until expiry."""
        if self.expiry_date:
            return (self.expiry_date - date.today()).days
        return None
    
    def __repr__(self) -> str:
        return f"<StockLot {self.batch_number}: {self.quantity_on_hand} units>"


# =============================================================================
# STOCK MOVEMENT (Audit Trail)
# =============================================================================

class StockMovement(SQLModel, table=True):
    """
    Stock movement audit trail.
    
    Records every change to inventory for:
        - Traceability
        - Fraud prevention
        - Accounting
    
    qty_change is positive for incoming stock, negative for outgoing.
    """
    __tablename__ = "stk_movements"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Product
    product_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("stk_products.id"), nullable=False, index=True)
    )
    
    # Lot (optional - for batch-tracked movements)
    lot_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("stk_lots.id"), nullable=True)
    )
    
    # Movement details
    qty_change: int = Field(
        description="Quantity change (+10 for purchase, -5 for dispense)"
    )
    
    reason: MovementReason = Field(
        sa_column=Column(String(20), nullable=False)
    )
    
    # References
    reference_type: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Reference type (prescription, purchase_order, transfer)"
    )
    
    reference_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
        description="Reference ID (prescription_id, etc.)"
    )
    
    # Location (for transfers)
    from_location_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True)
    )
    
    to_location_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True)
    )
    
    # Value (for accounting)
    unit_cost_cents: Optional[int] = Field(
        default=None,
        description="Unit cost at time of movement"
    )
    
    total_cost_cents: Optional[int] = Field(
        default=None,
        description="Total cost of movement"
    )
    
    # Who
    performed_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # When
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column_kwargs={"index": True}
    )
    
    def __repr__(self) -> str:
        return f"<StockMovement {self.reason}: {self.qty_change:+d}>"
