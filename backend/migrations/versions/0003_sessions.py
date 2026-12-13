"""sessions table (data-model.md: sessions; research R1)

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE sessions (
            id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            token_hash   bytea NOT NULL UNIQUE,
            user_id      bigint NOT NULL REFERENCES users (id),
            created_at   timestamptz NOT NULL DEFAULT now(),
            last_seen_at timestamptz NOT NULL DEFAULT now(),
            revoked_at   timestamptz
        )
        """
    )
    op.execute("CREATE INDEX sessions_user_open_idx ON sessions (user_id) WHERE revoked_at IS NULL")
    op.execute("GRANT SELECT, INSERT, UPDATE ON sessions TO legaldesk_app")


def downgrade() -> None:
    op.execute("DROP TABLE sessions")
