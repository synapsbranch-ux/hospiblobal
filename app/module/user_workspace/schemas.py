"""
HOSPIGLOBAL - User Workspace Schemas
====================================
Pydantic schemas for user profile, dashboard, and global search.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum


# =============================================================================
# PROFILE SCHEMAS
# =============================================================================

class ProfileResponse(BaseModel):
    """User profile response."""
    id: str
    email: str
    first_name: str
    last_name: str
    role: str
    avatar_url: Optional[str] = None
    signature_url: Optional[str] = None
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    preferences: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    last_login: Optional[datetime] = None


class ProfileUpdate(BaseModel):
    """Profile update schema."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    preferences: Optional[Dict[str, Any]] = None


class UploadResponse(BaseModel):
    """Response for file uploads."""
    url: str
    message: str


# =============================================================================
# PREFERENCES SCHEMAS
# =============================================================================

class NotificationPreferences(BaseModel):
    """Notification preference settings."""
    email_enabled: bool = True
    sms_enabled: bool = False
    push_enabled: bool = True
    digest_frequency: Literal["realtime", "daily", "weekly"] = "realtime"


class UserPreferences(BaseModel):
    """Full user preferences."""
    theme: Literal["light", "dark", "system"] = "system"
    language: str = "fr"
    notifications: NotificationPreferences = Field(default_factory=NotificationPreferences)


# =============================================================================
# SEARCH SCHEMAS
# =============================================================================

class SearchResultType(str, Enum):
    """Types of searchable entities."""
    USER = "user"
    PATIENT = "patient"
    DEPARTMENT = "department"
    LOCATION = "location"
    DOCUMENT = "document"


class SearchResult(BaseModel):
    """Single search result."""
    type: SearchResultType
    id: str
    title: str
    subtitle: Optional[str] = None
    url: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    """Search results response."""
    query: str
    results: List[SearchResult]
    total: int


# =============================================================================
# DASHBOARD SCHEMAS
# =============================================================================

class WidgetType(str, Enum):
    """Types of dashboard widgets."""
    APPOINTMENTS = "appointments"
    TASKS = "tasks"
    ANNOUNCEMENTS = "announcements"
    QUICK_ACTIONS = "quick_actions"
    STATS = "stats"
    RECENT_PATIENTS = "recent_patients"


class DashboardWidget(BaseModel):
    """Dashboard widget configuration."""
    id: str
    type: WidgetType
    title: str
    position: int
    visible: bool = True
    config: Dict[str, Any] = Field(default_factory=dict)


class DashboardConfig(BaseModel):
    """Dashboard configuration."""
    widgets: List[DashboardWidget]


class RecentItem(BaseModel):
    """Recently accessed item."""
    type: str
    id: str
    title: str
    accessed_at: datetime
