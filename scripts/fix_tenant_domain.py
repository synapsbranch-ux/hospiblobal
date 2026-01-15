import asyncio
import os
import sys
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
from sqlmodel import select

# Add backend directory to sys.path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.module.admin.models import Tenant

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
TENANT_NAME = "Hospiglobal Demo"

async def fix_tenant_domain():
    print(f"🔹 Connecting to Database...")
    if not DATABASE_URL:
        print("Error: DATABASE_URL not found")
        return

    engine = create_async_engine(DATABASE_URL)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # Find the demo tenant
        query = select(Tenant).where(Tenant.name == TENANT_NAME)
        result = await session.execute(query)
        tenant = result.scalar_one_or_none()

        if not tenant:
            print(f"❌ Tenant '{TENANT_NAME}' not found!")
            return

        print(f"Found tenant: {tenant.name} (ID: {tenant.id})")
        print(f"Current domains: {tenant.domains}")

        # Add localhost if missing
        if "localhost" not in tenant.domains:
            # Create a new list to ensure SQLAlchemy detects the change
            new_domains = list(tenant.domains)
            new_domains.append("localhost")
            tenant.domains = new_domains
            session.add(tenant)
            await session.commit()
            print(f"✅ Added 'localhost' to domains. New list: {tenant.domains}")
        else:
            print("ℹ️ 'localhost' already in domains.")

    await engine.dispose()

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(fix_tenant_domain())
