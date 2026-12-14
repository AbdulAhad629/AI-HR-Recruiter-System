"""Password hashing (bcrypt) and account helpers. No Streamlit imports: easy to unit-test."""
import base64
import hashlib
import os

import bcrypt

from config import settings
from database import models


def _prehash(password: str) -> bytes:
    # bcrypt only uses the first 72 bytes; pre-hashing removes that limit safely.
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt()).decode("utf-8")


def is_hashed(value: str) -> bool:
    return bool(value) and value.startswith("$2") and len(value) == 60


def verify_password(password: str, stored: str) -> bool:
    if not stored:
        return False
    if not is_hashed(stored):  # legacy plaintext row not migrated yet
        return stored == password
    try:
        return bcrypt.checkpw(_prehash(password), stored.encode("utf-8"))
    except ValueError:
        return False


def validate_new_password(password: str, confirm: str | None = None) -> str | None:
    """Return an error message, or None if the password is acceptable."""
    if confirm is not None and password != confirm:
        return "Passwords do not match."
    if len(password) < settings.MIN_PASSWORD_LENGTH:
        return f"Password must be at least {settings.MIN_PASSWORD_LENGTH} characters long."
    if password.isdigit() or password.isalpha():
        return "Use a mix of letters and numbers."
    return None


def validate_username(username: str) -> str | None:
    if not username or not username.strip():
        return "Username is required."
    if len(username) < 3 or len(username) > 32:
        return "Username must be 3-32 characters."
    if not all(ch.isalnum() or ch in "._-" for ch in username):
        return "Username may contain only letters, numbers, '.', '_' and '-'."
    return None


def migrate_plaintext_passwords() -> int:
    """Hash any password still stored in plain text (databases from older versions)."""
    migrated = 0
    for user in models.get_all_users_with_passwords():
        if not is_hashed(user["password"]):
            models.update_user_password(user["username"], hash_password(user["password"]))
            migrated += 1
    return migrated


def bootstrap_admin_from_env() -> bool:
    """Optionally create the first admin from ADMIN_USERNAME / ADMIN_PASSWORD."""
    username, password = os.getenv("ADMIN_USERNAME"), os.getenv("ADMIN_PASSWORD")
    if username and password and models.count_users() == 0:
        if validate_username(username) is None and validate_new_password(password) is None:
            models.create_user(username, hash_password(password), "HR Admin")
            models.log_event(username, "admin_bootstrapped", "user")
            return True
    return False


def register_user(username: str, password: str, confirm: str, role: str = "HR") -> str | None:
    """Create an account. Returns an error message or None on success."""
    error = validate_username(username) or validate_new_password(password, confirm)
    if error:
        return error
    if models.get_user(username):
        return "Username already exists. Please choose another username."
    models.create_user(username, hash_password(password), role)
    models.log_event(username, "user_created", "user", details={"role": role})
    return None


def authenticate(username: str, password: str):
    """Return (user_row | None, error | None). Applies a temporary lockout."""
    if models.count_recent_failed_logins(username, settings.LOGIN_LOCKOUT_MINUTES) >= settings.MAX_FAILED_LOGINS:
        return None, (
            f"Too many failed attempts. Try again in {settings.LOGIN_LOCKOUT_MINUTES} minutes."
        )

    user = models.get_user(username)
    if user and verify_password(password, user["password"]):
        models.log_event(username, "login_success", "user")
        return user, None

    models.log_event(username, "login_failed", "user")
    return None, "Invalid username or password."
