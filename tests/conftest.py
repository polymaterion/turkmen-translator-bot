import pytest
import pytest_asyncio

from app.config import Settings
from app.db import Database


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        bot_token="123:ABC",
        tahrirchi_api_key="KEY",
        admin_id=1,
        daily_char_limit=2500,
        db_path=str(tmp_path / "t.db"),
        backup_dir=str(tmp_path / "backups"),
    )


@pytest_asyncio.fixture
async def db(settings):
    database = Database(settings.db_path)
    await database.connect()
    yield database
    await database.close()
