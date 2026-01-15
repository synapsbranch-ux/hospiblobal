"""
HOSPIGLOBAL - Tenant Admin Portal
=================================
Commercial brain for tenant administration:
- Subscription management (upgrade/downgrade)
- Marketplace add-ons
- Unified overview dashboard
"""

from app.module.tenant_admin.router import router

__all__ = ["router"]
