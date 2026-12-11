"""Cryptographic utilities for Argon2 password hashing and session/CSRF tokens."""

import hashlib
import hmac
import secrets

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

_password_hasher = PasswordHash((Argon2Hasher(),))
_DUMMY_HASH = _password_hasher.hash("jobtrack-timing-padding-password")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    """Verify a password in near-constant time even when no stored hash exists."""
    if not hashed_password:
        _password_hasher.verify(plain_password, _DUMMY_HASH)
        return False
    return _password_hasher.verify(plain_password, hashed_password)


def generate_token() -> str:
    """Generate a cryptographically secure URL-safe token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Compute a SHA-256 hex digest for storing opaque session tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(left: str, right: str) -> bool:
    """Compare two secrets in constant time."""
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))

