"""Shared pytest fixtures using an isolated in-memory relational database."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.database.seed import DEMO_DOCTOR_PASSWORD, DEMO_PATIENT_PASSWORD, seed_database
from app.database.session import SessionLocal, get_db
from app.main import create_app
from app.models import Base
from mcp_server.tools import set_session_factory


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide a fresh seeded in-memory SQLite database session per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

    session = TestingSessionLocal()
    seed_database(session)
    set_session_factory(TestingSessionLocal)
    try:
        yield session
    finally:
        set_session_factory(SessionLocal)
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test DB session."""
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    """Log in via /api/auth/login and return Authorization Bearer headers."""
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    return login_headers(client, settings.seed_admin_email, settings.seed_admin_password)


@pytest.fixture()
def doctor_headers(client: TestClient) -> dict[str, str]:
    return login_headers(client, "aanya.sharma@healthcare.demo", DEMO_DOCTOR_PASSWORD)


@pytest.fixture()
def patient_headers(client: TestClient) -> dict[str, str]:
    return login_headers(client, "arjun.verma@example.demo", DEMO_PATIENT_PASSWORD)
