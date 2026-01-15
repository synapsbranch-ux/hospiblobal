"""
HOSPIGLOBAL - Cache Manager
============================
Redis-based caching for frequently accessed data (Tenant config, Plans, Permissions).

Reduces latency from 50ms to 5ms for hot data.
Keys are namespaced per tenant: tenant:{id}:{key}

Usage:
    from app.core.cache import cache_get, cache_set, cached
    
    # Manual
    data = await cache_get("tenant:123:config")
    await cache_set("tenant:123:config", data, ttl=300)
    
    # Decorator
    @cached(key="plans:all", ttl=600)
    async def get_all_plans():
        ...
"""

import json
import logging
from typing import Optional, Any, Callable, TypeVar
from functools import wraps

import redis.asyncio as redis

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar('T')


# =============================================================================
# REDIS CONNECTION
# =============================================================================

_cache_client: Optional[redis.Redis] = None


async def get_cache() -> redis.Redis:
    """Get or create Redis cache connection."""
    global _cache_client
    
    if _cache_client is None:
        redis_url = getattr(settings, 'REDIS_URL', None) or "redis://localhost:6379/1"
        _cache_client = redis.from_url(redis_url, encoding="utf-8", decode_responses=True)
        logger.info(f"✅ Cache connected: {redis_url}")
    
    return _cache_client


async def close_cache():
    """Close cache connection."""
    global _cache_client
    if _cache_client:
        await _cache_client.close()
        _cache_client = None
        logger.info("Cache connection closed")


# =============================================================================
# CORE CACHE OPERATIONS
# =============================================================================

async def cache_get(key: str) -> Optional[Any]:
    """
    Get value from cache.
    
    Args:
        key: Cache key
        
    Returns:
        Cached value (deserialized from JSON) or None
    """
    try:
        r = await get_cache()
        value = await r.get(key)
        
        if value:
            return json.loads(value)
        return None
        
    except Exception as e:
        logger.error(f"Cache GET error for {key}: {e}")
        return None


async def cache_set(key: str, value: Any, ttl: int = 300) -> bool:
    """
    Set value in cache.
    
    Args:
        key: Cache key
        value: Value to cache (must be JSON serializable)
        ttl: Time-to-live in seconds (default: 5 minutes)
        
    Returns:
        True if successful
    """
    try:
        r = await get_cache()
        serialized = json.dumps(value, default=str)
        await r.setex(key, ttl, serialized)
        return True
        
    except Exception as e:
        logger.error(f"Cache SET error for {key}: {e}")
        return False


async def cache_delete(key: str) -> bool:
    """Delete a cache key."""
    try:
        r = await get_cache()
        await r.delete(key)
        return True
    except Exception as e:
        logger.error(f"Cache DELETE error for {key}: {e}")
        return False


async def cache_delete_pattern(pattern: str) -> int:
    """
    Delete all keys matching pattern.
    
    Args:
        pattern: Redis pattern (e.g., "tenant:123:*")
        
    Returns:
        Number of keys deleted
    """
    try:
        r = await get_cache()
        keys = await r.keys(pattern)
        if keys:
            return await r.delete(*keys)
        return 0
    except Exception as e:
        logger.error(f"Cache DELETE PATTERN error for {pattern}: {e}")
        return 0


# =============================================================================
# TENANT-SCOPED HELPERS
# =============================================================================

def tenant_key(tenant_id: str, key: str) -> str:
    """Generate tenant-scoped cache key."""
    return f"tenant:{tenant_id}:{key}"


async def get_tenant_config(tenant_id: str) -> Optional[dict]:
    """Get cached tenant configuration."""
    return await cache_get(tenant_key(tenant_id, "config"))


async def set_tenant_config(tenant_id: str, config: dict, ttl: int = 600):
    """Cache tenant configuration."""
    await cache_set(tenant_key(tenant_id, "config"), config, ttl)


async def invalidate_tenant_cache(tenant_id: str):
    """Clear all cached data for a tenant."""
    pattern = f"tenant:{tenant_id}:*"
    deleted = await cache_delete_pattern(pattern)
    logger.info(f"Invalidated {deleted} cache keys for tenant {tenant_id}")


# =============================================================================
# CACHE DECORATOR
# =============================================================================

def cached(key: str, ttl: int = 300):
    """
    Decorator to cache function results.
    
    Args:
        key: Cache key (can include {arg_name} placeholders)
        ttl: Cache TTL in seconds
        
    Example:
        @cached(key="plan:{plan_id}", ttl=600)
        async def get_plan(plan_id: str):
            ...
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            # Build cache key from arguments
            cache_key = key.format(**kwargs) if kwargs else key
            
            # Try cache first
            cached_value = await cache_get(cache_key)
            if cached_value is not None:
                logger.debug(f"Cache HIT: {cache_key}")
                return cached_value
            
            # Cache miss - execute function
            logger.debug(f"Cache MISS: {cache_key}")
            result = await func(*args, **kwargs)
            
            # Store in cache
            if result is not None:
                await cache_set(cache_key, result, ttl)
            
            return result
        
        return wrapper
    return decorator
