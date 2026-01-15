import pytest
import asyncio
from typing import AsyncGenerator, Generator
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel

from app.main import app
from app.core.config import settings
from app.core.database import get_db
from app.module.auth.dependencies import get_current_user
from app.module.auth.models import User, UserRole

# Override settings for testing if needed
# settings.DATABASE_URL = "postgresql+asyncpg://user:pass@localhost:5432/test_db"

@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create an instance of the default event loop for each test case."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session")
async def db_engine():
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    # WARNING: We are running on the actual DEV DB. 
    # In a real CI/CD, we would create a separate test_db here.
    # async with engine.begin() as conn:
    #     await conn.run_sync(SQLModel.metadata.create_all)
    yield engine
    # async with engine.begin() as conn:
    #     await conn.run_sync(SQLModel.metadata.drop_all)
    await engine.dispose()

@pytest.fixture
async def session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    async_session = sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session() as session:
        yield session

@pytest.fixture
async def client(session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    Get a Test Client.
    We override the get_db dependency to use our test session.
    """
    def get_db_override():
        return session

    app.dependency_overrides[get_db] = get_db_override
    
    async with AsyncClient(app=app, base_url="http://test") as c:
        yield c
    
    app.dependency_overrides.clear()

# --- AUTH FIXTURES ---

@pytest.fixture
def mock_saas_admin():
    return User(
        id="00000000-0000-0000-0000-000000000001",
        email="admin@hospiglobal.com",
        role=UserRole.SUPER_ADMIN,
        first_name="Super",
        last_name="Admin",
        tenant_id=None,
        is_active=True
    )

@pytest.fixture
def mock_tenant_admin():
    return User(
        id="00000000-0000-0000-0000-000000000002",
        email="director@hospital.com",
        role=UserRole.TENANT_ADMIN,
        first_name="Dr.",
        last_name="Director",
        tenant_id="55fb20b3-db62-4674-a659-b55f80203d1b", # Matches verify_deployment.py data
        is_active=True
    )

def auth_override(user: User):
    """Helper to override auth dependency with a specific user"""
    async def _get_current_user_override():
        return user
    app.dependency_overrides[get_current_user] = _get_current_user_override

