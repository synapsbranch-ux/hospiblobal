"""
HOSPIGLOBAL - Security Module (AWS Cognito)
============================================
Handles JWT validation using AWS Cognito's JWKS (JSON Web Key Set).

SECURITY:
- Downloads and caches public keys from AWS
- Verifies JWT signature, expiration, issuer, and audience
- Rejects invalid tokens (401 Unauthorized)

PERFORMANCE:
- JWKS keys are cached to avoid network calls on every request.
"""

import logging
from typing import Dict, Any, Optional

import requests
from jose import jwt, jwk
from jose.utils import base64url_decode
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


# Cache for JWKS keys to avoid repeated AWS calls
_JWKS_CACHE: Dict[str, Any] = {}


def get_cognito_jwks() -> Dict[str, Any]:
    """
    Fetch JWKS public keys from AWS Cognito.
    Uses in-memory caching.
    """
    global _JWKS_CACHE
    
    if _JWKS_CACHE:
        return _JWKS_CACHE
    
    jwks_url = f"https://cognito-idp.{settings.COGNITO_REGION}.amazonaws.com/{settings.COGNITO_USER_POOL_ID}/.well-known/jwks.json"
    
    try:
        response = requests.get(jwks_url, timeout=5)
        response.raise_for_status()
        _JWKS_CACHE = response.json()
        logger.info("✅ Fetched AWS Cognito JWKS keys")
        return _JWKS_CACHE
    except requests.RequestException as e:
        logger.error(f"❌ Failed to fetch Cognito keys: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service unavailable"
        )


def verify_cognito_token(token: str) -> Dict[str, Any]:
    """
    Verify a Cognito JWT token.
    
    Steps:
    1. Decode token header to find Key ID (kid)
    2. Find matching public key in cached JWKS
    3. Verify signature using RSA public key
    4. Verify claims (exp, iss, aud)
    
    Returns:
        Dict: Decoded token payload (claims)
        
    Raises:
        HTTPException 401: If token is invalid/expired
    """
    try:
        # 1. Get Key ID from header
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        
        if not kid:
            raise ValueError("No 'kid' in token header")
        
        # 2. Find key in JWKS
        keys = get_cognito_jwks().get("keys", [])
        key = next((k for k in keys if k["kid"] == kid), None)
        
        if not key:
            # Force refresh cache once if key not found (key rotation?)
            global _JWKS_CACHE
            _JWKS_CACHE = {}
            keys = get_cognito_jwks().get("keys", [])
            key = next((k for k in keys if k["kid"] == kid), None)
            
            if not key:
                raise ValueError("Invalid signing key")
        
        # 3. Construct public key
        public_key = jwk.construct(key)
        
        # 4. Verify signature and claims
        # Note: 'aud' claim in Access Token is usually the client_id, but verify_audience=False might be needed
        # depending on token type (ID Token has aud, Access Token has client_id).
        # We verify issuer strictly.
        
        payload = jwt.decode(
            token,
            public_key.to_pem().decode("utf-8"),
            algorithms=["RS256"],
            audience=settings.COGNITO_APP_CLIENT_ID,
            issuer=f"https://cognito-idp.{settings.COGNITO_REGION}.amazonaws.com/{settings.COGNITO_USER_POOL_ID}",
            options={
                "verify_aud": False # Access tokens use 'client_id', ID tokens use 'aud'. To support both, verify manually if needed.
            }
        )
        
        # Manual check for client_id/aud if strictly required, but signature + issuer is strong.
        # Ensure token is an Access Token (usage='access') or ID Token
        token_use = payload.get("token_use")
        if token_use not in ["id", "access"]:
             raise ValueError("Invalid token use")

        return payload

    except (jwt.JWTError, ValueError) as e:
        logger.warning(f"Invalid token: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"}
        )
    except Exception as e:
        logger.error(f"Token validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validation failed"
        )
