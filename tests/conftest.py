from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from crop_engine.models import Base, User


@pytest.fixture()
def db_session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def users(db_session: Session) -> dict[str, User]:
    people = {
        role: User(
            email=f"{role}@example.test",
            display_name=role.title(),
            role=role,
            enabled=True,
        )
        for role in ("admin", "investigator", "reviewer", "viewer")
    }
    people["investigator_2"] = User(
        email="investigator2@example.test",
        display_name="Investigator Two",
        role="investigator",
        enabled=True,
    )
    db_session.add_all(people.values())
    db_session.flush()
    return people
