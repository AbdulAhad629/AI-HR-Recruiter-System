import pytest

from auth import security
from config import settings
from database import models


def test_hash_and_verify():
    h = security.hash_password("s3cretPass")
    assert h != "s3cretPass" and security.is_hashed(h)
    assert security.verify_password("s3cretPass", h)
    assert not security.verify_password("wrong", h)
    assert security.verify_password("x" * 200, security.hash_password("x" * 200))  # > 72 bytes ok


def test_register_validation_and_duplicate():
    assert security.register_user("al", "Passw0rdOK", "Passw0rdOK")            # username too short
    assert security.register_user("alice", "short1", "short1")                  # password too short
    assert security.register_user("alice", "12345678", "12345678")              # digits only
    assert security.register_user("alice", "Passw0rdOK", "different")           # mismatch
    assert security.register_user("alice", "Passw0rdOK", "Passw0rdOK") is None
    assert security.register_user("alice", "Passw0rdOK", "Passw0rdOK")          # duplicate


def test_authenticate_and_lockout():
    security.register_user("bob", "Passw0rdOK", "Passw0rdOK")
    user, err = security.authenticate("bob", "Passw0rdOK")
    assert user and err is None
    for _ in range(settings.MAX_FAILED_LOGINS):
        assert security.authenticate("bob", "nope")[0] is None
    user, err = security.authenticate("bob", "Passw0rdOK")        # locked, even with right password
    assert user is None and "Too many" in err


def test_successful_login_resets_failure_counter():
    security.register_user("carol", "Passw0rdOK", "Passw0rdOK")
    for _ in range(settings.MAX_FAILED_LOGINS - 1):
        security.authenticate("carol", "nope")
    assert security.authenticate("carol", "Passw0rdOK")[0]
    for _ in range(settings.MAX_FAILED_LOGINS - 1):
        assert security.authenticate("carol", "nope")[1] == "Invalid username or password."


def test_plaintext_passwords_are_migrated():
    models.create_user("legacy", "admin123", "HR")                # as stored by the old version
    assert security.migrate_plaintext_passwords() == 1
    stored = models.get_user("legacy")["password"]
    assert security.is_hashed(stored) and security.verify_password("admin123", stored)
    assert security.migrate_plaintext_passwords() == 0            # idempotent


def test_env_bootstrap(monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "root1")
    monkeypatch.setenv("ADMIN_PASSWORD", "Str0ngPassw0rd")
    assert security.bootstrap_admin_from_env() is True
    assert models.get_user("root1")["role"] == "HR Admin"
    assert security.bootstrap_admin_from_env() is False           # only when no users exist


@pytest.mark.parametrize("name", ["", "  ", "a b", "x" * 40, "bad/name"])
def test_invalid_usernames(name):
    assert security.validate_username(name)
