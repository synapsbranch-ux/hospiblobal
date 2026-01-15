import asyncio
import json
import logging
from uuid import uuid4
from fastapi import Request, HTTPException
from sqlalchemy import select

from app.core.database import db_manager
from app.core.config import settings
from app.core.security import verify_cognito_token
from app.module.auth.dependencies import get_current_user
from app.module.admin.models import Tenant
from app.module.auth.models import User, UserRole

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def run_test():
    logger.info("🔐 Starting LIVE Security Test...")
    
    # 1. Load Token
    try:
        with open("token.json", encoding="utf-16") as f:
            data = json.load(f)
            token = data["AuthenticationResult"]["AccessToken"]
            logger.info("✅ Loaded Access Token")
    except Exception as e:
        logger.error(f"❌ Failed to load token.json: {e}")
        return

    # 2. Verify Token with Cognito (Remote JWKS)
    try:
        payload = verify_cognito_token(token)
        cognito_sub = payload["sub"]
        logger.info(f"✅ Token Verified! Cognito SUB: {cognito_sub}")
    except Exception as e:
        logger.error(f"❌ Token Verification Failed: {e}")
        return

    # 3. Setup Database & Isolation Test
    db_manager.init(settings.DATABASE_URL)
    
    async with db_manager.get_session() as db:
        # Create Tenant A
        tenant_a = Tenant(
            name="Hospital A",
            domains=["hosp-a"],
            config_overrides={}
        )
        db.add(tenant_a)
        
        # Create Tenant B
        tenant_b = Tenant(
            name="Hospital B",
            domains=["hosp-b"],
            config_overrides={}
        )
        db.add(tenant_b)
        await db.flush()
        
        # Clean up existing user if any
        stmt = select(User).where(User.cognito_sub == cognito_sub)
        existing = await db.execute(stmt)
        if user := existing.scalar_one_or_none():
            await db.delete(user)
            await db.flush()
            
        # Create User linked to Tenant A
        user = User(
            cognito_sub=cognito_sub,
            tenant_id=tenant_a.id,
            email="testuser@example.com",
            first_name="Test",
            last_name="User",
            role=UserRole.DOCTOR
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        logger.info(f"✅ User created in DB (Tenant A: {tenant_a.id})")

        # --- Test Case 1: Valid Access (Tenant A) ---
        req_a = Request({"type": "http"})
        req_a.state.tenant = {"id": str(tenant_a.id)}
        
        try:
            auth_user = await get_current_user(req_a, token, db)
            assert auth_user.id == user.id
            logger.info("✅ ISOLATION TEST 1: Access Granted for correct Tenant -> PASS")
        except Exception as e:
            logger.error(f"❌ ISOLATION TEST 1 FAILED: {e}")

        # --- Test Case 2: Cross-Tenant Access (Tenant B) ---
        req_b = Request({"type": "http"})
        req_b.state.tenant = {"id": str(tenant_b.id)}
        
        try:
            await get_current_user(req_b, token, db)
            logger.error("❌ ISOLATION TEST 2 FAILED: Access was NOT blocked!")
        except HTTPException as e:
            if e.status_code == 403:
                logger.info("✅ ISOLATION TEST 2: Cross-Tenant Access Blocked (403) -> PASS")
            else:
                logger.error(f"❌ ISOLATION TEST 2 FAILED: Wrong error code {e.status_code}")
        except Exception as e:
             logger.error(f"❌ ISOLATION TEST 2 FAILED: Unexpected error {e}")

    await db_manager.disconnect()

if __name__ == "__main__":
    asyncio.run(run_test())
