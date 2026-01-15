"""
HOSPIGLOBAL - Alembic Environment Configuration
=================================================
Configuration pour les migrations de base de données avec SQLModel.

IMPORTANT: Ce fichier charge automatiquement les modèles SQLModel
et utilise SQLModel.metadata pour générer les migrations.
"""

from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context
import asyncio

# Import SQLModel to get all registered models
from sqlmodel import SQLModel

# Load settings from .env
from app.core.config import settings

# Import all models to register them with SQLModel.metadata
from app.module.admin import models  # noqa: F401
from app.module.auth import models as auth_models  # noqa: F401
from app.module.billing import models as billing_models  # noqa: F401
from app.module.tenant.structure import models as structure_models  # noqa: F401
from app.module.tenant_admin import models as tenant_admin_models  # noqa: F401

# Medical/Clinical Models
from app.module.emr import models as emr_models  # noqa: F401
from app.module.clinical import models as clinical_models  # noqa: F401
from app.module.reference import models as reference_models  # noqa: F401
from app.module.system import models as system_models  # noqa: F401
from app.module.inventory import models as inventory_models  # noqa: F401
from app.module.patient_billing import models as patient_billing_models  # noqa: F401
from app.module.lab import models as lab_models  # noqa: F401
from app.module.radiology import models as radiology_models  # noqa: F401
from app.module.hospital import models as hospital_models  # noqa: F401
from app.module.specialty import ophthalmology as ophthalmology_models  # noqa: F401
from app.module.specialty import dental as dental_models  # noqa: F401
from app.module.specialty import obgyn as obgyn_models  # noqa: F401

# this is the Alembic Config object
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set the database URL from our settings
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Target metadata for 'autogenerate' support
target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    This configures the context with just a URL and not an Engine,
    though an Engine is acceptable here as well. By skipping the Engine
    creation we don't even need a DBAPI to be available.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations with the given connection."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,  # Detect column type changes
        compare_server_default=True,  # Detect default value changes
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in async mode."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    In this scenario we need to create an Engine and associate a
    connection with the context.
    """
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
