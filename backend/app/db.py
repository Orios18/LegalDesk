"""Database engine and the one-transaction-per-request session (research R4).

Route handlers call ``db.commit()`` once, at the end, after the action and its audit entry
were both added. Any exception before that leaves nothing committed: ``get_db`` rolls back.
"""

import uuid
from collections.abc import Iterator
from functools import lru_cache

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=True, expire_on_commit=False)


def new_session() -> Session:
    return get_sessionmaker()()


def get_db(request: Request) -> Iterator[Session]:
    db = new_session()
    request.state.db = db
    request.state.request_id = uuid.uuid4()
    try:
        yield db
    finally:
        # No-op after a successful commit; undoes everything otherwise (fail closed).
        db.rollback()
        db.close()
