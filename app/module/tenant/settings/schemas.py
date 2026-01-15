"""
HOSPIGLOBAL - Tenant Settings Schemas
=====================================
Pydantic schemas for tenant configuration and branding.
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime


# =============================================================================
# BUSINESS HOURS
# =============================================================================

class DayHours(BaseModel):
    """Hours for a single day."""
    open: str = Field("08:00", description="Opening time (HH:MM)")
    close: str = Field("18:00", description="Closing time (HH:MM)")
    closed: bool = Field(False, description="Is closed on this day")


class BusinessHours(BaseModel):
    """Weekly business hours."""
    monday: DayHours = Field(default_factory=DayHours)
    tuesday: DayHours = Field(default_factory=DayHours)
    wednesday: DayHours = Field(default_factory=DayHours)
    thursday: DayHours = Field(default_factory=DayHours)
    friday: DayHours = Field(default_factory=DayHours)
    saturday: DayHours = Field(default_factory=lambda: DayHours(open="08:00", close="12:00"))
    sunday: DayHours = Field(default_factory=lambda: DayHours(closed=True))


# =============================================================================
# CONFIG SCHEMAS
# =============================================================================

class TenantConfigUpdate(BaseModel):
    """Schema for updating tenant configuration."""
    # Branding
    logo_url: Optional[str] = Field(None, description="URL to hospital logo (S3)")
    
    # Regional
    timezone: Optional[str] = Field(None, description="Timezone (e.g., 'America/Port-au-Prince')")
    currency: Optional[str] = Field(None, max_length=3, description="Currency code (e.g., 'HTG', 'USD')")
    date_format: Optional[str] = Field(None, description="Date format (e.g., 'DD/MM/YYYY')")
    
    # Legal
    legal_header: Optional[str] = Field(None, description="Header text for PDF documents")
    legal_footer: Optional[str] = Field(None, description="Footer text for PDF documents")
    
    # Contact
    phone: Optional[str] = Field(None, max_length=20)
    address: Optional[str] = Field(None)
    email: Optional[str] = Field(None)
    website: Optional[str] = Field(None)
    
    # Operations
    business_hours: Optional[BusinessHours] = Field(None, description="Weekly schedule")


class TenantConfigResponse(BaseModel):
    """Response with current tenant configuration."""
    tenant_id: str
    tenant_name: str
    
    # Branding
    logo_url: Optional[str] = None
    
    # Regional
    timezone: str = "UTC"
    currency: str = "USD"
    date_format: str = "YYYY-MM-DD"
    
    # Legal
    legal_header: Optional[str] = None
    legal_footer: Optional[str] = None
    
    # Contact
    phone: Optional[str] = None
    address: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    
    # Operations
    business_hours: Optional[BusinessHours] = None
    
    # Meta
    updated_at: Optional[datetime] = None


class LogoUploadResponse(BaseModel):
    """Response after logo upload."""
    logo_url: str
    message: str
