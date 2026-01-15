"""
HOSPIGLOBAL - Core Utilities Package
=====================================
All cross-cutting utilities for the SaaS platform.
"""

# Security & Compliance
from app.core.utils.audit import AuditLog, AuditAction, log_action, get_request_context
from app.core.utils.crypto import encrypt_field, decrypt_field, generate_encryption_key
from app.core.utils.sanitizer import sanitize_html, sanitize_text, is_dangerous
from app.core.utils.limiter import rate_limit, init_rate_limiter, check_rate_limit

# Infrastructure
from app.core.utils.cache import cache_get, cache_set, cache_delete, cached, tenant_key
from app.core.utils.worker import enqueue_task, WorkerSettings

# Data I/O
from app.core.utils.storage import StorageService
from app.core.utils.pdf import PDFGenerator

# Communication
from app.core.utils.notifications import NotificationHub, send_email, send_sms

# Business Primitives
from app.core.utils.primitives import (
    to_utc, to_local, format_datetime,
    Money, format_money, parse_money,
    next_sequence, reset_sequence
)

# External Integrations
from app.core.utils.external import ai_complete, ai_medical_scribe, send_webhook

__all__ = [
    # Audit
    "AuditLog", "AuditAction", "log_action", "get_request_context",
    # Crypto
    "encrypt_field", "decrypt_field", "generate_encryption_key",
    # Sanitizer
    "sanitize_html", "sanitize_text", "is_dangerous",
    # Limiter
    "rate_limit", "init_rate_limiter", "check_rate_limit",
    # Cache
    "cache_get", "cache_set", "cache_delete", "cached", "tenant_key",
    # Worker
    "enqueue_task", "WorkerSettings",
    # Storage
    "StorageService",
    # PDF
    "PDFGenerator",
    # Notifications
    "NotificationHub", "send_email", "send_sms",
    # Primitives
    "to_utc", "to_local", "format_datetime",
    "Money", "format_money", "parse_money",
    "next_sequence", "reset_sequence",
    # External
    "ai_complete", "ai_medical_scribe", "send_webhook",
]
