import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from app.backup import make_backup
from app.i18n import pick_ui_lang, t
from app.services.notifier import AdminNotifier
from app.utils import seconds_until_next, split_message, today_str

ASH = "Asia/Ashgabat"


def test_today_str_uses_timezone():
    now = datetime(2026, 12, 17, 20, 0, tzinfo=ZoneInfo("UTC"))  # 01:00 18 декабря в Ашхабаде
    assert today_str(ASH, now) == "2026-12-18"


def test_seconds_until_next_backup():
    now = datetime(2026, 12, 17, 2, 0, tzinfo=ZoneInfo(ASH))
    assert seconds_until_next(3, ASH, now) == 3600
    now = datetime(2026, 12, 17, 4, 0, tzinfo=ZoneInfo(ASH))
    assert seconds_until_next(3, ASH, now) == 23 * 3600


def test_split_message():
    text = ("слово " * 1000).strip()
    parts = split_message(text, 100)
    assert all(len(p) <= 100 for p in parts)
    assert " ".join(parts).split() == text.split()


def test_ui_lang_selection():
    assert pick_ui_lang("en-US") == "en"
    assert pick_ui_lang("ru") == "ru"
    assert pick_ui_lang("tr") == "ru"
    assert pick_ui_lang(None) == "ru"
    assert "10" in t("en", "limit", n=10, remaining=1, limit=2, tz="X")


async def test_notifier_throttles():
    sent = []

    class Bot:
        async def send_message(self, chat_id, text):
            sent.append((chat_id, text))

    now = [0.0]
    n = AdminNotifier(Bot(), 1, throttle=3600, clock=lambda: now[0])
    assert await n.notify("k", "a") is True
    assert await n.notify("k", "b") is False
    assert await n.notify("other", "c") is True
    now[0] = 3601
    assert await n.notify("k", "d") is True
    assert [s[1] for s in sent] == ["a", "c", "d"]


def test_backup_keeps_only_latest(tmp_path):
    db_file = tmp_path / "bot.db"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE t (x)")
    conn.execute("INSERT INTO t VALUES (1)")
    conn.commit()
    conn.close()

    folder = tmp_path / "bk"
    folder.mkdir()
    for i in range(9):
        (folder / f"bot_20200101_00000{i}.db").write_bytes(b"old")
    dest = make_backup(str(db_file), str(folder), keep=7)

    files = sorted(folder.glob("bot_*.db"))
    assert len(files) == 7 and dest in files
    assert sqlite3.connect(dest).execute("SELECT x FROM t").fetchone() == (1,)
