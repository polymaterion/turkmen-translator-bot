import unicodedata

from app.langs import TK


def count_scripts(text: str) -> tuple[int, int]:
    """Возвращает (кириллических букв, латинских букв)."""
    cyr = lat = 0
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        if name.startswith("CYRILLIC"):
            cyr += 1
        elif name.startswith("LATIN"):
            lat += 1
    return cyr, lat


def is_wrong_script(text: str, source_lang: str) -> bool:
    """У туркменского нет кириллицы: если исходный язык туркменский,
    а кириллицы в тексте больше, чем латиницы, направление выбрано неверно."""
    if source_lang != TK:
        return False
    cyr, lat = count_scripts(text)
    return cyr > lat
