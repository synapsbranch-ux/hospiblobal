"""
HOSPIGLOBAL - Inventory Module (Add-on)
========================================
Pharmacy and stock management.

Tables:
    - stk_products: Product catalog
    - stk_lots: Stock lots with batch/expiry
    - stk_movements: Stock movement audit trail
"""

from app.module.inventory.models import (
    Product,
    ProductType,
    StockLot,
    StockMovement,
    MovementReason,
)

__all__ = [
    "Product",
    "ProductType",
    "StockLot",
    "StockMovement",
    "MovementReason",
]
