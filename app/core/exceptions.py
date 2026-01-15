from typing import Any, Dict, Optional
from fastapi import Request, status, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.core.response import ErrorResponse
import logging

logger = logging.getLogger(__name__)

# =============================================================================
# BASE EXCEPTIONS
# =============================================================================

class AppException(Exception):
    """Base class for all application logic errors."""
    def __init__(
        self, 
        code: str, 
        message: str, 
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Optional[Dict[str, Any]] = None
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)

# =============================================================================
# SPECIFIC EXCEPTIONS
# =============================================================================

class ResourceNotFoundException(AppException):
    def __init__(self, resource: str, id: Any = None):
        msg = f"{resource} not found"
        if id:
            msg += f" with ID {id}"
        super().__init__(
            code="RESOURCE_NOT_FOUND",
            message=msg,
            status_code=status.HTTP_404_NOT_FOUND
        )

class PermissionDeniedException(AppException):
    def __init__(self, message: str = "Permission denied"):
        super().__init__(
            code="PERMISSION_DENIED",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN
        )

class AuthenticationFailedException(AppException):
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(
            code="AUTHENTICATION_FAILED",
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED
        )

class ValidationException(AppException):
    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details
        )

class TenantIsolationException(AppException):
    """Critical security exception for cross-tenant leakage attempts."""
    def __init__(self, message: str = "Tenant isolation violation"):
        super().__init__(
            code="TENANT_VIOLATION",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN
        )

class QuotaExceededException(AppException):
    def __init__(self, quota: str, limit: int):
        super().__init__(
            code="QUOTA_EXCEEDED",
            message=f"Quota exceeded for {quota}. Limit is {limit}.",
            status_code=status.HTTP_402_PAYMENT_REQUIRED # Or 400/403
        )

# =============================================================================
# HANDLERS
# =============================================================================

async def app_exception_handler(request: Request, exc: AppException):
    """Handle our custom exceptions."""
    return ErrorResponse.json(
        code=exc.code,
        message=exc.message,
        details=exc.details,
        status_code=exc.status_code
    )

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors."""
    return ErrorResponse.json(
        code="VALIDATION_ERROR",
        message="Invalid request data",
        details={"errors": exc.errors()},
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY
    )

async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle standard FastAPI/Starlette HTTP exceptions."""
    return ErrorResponse.json(
        code=f"HTTP_{exc.status_code}",
        message=str(exc.detail),
        status_code=exc.status_code
    )

async def global_exception_handler(request: Request, exc: Exception):
    """Handle everything else (500)."""
    logger.exception(f"Unhandled exception: {exc}")
    return ErrorResponse.json(
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred. Please contact support.",
        details={"error": str(exc)} if request.app.debug else None,
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
    )
