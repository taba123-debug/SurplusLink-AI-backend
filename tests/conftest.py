import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from auth_helpers import SECRET, add_sessions


@pytest.fixture(scope="session")
def db_engine():
    import subprocess
    import sys
    from uuid import uuid4
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.core.config import get_settings
    from app.seed import seed
    # Fresh fixtures per run: idempotent demo seeding intentionally preserves
    # old records, including expired dates, and must not be used to reset them.
    database = f"surpluslink_test_{uuid4().hex[:12]}"
    subprocess.run([sys.executable, "-m", "app.testing", "--database", database], check=True)
    url = get_settings().sqlalchemy_url.set(database=database)
    assert url.database == database
    engine = create_engine(url, pool_size=3, max_overflow=2)
    try:
        with Session(engine) as session, session.begin():
            seed(session)
            add_sessions(session)
        yield engine
    finally:
        engine.dispose()
        # Drop only this run's generated database, never existing demo storage.
        import re
        assert re.fullmatch(r"surpluslink_test_[0-9a-f]{12}", database)
        admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
        try:
            with admin.connect() as connection:
                connection.execute(text(f'DROP DATABASE "{database}"'))
        finally:
            admin.dispose()


@pytest.fixture
def db(db_engine):
    from sqlalchemy.orm import Session
    with db_engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        yield session
        session.close()
        transaction.rollback()


@pytest.fixture
def market_client(app, client, db):
    from app.api.dependencies import get_db
    app.dependency_overrides[get_db] = lambda: db
    return client


@pytest.fixture
def app():
    return create_app(Settings(_env_file=None, postgres_password="test-password", jwt_secret=SECRET,
                               docs_username=None, docs_password=None, debug=True))


@pytest.fixture
def client(app):
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.clear()
