import asyncio
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

from app.utils import seconds_until_next

log = logging.getLogger(__name__)


def make_backup(db_path: str, backup_dir: str, keep: int) -> Path:
    """Безопасная копия SQLite (через backup API) и удаление старых копий."""
    folder = Path(backup_dir)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"bot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    for old in sorted(folder.glob("bot_*.db"))[:-keep]:
        old.unlink(missing_ok=True)
    return dest


async def backup_loop(db_path: str, backup_dir: str, keep: int, hour: int, tz: str) -> None:
    while True:
        await asyncio.sleep(seconds_until_next(hour, tz))
        try:
            dest = await asyncio.to_thread(make_backup, db_path, backup_dir, keep)
            log.info("backup created: %s", dest)
        except Exception:
            log.exception("backup failed")
