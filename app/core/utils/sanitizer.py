"""
HOSPIGLOBAL - HTML Sanitizer (Anti-XSS)
========================================
Sanitize rich text input (Doctor notes with bold/italic) to prevent XSS attacks.

Uses: bleach library for safe HTML sanitization.

Usage:
    from app.core.sanitizer import sanitize_html, sanitize_text
    
    # Allow basic formatting
    safe_html = sanitize_html(user_input)
    
    # Strip ALL HTML
    plain_text = sanitize_text(user_input)
"""

import logging
from typing import List, Optional

import bleach

logger = logging.getLogger(__name__)


# =============================================================================
# ALLOWED TAGS & ATTRIBUTES (Medical Notes)
# =============================================================================

# Basic formatting allowed in medical notes
ALLOWED_TAGS: List[str] = [
    'p', 'br', 'span',
    'strong', 'b', 'em', 'i', 'u',
    'ul', 'ol', 'li',
    'h1', 'h2', 'h3', 'h4',
    'blockquote',
    'table', 'thead', 'tbody', 'tr', 'th', 'td',
]

ALLOWED_ATTRIBUTES: dict = {
    '*': ['class'],  # Allow CSS classes for styling
    'a': ['href', 'title'],  # If links are ever needed
    'td': ['colspan', 'rowspan'],
    'th': ['colspan', 'rowspan'],
}

# Dangerous patterns to always strip
STRIP_TAGS: List[str] = [
    'script', 'style', 'iframe', 'object', 'embed',
    'form', 'input', 'button', 'textarea',
    'meta', 'link', 'base',
]


# =============================================================================
# SANITIZATION FUNCTIONS
# =============================================================================

def sanitize_html(
    html: str,
    allowed_tags: Optional[List[str]] = None,
    allowed_attrs: Optional[dict] = None,
    strip: bool = True
) -> str:
    """
    Sanitize HTML content, keeping allowed formatting tags.
    
    Args:
        html: Raw HTML input from user
        allowed_tags: Override default allowed tags
        allowed_attrs: Override default allowed attributes
        strip: If True, remove disallowed tags; if False, escape them
        
    Returns:
        Sanitized HTML string safe for rendering
    """
    if not html:
        return ""
    
    tags = allowed_tags or ALLOWED_TAGS
    attrs = allowed_attrs or ALLOWED_ATTRIBUTES
    
    # Clean the HTML
    clean = bleach.clean(
        html,
        tags=tags,
        attributes=attrs,
        strip=strip,
        strip_comments=True
    )
    
    return clean


def sanitize_text(text: str) -> str:
    """
    Strip ALL HTML tags, returning plain text only.
    Use for fields that should never contain HTML.
    
    Args:
        text: Input possibly containing HTML
        
    Returns:
        Plain text with all HTML removed
    """
    if not text:
        return ""
    
    # Strip all tags
    return bleach.clean(text, tags=[], strip=True)


def sanitize_for_search(text: str) -> str:
    """
    Prepare text for full-text search indexing.
    Strips HTML and normalizes whitespace.
    
    Args:
        text: Raw text or HTML
        
    Returns:
        Clean, normalized text
    """
    if not text:
        return ""
    
    # Remove HTML
    plain = sanitize_text(text)
    
    # Normalize whitespace
    return ' '.join(plain.split())


def is_dangerous(html: str) -> bool:
    """
    Check if HTML contains potentially dangerous content.
    Use for logging/alerting.
    
    Args:
        html: Input to check
        
    Returns:
        True if suspicious content detected
    """
    if not html:
        return False
    
    html_lower = html.lower()
    
    dangerous_patterns = [
        '<script', 'javascript:', 'onerror=', 'onload=',
        'onclick=', 'onmouseover=', 'onfocus=',
        'data:', 'vbscript:', '<iframe', '<object',
        'expression(', 'eval(', 'document.cookie',
    ]
    
    for pattern in dangerous_patterns:
        if pattern in html_lower:
            logger.warning(f"⚠️ Dangerous pattern detected: {pattern}")
            return True
    
    return False
