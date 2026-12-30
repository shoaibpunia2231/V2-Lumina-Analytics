from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.middleware.rate_limit import brute_force_guard, rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.email.providers import MockEmailProvider

# Connect to isolated test database
test_engine = create_engine(
    settings.TEST_DATABASE_URL,
    pool_pre_ping=True,
    echo=False,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
    expire_on_commit=False,
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Ensure all tables and migrations exist in test database."""
    try:
        from alembic import command
        from alembic.config import Config
        cfg_path = Path(__file__).resolve().parent.parent / "alembic.ini"
        cfg = Config(str(cfg_path))
        cfg.set_main_option("sqlalchemy.url", settings.TEST_DATABASE_URL)
        command.upgrade(cfg, "head")
    except Exception:
        Base.metadata.create_all(bind=test_engine)
    yield


@pytest.fixture(autouse=True)
def reset_security_state_per_test():
    """Keep tests isolated across rate limits, login lockouts, and mock emails."""
    rate_limiter.reset()
    brute_force_guard.reset()
    MockEmailProvider.clear_sent()
    yield


@pytest.fixture
def db_session():
    """Provides a transactional database session per test, rolled back afterwards."""
    connection = test_engine.connect()
    transaction = connection.begin()
    # Savepoints let application code commit and roll back as it does in production.
    session = TestingSessionLocal(bind=connection, join_transaction_mode="create_savepoint")

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    """
    TestClient with get_db overridden to use the isolated test database session.
    """
    def override_get_db():
        # Each real request has its own session, so it must not see cached objects here either.
        db_session.expire_all()
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, base_url="http://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()
