
import asyncio
import sys
import os
import secrets
# Add backend directory to python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update

import os
import secrets

# Mock Environment Variables BEFORE importing settings
os.environ["DATABASE_URL"] = "postgresql+asyncpg://postgres:postgres@localhost:5432/hospiglobal"
os.environ["SECRET_KEY"] = "mock_secret_key_for_testing"
os.environ["COGNITO_USER_POOL_ID"] = "us-east-1_mockpool"
os.environ["COGNITO_APP_CLIENT_ID"] = "mockclientid"
os.environ["COGNITO_REGION"] = "us-east-1"
os.environ["STRIPE_SECRET_KEY"] = "sk_test_mock"
os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_mock"

from app.core.config import settings

from app.module.auth.models import User, UserRole
from app.module.admin.models import Tenant, Plan
from app.module.billing.models import Subscription

# Mock request dependency override
from fastapi import FastAPI
from httpx import AsyncClient
from app.main import app
from app.core.middleware import TenantMiddleware

async def verify_phase_3():
    print("🚀 Starting Phase 3 Verification: Tenant Operating System")
    
    # 1. Setup Data (Tenant + Admin User)
    async_engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    async_session = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)

    tenant_id = None
    admin_token = None
    
    async with async_session() as db:
        print("\n[1] Setting up Test Data...")
        # Create or Get Test Tenant
        stmt = select(Tenant).where(Tenant.name == "Verification Clinic")
        result = await db.execute(stmt)
        tenant = result.scalar_one_or_none()
        
        if not tenant:
            tenant = Tenant(name="Verification Clinic", domains=["verify-clinic.local"])
            db.add(tenant)
            await db.commit()
            await db.refresh(tenant)
            print(f"  ✅ Created Tenant: {tenant.id}")
        else:
            print(f"  ℹ️  Using existing Tenant: {tenant.id}")
            
        tenant_id = str(tenant.id)
        
        # Create or Get Tenant Admin User
        stmt = select(User).where(User.email == "admin@verify-clinic.local")
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            user = User(
                email="admin@verify-clinic.local",
                first_name="Verify",
                last_name="Admin",
                role=UserRole.TENANT_ADMIN,
                tenant_id=tenant.id,
                cognito_sub=f"mock_sub_{secrets.token_hex(4)}"
            )
            db.add(user)
            await db.commit()
            print(f"  ✅ Created Tenant Admin: {user.email}")
        else:
            # Ensure proper role
            if user.role != UserRole.TENANT_ADMIN:
                user.role = UserRole.TENANT_ADMIN
                await db.commit()
            print(f"  ℹ️  Using existing Admin: {user.email}")

        # Ensure active subscription (Mock)
        # Check if plan exists
        stmt = select(Plan).where(Plan.id == "tier_verification")
        result = await db.execute(stmt)
        plan = result.scalar_one_or_none()
        if not plan:
             plan = Plan(id="tier_verification", name="Verification Tier", price_cents=5000)
             db.add(plan)
             await db.commit()
        
        tenant.plan_id = plan.id
        await db.commit()

        # Mock Token (We bypass actual Cognito verification in tests usually, but here we can mock dependency)
        # For simplicity, we'll rely on the fact that we can interact with DB directly or mock dependencies.
        # But to test Endpoints, we need to bypass auth or generate a valid token.
        # Since we are running outside of pytest context, overriding dependencies is trickier globally.
        # So we will use a "TestClient" approach with dependency overrides.

    # 2. Test Endpoints
    print("\n[2] Testing API Endpoints...")
    
    # Override Auth Dependency
    async def mock_get_current_user():
        async with async_session() as db:
            stmt = select(User).where(User.email == "admin@verify-clinic.local")
            result = await db.execute(stmt)
            return result.scalar_one()

    app.dependency_overrides["app.module.auth.dependencies.get_current_user"] = mock_get_current_user
    
    # Create request headers to simulate tenant resolution
    headers = {"X-Tenant-ID": tenant_id}

    async with AsyncClient(app=app, base_url="http://test") as ac:
        
        # A. Overview
        print("\n  [A] Testing Dashboard Overview...")
        resp = await ac.get("/tenant-admin/overview", headers=headers)
        if resp.status_code == 200:
            print("    ✅ GET /tenant-admin/overview: OK")
        else:
            print(f"    ❌ GET /tenant-admin/overview: FAILED {resp.status_code} - {resp.text}")

        # B. Subscription
        print("\n  [B] Testing Subscription...")
        resp = await ac.get("/tenant-admin/subscription", headers=headers)
        if resp.status_code == 200:
            print("    ✅ GET /tenant-admin/subscription: OK")
            data = resp.json()
            if data['plan_id'] == "tier_verification":
                 print("    ✅ Correct Plan Verified")
        else:
            print(f"    ❌ GET /tenant-admin/subscription: FAILED {resp.status_code}")

        # C. Marketplace
        print("\n  [C] Testing Marketplace...")
        resp = await ac.get("/tenant-admin/marketplace", headers=headers)
        if resp.status_code == 200:
            print("    ✅ GET /tenant-admin/marketplace: OK")
        else:
            print(f"    ❌ GET /tenant-admin/marketplace: FAILED {resp.status_code}")

        # D. Staff
        print("\n  [D] Testing Staff Management...")
        resp = await ac.get("/tenant/staff", headers=headers)
        if resp.status_code == 200:
            print("    ✅ GET /tenant/staff: OK")
            users = resp.json()['items']
            print(f"    ℹ️  Found {len(users)} staff members")
        else:
            print(f"    ❌ GET /tenant/staff: FAILED {resp.status_code}")

        # E. Settings
        print("\n  [E] Testing Settings...")
        resp = await ac.get("/tenant/settings", headers=headers)
        if resp.status_code == 200:
            print("    ✅ GET /tenant/settings: OK")
        else:
            print(f"    ❌ GET /tenant/settings: FAILED {resp.status_code}")

        # F. Audit Logs (New Feature)
        print("\n  [F] Testing Audit Logs (NEW)...")
        resp = await ac.get("/tenant-admin/audit-logs", headers=headers)
        if resp.status_code == 200:
            print("    ✅ GET /tenant-admin/audit-logs: OK")
            logs = resp.json()['items']
            print(f"    ℹ️  Retrieved {len(logs)} audit logs")
        else:
            print(f"    ❌ GET /tenant-admin/audit-logs: FAILED {resp.status_code} - {resp.text}")
            
    print("\n🏁 Phase 3 Verification Complete.")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(verify_phase_3())
