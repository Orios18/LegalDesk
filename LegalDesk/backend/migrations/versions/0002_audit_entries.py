"""audit_entries table, append-only (data-model.md: audit_entries; research R5; I4)

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE audit_entries (
            id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            occurred_at        timestamptz NOT NULL DEFAULT now(),
            actor_user_id      bigint REFERENCES users (id),
            attempted_username text,
            action             text NOT NULL,
            outcome            text NOT NULL CHECK (outcome IN ('success', 'denied', 'failure')),
            target_type        text,
            target_id          text,
            details            jsonb NOT NULL DEFAULT '{}'::jsonb,
            request_id         uuid NOT NULL,
            -- actor may be empty only for unauthenticated sign-in events and the seed
            CONSTRAINT audit_actor_required CHECK (
                actor_user_id IS NOT NULL
                OR action IN ('auth.login_failed', 'auth.login_rate_limited')
                OR details ->> 'source' = 'seed'
            )
        )
        """
    )
    op.execute("CREATE INDEX audit_entries_occurred_at_idx ON audit_entries (occurred_at DESC)")
    op.execute(
        "CREATE INDEX audit_entries_actor_idx ON audit_entries (actor_user_id, occurred_at DESC)"
    )
    op.execute(
        "CREATE INDEX audit_entries_rate_limit_idx "
        "ON audit_entries (action, attempted_username, occurred_at)"
    )

    # Append-only: refuse UPDATE, DELETE and TRUNCATE for every role, the owner included.
    op.execute(
        """
        CREATE FUNCTION audit_entries_no_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_entries is append-only (% refused)', TG_OP
                USING ERRCODE = 'insufficient_privilege';
        END
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER audit_entries_no_update_delete BEFORE UPDATE OR DELETE ON audit_entries "
        "FOR EACH ROW EXECUTE FUNCTION audit_entries_no_change()"
    )
    op.execute(
        "CREATE TRIGGER audit_entries_no_truncate BEFORE TRUNCATE ON audit_entries "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit_entries_no_change()"
    )
    # The app role can only read and add entries.
    op.execute("GRANT SELECT, INSERT ON audit_entries TO legaldesk_app")


def downgrade() -> None:
    op.execute("DROP TABLE audit_entries")
    op.execute("DROP FUNCTION audit_entries_no_change()")
