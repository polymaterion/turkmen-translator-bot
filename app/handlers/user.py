from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove

from app.handlers.common import get_user
from app.i18n import pick_ui_lang, t
from app.langs import BY_LABEL, DIRECTIONS
from app.utils import today_str


def direction_keyboard() -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=d.label)] for d in DIRECTIONS.values()]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, one_time_keyboard=True)


def build_router() -> Router:
    """Новый роутер на каждый вызов: роутер можно подключить только к одному диспетчеру."""
    router = Router(name="user")

    @router.message(CommandStart())
    async def cmd_start(message: Message, db, settings):
        lang = pick_ui_lang(message.from_user.language_code, settings.default_ui_lang)
        await db.upsert_user(message.from_user.id, lang)
        await message.answer(
            t(lang, "start", limit=settings.daily_char_limit), reply_markup=direction_keyboard()
        )

    @router.message(Command("setlang"))
    async def cmd_setlang(message: Message, db, settings):
        user = await get_user(db, message, settings)
        await message.answer(t(user["ui_lang"], "choose_direction"), reply_markup=direction_keyboard())

    @router.message(Command("help"))
    async def cmd_help(message: Message, db, settings):
        user = await get_user(db, message, settings)
        lang = user["ui_lang"]
        direction = DIRECTIONS.get(user["direction"]) if user["direction"] else None
        used = await db.get_used(user["user_id"], today_str(settings.timezone))
        await message.answer(
            t(
                lang, "help",
                label=direction.label if direction else t(lang, "no_direction"),
                remaining=max(settings.daily_char_limit - used, 0),
                limit=settings.daily_char_limit,
                tz=settings.timezone,
            )
        )

    @router.message(F.text.in_(set(BY_LABEL)))
    async def on_direction_chosen(message: Message, db, settings):
        user = await get_user(db, message, settings)
        direction = BY_LABEL[message.text]
        await db.set_direction(user["user_id"], direction.key)
        used = await db.get_used(user["user_id"], today_str(settings.timezone))
        await message.answer(
            t(
                user["ui_lang"], "direction_set",
                label=direction.label,
                remaining=max(settings.daily_char_limit - used, 0),
                limit=settings.daily_char_limit,
            ),
            reply_markup=ReplyKeyboardRemove(),
        )

    return router
