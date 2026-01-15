"""
HOSPIGLOBAL - Auth Module Service
==================================
Business logic for authentication and authorization.

SÉCURITÉ:
- Passwords hashés avec bcrypt via passlib
- JWT tokens avec expiration configurable
- Validation du tenant context pour chaque opération

Usage:
    from app.module.auth.service import authenticate_user, create_access_token
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from typing import Optional
from datetime import datetime, timedelta
from uuid import UUID
import logging

from passlib.context import CryptContext
from jose import jwt, JWTError

from app.core.config import settings
from app.module.auth.models import (
    User, UserCreate, UserResponse, UserLogin, 
    TokenResponse, TokenPayload, UserRole
)

logger = logging.getLogger(__name__)

# =============================================================================
# PASSWORD HASHING
# =============================================================================

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


# =============================================================================
# JWT TOKENS
# =============================================================================

# JWT Configuration
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours


def create_access_token(
    user_id: str,
    tenant_id: str,
    role: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT access token.
    
    Args:
        user_id: UUID of the user
        tenant_id: UUID of the tenant
        role: User role string
        expires_delta: Custom expiration time
    
    Returns:
        Encoded JWT token string
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    payload = {
        "sub": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "exp": expire,
        "iat": datetime.utcnow(),
    }
    
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[TokenPayload]:
    """
    Decode and validate a JWT token.
    
    Returns:
        TokenPayload if valid, None if invalid/expired
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return TokenPayload(
            sub=payload["sub"],
            tenant_id=payload["tenant_id"],
            role=payload["role"],
            exp=payload["exp"]
        )
    except JWTError as e:
        logger.warning(f"JWT decode error: {e}")
        return None


# =============================================================================
# EXCEPTIONS
# =============================================================================

class AuthServiceError(Exception):
    """Base exception for auth service errors."""
    pass


class UserAlreadyExistsError(AuthServiceError):
    """Raised when trying to create a user that already exists."""
    pass


class InvalidCredentialsError(AuthServiceError):
    """Raised when login credentials are invalid."""
    pass


class UserNotFoundError(AuthServiceError):
    """Raised when user is not found."""
    pass


class InactiveUserError(AuthServiceError):
    """Raised when user account is inactive."""
    pass


# =============================================================================
# USER OPERATIONS
# =============================================================================

async def create_user(
    db: AsyncSession,
    tenant_id: str,
    payload: UserCreate
) -> UserResponse:
    """
    Create a new user for a tenant.
    
    Args:
        db: Database session
        tenant_id: UUID of the tenant this user belongs to
        payload: User registration data
    
    Returns:
        UserResponse with created user data
        
    Raises:
        UserAlreadyExistsError: If email is already registered
    """
    # Check if email already exists
    stmt = select(User).where(User.email == payload.email.lower())
    result = await db.execute(stmt)
    
    if result.scalar_one_or_none():
        raise UserAlreadyExistsError(f"Email {payload.email} is already registered")
    
    # Create user with hashed password
    user = User(
        tenant_id=UUID(tenant_id),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        first_name=payload.first_name,
        last_name=payload.last_name,
        role=payload.role,
        is_active=True,
        is_verified=False
    )
    
    db.add(user)
    await db.flush()
    await db.refresh(user)
    
    logger.info(f"Created user {user.email} for tenant {tenant_id}")
    
    return UserResponse(
        id=str(user.id),
        tenant_id=str(user.tenant_id),
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        created_at=user.created_at,
        last_login=user.last_login
    )


async def authenticate_user(
    db: AsyncSession,
    credentials: UserLogin
) -> TokenResponse:
    """
    Authenticate a user and return a JWT token.
    
    Args:
        db: Database session
        credentials: Login email and password
    
    Returns:
        TokenResponse with access token and user info
        
    Raises:
        InvalidCredentialsError: If email/password is wrong
        InactiveUserError: If account is disabled
    """
    # Find user by email
    stmt = select(User).where(User.email == credentials.email.lower())
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        logger.warning(f"Login attempt for unknown email: {credentials.email}")
        raise InvalidCredentialsError("Invalid email or password")
    
    # Verify password
    if not verify_password(credentials.password, user.password_hash):
        logger.warning(f"Invalid password for user: {credentials.email}")
        raise InvalidCredentialsError("Invalid email or password")
    
    # Check if active
    if not user.is_active:
        logger.warning(f"Login attempt for inactive user: {credentials.email}")
        raise InactiveUserError("Account is disabled")
    
    # Update last login
    stmt = (
        update(User)
        .where(User.id == user.id)
        .values(last_login=datetime.utcnow())
    )
    await db.execute(stmt)
    await db.flush()
    
    # Generate token
    access_token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(user.tenant_id),
        role=user.role.value
    )
    
    logger.info(f"User {user.email} logged in successfully")
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse(
            id=str(user.id),
            tenant_id=str(user.tenant_id),
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            role=user.role,
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
            last_login=datetime.utcnow()
        )
    )


async def get_user_by_id(
    db: AsyncSession,
    user_id: str
) -> Optional[UserResponse]:
    """Get a user by their UUID."""
    try:
        stmt = select(User).where(User.id == UUID(user_id))
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user:
            return UserResponse(
                id=str(user.id),
                tenant_id=str(user.tenant_id),
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name,
                role=user.role,
                is_active=user.is_active,
                is_verified=user.is_verified,
                created_at=user.created_at,
                last_login=user.last_login
            )
        return None
    except ValueError:
        return None


async def get_current_user_from_token(
    db: AsyncSession,
    token: str
) -> Optional[UserResponse]:
    """
    Validate token and return current user.
    
    Used by dependency injection for protected routes.
    """
    payload = decode_access_token(token)
    
    if not payload:
        return None
    
    return await get_user_by_id(db, payload.sub)
