"""
Test setup: real PostgreSQL (concurrency can't be proven on SQLite).

- Uses a separate database (TEST_DATABASE_URL, default `ticketing_test`) that
  is created automatically and wiped before every test.
- Environment overrides are applied BEFORE the app is imported, because
  settings and the engine are created at import time.
- Celery is never contacted: expiry scheduling is replaced by a no-op and
  tests call the expiry service functions directly.
"""

import os

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://ticketing:ticketing@localhost:5433/ticketing_test"
)
os.environ["BCRYPT_ROUNDS"] = "4"  # fast hashing; security of test passwords is irrelevant

from collections.abc import AsyncIterator  # noqa: E402

import asyncpg  # noqa: E402
import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.tasks import scheduling  # noqa: E402
from tests.helpers import API, register_and_login  # noqa: E402


async def _create_test_database_if_missing() -> None:
    database_url = make_url(os.environ["DATABASE_URL"])
    connection = await asyncpg.connect(
        user=database_url.username,
        password=database_url.password,
        host=database_url.host,
        port=database_url.port,
        database="postgres",
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", database_url.database
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{database_url.database}"')
    finally:
        await connection.close()


@pytest.fixture(scope="session", autouse=True)
async def database_schema() -> AsyncIterator[None]:
    await _create_test_database_if_missing()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
async def clean_tables(database_schema) -> None:
    table_names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def disable_celery_scheduling(monkeypatch) -> None:
    monkeypatch.setattr(scheduling, "schedule_booking_expiry", lambda booking_id, expires_at: None)


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=f"http://test{API}") as http_client:
        yield http_client


@pytest.fixture
async def db_session():
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture
async def organizer(client) -> dict[str, str]:
    return await register_and_login(client, "ORGANIZER")


@pytest.fixture
async def customer(client) -> dict[str, str]:
    return await register_and_login(client, "CUSTOMER")