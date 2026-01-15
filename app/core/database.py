"""
HOSPIGLOBAL - Database Connection Manager (SQLModel + PostgreSQL)
==================================================================
Gestion du cycle de vie de la connexion PostgreSQL avec SQLModel/SQLAlchemy Async.

ARCHITECTURE:
- AsyncEngine: Moteur SQLAlchemy async pour PostgreSQL
- AsyncSessionLocal: Factory pour créer des sessions
- SQLModel: Combine SQLAlchemy ORM + Pydantic validation

PRÊT POUR ALEMBIC:
- Les modèles utilisent SQLModel.metadata
- Alembic peut générer les migrations automatiquement

Usage:
    from app.core.database import get_session, engine
    
    @router.get("/items")
    async def get_items(session: AsyncSession = Depends(get_session)):
        result = await session.execute(select(Item))
        return result.scalars().all()
"""

from sqlalchemy.ext.asyncio import (
    create_async_engine, 
    AsyncSession, 
    async_sessionmaker,
    AsyncEngine
)
from sqlmodel import SQLModel
from typing import AsyncGenerator
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# DATABASE ENGINE & SESSION
# =============================================================================

class DatabaseManager:
    """
    PostgreSQL connection manager using SQLAlchemy async.
    
    Handles engine and session lifecycle.
    SQLModel models are registered through SQLModel.metadata.
    """
    
    engine: AsyncEngine | None = None
    async_session_factory: async_sessionmaker[AsyncSession] | None = None
    
    def init(self, database_url: str, echo: bool = False) -> None:
        """
        Initialize the database engine and session factory.
        
        Args:
            database_url: PostgreSQL connection string 
                         (e.g., postgresql+asyncpg://user:pass@host:port/db)
            echo: If True, log all SQL statements (for debugging)
        """
        logger.info("Initializing PostgreSQL connection...")
        
        self.engine = create_async_engine(
            database_url,
            echo=echo,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20
        )
        
        self.async_session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False
        )
        
        logger.info("✅ PostgreSQL engine initialized")
    
    async def create_tables(self) -> None:
        """
        Create all tables defined in SQLModel models.
        
        Uses SQLModel.metadata which automatically collects
        all models that inherit from SQLModel with table=True.
        
        NOTE: In production, use Alembic migrations instead.
        """
        if self.engine is None:
            raise RuntimeError("Database not initialized. Call init() first.")
        
        async with self.engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
        
        logger.info("✅ Database tables created via SQLModel.metadata")
    
    async def drop_tables(self) -> None:
        """
        Drop all tables. USE WITH CAUTION!
        
        Only for testing purposes.
        """
        if self.engine is None:
            raise RuntimeError("Database not initialized. Call init() first.")
        
        async with self.engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.drop_all)
        
        logger.warning("⚠️ All database tables dropped")
    
    async def disconnect(self) -> None:
        """
        Close database connection gracefully.
        """
        if self.engine is not None:
            await self.engine.dispose()
            logger.info("PostgreSQL connection closed")
    
    def get_session(self) -> AsyncSession:
        """
        Create a new database session.
        """
        if self.async_session_factory is None:
            raise RuntimeError(
                "Database not initialized. "
                "Ensure db_manager.init() is called during application startup."
            )
        return self.async_session_factory()


# Singleton instance
db_manager = DatabaseManager()


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency injection function to get a database session.
    
    Usage in FastAPI:
        @router.post("/tenants")
        async def create(session: AsyncSession = Depends(get_session)):
            ...
    
    Yields:
        AsyncSession: A database session that auto-closes after request
    """
    session = db_manager.get_session()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


# Alias for backward compatibility
get_db = get_session
