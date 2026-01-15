from typing import Any, Generic, TypeVar, Optional, Dict
from pydantic import BaseModel, Field
from fastapi.responses import JSONResponse
from fastapi import status

T = TypeVar("T")

class ResponseMeta(BaseModel):
    """Metadata for pagination or other context."""
    page: Optional[int] = None
    limit: Optional[int] = None
    total: Optional[int] = None
    context: Optional[Dict[str, Any]] = None

class StandardResponse(BaseModel, Generic[T]):
    """
    Standardized API Response wrapper.
    Follows JSend-like format but typed.
    """
    status: str = "success"
    message: Optional[str] = None
    data: Optional[T] = None
    meta: Optional[ResponseMeta] = None

    @classmethod
    def success(
        cls, 
        data: T, 
        message: str = "Operation successful",
        meta: Optional[ResponseMeta] = None,
        status_code: int = status.HTTP_200_OK
    ) -> JSONResponse:
        """Helper to return a success JSONResponse."""
        content = cls(
            status="success",
            message=message,
            data=data,
            meta=meta
        ).model_dump(mode="json", exclude_none=True)
        return JSONResponse(content=content, status_code=status_code)

    @classmethod
    def created(
        cls, 
        data: T, 
        message: str = "Resource created",
        meta: Optional[ResponseMeta] = None
    ) -> JSONResponse:
        """Helper for 201 Created."""
        return cls.success(data, message, meta, status_code=status.HTTP_201_CREATED)

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None

class ErrorResponse(BaseModel):
    """
    Standardized Error Response.
    """
    status: str = "error"
    error: ErrorDetail

    @classmethod
    def json(
        cls,
        code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        status_code: int = status.HTTP_400_BAD_REQUEST
    ) -> JSONResponse:
        content = cls(
            status="error",
            error=ErrorDetail(code=code, message=message, details=details)
        ).model_dump(mode="json")
        return JSONResponse(content=content, status_code=status_code)
