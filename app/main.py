"""
HOSPIGLOBAL - Application Entry Point (PostgreSQL)
===================================================
L'Orchestrateur - Point d'assemblage de tous les composants.

Ce fichier est le cœur de l'application. Il:
1. Configure le cycle de vie (startup/shutdown)
2. Monte les middlewares dans le bon ordre
3. Enregistre les routers

Usage:
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from app.core.config import settings
from app.core.database import db_manager
from app.core.middleware import TenantMiddleware
from app.module.admin.router import router as admin_router
from app.module.auth.router import router as auth_router
from app.module.billing.router import router as billing_router
from app.module.support.router import client_router as support_router, admin_router as admin_support_router

# Tenant Operating System Routers
from app.module.tenant.staff.router import router as staff_router
from app.module.tenant.structure.router import router as structure_router
from app.module.tenant.settings.router import router as settings_router
from app.module.user_workspace.router import router as workspace_router

# Tenant Admin Portal (Commercial Brain)
from app.module.tenant_admin.router import router as tenant_admin_router

# Medical Modules (Core)
from app.module.emr.router import router as emr_router
from app.module.clinical.router import router as clinical_router

# Add-on Modules
from app.module.inventory.router import router as inventory_router
from app.module.patient_billing.router import router as patient_billing_router
from app.module.lab.router import router as lab_router
from app.module.radiology.router import router as radiology_router
from app.module.hospital.router import router as hospital_router

# Specialty Modules
from app.module.specialty.router import router as specialty_router

# AI Module
from app.module.ai.router import router as ai_router

# Import models to register them with SQLModel.metadata
from app.module.admin import models as admin_models  # noqa: F401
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
from app.module.support import models as support_models  # noqa: F401

# Configuration du logging
logging.basicConfig(
    level=logging.DEBUG if settings.is_development else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gestion du cycle de vie de l'application.
    
    Startup:
        - Initialisation du moteur SQLAlchemy
        - Création des tables (dev only)
        
    Shutdown:
        - Fermeture propre de la connexion PostgreSQL
    """
    # === STARTUP ===
    logger.info("🚀 Starting HOSPIGLOBAL Backend...")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    
    # Initialize SQLAlchemy engine
    db_manager.init(settings.DATABASE_URL)
    
    # Create tables (in production, use Alembic migrations instead)
    await db_manager.create_tables()
    
    logger.info("✅ Application ready to serve requests")
    
    yield  # L'application tourne ici
    
    # === SHUTDOWN ===
    logger.info("🛑 Shutting down HOSPIGLOBAL Backend...")
    await db_manager.disconnect()
    logger.info("👋 Goodbye!")


# === APPLICATION FASTAPI ===
app = FastAPI(
    title="HOSPIGLOBAL - Multi-Tenant Hospital SaaS",
    description="""
    ## 🏥 Kernel Backend pour Système Hospitalier Multi-Tenant
    
    Ce backend gère l'infrastructure de base pour un SaaS destiné 
    aux institutions médicales.
    
    ### Fonctionnalités du Noyau
    
    - **Tenant Resolution**: Résolution automatique de l'institution via le hostname
    - **Admin API**: Gestion des tenants (création, configuration, désactivation)
    
    ### Architecture
    
    - **Modular Monolith**: Noyau immutable + Modules métier
    - **Multi-Tenant**: Base de données partagée avec isolation stricte
    - **Async First**: PostgreSQL avec SQLAlchemy async
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


# === MIDDLEWARE STACK ===
# Note: Middleware is added in reverse order of execution (LIFO).
# The LAST middleware added is the FIRST to handle the request (Outer Layer).

# 1. TenantMiddleware (Inner Layer - processed second)
app.add_middleware(TenantMiddleware)

# 2. CORS Middleware (Outer Layer - processed first)
# Must be outer to handle CORS headers even if usage errors occur in inner layers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:4173",
    ], # Specific origins required for allow_credentials=True
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# === ROUTERS ===
# Core SaaS Routers
app.include_router(admin_router)
app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(admin_support_router)
app.include_router(support_router)

# Tenant Operating System Routers
app.include_router(staff_router)
app.include_router(structure_router)
app.include_router(settings_router)
app.include_router(workspace_router)

# Tenant Admin Portal (Commercial Brain)
app.include_router(tenant_admin_router)

# Medical & Clinical Modules (Core)
app.include_router(emr_router)
app.include_router(clinical_router)

# Add-on Modules
app.include_router(inventory_router)
app.include_router(patient_billing_router)
app.include_router(lab_router)
app.include_router(radiology_router)
app.include_router(hospital_router)

# Specialty Modules
app.include_router(specialty_router)

# AI Module
app.include_router(ai_router)


# === ENDPOINTS DE BASE ===

@app.get(
    "/",
    summary="Root endpoint",
    description="Returns basic API information",
    tags=["System"]
)
async def root():
    """Root endpoint - returns API info."""
    return {
        "service": "HOSPIGLOBAL Backend",
        "version": "1.0.0",
        "database": "PostgreSQL",
        "documentation": "/docs",
        "status": "operational"
    }


@app.get(
    "/health",
    summary="Health check",
    description="Endpoint for load balancer health checks",
    tags=["System"]
)
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT
    }


@app.get(
    "/debug",
    summary="Debug tenant resolution",
    description="Development endpoint to verify tenant middleware is working",
    tags=["System"]
)
async def debug_tenant(request: Request):
    """Debug endpoint pour vérifier le fonctionnement du middleware."""
    tenant = getattr(request.state, "tenant", None)
    
    return {
        "connected_tenant": tenant,
        "host": request.headers.get("host"),
        "path": str(request.url.path),
    }


# === ERROR HANDLERS ===
from app.core.exceptions import (
    AppException, 
    app_exception_handler, 
    validation_exception_handler, 
    http_exception_handler, 
    global_exception_handler
)
from fastapi.exceptions import RequestValidationError

app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, global_exception_handler)

