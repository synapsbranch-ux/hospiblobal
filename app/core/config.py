"""
HOSPIGLOBAL - Core Configuration Module
========================================
Centralized configuration management using Pydantic BaseSettings.

PRINCIPE SOLID: Single Responsibility
- Ce module est la SEULE source de vérité pour la configuration.
- Aucun autre fichier ne doit utiliser os.getenv() directement.

Usage:
    from app.core.config import settings
    print(settings.DATABASE_URL)
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal, Optional


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    All configuration is validated at startup. If required variables
    are missing, the application will fail fast with a clear error.
    """
    
    # --- PostgreSQL Configuration ---
    DATABASE_URL: str
    
    # --- Security ---
    SECRET_KEY: str
    
    # --- AWS Cognito ---
    COGNITO_USER_POOL_ID: str
    COGNITO_APP_CLIENT_ID: str
    COGNITO_REGION: str
    
    # --- Environment ---
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    
    # --- Core Utilities ---
    # Redis (Cache, Rate Limiter, Background Worker, Sequences)
    REDIS_URL: str = "redis://localhost:6379"
    
    # Field-Level Encryption (Fernet)
    ENCRYPTION_KEY: Optional[str] = None
    
    # AWS S3 Storage
    S3_BUCKET: str = "hospiglobal-storage"
    AWS_REGION: str = "us-east-1"
    
    # Email Notifications
    EMAIL_FROM: str = "noreply@hospiglobal.com"
    
    # AI Provider
    AI_PROVIDER: Literal["bedrock", "openai"] = "bedrock"
    OPENAI_API_KEY: Optional[str] = None
    BEDROCK_MODEL_ID: str = "us.amazon.nova-pro-v1:0"
    
    # --- Payment Providers ---
    # Stripe
    STRIPE_SECRET_KEY: Optional[str] = None
    STRIPE_PUBLISHABLE_KEY: Optional[str] = None
    STRIPE_WEBHOOK_SECRET: Optional[str] = None
    
    # Wise (TransferWise)
    WISE_API_KEY: Optional[str] = None
    WISE_PROFILE_ID: Optional[str] = None
    
    # Payoneer
    PAYONEER_PARTNER_ID: Optional[str] = None
    PAYONEER_USERNAME: Optional[str] = None
    PAYONEER_PASSWORD: Optional[str] = None
    
    # Airwallex
    AIRWALLEX_CLIENT_ID: Optional[str] = None
    AIRWALLEX_API_KEY: Optional[str] = None
    
    # App URLs (for payment redirects)
    APP_URL: str = "http://localhost:3000"
    API_URL: str = "http://localhost:8000"
    
    # --- Pydantic Settings Configuration ---
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"  # Ignore extra env vars not defined in the model
    )
    
    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.ENVIRONMENT == "production"
    
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.ENVIRONMENT == "development"
    
    @property
    def database_url_sync(self) -> str:
        """Get synchronous database URL (for Alembic migrations)."""
        return self.DATABASE_URL.replace("+asyncpg", "")


# Singleton instance - import this everywhere
settings = Settings()
