# utils/security.py
"""
Password hashing.

New passwords are hashed with pwdlib (recommended settings, Argon2), as in the
course's 08A login walkthrough. Hashes created by the old Advanced Programming
version (pbkdf2_sha256$...) can still be verified, so existing accounts keep working.
"""
from __future__ import annotations

import hashlib
import hmac

from pwdlib import PasswordHash

_password_hash = PasswordHash.recommended()
_LEGACY_PREFIX = "pbkdf2_sha256$"


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("Password cannot be empty")
    return _password_hash.hash(password)


def _verify_legacy_pbkdf2(password: str, stored: str) -> bool:
    try:
        _algo, iters_str, salt_hex, hash_hex = stored.split("$", 3)
        iterations = int(iters_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except Exception:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def verify_password(password: str, stored: str) -> bool:
    if not password or not stored:
        return False
    if stored.startswith(_LEGACY_PREFIX):
        return _verify_legacy_pbkdf2(password, stored)
    try:
        return _password_hash.verify(password, stored)
    except Exception:
        return False
