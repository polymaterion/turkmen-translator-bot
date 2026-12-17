"""Сквозная проверка: Update -> роутеры -> ответы бота (без сети и настоящего Telegram)."""
from datetime import datetime

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendChatAction, SendDocument, SendMessage, SetMyCommands
from aiogram.types import Chat, Message, MessageEntity, Update, User

from app.main import build_dispatcher
from app.services.notifier import AdminNotifier
from app.services.translator import TranslationError
from tests.fakes import FakeTranslator

ADMIN = 1
USER = 5


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.sent: list = []

    async def close(self):
        pass

    async def stream_content(self, *a, **kw):
        yield b""

    async def make_request(self, bot, method, timeout=None):
        self.sent.append(method)
        if isinstance(method, (SendMessage, SendDocument)):
            return Message(message_id=len(self.sent), date=datetime.now(),
                           chat=Chat(id=1, type="private"))
        return True


class Harness:
    def __init__(self, settings, db, translator):
        self.session = FakeSession()
        self.bot = Bot("123:ABC", session=self.session)
        notifier = AdminNotifier(self.bot, settings.admin_id)
        self.dp = build_dispatcher(settings=settings, db=db, translator=translator, notifier=notifier)
        self.n = 0

    async def say(self, user_id, text, lang="ru"):
        self.n += 1
        entities = None
        if text.startswith("/"):
            entities = [MessageEntity(type="bot_command", offset=0, length=len(text.split()[0]))]
        msg = Message(
            message_id=self.n, date=datetime.now(), chat=Chat(id=user_id, type="private"),
            from_user=User(id=user_id, is_bot=False, first_name="T", language_code=lang),
            text=text, entities=entities,
        )
        before = len(self.session.sent)
        await self.dp.feed_update(self.bot, Update(update_id=self.n, message=msg))
        return [m for m in self.session.sent[before:] if isinstance(m, (SendMessage, SendDocument))]


@pytest.fixture
def make(settings, db):
    def _make(translator=None):
        return Harness(settings, db, translator or FakeTranslator(result="Hello"))
    return _make


async def test_full_user_journey(make):
    tr = FakeTranslator(result="Hello")
    h = make(tr)

    [m] = await h.say(USER, "/start")
    assert "Привет" in m.text and m.reply_markup is not None
    assert len(m.reply_markup.keyboard) == 4  # 4 направления

    [m] = await h.say(USER, "Salam")  # направление не выбрано
    assert "направление" in m.text and tr.calls == []

    [m] = await h.say(USER, "🇹🇲 Türkmençe → 🇬🇧 English")
    assert "Осталось сегодня: 2500" in m.text

    [m] = await h.say(USER, "Salam")
    assert m.text == "Hello"
    assert tr.calls == [("Salam", "tuk_Latn", "eng_Latn")]

    [m] = await h.say(USER, "/help")
    assert "Осталось сегодня: 2495" in m.text

    [m] = await h.say(USER, "Привет")  # кириллица при туркменском источнике
    assert "кириллицей" in m.text and len(tr.calls) == 1


async def test_setlang_shows_keyboard_and_english_ui(make):
    h = make()
    [m] = await h.say(USER, "/setlang", lang="en")
    assert "Choose" in m.text and len(m.reply_markup.keyboard) == 4


async def test_unknown_command_and_non_text(make):
    h = make()
    [m] = await h.say(USER, "/whatever")
    assert "Неизвестная команда" in m.text


async def test_admin_commands_hidden_from_regular_users(make):
    h = make()
    [m] = await h.say(USER, "/stats")
    assert "Неизвестная команда" in m.text
    [m] = await h.say(USER, "/export")
    assert "Неизвестная команда" in m.text


async def test_admin_stats_and_export(make):
    h = make(FakeTranslator(result="Hello"))
    await h.say(ADMIN, "/start")
    await h.say(ADMIN, "🇹🇲 Türkmençe → 🇬🇧 English")
    await h.say(ADMIN, "Salam")

    [m] = await h.say(ADMIN, "/stats")
    assert "Пользователей: 1" in m.text and "Всего: 1 переводов, 5 символов" in m.text

    [doc] = await h.say(ADMIN, "/export")
    assert isinstance(doc, SendDocument)
    data = doc.document.data.decode("utf-8-sig")
    assert "tuk_Latn,eng_Latn,Salam,Hello,sayqalchi" in data and "user_id" not in data

    [m] = await h.say(ADMIN, "/export")  # новых больше нет
    assert "Нет записей" in m.text
    [doc] = await h.say(ADMIN, "/export all")
    assert isinstance(doc, SendDocument)
    [m] = await h.say(ADMIN, "/export xx yy")
    assert "Использование" in m.text


async def test_api_balance_error_notifies_admin_once(make):
    err = TranslationError("balance", "no money", 402)
    h = make(FakeTranslator(error=err))
    await h.say(USER, "/start")
    await h.say(USER, "🇹🇲 Türkmençe → 🇷🇺 Русский")

    sent = await h.say(USER, "Salam")
    assert any(isinstance(m, SendMessage) and m.chat_id == USER and "недоступен" in m.text for m in sent)
    assert any(isinstance(m, SendMessage) and m.chat_id == ADMIN for m in sent)

    sent = await h.say(USER, "Salam")  # повторная ошибка: админа не спамим
    assert not any(m.chat_id == ADMIN for m in sent)
