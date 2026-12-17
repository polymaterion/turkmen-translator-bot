import csv
import io

from app.export import COLUMNS, build_csv_chunks


def row(i, src="Salam", dst="Привет"):
    return {"id": i, "source_lang": "tuk_Latn", "target_lang": "rus_Cyrl",
            "source_text": src, "translated_text": dst, "model": "sayqalchi",
            "created_at": "2026-12-17T10:00:00+00:00"}


def parse(data: bytes):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def test_single_chunk_columns_and_no_user_id():
    rows = [row(1), row(2, 'text, with "quotes"\nand newline', "перевод")]
    [(data, ids)] = build_csv_chunks(rows, 10_000)
    assert ids == [1, 2]
    parsed = parse(data)
    assert list(parsed[0].keys()) == COLUMNS
    assert "user_id" not in parsed[0]
    assert parsed[1]["source_text"] == 'text, with "quotes"\nand newline'
    assert data.startswith("\ufeff".encode("utf-8"))


def test_split_into_parts_under_limit_without_loss():
    rows = [row(i, "a" * 100, "б" * 100) for i in range(1, 51)]
    chunks = build_csv_chunks(rows, 2000)
    assert len(chunks) > 1
    assert all(len(data) <= 2000 for data, _ in chunks)
    all_ids = [i for _, ids in chunks for i in ids]
    assert all_ids == list(range(1, 51))
    assert sum(len(parse(d)) for d, _ in chunks) == 50


def test_empty_rows_give_no_chunks():
    assert build_csv_chunks([], 1000) == []


async def test_export_marks_only_new(db):
    await db.ensure_user(1, "ru")
    for text in ("a", "b"):
        await db.record_translation(user_id=1, source_lang="tuk_Latn", target_lang="eng_Latn",
                                    source_text=text, translated_text=text.upper(),
                                    model="sayqalchi", day="2026-12-17")
    new = await db.export_rows()
    assert len(new) == 2
    await db.mark_exported([r["id"] for r in new])
    assert await db.export_rows() == []
    assert len(await db.export_rows(include_exported=True)) == 2

    await db.record_translation(user_id=1, source_lang="eng_Latn", target_lang="tuk_Latn",
                                source_text="c", translated_text="C",
                                model="sayqalchi", day="2026-12-17")
    assert [r["source_text"] for r in await db.export_rows()] == ["c"]
    only_pair = await db.export_rows(("tuk_Latn", "eng_Latn"), include_exported=True)
    assert [r["source_text"] for r in only_pair] == ["a", "b"]
