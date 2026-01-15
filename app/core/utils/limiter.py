"""
HOSPIGLOBAL - Rate Limiter (The Guardian)
==========================================
Protect APIs from abuse (DDoS, buggy scripts).
Limits requests per tenant/user using Token Bucket algorithm via Redis.

Uses: fastapi-limiter + redis

Setup:
    In main.py lifespan:
        await init_rate_limiter()
    
Usage:
    from app.core.limiter import rate_limit
    
    @router.get("/resource")
    @rate_limit(times=100, seconds=60)  # 100 req/min
    async def get_resource():
        ...
"""

import logging
from typing import Optional, Callable
from functools import wraps

import redis.asyncio as redis
from fastapi import Request, HTTPException, status
from fastapi_limiter import FastAPILimiter
from fastapi_limiter.depends import RateLimiter

from app.core.config import settings

logger = logging.getLogger(__name__)


# =============================================================================
# REDIS CONNECTION
# =============================================================================

_redis_client: Optional[redis.Redis] = None


async def get_redis() -> redis.Redis:
    """Get or create Redis connection."""
    global _redis_client
    
    if _redis_client is None:
        redis_url = getattr(settings, 'REDIS_URL', None) or "redis://localhost:6379"
        _redis_client = redis.from_url(redis_url, encoding="utf-8", decode_responses=True)
        logger.info(f"✅ Redis connected: {redis_url}")
    
    return _redis_client


async def close_redis():
    """Close Redis connection."""
    global _redis_client
    if _redis_client:
        await _redis_client.close()
        _redis_client = None
        logger.info("Redis connection closed")


# =============================================================================
# RATE LIMITER INITIALIZATION
# =============================================================================

async def init_rate_limiter():
    """
    Initialize FastAPI-Limiter with Redis.
    Call this in your app's lifespan startup.
    """
    try:
        redis_client = await get_redis()
        await FastAPILimiter.init(redis_client)
        logger.info("✅ Rate Limiter initialized")
    except Exception as e:
        logger.error(f"❌ Rate Limiter init failed: {e}")
        # Don't crash app if Redis is unavailable
        pass


# =============================================================================
# CUSTOM IDENTIFIERS
# =============================================================================

async def tenant_identifier(request: Request) -> str:
    """
    Identify requests by tenant for rate limiting.
    Falls back to IP if tenant not resolved.
    """
    tenant = getattr(request.state, 'tenant', None)
    if tenant and isinstance(tenant, dict):
        return f"tenant:{tenant.get('id', 'unknown')}"
    
    # Fallback to IP
    client_ip = request.client.host if request.client else "unknown"
    return f"ip:{client_ip}"


async def user_identifier(request: Request) -> str:
    """
    Identify requests by user for rate limiting.
    Falls back to tenant, then IP.
    """
    user = getattr(request.state, 'user', None)
    if user:
        return f"user:{getattr(user, 'id', 'unknown')}"
    
    return await tenant_identifier(request)


# =============================================================================
# RATE LIMIT DECORATOR
# =============================================================================

def rate_limit(times: int = 100, seconds: int = 60, identifier: Callable = tenant_identifier):
    """
    Decorator for rate limiting endpoints.
    
    Args:
        times: Number of requests allowed
        seconds: Time window in seconds
        identifier: Function to identify the requester
        
    Example:
        @rate_limit(times=10, seconds=60)  # 10 req/min
        async def my_endpoint():
            ...
    """
    return RateLimiter(times=times, seconds=seconds, identifier=identifier)


# =============================================================================
# MANUAL RATE CHECK (For non-decorator use)
# =============================================================================

async def check_rate_limit(
    key: str,
    limit: int = 100,
    window_seconds: int = 60
) -> bool:
    """
    Manually check rate limit for a key.
    
    Args:
        key: Unique identifier (e.g., "tenant:123:action:export")
        limit: Max requests allowed
        window_seconds: Time window
        
    Returns:
        True if allowed, False if rate limited
    """
    try:
        r = await get_redis()
        
        # Increment counter
        current = await r.incr(key)
        
        # Set expiry on first request
        if current == 1:
            await r.expire(key, window_seconds)
        
        # Check limit
        if current > limit:
            logger.warning(f"Rate limit exceeded for {key}: {current}/{limit}")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"Rate limit check failed: {e}")
        # Fail open (allow request) if Redis is down
        return True
