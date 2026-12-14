from unittest.mock import patch

import pytest

from app.core.config import Settings
from app.testing import prepare


@pytest.mark.parametrize("database", ["surpluslink", "postgres", "surpluslink_test_foo", 'surpluslink_test"; DROP DATABASE surpluslink;--'])
def test_test_database_name_is_restricted(database):
    settings = Settings(_env_file=None, postgres_password="test")
    with patch("app.testing.get_settings", return_value=settings), patch("app.testing.create_engine") as engine:
        with pytest.raises(ValueError):
            prepare(database)
        engine.assert_not_called()


def test_test_database_cannot_be_used_as_admin_configuration():
    settings = Settings(_env_file=None, postgres_password="test", postgres_db="surpluslink_test_123456abcdef")
    with patch("app.testing.get_settings", return_value=settings), patch("app.testing.create_engine") as engine:
        with pytest.raises(RuntimeError):
            prepare("surpluslink_test_abcdef123456")
        engine.assert_not_called()
