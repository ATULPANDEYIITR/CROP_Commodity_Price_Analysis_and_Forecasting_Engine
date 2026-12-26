"""Persist user-administration audit events.

Revision ID: 0002_user_events
Revises: 0001_identity_cases
Create Date: 2026-12-26
"""

import sqlalchemy as sa

from alembic import op

revision = "0002_user_events"
down_revision = "0001_identity_cases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_events",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("target_user_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["target_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "ix_user_events_target_created",
        "user_events",
        ["target_user_id", "created_at"],
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO crop_app"
    )
    op.execute("REVOKE UPDATE, DELETE ON user_events FROM crop_app")


def downgrade() -> None:
    op.drop_index("ix_user_events_target_created", table_name="user_events")
    op.drop_table("user_events")
