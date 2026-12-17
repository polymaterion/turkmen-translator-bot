import asyncio
from collections import defaultdict

import pytest

from app.services import flow
from app.services.flow import Status, run_translation
from app.services.translator import TranslationError
from tests.fakes import FakeTranslator

UID = 10


async def make_user(db, direction="tk-ru"):
    await db.ensure_user(UID, "ru")
    if direction:
        await db.set_direction(UID, direction)


async def run(db, settings, translator, text, locks=None):
    return await run_translation(
        db=db, translator=translator, settings=settings,
        locks=locks if locks is not None else defaultdict(asyncio.Lock),
        user_id=UID, text=text,
    )


async def test_no_direction(db, settings):
    await make_user(db, direction=None)
    tr = FakeTranslator()
    res = await run(db, settings, tr, "Salam")
    assert res.status is Status.NO_DIRECTION
    assert tr.calls == []


async def test_success_spends_chars_and_saves_pair(db, settings):
    await make_user(db)
    tr = FakeTranslator(result="Привет")
    res = await run(db, settings, tr, "Salam")
    assert res.status is Status.OK
    assert res.translated == "Привет"
    assert res.remaining == 2500 - 5
    assert tr.calls == [("Salam", "tuk_Latn", "rus_Cyrl")]

    rows = await db.export_rows(include_exported=True)
    assert len(rows) == 1
    assert (rows[0]["source_lang"], rows[0]["target_lang"]) == ("tuk_Latn", "rus_Cyrl")
    assert rows[0]["source_text"] == "Salam" and rows[0]["translated_text"] == "Привет"
    assert rows[0]["model"] == "sayqalchi"


async def test_text_that_does_not_fit_is_rejected_whole(db, settings):
    await make_user(db)
    tr = FakeTranslator()
    await run(db, settings, tr, "a" * 2000)
    calls_before = len(tr.calls)

    res = await run(db, settings, tr, "b" * 501)  # осталось 500
    assert res.status is Status.LIMIT
    assert res.remaining == 500
    assert len(tr.calls) == calls_before  # в API не ходили
    assert await db.get_used(UID, flow.today_str(settings.timezone)) == 2000


async def test_exact_remaining_is_allowed(db, settings):
    await make_user(db)
    tr = FakeTranslator()
    await run(db, settings, tr, "a" * 2000)
    res = await run(db, settings, tr, "b" * 500)
    assert res.status is Status.OK
    assert res.remaining == 0


async def test_limit_resets_on_new_day(db, settings, monkeypatch):
    await make_user(db)
    tr = FakeTranslator()
    monkeypatch.setattr(flow, "today_str", lambda tz: "2026-12-17")
    assert (await run(db, settings, tr, "a" * 2500)).status is Status.OK
    assert (await run(db, settings, tr, "x")).status is Status.LIMIT

    monkeypatch.setattr(flow, "today_str", lambda tz: "2026-12-18")
    res = await run(db, settings, tr, "x")
    assert res.status is Status.OK
    assert res.remaining == 2499


async def test_api_error_does_not_spend_limit_or_save(db, settings):
    await make_user(db)
    tr = FakeTranslator(error=TranslationError("server", "HTTP 503", 503))
    res = await run(db, settings, tr, "Salam")
    assert res.status is Status.API_ERROR
    assert res.error.kind == "server"
    assert await db.get_used(UID, flow.today_str(settings.timezone)) == 0
    assert await db.export_rows(include_exported=True) == []


async def test_wrong_script_does_not_call_api_or_spend(db, settings):
    await make_user(db, "tk-en")
    tr = FakeTranslator()
    res = await run(db, settings, tr, "Привет, мир")
    assert res.status is Status.WRONG_SCRIPT
    assert tr.calls == []
    assert await db.get_used(UID, flow.today_str(settings.timezone)) == 0


async def test_too_long_and_empty(db, settings):
    await make_user(db)
    tr = FakeTranslator()
    assert (await run(db, settings, tr, "a" * 5001)).status is Status.TOO_LONG
    assert (await run(db, settings, tr, "   \n ")).status is Status.EMPTY
    assert tr.calls == []


async def test_parallel_messages_cannot_exceed_limit(db, settings):
    await make_user(db)
    tr = FakeTranslator(delay=0.01)
    locks = defaultdict(asyncio.Lock)
    results = await asyncio.gather(*[run(db, settings, tr, "a" * 600, locks) for _ in range(6)])
    ok = [r for r in results if r.status is Status.OK]
    rejected = [r for r in results if r.status is Status.LIMIT]
    assert len(ok) == 4 and len(rejected) == 2  # 4 * 600 = 2400 <= 2500
    assert await db.get_used(UID, flow.today_str(settings.timezone)) == 2400
