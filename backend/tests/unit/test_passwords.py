"""US1: password hashing and policy (T025)."""

import pytest

from app.modules.auth.passwords import (
    PasswordPolicyError,
    hash_password,
    validate_password_policy,
    verify_password,
)


def test_round_trip_and_mismatch():
    h = hash_password("a-long-enough-pw")
    assert h.startswith("$argon2id$")
    assert verify_password(h, "a-long-enough-pw")
    assert not verify_password(h, "a-long-enough-pX")


def test_hebrew_passphrase():
    pw = "סיסמה-ארוכה-בעברית-123"
    assert verify_password(hash_password(pw), pw)


def test_same_password_gets_different_hashes():
    assert hash_password("a-long-enough-pw") != hash_password("a-long-enough-pw")


@pytest.mark.parametrize("pw", ["", "short", "11-chars-xx"])
def test_policy_rejects_short(pw):
    with pytest.raises(PasswordPolicyError):
        validate_password_policy(pw)


def test_policy_accepts_twelve():
    assert validate_password_policy("12-chars-xxx") == "12-chars-xxx"


def test_garbage_hash_is_a_mismatch_not_a_crash():
    assert not verify_password("not-a-hash", "whatever-password")
