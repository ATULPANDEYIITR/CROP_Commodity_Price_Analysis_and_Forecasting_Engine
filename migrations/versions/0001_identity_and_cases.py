"""Create named-user registry and investigation case tables.

Revision ID: 0001_identity_cases
Revises:
Create Date: 2026-12-26
"""

import sqlalchemy as sa

from alembic import op

revision = "0001_identity_cases"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=True),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("oidc_issuer", sa.String(length=512), nullable=True),
        sa.Column("oidc_subject", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "role IN ('admin', 'investigator', 'reviewer', 'viewer')",
            name="ck_users_role",
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("uq_users_oidc_identity", "users", ["oidc_issuer", "oidc_subject"], unique=True)

    op.create_table(
        "investigation_cases",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("case_number", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("priority", sa.String(length=24), nullable=False),
        sa.Column("commodity", sa.String(length=120), nullable=True),
        sa.Column("market", sa.String(length=160), nullable=True),
        sa.Column("price_unit", sa.String(length=80), nullable=True),
        sa.Column("incident_date", sa.Date(), nullable=True),
        sa.Column("source_reference", sa.String(length=500), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_to_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "status IN ('open', 'in_review', 'closed', 'archived')",
            name="ck_cases_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'critical')",
            name="ck_cases_priority",
        ),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assigned_to_id"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("case_number", name="uq_investigation_cases_case_number"),
    )
    op.create_index(
        "ix_cases_status_priority_updated",
        "investigation_cases",
        ["status", "priority", "updated_at"],
    )
    op.create_index("ix_cases_created_by", "investigation_cases", ["created_by_id"])
    op.create_index("ix_cases_assigned_to", "investigation_cases", ["assigned_to_id"])
    op.create_index("ix_cases_commodity_market", "investigation_cases", ["commodity", "market"])

    op.create_table(
        "case_notes",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["investigation_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_case_notes_case_created", "case_notes", ["case_id", "created_at"])

    op.create_table(
        "case_events",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["investigation_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_case_events_case_created", "case_events", ["case_id", "created_at"])

    # The application connects with a restricted DML role. Schema migrations run
    # separately through crop_owner; runtime sessions cannot create or alter tables.
    op.execute("GRANT USAGE ON SCHEMA public TO crop_app")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO crop_app"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE crop_owner IN SCHEMA public "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO crop_app"
    )
    # Notes and audit-event tables are append-only for the application role.
    op.execute("REVOKE UPDATE, DELETE ON case_notes, case_events FROM crop_app")


def downgrade() -> None:
    op.drop_index("ix_case_events_case_created", table_name="case_events")
    op.drop_table("case_events")
    op.drop_index("ix_case_notes_case_created", table_name="case_notes")
    op.drop_table("case_notes")
    op.drop_index("ix_cases_commodity_market", table_name="investigation_cases")
    op.drop_index("ix_cases_assigned_to", table_name="investigation_cases")
    op.drop_index("ix_cases_created_by", table_name="investigation_cases")
    op.drop_index("ix_cases_status_priority_updated", table_name="investigation_cases")
    op.drop_table("investigation_cases")
    op.drop_index("uq_users_oidc_identity", table_name="users")
    op.drop_table("users")
