"""
HOSPIGLOBAL - Tenant Resolution Middleware (PostgreSQL)
========================================================
LE GATEKEEPER - Le composant le plus critique du système multi-tenant.
"""

from fastapi import Request, status, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Optional, Set
import logging

from app.core.database import db_manager
from app.module.admin import service as tenant_service

logger = logging.getLogger(__name__)


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware de résolution de tenant par hostname.
    """
    
    # Routes exclues de la résolution de tenant
    EXCLUDED_PREFIXES: Set[str] = {
        "/admin",       # Backoffice SaaS (super-admin)
        "/auth",        # Authentication (login, register, me)
        "/docs",        # Swagger UI
        "/redoc",       # ReDoc documentation
        "/openapi.json",# OpenAPI schema
        "/health",      # Health check endpoint
    }
    
    async def dispatch(self, request: Request, call_next):
        """
        Point d'interception principal.
        """
        # === FIX CORS CRITIQUE : Laisser passer les requêtes OPTIONS ===
        if request.method == "OPTIONS":
            return await call_next(request)

        # === ÉTAPE 1: Extraction de l'identifiant (ID ou Host) ===
        # Priorité 1: Header explicite (pour API/Dev/Tests)
        tenant_id_header = request.headers.get("X-Tenant-ID")
        
        # Priorité 2: Hostname
        host_header = request.headers.get("host", "")
        host = host_header.split(":")[0].lower().strip()
        
        # === ÉTAPE 2: Vérification des exclusions ===
        if self._is_excluded_route(request.url.path):
            request.state.tenant = None
            return await call_next(request)
        
        # === ÉTAPE 3: Résolution du tenant ===
        tenant = None
        try:
            async with db_manager.get_session() as db:
                if tenant_id_header:
                    # Résolution par ID direct (UUID)
                    from app.module.admin.models import Tenant
                    try:
                        # Validation format UUID
                        import uuid
                        uuid_obj = uuid.UUID(tenant_id_header)
                        tenant = await db.get(Tenant, uuid_obj)
                    except ValueError:
                         logger.warning(f"Invalid X-Tenant-ID format: {tenant_id_header}")
                
                if not tenant:
                    # Fallback sur Host
                    tenant = await tenant_service.get_tenant_by_host(db, host)
                    
        except Exception as e:
            logger.critical(f"CRITICAL: Tenant resolution crashed: {e}", exc_info=True)
            from app.core.exceptions import AppException
            from fastapi import status
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal Server Error (Tenant Resolution)"
            )
        
        # === ÉTAPE 4: Décision ===
        if tenant is None:
            # Si on a fourni un ID invalide, c'est une 404 claire
            # Si c'était par host, c'est aussi une 404
            logger.warning(
                f"Tenant resolution failed. Header='{tenant_id_header}', Host='{host}' "
                f"on path '{request.url.path}'"
            )
            from app.core.exceptions import ResourceNotFoundException
            # On raise une simple 404 pour ne pas exposer trop d'infos
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found"
            )
        
        if not tenant.is_active:
             raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Institution account is suspended."
            )

        # SUCCÈS: Injecter le tenant dans request.state
        # On passe un dict ou l'objet ? L'objet est attaché à la session DB qui va fermer.
        # Il vaut mieux passer un dictionnaire léger ou s'assurer que l'objet est détaché.
        # Ici on passait l'objet. Attention au Lazy Loading hors session.
        request.state.tenant = {
            "id": str(tenant.id),
            "name": tenant.name,
            "plan_id": tenant.plan_id,
            "config": tenant.config_overrides
        }
        
        return await call_next(request)
    
    def _is_excluded_route(self, path: str) -> bool:
        if path == "/": return True
        return any(path == prefix or path.startswith(f"{prefix}/") for prefix in self.EXCLUDED_PREFIXES)


def get_current_tenant(request: Request) -> Optional[dict]:
    """Helper pour récupérer le tenant courant depuis la requête."""
    return getattr(request.state, "tenant", None)


def require_tenant(request: Request) -> dict:
    """Helper qui EXIGE un tenant (pour les routes protégées)."""
    from app.core.exceptions import TenantIsolationException
    
    tenant = get_current_tenant(request)
    
    if tenant is None:
        raise TenantIsolationException("No tenant context. This endpoint requires a valid institution.")
    
    return tenant