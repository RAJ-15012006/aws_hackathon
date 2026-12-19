"""Lightweight local passenger authentication with PBKDF2-HMAC-SHA256 password hashing."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from config import LOCAL_DB_PATH

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(ValueError):
    """Raised when registration or sign-in fails validation or credentials check."""


def _init_users_table() -> None:
    LOCAL_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(LOCAL_DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at_utc TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        120_000,
    )
    return dk.hex()


def register_user(name: str, email: str, password: str) -> dict[str, Any]:
    """Register a new passenger account using salted PBKDF2-HMAC-SHA256 hashing."""
    clean_name = " ".join((name or "").strip().split())
    clean_email = (email or "").strip().lower()
    if len(clean_name) < 2:
        raise AuthError("Full name must be at least 2 characters long.")
    if not _EMAIL_RE.match(clean_email):
        raise AuthError("Please enter a valid email address.")
    if not password or len(password) < 6:
        raise AuthError("Password must be at least 6 characters long.")

    _init_users_table()
    user_id = f"usr_{uuid.uuid4().hex[:10]}"
    salt_hex = secrets.token_hex(16)
    pwd_hash = _hash_password(password, salt_hex)
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    try:
        with sqlite3.connect(LOCAL_DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, name, email, password_salt, password_hash, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, clean_name, clean_email, salt_hex, pwd_hash, created_at),
            )
            conn.commit()
    except sqlite3.IntegrityError as exc:
        raise AuthError("An account with this email already exists. Please sign in.") from exc

    return {
        "user_id": user_id,
        "name": clean_name,
        "email": clean_email,
        "auth_mode": "SIGNED_IN_ACCOUNT",
    }


def authenticate_user(email: str, password: str) -> dict[str, Any]:
    """Verify passenger email and password and return a safe session profile."""
    clean_email = (email or "").strip().lower()
    if not _EMAIL_RE.match(clean_email):
        raise AuthError("Please enter a valid email address.")
    if not password:
        raise AuthError("Password is required.")

    _init_users_table()
    with sqlite3.connect(LOCAL_DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT user_id, name, email, password_salt, password_hash FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()

    if row is None:
        raise AuthError("Invalid email or password.")

    computed_hash = _hash_password(password, row["password_salt"])
    if not hmac.compare_digest(computed_hash, row["password_hash"]):
        raise AuthError("Invalid email or password.")

    return {
        "user_id": row["user_id"],
        "name": row["name"],
        "email": row["email"],
        "auth_mode": "SIGNED_IN_ACCOUNT",
    }


def guest_session(name: str = "Guest Traveller") -> dict[str, Any]:
    """Return a non-persistent guest session for quick demo exploration."""
    return {
        "user_id": "guest",
        "name": name,
        "email": "",
        "auth_mode": "GUEST_DEMO",
    }
