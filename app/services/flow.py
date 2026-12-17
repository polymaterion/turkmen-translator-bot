import asyncio
from dataclasses import dataclass
from enum import Enum

from app.config import Settings
from app.db import Database
from app.langs import DIRECTIONS, Direction
from app.scriptcheck import is_wrong_script
from app.services.translator import TranslationError
from app.utils import today_str


class Status(str, Enum):
    OK = "ok"
    NO_DIRECTION = "no_direction"
    EMPTY = "empty"
    TOO_LONG = "too_long"
    WRONG_SCRIPT = "wrong_script"
    LIMIT = "limit"
    API_ERROR = "api_error"


@dataclass
class FlowResult:
    status: Status
    translated: str | None = None
    remaining: int | None = None
    length: int = 0
    error: TranslationError | None = None
    direction: Direction | None = None


async def run_translation(*, db: Database, translator, settings: Settings,
                          locks: dict[int, asyncio.Lock], user_id: int, text: str) -> FlowResult:
    user = await db.get_user(user_id)
    direction = DIRECTIONS.get(user["direction"]) if user and user["direction"] else None
    if direction is None:
        return FlowResult(Status.NO_DIRECTION)

    text = text.strip()
    if not text:
        return FlowResult(Status.EMPTY, direction=direction)
    n = len(text)
    if n > settings.max_text_chars:
        return FlowResult(Status.TOO_LONG, length=n, direction=direction)
    if is_wrong_script(text, direction.source):
        return FlowResult(Status.WRONG_SCRIPT, length=n, direction=direction)

    # блокировка на пользователя: параллельные сообщения не обойдут лимит
    async with locks[user_id]:
        day = today_str(settings.timezone)
        remaining = settings.daily_char_limit - await db.get_used(user_id, day)
        if n > remaining:
            return FlowResult(Status.LIMIT, remaining=max(remaining, 0), length=n, direction=direction)
        try:
            translated = await translator.translate(text, direction.source, direction.target)
        except TranslationError as exc:
            return FlowResult(Status.API_ERROR, error=exc, length=n, direction=direction)
        await db.record_translation(
            user_id=user_id,
            source_lang=direction.source,
            target_lang=direction.target,
            source_text=text,
            translated_text=translated,
            model=settings.translation_model,
            day=day,
        )
    return FlowResult(Status.OK, translated=translated, remaining=remaining - n,
                      length=n, direction=direction)
