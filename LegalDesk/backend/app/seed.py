"""Idempotent seed: three fictional users, one per role (data-model.md "Seed data").

Run: uv run python -m app.seed
"""

import uuid

from sqlalchemy import func, select

from app.config import get_settings
from app.db import new_session
from app.modules.audit.service import AuditWriter
from app.modules.auth.passwords import hash_password, validate_password_policy
from app.modules.users.models import Role, User, UserStatus


def seed_users() -> list[str]:
    settings = get_settings()
    wanted = [
        ("partner", "דנה לוי", Role.MANAGING_PARTNER, settings.seed_password_partner),
        ("admin", "יוסי מזרחי", Role.ADMIN, settings.seed_password_admin),
        ("lawyer", "מיכל אברהם", Role.LAWYER, settings.seed_password_lawyer),
    ]
    audit = AuditWriter()
    created: list[str] = []
    request_id = uuid.uuid4()
    with new_session() as db:
        for username, full_name, role, password in wanted:
            exists = db.scalar(select(User.id).where(func.lower(User.username) == username))
            if exists is not None:
                continue
            validate_password_policy(password)
            user = User(
                full_name=full_name,
                username=username,
                password_hash=hash_password(password),
                role=role,
                status=UserStatus.ACTIVE,
            )
            db.add(user)
            db.flush()
            audit.record(
                db,
                actor=None,
                action="user.create",
                target_type="user",
                target_id=user.id,
                details={"source": "seed", "after": {"username": username, "role": role.value}},
                request_id=request_id,
            )
            created.append(username)
        db.commit()
    return created


if __name__ == "__main__":
    made = seed_users()
    print(f"seed: created {made}" if made else "seed: nothing to do")
