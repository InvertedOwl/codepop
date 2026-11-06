"""Encryption at rest for personal data (LLD userTable: name and email are encrypted).

- EncryptedTextField: Fernet (AES-128-CBC + HMAC) encrypted text column.
- email_hash(): HMAC-SHA256 of the normalized email, used for lookups and the
  unique constraint, since encrypted values can't be searched.
"""

import hashlib
import hmac
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    return Fernet(settings.FIELD_ENCRYPTION_KEY.encode())


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:  # wrong key or tampered data
        raise ValueError("Encrypted field could not be decrypted; check FIELD_ENCRYPTION_KEY") from exc


def normalize_email(email: str) -> str:
    return email.strip().lower()


def email_hash(email: str) -> str:
    key = settings.EMAIL_HASH_KEY.encode()
    return hmac.new(key, normalize_email(email).encode(), hashlib.sha256).hexdigest()


class EncryptedTextField(models.TextField):
    """Stores ciphertext; Python code only ever sees plaintext."""

    def from_db_value(self, value, expression, connection):
        return None if value is None else decrypt(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return None if value is None else encrypt(value)
