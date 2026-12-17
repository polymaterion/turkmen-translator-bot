from aiogram.types import Message

from app.i18n import pick_ui_lang


async def get_user(db, message: Message, settings):
    """Гарантирует запись пользователя и возвращает её (язык интерфейса берётся из language_code)."""
    code = message.from_user.language_code if message.from_user else None
    return await db.ensure_user(message.from_user.id, pick_ui_lang(code, settings.default_ui_lang))
