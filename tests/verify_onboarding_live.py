import asyncio
import logging
import boto3
from sqlalchemy import select, delete
from app.core.database import db_manager
from app.core.config import settings
from app.module.admin import service
from app.module.admin.schemas import TenantCreate, UserInvite, UserRole
from app.module.admin.models import Tenant
from app.module.auth.models import User

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TEST_EMAIL = "onboarding_test@example.com"
TENANT_NAME = "Onboarding Clinic"

async def run_test():
    logger.info("🚀 Starting Onboarding Live Verification...")
    
    # 1. Setup DB
    db_manager.init(settings.DATABASE_URL)
    
    # 2. Setup AWS Client
    cognito = boto3.client('cognito-idp', region_name=settings.COGNITO_REGION)
    
    # Clean up previous runs
    logger.info("🧹 Cleaning up previous test data...")
    try:
        cognito.admin_delete_user(
            UserPoolId=settings.COGNITO_USER_POOL_ID,
            Username=TEST_EMAIL
        )
        logger.info("✅ Deleted existing Cognito user.")
    except cognito.exceptions.UserNotFoundException:
        pass
    except Exception as e:
        logger.warning(f"Cleanup warning: {e}")

    async with db_manager.get_session() as db:
        # Clean up DB Logic
        # Delete user
        await db.execute(delete(User).where(User.email == TEST_EMAIL))
        # Delete tenant if exists (need to handle domains)
        stmt = select(Tenant).where(Tenant.name == TENANT_NAME)
        if existing_tenant := (await db.execute(stmt)).scalar_one_or_none():
            await db.delete(existing_tenant)
        await db.commit()
        
        # --- TEST 1: Tenant Creation ---
        logger.info("--- TEST 1: Tenant Creation ---")
        tenant_payload = TenantCreate(
            name=TENANT_NAME,
            domains=["onboarding.test"],
            plan_id="tier_clinic" # Assumes seeded 'tier_clinic' exists
        )
        try:
            tenant = await service.create_tenant(db, tenant_payload)
            logger.info(f"✅ Tenant Created: {tenant.id}")
        except Exception as e:
            logger.error(f"❌ Tenant Creation Failed: {e}")
            return

        # --- TEST 2: User Invite ---
        logger.info("--- TEST 2: User Onboarding (Cognito + DB) ---")
        invite_payload = UserInvite(
            email=TEST_EMAIL,
            first_name="Test",
            last_name="Onboard",
            tenant_id=tenant.id,
            role=UserRole.ADMIN
        )
        
        try:
            user = await service.invite_user_to_cognito_and_db(db, invite_payload)
            logger.info(f"✅ User Onboarded! ID: {user.id}, SUB: {user.cognito_sub}")
            
            # Verify Cognito
            cog_user = cognito.admin_get_user(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=TEST_EMAIL
            )
            assert cog_user['UserAttributes'][0]['Value'] # Just check we got attributes
            logger.info("✅ Verified User exists in Cognito")
            
        except Exception as e:
            logger.error(f"❌ User Onboarding Failed: {e}")
            raise e

    logger.info("🎉 Verification Successful!")

if __name__ == "__main__":
    asyncio.run(run_test())
