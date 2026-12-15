import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core import models  # noqa: F401
from app.core.database import Base, get_db
from app.core.limits import rate_limit
from app.main import app
from app.modules.categories.models import Category


@pytest.fixture(autouse=True)
def offline_ai(monkeypatch):
    """Keep local API credentials out of automated tests."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "AI_API_KEY", "")
    monkeypatch.setattr(get_settings(), "EMBEDDING_MODEL", "")


DEFAULT_TEST_DATABASE_URL = (
    "postgresql+psycopg://exser:exser_dev_password@localhost:5432/exser_test"
)
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)


def _ensure_test_database_exists(db_url: str) -> None:
    url = make_url(db_url)
    target_db = url.database
    import re

    from app.core.config import get_settings

    if (
        not target_db
        or not re.fullmatch(r"[a-z0-9_]+_test", target_db)
        or target_db == make_url(get_settings().DATABASE_URL).database
    ):
        raise RuntimeError("Нужна отдельная база с суффиксом _test")
    admin_url = url.set(database="postgres")
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": target_db},
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{target_db}"'))
    finally:
        admin_engine.dispose()


_ensure_test_database_exists(TEST_DATABASE_URL)

test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True, future=True)
TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_schema() -> Generator[None, None, None]:
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables() -> Generator[None, None, None]:
    yield
    with test_engine.begin() as conn:
        table_names = [table.name for table in reversed(Base.metadata.sorted_tables)]
        if table_names:
            quoted = ", ".join(f'"{name}"' for name in table_names)
            conn.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[rate_limit] = lambda: None
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def marketplace(client: TestClient, db_session: Session):
    category = Category(name="Уборка", slug="cleaning-test")
    db_session.add(category)
    db_session.commit()
    accounts = []
    for name in ("provider", "customer", "outsider"):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"{name}@exser.test",
                "password": "Password123!",
                "full_name": name,
                "is_provider": name == "provider",
            },
        )
        assert response.status_code == 201
        out = response.json()
        accounts.append((out["user"]["id"], {"Authorization": f"Bearer {out['access_token']}"}))
    return category.id, accounts
