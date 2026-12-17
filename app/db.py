import asyncio
import os
from typing import Iterable

import aiosqlite

from app.utils import utc_now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id    INTEGER PRIMARY KEY,
    direction  TEXT,
    ui_lang    TEXT NOT NULL DEFAULT 'ru',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS usage (
    user_id INTEGER NOT NULL,
    day     TEXT NOT NULL,
    chars   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day)
);

CREATE TABLE IF NOT EXISTS translations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    source_lang     TEXT NOT NULL,
    target_lang     TEXT NOT NULL,
    source_text     TEXT NOT NULL,
    translated_text TEXT NOT NULL,
    chars           INTEGER NOT NULL,
    model           TEXT NOT NULL,
    day             TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    exported_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_tr_pair     ON translations (source_lang, target_lang);
CREATE INDEX IF NOT EXISTS idx_tr_user     ON translations (user_id);
CREATE INDEX IF NOT EXISTS idx_tr_day      ON translations (day);
CREATE INDEX IF NOT EXISTS idx_tr_exported ON translations (exported_at);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        self._conn: aiosqlite.Connection | None = None
        self._lock = asyncio.Lock()  # сериализует записи с общей транзакцией

    async def connect(self) -> None:
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.executescript(SCHEMA)
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def _fetchone(self, sql: str, params: Iterable = ()):
        async with self._conn.execute(sql, tuple(params)) as cur:
            return await cur.fetchone()

    async def _fetchall(self, sql: str, params: Iterable = ()):
        async with self._conn.execute(sql, tuple(params)) as cur:
            return await cur.fetchall()

    # --- пользователи ---------------------------------------------------

    async def get_user(self, user_id: int):
        return await self._fetchone("SELECT * FROM users WHERE user_id = ?", (user_id,))

    async def ensure_user(self, user_id: int, ui_lang: str):
        async with self._lock:
            await self._conn.execute(
                "INSERT OR IGNORE INTO users (user_id, ui_lang, created_at) VALUES (?, ?, ?)",
                (user_id, ui_lang, utc_now_iso()),
            )
            await self._conn.commit()
        return await self.get_user(user_id)

    async def upsert_user(self, user_id: int, ui_lang: str) -> None:
        async with self._lock:
            await self._conn.execute(
                "INSERT INTO users (user_id, ui_lang, created_at) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET ui_lang = excluded.ui_lang",
                (user_id, ui_lang, utc_now_iso()),
            )
            await self._conn.commit()

    async def set_direction(self, user_id: int, direction_key: str) -> None:
        async with self._lock:
            await self._conn.execute(
                "UPDATE users SET direction = ? WHERE user_id = ?", (direction_key, user_id)
            )
            await self._conn.commit()

    # --- лимиты ---------------------------------------------------------

    async def get_used(self, user_id: int, day: str) -> int:
        row = await self._fetchone(
            "SELECT chars FROM usage WHERE user_id = ? AND day = ?", (user_id, day)
        )
        return int(row["chars"]) if row else 0

    async def record_translation(
        self,
        *,
        user_id: int,
        source_lang: str,
        target_lang: str,
        source_text: str,
        translated_text: str,
        model: str,
        day: str,
    ) -> None:
        """Сохраняет перевод и списывает символы одной транзакцией."""
        chars = len(source_text)
        async with self._lock:
            await self._conn.execute(
                "INSERT INTO translations (user_id, source_lang, target_lang, source_text, "
                "translated_text, chars, model, day, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (user_id, source_lang, target_lang, source_text, translated_text,
                 chars, model, day, utc_now_iso()),
            )
            await self._conn.execute(
                "INSERT INTO usage (user_id, day, chars) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id, day) DO UPDATE SET chars = chars + excluded.chars",
                (user_id, day, chars),
            )
            await self._conn.commit()

    # --- статистика и выгрузка -----------------------------------------

    async def stats(self, day: str) -> dict:
        users = (await self._fetchone("SELECT COUNT(*) AS c FROM users"))["c"]
        today = await self._fetchone(
            "SELECT COUNT(*) AS n, COALESCE(SUM(chars), 0) AS s FROM translations WHERE day = ?",
            (day,),
        )
        total = await self._fetchone(
            "SELECT COUNT(*) AS n, COALESCE(SUM(chars), 0) AS s FROM translations"
        )
        return {
            "users": users,
            "today_count": today["n"], "today_chars": today["s"],
            "total_count": total["n"], "total_chars": total["s"],
        }

    async def export_rows(self, pair: tuple[str, str] | None = None, include_exported: bool = False):
        sql = (
            "SELECT id, source_lang, target_lang, source_text, translated_text, model, created_at "
            "FROM translations WHERE 1 = 1"
        )
        params: list = []
        if not include_exported:
            sql += " AND exported_at IS NULL"
        if pair:
            sql += " AND source_lang = ? AND target_lang = ?"
            params += [pair[0], pair[1]]
        sql += " ORDER BY id"
        return await self._fetchall(sql, params)

    async def mark_exported(self, ids: list[int]) -> None:
        if not ids:
            return
        stamp = utc_now_iso()
        async with self._lock:
            for i in range(0, len(ids), 500):
                batch = ids[i:i + 500]
                marks = ",".join("?" * len(batch))
                await self._conn.execute(
                    f"UPDATE translations SET exported_at = ? "
                    f"WHERE exported_at IS NULL AND id IN ({marks})",
                    [stamp, *batch],
                )
            await self._conn.commit()
