"""
HOSPIGLOBAL - Business Primitives (Transverse Utilities)
=========================================================
Common utilities used across all modules.

Includes:
- Timezone Manager: UTC conversion + tenant-local display
- Money Handler: Precise decimal arithmetic for billing
- Sequence Generator: Human-readable IDs (INV-2025-0001)

Usage:
    from app.core.primitives import (
        to_utc, to_local, format_money, next_sequence
    )
"""

import logging
from datetime import datetime, timezone as tz
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Dict
from zoneinfo import ZoneInfo

import redis.asyncio as redis

from app.core.config import settings

logger = logging.getLogger(__name__)


# =============================================================================
# TIMEZONE MANAGER
# =============================================================================

# Common medical facility timezones
TIMEZONE_MAP = {
    "HT": "America/Port-au-Prince",  # Haiti
    "US": "America/New_York",
    "FR": "Europe/Paris",
    "DR": "America/Santo_Domingo",
    "CO": "America/Bogota",
}


def to_utc(dt: datetime, source_tz: str = "UTC") -> datetime:
    """
    Convert a datetime to UTC.
    
    Args:
        dt: The datetime to convert (naive or aware)
        source_tz: Source timezone if dt is naive
        
    Returns:
        UTC datetime (timezone-aware)
    """
    if dt is None:
        return None
    
    if dt.tzinfo is None:
        # Naive datetime - assume it's in source_tz
        local_tz = ZoneInfo(source_tz)
        dt = dt.replace(tzinfo=local_tz)
    
    return dt.astimezone(tz.utc)


def to_local(dt: datetime, target_tz: str) -> datetime:
    """
    Convert a UTC datetime to local timezone.
    
    Args:
        dt: The UTC datetime
        target_tz: Target timezone (e.g., "America/Port-au-Prince")
        
    Returns:
        Local datetime
    """
    if dt is None:
        return None
    
    # Ensure UTC
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz.utc)
    
    local_tz = ZoneInfo(target_tz)
    return dt.astimezone(local_tz)


def format_datetime(dt: datetime, target_tz: str = "UTC", format_str: str = "%Y-%m-%d %H:%M") -> str:
    """
    Format datetime for display in target timezone.
    
    Args:
        dt: The datetime (UTC or aware)
        target_tz: Display timezone
        format_str: strftime format
        
    Returns:
        Formatted string
    """
    if dt is None:
        return ""
    
    local_dt = to_local(dt, target_tz)
    return local_dt.strftime(format_str)


def get_tenant_timezone(tenant: Dict) -> str:
    """Get timezone from tenant configuration."""
    config = tenant.get("config_overrides", {})
    return config.get("timezone", "UTC")


# =============================================================================
# MONEY HANDLER
# =============================================================================

# Supported currencies with decimal places and symbols
CURRENCIES = {
    "USD": {"symbol": "$", "decimals": 2, "name": "US Dollar"},
    "HTG": {"symbol": "G", "decimals": 2, "name": "Haitian Gourde"},
    "EUR": {"symbol": "€", "decimals": 2, "name": "Euro"},
    "XOF": {"symbol": "CFA", "decimals": 0, "name": "West African CFA"},
}


