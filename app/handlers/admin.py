import logging
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command, CommandObject, Filter
from aiogram.types import BufferedInputFile, Message

from app.export import build_csv_chunks
from app.langs import SUPPORTED
from app.utils import today_str

log = logging.getLogger(__name__)


class IsAdmin(Filter):
    async def __call__(self, message: Message, settings) -> bool:
        return bool(message.from_user) and message.from_user.id == settings.admin_id


def build_router() -> Router:
    """Новый роутер на каждый вызов: роутер можно подключить только к одному диспетчеру."""
    router = Router(name="admin")

    @router.message(Command("stats"), IsAdmin())
    async def cmd_stats(message: Message, db, settings):
        s = await db.stats(today_str(settings.timezone))
        price = settings.price_per_char_uzs
        await message.answer(
            "📊 Статистика\n"
            f"Пользователей: {s['users']}\n"
            f"Сегодня: {s['today_count']} переводов, {s['today_chars']} символов "
            f"(≈ {s['today_chars'] * price:.0f} UZS)\n"
            f"Всего: {s['total_count']} переводов, {s['total_chars']} символов "
            f"(≈ {s['total_chars'] * price:.0f} UZS)\n"
            f"Расходы оценены по {price} UZS за символ."
        )

    @router.message(Command("export"), IsAdmin())
    async def cmd_export(message: Message, command: CommandObject, db, settings):
        args = (command.args or "").split()
        include_all = any(a.lower() == "all" for a in args)
        langs = [a for a in args if a.lower() != "all"]

        pair = None
        if langs:
            if len(langs) != 2 or any(code not in SUPPORTED for code in langs):
                await message.answer(
                    "Использование:\n/export — только новые записи\n/export all — все записи\n"
                    "/export tuk_Latn rus_Cyrl — только пара (можно добавить all)\n"
                    f"Коды языков: {', '.join(SUPPORTED)}"
                )
                return
            pair = (langs[0], langs[1])

        rows = await db.export_rows(pair, include_all)
        if not rows:
            await message.answer("Нет записей для выгрузки.")
            return

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
        chunks = build_csv_chunks(rows, settings.export_chunk_bytes)
        for i, (data, ids) in enumerate(chunks, start=1):
            await message.answer_document(
                BufferedInputFile(data, filename=f"translations_{stamp}_part{i}.csv"),
                caption=f"Часть {i} из {len(chunks)}: {len(ids)} пар",
            )
            await db.mark_exported(ids)  # помечаем только после успешной отправки

    return router
