"""Create/migrate a dedicated test database; never recreate development storage."""
from sqlalchemy import create_engine, text
from alembic import command
from alembic.config import Config
import re

from app.core.config import get_settings

TEST_DATABASE = "surpluslink_test"


def prepare(database=TEST_DATABASE):
    import os
    settings = get_settings()
    if not re.fullmatch(r"surpluslink_test(?:_[0-9a-f]{12})?", database):
        raise ValueError("Only dedicated test database names are allowed")
    if (settings.sqlalchemy_url.database or "").startswith(TEST_DATABASE):
        raise RuntimeError("Run preparation with development settings, not test settings")
    engine = create_engine(settings.sqlalchemy_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        if not connection.execute(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": database}).scalar():
            # Identifier is restricted by the full-match allowlist above.
            connection.execute(text(f'CREATE DATABASE "{database}"'))
    engine.dispose()
    os.environ["DATABASE_URL"] = settings.sqlalchemy_url.set(database=database).render_as_string(hide_password=False)
    get_settings.cache_clear()
    command.upgrade(Config("alembic.ini"), "head")
    print(f"Dedicated test database migrated: {database}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=TEST_DATABASE)
    prepare(parser.parse_args().database)
