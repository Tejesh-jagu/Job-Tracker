"""Symmetric authenticated encryption helpers for sensitive OAuth refresh tokens."""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def get_fernet(encryption_key: str | None = None) -> Fernet:
    """Return a configured Fernet cipher instance from settings or an explicit key."""
    key = (encryption_key if encryption_key is not None else settings.GMAIL_TOKEN_ENCRYPTION_KEY) or ""
    key = key.strip()
    if not key:
        raise RuntimeError(
            "GMAIL_TOKEN_ENCRYPTION_KEY must be configured to encrypt or decrypt Gmail tokens."
        )
    try:
        return Fernet(key.encode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid GMAIL_TOKEN_ENCRYPTION_KEY format; expected a Fernet key.") from exc


def encrypt_token(plaintext: str, encryption_key: str | None = None) -> str:
    """Encrypt an OAuth token before persisting it to PostgreSQL."""
    fernet = get_fernet(encryption_key)
    return fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_token(ciphertext: str, encryption_key: str | None = None) -> str:
    """Decrypt a stored OAuth token for Gmail API access."""
    fernet = get_fernet(encryption_key)
    try:
        return fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored Gmail token.") from exc

