"""Test fixtures (T021). Tests run against the real PostgreSQL test database, as the app role.

Every request commits for real (as in production), so each test is cleaned up afterwards by
the owner role: it switches off the audit table's append-only triggers only for the TRUNCATE.
"""

import os

import app as _app_package  # noqa: F401  # sets DISABLE_SQLALCHEMY_CEXT_RUNTIME before SQLAlchemy loads
from app.config import get_settings

_base = get_settings()
if not _base.test_database_url or not _base.test_database_owner_url:
    raise RuntimeError("TEST_DATABASE_URL and TEST_DATABASE_OWNER_URL must be set")
os.environ["DATABASE_URL"] = _base.test_database_url
os.environ["DATABASE_OWNER_URL"] = _base.test_database_owner_url
os.environ["COOKIE_SECURE"] = "false"
get_settings.cache_clear()

from collections.abc import Callable, Iterator  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from functools import lru_cache  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import get_engine, get_sessionmaker, new_session  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.audit.models import AuditEntry  # noqa: E402
from app.modules.auth.passwords import hash_password  # noqa: E402
from app.modules.users.models import Role, User, UserStatus  # noqa: E402

get_engine.cache_clear()
get_sessionmaker.cache_clear()

SETTINGS = get_settings()
ORIGIN = SETTINGS.frontend_origin
PASSWORD = "correct-horse-battery"  # 21 chars, passes the policy
_HASH = hash_password(PASSWORD)  # hash once; Argon2 is slow on purpose


def alembic_config() -> Config:
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option(
        "script_location", os.path.join(os.path.dirname(__file__), "..", "migrations")
    )
    cfg.set_main_option("sqlalchemy.url", SETTINGS.test_database_owner_url)
    return cfg


@lru_cache
def owner_engine() -> Engine:
    return create_engine(SETTINGS.test_database_owner_url)


def wipe() -> None:
    with owner_engine().begin() as conn:
        conn.execute(text("ALTER TABLE audit_entries DISABLE TRIGGER USER"))
        conn.execute(text("TRUNCATE sessions, audit_entries, users RESTART IDENTITY CASCADE"))
        conn.execute(text("ALTER TABLE audit_entries ENABLE TRIGGER USER"))


@pytest.fixture(scope="session", autouse=True)
def _schema() -> Iterator[None]:
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    yield
    wipe()


@pytest.fixture
def db() -> Iterator[Session]:
    with new_session() as session:
        yield session


@pytest.fixture
def app():  # noqa: ANN201
    return create_app()


@pytest.fixture
def client(app) -> TestClient:  # noqa: ANN001
    return TestClient(app, headers={"Origin": ORIGIN}, raise_server_exceptions=False)


@pytest.fixture
def make_user() -> Callable[..., User]:
    counter = {"n": 0}

    def _make(
        role: Role = Role.LAWYER,
        status: UserStatus = UserStatus.ACTIVE,
        username: str | None = None,
        full_name: str = "משתמש בדיקה",
    ) -> User:
        counter["n"] += 1
        with new_session() as session:
            user = User(
                full_name=full_name,
                username=username or f"{role.value[:6]}.{counter['n']}",
                password_hash=_HASH,
                role=role,
                status=status,
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            return user

    return _make


@dataclass
class Caller:
    user: User | None
    client: TestClient


@pytest.fixture
def login(app) -> Callable[[User], TestClient]:  # noqa: ANN001
    """A separate signed-in client (own cookie jar) for the given user."""

    def _login(user: User, password: str = PASSWORD) -> TestClient:
        c = TestClient(app, headers={"Origin": ORIGIN}, raise_server_exceptions=False)
        r = c.post("/api/auth/login", json={"username": user.username, "password": password})
        assert r.status_code == 200, r.text
        return c

    return _login


def audit_rows(action: str | None = None) -> list[AuditEntry]:
    with new_session() as session:
        q = session.query(AuditEntry).order_by(AuditEntry.id)
        if action:
            q = q.filter(AuditEntry.action == action)
        return list(q)


def owner_sql(sql: str, **params: object) -> None:
    with owner_engine().begin() as conn:
        conn.execute(text(sql), params)
