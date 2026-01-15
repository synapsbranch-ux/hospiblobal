"""
HOSPIGLOBAL - Field-Level Encryption (Crypto Service)
=======================================================
Encrypt sensitive columns (SSN, Pathologies) in the database.
Even if the DBA steals the database, they cannot read encrypted fields.

Uses: Fernet (AES-128-CBC) symmetric encryption.
Key Management: Environment variable (MVP) or AWS KMS (Production).

Usage:
    from app.core.crypto import encrypt_field, decrypt_field
    
    # Encrypt before storing
    user.ssn_encrypted = encrypt_field(user.ssn)
    
    # Decrypt when reading
    ssn = decrypt_field(user.ssn_encrypted)
"""

import os
import logging
from typing import Optional
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger(__name__)


# =============================================================================
# KEY MANAGEMENT
# =============================================================================

@lru_cache(maxsize=1)
def get_encryption_key() -> bytes:
    """
    Retrieve the encryption key.
    
    Priority:
    1. ENCRYPTION_KEY from environment/settings
    2. Generate and log warning (DEV ONLY)
    
    In production, use AWS KMS or HashiCorp Vault.
    """
    key = getattr(settings, 'ENCRYPTION_KEY', None) or os.getenv('ENCRYPTION_KEY')
    
    if key:
        # Key should be base64-encoded 32-byte key
        return key.encode() if isinstance(key, str) else key
    
    # DEV FALLBACK: Generate a key (NOT FOR PRODUCTION!)
    logger.warning("⚠️ ENCRYPTION_KEY not set! Generating temporary key. DO NOT USE IN PRODUCTION!")
    generated_key = Fernet.generate_key()
    logger.warning(f"Generated key (add to .env): ENCRYPTION_KEY={generated_key.decode()}")
    return generated_key


@lru_cache(maxsize=1)
def get_fernet() -> Fernet:
    """Get cached Fernet instance."""
    return Fernet(get_encryption_key())


# =============================================================================
# ENCRYPTION FUNCTIONS
# =============================================================================

def encrypt_field(plaintext: str) -> str:
    """
    Encrypt a string field for database storage.
    
    Args:
        plaintext: The sensitive data to encrypt
        
    Returns:
        Base64-encoded encrypted string (safe for VARCHAR storage)
    """
    if not plaintext:
        return ""
    
    fernet = get_fernet()
    encrypted = fernet.encrypt(plaintext.encode('utf-8'))
    return encrypted.decode('utf-8')


def decrypt_field(ciphertext: str) -> Optional[str]:
    """
    Decrypt an encrypted field from the database.
    
    Args:
        ciphertext: The encrypted string from database
        
    Returns:
        Original plaintext or None if decryption fails
    """
    if not ciphertext:
        return None
    
    try:
        fernet = get_fernet()
        decrypted = fernet.decrypt(ciphertext.encode('utf-8'))
        return decrypted.decode('utf-8')
    except InvalidToken:
        logger.error("❌ Decryption failed: Invalid token or wrong key")
        return None
    except Exception as e:
        logger.error(f"❌ Decryption error: {e}")
        return None


def rotate_key(old_ciphertext: str, new_key: bytes) -> Optional[str]:
    """
    Re-encrypt data with a new key (for key rotation).
    
    Args:
        old_ciphertext: Data encrypted with current key
        new_key: The new encryption key
        
    Returns:
        Data encrypted with new key
    """
    plaintext = decrypt_field(old_ciphertext)
    if plaintext is None:
        return None
    
    new_fernet = Fernet(new_key)
    return new_fernet.encrypt(plaintext.encode('utf-8')).decode('utf-8')


# =============================================================================
# UTILITY: Generate New Key
# =============================================================================

def generate_encryption_key() -> str:
    """
    Generate a new Fernet encryption key.
    Use this to create ENCRYPTION_KEY for .env.
    
    Returns:
        Base64-encoded key string
    """
    return Fernet.generate_key().decode('utf-8')
