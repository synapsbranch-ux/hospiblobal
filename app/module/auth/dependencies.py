"""
HOSPIGLOBAL - Authentication Dependencies
==========================================
CRITICAL SECURITY LAYER - Tenant Isolation Enforcement.
"""

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timedelta
import logging

from app.core.database import get_session
from app.core.security import verify_cognito_token
from app.module.auth.models import User, UserRole
from app.core.exceptions import (
    AuthenticationFailedException, PermissionDeniedException, TenantIsolationException
)

logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="https://auth.hospiglobal.com/login", auto_error=True)


async def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_session)
) -> User:
    """
    Authenticate user + Tenant Logic.
    """
    # 1. JWT Validation
    payload = verify_cognito_token(token)
    cognito_sub = payload.get("sub")
    
    if not cognito_sub:
        raise AuthenticationFailedException("Invalid token payload")

    # 2. Database Lookup
    stmt = select(User).where(User.cognito_sub == cognito_sub)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        logger.warning(f"Orphan Cognito user detected: {cognito_sub}")
        raise AuthenticationFailedException("User profile not found in SaaS database.")

    if not user.is_active:
        raise PermissionDeniedException("Account disabled")

    # 3. CRITICAL: TENANT ISOLATION CHECK
    # Retrieve the tenant resolved by middleware (may be None for /auth routes)
    current_tenant = getattr(request.state, "tenant", None)
    
    if current_tenant:
        # === CAS A : On est dans le contexte d'un Hôpital ===
        # L'utilisateur DOIT appartenir à cet hôpital.
        tenant_id = str(current_tenant["id"])
        
        # SUPER_ADMIN bypass
        if user.role == UserRole.SUPER_ADMIN:
             logger.info(f"SUPER_ADMIN {user.email} accessing tenant {tenant_id}")
             # On laisse passer
        
        # Standard User Check
        elif str(user.tenant_id) != tenant_id:
            logger.critical(
                f"SECURITY VIOLATION: User {user.email} (Tenant {user.tenant_id}) "
                f"attempted to access Tenant {tenant_id}."
            )
            raise TenantIsolationException("Access to this tenant is forbidden.")
    else:
        # === CAS B : Pas de contexte Tenant (ex: /auth/me) ===
        # La route a été exclue par le middleware.
        # On ne fait PAS de vérification de tenant ici, car l'utilisateur
        # demande juste "Qui suis-je ?".
        pass

    # 4. UPDATE ACTIVITY TRACKING
    now = datetime.utcnow()
    if not user.last_login or (now - user.last_login > timedelta(minutes=5)):
        user.last_login = now
        try:
            db.add(user)
            await db.commit()
            await db.refresh(user)
        except Exception as e:
            logger.error(f"Failed to update last_login for {user.id}: {e}")

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Helper for endpoints requiring verified active users."""
    return current_user


# =============================================================================
# SUPER ADMIN SECURITY
# =============================================================================

async def require_super_admin(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_session)
) -> User:
    # 1. Validate JWT
    payload = verify_cognito_token(token)
    cognito_sub = payload.get("sub")
    
    if not cognito_sub:
        raise AuthenticationFailedException("Invalid token payload")
    
    # 2. Lookup user
    stmt = select(User).where(User.cognito_sub == cognito_sub)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        raise AuthenticationFailedException("User not found")
    
    if not user.is_active:
        raise PermissionDeniedException("Account disabled")
    
    # 3. STRICT ROLE CHECK
    if user.role != UserRole.SUPER_ADMIN:
        client_ip = request.client.host if request.client else "unknown"
        logger.warning(f"🚨 GOD MODE ACCESS DENIED | User: {user.email} | IP: {client_ip}")
        raise PermissionDeniedException("God Mode required.")
    
    return user


def require_role(*allowed_roles: UserRole):
    """
    Factory dépendance pour restriction par rôle.
    
    Usage simple:
        @router.get("/patients", dependencies=[Depends(require_role(UserRole.DOCTOR, UserRole.NURSE))])
    
    Usage avec accès au user:
        @router.post("/prescriptions")
        async def create_prescription(user: User = Depends(require_role(UserRole.DOCTOR))):
    """
    async def role_checker(
        current_user: User = Depends(get_current_user)
    ) -> User:
        if current_user.role not in allowed_roles:
            raise PermissionDeniedException(
                f"Accès refusé. Rôles requis: {[r.value for r in allowed_roles]}"
            )
        return current_user
    return role_checker


class RoleChecker:
    """
    Classe de vérification de rôle pour utilisation comme dépendance.
    
    Usage:
        @router.post("/prescriptions", dependencies=[Depends(RoleChecker([UserRole.DOCTOR]))])
        async def create_prescription(...):
        
        @router.get("/patients", dependencies=[Depends(RoleChecker([UserRole.DOCTOR, UserRole.NURSE, UserRole.RECEPTIONIST]))])
        async def list_patients(...):
    """
    
    def __init__(self, allowed_roles: list[UserRole]):
        self.allowed_roles = allowed_roles
    
    async def __call__(
        self,
        current_user: User = Depends(get_current_user)
    ) -> User:
        # SUPER_ADMIN bypass - a accès à tout
        if current_user.role == UserRole.SUPER_ADMIN:
            return current_user
        
        # TENANT_ADMIN bypass - a accès à tout dans son tenant
        if current_user.role == UserRole.TENANT_ADMIN:
            return current_user
        
        # Vérification du rôle standard
        if current_user.role not in self.allowed_roles:
            logger.warning(
                f"🚫 ACCESS DENIED | User: {current_user.email} | "
                f"Role: {current_user.role} | Required: {[r.value for r in self.allowed_roles]}"
            )
            raise PermissionDeniedException(
                f"Accès refusé. Rôles requis: {[r.value for r in self.allowed_roles]}"
            )
        
        return current_user


# =============================================================================
# SHORTCUTS POUR RÔLES COMMUNS
# =============================================================================

# Accès médical (patient data)
require_medical_staff = RoleChecker([
    UserRole.DOCTOR, 
    UserRole.NURSE
])

# Accès réception (scheduling, basic patient info)
require_front_desk = RoleChecker([
    UserRole.DOCTOR, 
    UserRole.NURSE, 
    UserRole.RECEPTIONIST
])

# Accès facturation
require_billing_access = RoleChecker([
    UserRole.BILLING_AGENT
])

# Accès laboratoire
require_lab_access = RoleChecker([
    UserRole.DOCTOR, 
    UserRole.LAB_TECH
])

# Accès pharmacie
require_pharmacy_access = RoleChecker([
    UserRole.DOCTOR, 
    UserRole.PHARMACIST
])

# Accès radiologie
require_radiology_access = RoleChecker([
    UserRole.DOCTOR, 
    UserRole.RADIOLOGIST
])