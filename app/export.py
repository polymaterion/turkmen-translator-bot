import csv
import io

COLUMNS = ["source_lang", "target_lang", "source_text", "translated_text", "model", "created_at"]
BOM = "\ufeff"  # чтобы Excel правильно открывал UTF-8


def _line(values) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerow(values)
    return buf.getvalue()


def build_csv_chunks(rows, max_bytes: int) -> list[tuple[bytes, list[int]]]:
    """Делит строки на CSV-файлы не больше max_bytes. user_id в файл не попадает.
    Возвращает список (содержимое файла, id записей в нём)."""
    header = _line(COLUMNS)
    base_size = len((BOM + header).encode("utf-8"))

    chunks: list[tuple[bytes, list[int]]] = []
    lines = [header]
    ids: list[int] = []
    size = base_size

    def flush() -> None:
        chunks.append(((BOM + "".join(lines)).encode("utf-8"), list(ids)))

    for row in rows:
        line = _line([row[c] for c in COLUMNS])
        line_size = len(line.encode("utf-8"))
        if ids and size + line_size > max_bytes:
            flush()
            lines, ids, size = [header], [], base_size
        lines.append(line)
        ids.append(row["id"])
        size += line_size
    if ids:
        flush()
    return chunks
