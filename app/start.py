"""Production entrypoint: migrate, seed demo data when enabled, then serve.

Any failure stops startup, so the host keeps the previous release running.
"""
import os
import sys

from alembic import command
from alembic.config import Config

from app.core.config import get_settings
from app.db.session import create_session_factory
from app.seed import seed
from app.services.deal_service import expire_unpaid
from app.services.demo_data import renew_demo_data


def prepare() -> None:
    command.upgrade(Config("alembic.ini"), "head")
    settings = get_settings()
    if settings.demo_mode:
        engine, factory = create_session_factory(settings)
        try:
            with factory.begin() as session:
                seed(session)
                renew_demo_data(session)
            with factory() as session:
                expire_unpaid(session)
        finally:
            engine.dispose()


def main() -> None:
    prepare()
    port = os.environ.get("PORT", "8000")
    # exec replaces this process, so the server receives the host's stop signal.
    os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "app.main:create_app",
                              "--factory", "--host", "0.0.0.0", "--port", port])


if __name__ == "__main__":
    main()
