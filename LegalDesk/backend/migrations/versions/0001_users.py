"""users table (data-model.md: users)

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE user_role AS ENUM ('managing_partner', 'admin', 'lawyer')")
    op.execute("CREATE TYPE user_status AS ENUM ('active', 'disabled')")
    op.execute(
        """
        CREATE TABLE users (
            id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            full_name     text NOT NULL CHECK (char_length(full_name) BETWEEN 2 AND 100),
            username      text NOT NULL CHECK (username ~ '^[A-Za-z0-9._-]{3,50}$'),
            password_hash text NOT NULL,
            role          user_role NOT NULL,
            status        user_status NOT NULL DEFAULT 'active',
            version       integer NOT NULL DEFAULT 1,
            created_at    timestamptz NOT NULL DEFAULT now(),
            updated_at    timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # Usernames are unique ignoring case (FR-016).
    op.execute("CREATE UNIQUE INDEX users_username_lower_key ON users (lower(username))")
    # Users are never deleted (FR-011): the app role gets no DELETE.
    op.execute("GRANT SELECT, INSERT, UPDATE ON users TO legaldesk_app")


def downgrade() -> None:
    op.execute("DROP TABLE users")
    op.execute("DROP TYPE user_status")
    op.execute("DROP TYPE user_role")
