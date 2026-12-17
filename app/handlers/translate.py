import logging

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.types import Message

from app.handlers.common import get_user
from app.handlers.user import direction_keyboard
from app.i18n import t
from app.services.flow import Status, run_translation
from app.utils import split_message

log = logging.getLogger(__name__)

NOTIFY_KINDS = {"auth", "balance"}  # ошибки, о которых нужно сразу узнать админу


def build_router() -> Router:
    """Новый роутер на каждый вызов: роутер можно подключить только к одному диспетчеру."""
    router = Router(name="translate")

    @router.message(F.text, ~F.text.startswith("/"))
    async def on_text(message: Message, db, translator, settings, locks, notifier):
        user = await get_user(db, message, settings)
        lang = user["ui_lang"]

        await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)
        res = await run_translation(
            db=db, translator=translator, settings=settings, locks=locks,
            user_id=user["user_id"], text=message.text,
        )

        if res.status is Status.OK:
            for part in split_message(res.translated):
                await message.answer(part)
        elif res.status is Status.NO_DIRECTION:
            await message.answer(t(lang, "need_direction"), reply_markup=direction_keyboard())
        elif res.status is Status.EMPTY:
            await message.answer(t(lang, "empty"))
        elif res.status is Status.TOO_LONG:
            await message.answer(t(lang, "too_long", max=settings.max_text_chars))
        elif res.status is Status.WRONG_SCRIPT:
            await message.answer(t(lang, "wrong_script"))
        elif res.status is Status.LIMIT:
            await message.answer(
                t(lang, "limit", n=res.length, remaining=res.remaining,
                  limit=settings.daily_char_limit, tz=settings.timezone)
            )
        else:  # API_ERROR
            err = res.error
            log.warning("translation failed: kind=%s status=%s", err.kind, err.status)
            await message.answer(t(lang, "api_error"))
            if err.kind in NOTIFY_KINDS:
                await notifier.notify(
                    f"api_{err.kind}",
                    f"⚠️ Ошибка Tahrirchi API: {err.kind} (HTTP {err.status}). "
                    f"{err.message[:300]}\nПроверьте ключ и баланс.",
                )

    return router
