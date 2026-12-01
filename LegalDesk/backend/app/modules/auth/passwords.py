"""Password hashing with Argon2id (research R2) and the password policy (FR-003)."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 256

_hasher = PasswordHasher()
# Verified against when the username does not exist, so the response takes similar time.
_DUMMY_HASH = _hasher.hash("legaldesk-dummy-password-for-timing")


class PasswordPolicyError(ValueError):
    pass


def validate_password_policy(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"הסיסמה חייבת להכיל לפחות {MIN_PASSWORD_LENGTH} תווים.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"הסיסמה ארוכה מ-{MAX_PASSWORD_LENGTH} תווים.")
    return password


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy(password: str) -> None:
    verify_password(_DUMMY_HASH, password)


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)
