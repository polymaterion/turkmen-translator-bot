from aiogram import F, Router
from aiogram.types import Message

from app.handlers.common import get_user
from app.i18n import t


def build_router() -> Router:
    """Новый роутер на каждый вызов: роутер можно подключить только к одному диспетчеру."""
    router = Router(name="fallback")

    @router.message(F.text.startswith("/"))
    async def unknown_command(message: Message, db, settings):
        user = await get_user(db, message, settings)
        await message.answer(t(user["ui_lang"], "unknown_command"))

    @router.message()
    async def unsupported(message: Message, db, settings):
        if message.from_user is None:
            return
        user = await get_user(db, message, settings)
        await message.answer(t(user["ui_lang"], "unsupported"))

    return router
