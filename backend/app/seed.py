"""Idempotent seed: the three demo users, one per role, named after the team members
(data-model.md "Seed data").

Run: uv run python -m app.seed
"""

import uuid

from sqlalchemy import func, select

from app.config import get_settings
from app.db import new_session
from app.modules.audit.service import AuditWriter
from app.modules.auth.passwords import hash_password, validate_password_policy
from app.modules.users.models import Role, User, UserStatus

# Names the seed used before 2026-12-13. A seed user still carrying one is renamed; a name
# someone changed in the app is left alone.
PREVIOUS_SEED_NAMES = {"partner": "דנה לוי", "admin": "יוסי מזרחי", "lawyer": "מיכל אברהם"}


def seed_users() -> list[str]:
    settings = get_settings()
    wanted = [
        ("partner", "אורי אזוביב", Role.MANAGING_PARTNER, settings.seed_password_partner),
        ("admin", "עמית אמסלם", Role.ADMIN, settings.seed_password_admin),
        ("lawyer", "שי חדד", Role.LAWYER, settings.seed_password_lawyer),
    ]
    audit = AuditWriter()
    created: list[str] = []
    renamed: list[str] = []
    request_id = uuid.uuid4()
    with new_session() as db:
        for username, full_name, role, password in wanted:
            existing = db.scalar(select(User).where(func.lower(User.username) == username))
            if existing is not None:
                if existing.full_name == PREVIOUS_SEED_NAMES.get(username):
                    before = existing.full_name
                    existing.full_name = full_name
                    db.flush()
                    audit.record(
                        db,
                        actor=None,
                        action="user.update",
                        target_type="user",
                        target_id=existing.id,
                        details={
                            "source": "seed",
                            "before": {"full_name": before},
                            "after": {"full_name": full_name},
                        },
                        request_id=request_id,
                    )
                    renamed.append(username)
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
    if renamed:
        print(f"seed: renamed {renamed}")
    return created


if __name__ == "__main__":
    made = seed_users()
    print(f"seed: created {made}" if made else "seed: no new users")
