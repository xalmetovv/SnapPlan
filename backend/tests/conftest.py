"""Tests run against a real PostgreSQL, in a database of their own."""
import os
import tempfile

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BASE_URL = make_url(os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://snapplan:snapplan-local@localhost:5432/snapplan"))
TEST_DB = "snapplan_test"

admin = create_engine(BASE_URL, isolation_level="AUTOCOMMIT")
with admin.connect() as connection:
    connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
    connection.execute(text(f"CREATE DATABASE {TEST_DB}"))
admin.dispose()

# Set before the app is imported, because it reads its settings on import.
os.environ.update(
    DATABASE_URL=BASE_URL.set(database=TEST_DB).render_as_string(hide_password=False),
    DATA_DIR=tempfile.mkdtemp(), RUN_SCHEDULER="false", INLINE_JOBS="true", GEMINI_API_KEY="",
)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "correct horse battery"


@pytest.fixture(scope="session", autouse=True)
def tables():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def empty_database(tables):
    yield
    with SessionLocal() as db:
        db.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
        db.commit()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def settings():
    return get_settings()


def new_client(email: str, tz: str = "Asia/Baku") -> TestClient:
    client = TestClient(app)
    response = client.post("/api/auth/register", json={
        "email": email, "name": "Test Student", "password": PASSWORD, "timezone": tz})
    assert response.status_code == 201, response.text
    return client


@pytest.fixture
def client():
    return new_client("student@example.com")


@pytest.fixture
def stranger():
    return new_client("stranger@example.com")
