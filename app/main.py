import asyncio
import logging
from collections import defaultdict

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand

from app.backup import backup_loop
from app.config import Settings
from app.db import Database
from app.handlers import admin, fallback, translate, user
from app.services.notifier import AdminNotifier
from app.services.translator import Translator


def build_dispatcher(*, settings, db, translator, notifier) -> Dispatcher:
    dp = Dispatcher()
    dp.workflow_data.update(
        settings=settings, db=db, translator=translator, notifier=notifier,
        locks=defaultdict(asyncio.Lock),
    )
    # порядок важен: админ-команды, команды и кнопки, перевод, затем всё остальное
    dp.include_router(admin.build_router())
    dp.include_router(user.build_router())
    dp.include_router(translate.build_router())
    dp.include_router(fallback.build_router())
    return dp


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # не логируем запросы к API

    settings = Settings()
    db = Database(settings.db_path)
    await db.connect()
    translator = Translator(
        settings.tahrirchi_api_key, settings.api_url,
        settings.translation_model, settings.api_timeout,
    )
    bot = Bot(settings.bot_token)
    notifier = AdminNotifier(bot, settings.admin_id)
    dp = build_dispatcher(settings=settings, db=db, translator=translator, notifier=notifier)

    await bot.set_my_commands([
        BotCommand(command="start", description="Начать"),
        BotCommand(command="setlang", description="Выбрать направление перевода"),
        BotCommand(command="help", description="Справка"),
    ])
    backup_task = asyncio.create_task(
        backup_loop(settings.db_path, settings.backup_dir, settings.backup_keep,
                    settings.backup_hour, settings.timezone)
    )
    try:
        await dp.start_polling(bot)
    finally:
        backup_task.cancel()
        await translator.close()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