class Money:
    """
    Immutable money representation.
    Uses Decimal for precise arithmetic - NEVER use float for money!
    """
    
    def __init__(self, amount: Decimal | str | int, currency: str = "USD"):
        """
        Create Money instance.
        
        Args:
            amount: Amount as Decimal, string, or integer (cents)
            currency: Currency code
        """
        if isinstance(amount, int):
            # Assume cents
            decimals = CURRENCIES.get(currency, {}).get("decimals", 2)
            self.amount = Decimal(amount) / Decimal(10 ** decimals)
        else:
            self.amount = Decimal(str(amount))
        
        self.currency = currency.upper()
        
        if self.currency not in CURRENCIES:
            logger.warning(f"Unknown currency: {self.currency}")
    
    def __repr__(self) -> str:
        return f"Money({self.amount}, '{self.currency}')"
    
    def __str__(self) -> str:
        return self.format()
    
    def __add__(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError(f"Cannot add {self.currency} and {other.currency}")
        return Money(self.amount + other.amount, self.currency)
    
    def __sub__(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError(f"Cannot subtract {self.currency} and {other.currency}")
        return Money(self.amount - other.amount, self.currency)
    
    def __mul__(self, factor: Decimal | int | float) -> "Money":
        return Money(self.amount * Decimal(str(factor)), self.currency)
    
    def __eq__(self, other: "Money") -> bool:
        return self.currency == other.currency and self.amount == other.amount
    
    def to_cents(self) -> int:
        """Convert to integer cents (for storage/APIs)."""
        decimals = CURRENCIES.get(self.currency, {}).get("decimals", 2)
        return int((self.amount * (10 ** decimals)).quantize(Decimal("1"), ROUND_HALF_UP))
    
    def format(self, with_symbol: bool = True, with_code: bool = False) -> str:
        """
        Format for display.
        
        Args:
            with_symbol: Include currency symbol
            with_code: Include currency code
            
        Returns:
            Formatted string (e.g., "$1,234.56" or "1,234.56 USD")
        """
        currency_info = CURRENCIES.get(self.currency, {"symbol": "", "decimals": 2})
        decimals = currency_info["decimals"]
        symbol = currency_info["symbol"]
        
        # Round to currency's decimal places
        quantizer = Decimal(10) ** -decimals
        rounded = self.amount.quantize(quantizer, ROUND_HALF_UP)
        
        # Format with thousand separators
        formatted = f"{rounded:,.{decimals}f}"
        
        if with_symbol:
            formatted = f"{symbol}{formatted}"
        
        if with_code:
            formatted = f"{formatted} {self.currency}"
        
        return formatted


def format_money(amount: Decimal | int | str, currency: str = "USD") -> str:
    """Quick format function."""
    return Money(amount, currency).format()


def parse_money(value: str, default_currency: str = "USD") -> Money:
    """Parse money from string (e.g., "$1,234.56" or "1234.56 USD")."""
    # Remove common separators and symbols
    cleaned = value.replace(",", "").replace("$", "").replace("€", "").replace("G", "").strip()
    
    # Check for currency code at end
    parts = cleaned.split()
    if len(parts) == 2 and parts[1].upper() in CURRENCIES:
        return Money(parts[0], parts[1].upper())
    
    return Money(cleaned, default_currency)


# =============================================================================
# SEQUENCE GENERATOR
# =============================================================================

_redis_client: Optional[redis.Redis] = None


async def _get_redis() -> redis.Redis:
    """Get Redis client for sequences."""
    global _redis_client
    if _redis_client is None:
        redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379')
        _redis_client = redis.from_url(redis_url)
    return _redis_client


async def next_sequence(
    tenant_id: str,
    sequence_type: str,
    prefix: Optional[str] = None,
    year: Optional[int] = None,
    padding: int = 4
) -> str:
    """
    Generate next sequential ID for a tenant.
    
    Format: {PREFIX}-{YEAR}-{PADDED_NUMBER}
    Example: INV-2025-0001, PAT-00452
    
    Args:
        tenant_id: Tenant UUID
        sequence_type: Sequence name (e.g., "invoice", "patient")
        prefix: ID prefix (default: first 3 chars of type uppercase)
        year: Year for annual reset (None = no year component)
        padding: Zero-padding width
        
    Returns:
        Generated ID string
    """
    # Build Redis key
    year_str = str(year) if year else str(datetime.now().year)
    key = f"seq:{tenant_id}:{sequence_type}:{year_str}"
    
    try:
        r = await _get_redis()
        value = await r.incr(key)
        
        # Build ID
        pref = prefix or sequence_type[:3].upper()
        number = str(value).zfill(padding)
        
        if year:
            return f"{pref}-{year_str}-{number}"
        else:
            return f"{pref}-{number}"
            
    except Exception as e:
        logger.error(f"Sequence generation failed: {e}")
        # Fallback to timestamp-based
        import time
        ts = int(time.time() * 1000) % 1000000
        pref = prefix or sequence_type[:3].upper()
        return f"{pref}-{ts}"


async def reset_sequence(tenant_id: str, sequence_type: str, year: Optional[int] = None):
    """Reset a sequence to zero."""
    year_str = str(year) if year else str(datetime.now().year)
    key = f"seq:{tenant_id}:{sequence_type}:{year_str}"
    
    try:
        r = await _get_redis()
        await r.delete(key)
        logger.info(f"Reset sequence: {key}")
    except Exception as e:
        logger.error(f"Sequence reset failed: {e}")


async def get_current_sequence(tenant_id: str, sequence_type: str, year: Optional[int] = None) -> int:
    """Get current sequence value without incrementing."""
    year_str = str(year) if year else str(datetime.now().year)
    key = f"seq:{tenant_id}:{sequence_type}:{year_str}"
    
    try:
        r = await _get_redis()
        value = await r.get(key)
        return int(value) if value else 0
    except Exception as e:
        logger.error(f"Get sequence failed: {e}")
        return 0
