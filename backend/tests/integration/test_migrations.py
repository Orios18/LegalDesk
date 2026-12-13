"""US5: migrations go all the way down and back up (T059, FR-028)."""

from alembic import command
from sqlalchemy import inspect

from tests.conftest import alembic_config, owner_engine


def test_downgrade_to_base_and_upgrade_again():
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    assert set(inspect(owner_engine()).get_table_names()) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    assert {"users", "sessions", "audit_entries"} <= set(inspect(owner_engine()).get_table_names())
