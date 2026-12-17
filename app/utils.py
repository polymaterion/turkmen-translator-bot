from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def today_str(tz: str, now: datetime | None = None) -> str:
    """Текущая дата в часовом поясе tz (ключ дневного лимита)."""
    zone = ZoneInfo(tz)
    now = now or datetime.now(zone)
    return now.astimezone(zone).date().isoformat()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seconds_until_next(hour: int, tz: str, now: datetime | None = None) -> float:
    zone = ZoneInfo(tz)
    now = (now or datetime.now(zone)).astimezone(zone)
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def split_message(text: str, limit: int = 4096) -> list[str]:
    """Режет длинный текст на части под лимит сообщения Telegram."""
    parts: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        parts.append(text[:cut])
        text = text[cut:].lstrip()
    parts.append(text)
    return parts
