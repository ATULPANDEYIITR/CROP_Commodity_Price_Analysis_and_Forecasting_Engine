from __future__ import annotations

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from crop_engine.models import User


@pytest.mark.skipif(not os.getenv("APP_DATABASE_URL"), reason="APP_DATABASE_URL is not configured")
def test_postgres_migration_and_restricted_runtime_role() -> None:
    engine = create_engine(os.environ["APP_DATABASE_URL"], pool_pre_ping=True)
    try:
        assert engine.dialect.name == "postgresql"
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT current_user")) == "crop_app"

        tables = set(inspect(engine).get_table_names())
        assert {
            "users",
            "investigation_cases",
            "case_notes",
            "case_events",
            "user_events",
            "alembic_version",
        }.issubset(tables)

        with engine.connect() as connection:
            for table in ("users", "investigation_cases"):
                for privilege in ("SELECT", "INSERT", "UPDATE"):
                    assert connection.scalar(
                        text(
                            "SELECT has_table_privilege(current_user, :table_name, :privilege)"
                        ),
                        {"table_name": table, "privilege": privilege},
                    )
                assert not connection.scalar(
                    text("SELECT has_table_privilege(current_user, :table_name, 'DELETE')"),
                    {"table_name": table},
                )

            for table in ("case_notes", "case_events", "user_events"):
                for privilege in ("SELECT", "INSERT"):
                    assert connection.scalar(
                        text(
                            "SELECT has_table_privilege(current_user, :table_name, :privilege)"
                        ),
                        {"table_name": table, "privilege": privilege},
                    )
                for privilege in ("UPDATE", "DELETE"):
                    assert not connection.scalar(
                        text(
                            "SELECT has_table_privilege(current_user, :table_name, :privilege)"
                        ),
                        {"table_name": table, "privilege": privilege},
                    )

            assert not connection.scalar(
                text("SELECT has_table_privilege(current_user, 'alembic_version', 'SELECT')")
            )
            assert not connection.scalar(
                text("SELECT has_schema_privilege(current_user, 'public', 'CREATE')")
            )

        with Session(engine) as session:
            user = User(
                email=f"ci-{uuid4().hex}@example.test",
                role="viewer",
                enabled=True,
            )
            session.add(user)
            session.flush()
            assert session.get(User, user.id) is not None
            session.rollback()
    finally:
        engine.dispose()
