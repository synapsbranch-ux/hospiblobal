import asyncio
import os
import sys
import boto3
import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Add backend directory to sys.path to import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.module.auth.models import User, UserRole
from app.module.admin.models import Tenant, Plan
from sqlmodel import select

# Load environment variables
load_dotenv()

# Configuration
COGNITO_USER_POOL_ID = os.getenv("COGNITO_USER_POOL_ID")
COGNITO_APP_CLIENT_ID = os.getenv("COGNITO_APP_CLIENT_ID")
AWS_REGION = os.getenv("COGNITO_REGION", "us-east-1")
DATABASE_URL = os.getenv("DATABASE_URL")

# Static Data
TENANT_NAME = "Hospiglobal Demo"
TENANT_SLUG = "demo-hospital"
ADMIN_EMAIL = "admin@demo.hospiglobal.com"
ADMIN_PASSWORD = "Password123!"
ADMIN_FIRST_NAME = "Jean"
ADMIN_LAST_NAME = "Dupont"

def get_or_create_cognito_user():
    """Synchronous Cognito operations using boto3"""
    print(f"🔹 Connecting to Cognito: {COGNITO_USER_POOL_ID}")
    cognito_client = boto3.client('cognito-idp', region_name=AWS_REGION)
    
    try:
        # Try to create user
        cognito_client.admin_create_user(
            UserPoolId=COGNITO_USER_POOL_ID,
            Username=ADMIN_EMAIL,
            UserAttributes=[
                {'Name': 'email', 'Value': ADMIN_EMAIL},
                {'Name': 'given_name', 'Value': ADMIN_FIRST_NAME},
                {'Name': 'family_name', 'Value': ADMIN_LAST_NAME},
                {'Name': 'email_verified', 'Value': 'true'}
            ],
            MessageAction='SUPPRESS'
        )
        print("✅ User created in Cognito")
        
        # Set password
        cognito_client.admin_set_user_password(
            UserPoolId=COGNITO_USER_POOL_ID,
            Username=ADMIN_EMAIL,
            Password=ADMIN_PASSWORD,
            Permanent=True
        )
        print("✅ Password set for Cognito user")
        
    except cognito_client.exceptions.UsernameExistsException:
        print(f"ℹ️ User {ADMIN_EMAIL} already exists in Cognito")

    # Get User Info to retrieve 'sub'
    user_info = cognito_client.admin_get_user(
        UserPoolId=COGNITO_USER_POOL_ID,
        Username=ADMIN_EMAIL
    )
    
    # Extract sub
    cognito_sub = next(
        (attr['Value'] for attr in user_info['UserAttributes'] if attr['Name'] == 'sub'), 
        user_info['Username']
    )
    print(f"🔹 Cognito User Sub: {cognito_sub}")
    return cognito_sub

async def seed_database(cognito_sub):
    """Async Database operations"""
    print(f"🔹 Connecting to Database...")
    if not DATABASE_URL:
        print("Error: DATABASE_URL not found")
        return

    engine = create_async_engine(DATABASE_URL)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # 1. Create Tenant
        query = select(Tenant).where(Tenant.name == TENANT_NAME)
        result = await session.execute(query)
        tenant = result.scalar_one_or_none()

        if not tenant:
            print(f"Creating tenant: {TENANT_NAME}")
            tenant = Tenant(
                name=TENANT_NAME,
                is_active=True,
                plan_id="tier_hospital",
                domains=[TENANT_SLUG + ".localhost"],
                created_at=datetime.utcnow()
            )
            session.add(tenant)
            await session.commit()
            await session.refresh(tenant)
            print(f"✅ Tenant created with ID: {tenant.id}")
        else:
            print(f"ℹ️ Tenant {TENANT_NAME} already exists (ID: {tenant.id})")

        # 2. Create DB User
        query = select(User).where(User.email == ADMIN_EMAIL)
        result = await session.execute(query)
        db_user = result.scalar_one_or_none()

        # try:
        #     user_uuid = uuid.UUID(cognito_sub)
        # except ValueError:
        #     print(f"❌ Error: Cognito Sub '{cognito_sub}' is not a valid UUID. Cannot sync with DB.")
        #     return

        if not db_user:
            print(f"Creating DB User linked to Tenant...")
            db_user = User(
                id=uuid.uuid4(), # Generate a new internal ID
                cognito_sub=cognito_sub, # Store the external Cognito ID
                email=ADMIN_EMAIL,
                hashed_password="COGNITO_MANAGED",
                first_name=ADMIN_FIRST_NAME,
                last_name=ADMIN_LAST_NAME,
                is_active=True,
                is_superuser=False,
                role=UserRole.ADMIN,
                tenant_id=tenant.id
            )
            session.add(db_user)
            await session.commit()
            print("✅ User created in Database")
        else:
            print("ℹ️ User already exists in Database")
            # Ensure tenant link
            if db_user.tenant_id != tenant.id:
                db_user.tenant_id = tenant.id
                session.add(db_user)
                await session.commit()
                print("✅ Corrected user tenant linkage")

    await engine.dispose()
    
    # Generate Credentials File
    credentials_content = f"""# Seed Credentials
    
**Generated at**: {datetime.now()}

## Tenant
- **Name**: {TENANT_NAME}
- **ID**: {tenant.id}

## Admin User
- **Email**: `{ADMIN_EMAIL}`
- **Password**: `{ADMIN_PASSWORD}`
- **Role**: Admin
"""
    
    with open("credentials.md", "w") as f:
        f.write(credentials_content)
    
    print("\n🎉 Seed completed! Credentials saved to credentials.md")

if __name__ == "__main__":
    try:
        # 1. Cognito (Sync)
        sub = get_or_create_cognito_user()
        
        # 2. Database (Async)
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        
        asyncio.run(seed_database(sub))
        
    except Exception as e:
        print(f"\n❌ Script failed: {e}")
        import traceback
        traceback.print_exc()
