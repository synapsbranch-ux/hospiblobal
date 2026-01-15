"""
Script to create a Super Admin user.
Usage: python scripts/create_superuser.py
"""

import asyncio
import os
import sys
import boto3
import uuid
from datetime import datetime

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select

from app.core.config import settings
from app.module.auth.models import User, UserRole
from app.module.admin.models import Tenant

async def main():
    print("Initializing Super Admin Creation...")

    # 1. Setup DB
    engine = create_async_engine(settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://"), echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        # 2. Check/Create System Tenant
        print("Checking System Tenant...")
        result = await db.execute(select(Tenant).where(Tenant.name == "Hospiglobal System"))
        system_tenant = result.scalars().first()

        if not system_tenant:
            print("   Creating System Tenant...")
            system_tenant = Tenant(
                name="Hospiglobal System",
                domains=["system.admin"],
                is_active=True,
                config_overrides={"type": "system"}
            )
            db.add(system_tenant)
            await db.commit()
            await db.refresh(system_tenant)
            print(f"   Created System Tenant: {system_tenant.id}")
        else:
            print(f"   Found System Tenant: {system_tenant.id}")

        # 3. Create Cognito User
        email = "admin@hospiglobal.com"
        password = "AdminPassword123!" # Hardcoded for initial setup, should be changed
        
        print(f"Creating Cognito User: {email}...")
        cognito = boto3.client('cognito-idp', region_name=settings.COGNITO_REGION)
        
        try:
            # Create user (Only standard attributes - role is in PostgreSQL)
            response = cognito.admin_create_user(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=email,
                UserAttributes=[
                    {'Name': 'email', 'Value': email},
                    {'Name': 'email_verified', 'Value': 'true'},
                ],
                MessageAction='SUPPRESS' # Don't send email
            )
            # Extract the real 'sub' from Attributes (it's a UUID, not the email)
            attributes = {attr['Name']: attr['Value'] for attr in response['User']['Attributes']}
            cognito_sub = attributes.get('sub')
            if not cognito_sub:
                raise Exception("Cognito did not return a 'sub' attribute")
            print(f"   Created Cognito User (SUB: {cognito_sub})")
            
            # Set password
            cognito.admin_set_user_password(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=email,
                Password=password,
                Permanent=True
            )
            print("   Password set")
            
        except cognito.exceptions.UsernameExistsException:
            print("   User already exists in Cognito. Fetching details...")
            response = cognito.admin_get_user(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=email
            )
            # Extract 'sub' from UserAttributes
            attributes = {attr['Name']: attr['Value'] for attr in response['UserAttributes']}
            cognito_sub = attributes.get('sub')
            if not cognito_sub:
                raise Exception("Cognito did not return a 'sub' attribute")
            print(f"   Retrieved SUB: {cognito_sub}")

        # 4. Create/Update DB User
        print("Syncing to Database...")
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalars().first()

        if not user:
            user = User(
                email=email,
                cognito_sub=cognito_sub,
                tenant_id=system_tenant.id,
                first_name="Super",
                last_name="Admin",
                role=UserRole.SUPER_ADMIN,
                is_active=True
            )
            db.add(user)
            print("   Created new DB User")
        else:
            user.role = UserRole.SUPER_ADMIN
            user.tenant_id = system_tenant.id
            user.cognito_sub = cognito_sub
            print("   Updated existing DB User")

        await db.commit()
        await db.refresh(user)
        
        print("\nSUPER ADMIN READY!")
        print(f"Email: {email}")
        print(f"Password: {password}")
        print(f"Tenant ID: {system_tenant.id}")

        # Write credentials.md
        with open("credentials.md", "w") as f:
            f.write("# Super Admin Credentials\n\n")
            f.write(f"- **Email**: `{email}`\n")
            f.write(f"- **Password**: `{password}`\n")
            f.write(f"- **Tenant ID**: `{system_tenant.id}`\n")
            f.write(f"- **Role**: `{str(UserRole.SUPER_ADMIN.value)}`\n")
            f.write(f"- **Created At**: {datetime.now()}\n")

if __name__ == "__main__":
    asyncio.run(main())
