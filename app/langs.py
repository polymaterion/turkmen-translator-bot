from dataclasses import dataclass

TK = "tuk_Latn"
EN = "eng_Latn"
RU = "rus_Cyrl"
SUPPORTED = (TK, EN, RU)


@dataclass(frozen=True)
class Direction:
    key: str
    source: str
    target: str
    label: str


DIRECTIONS: dict[str, Direction] = {
    d.key: d
    for d in (
        Direction("tk-en", TK, EN, "🇹🇲 Türkmençe → 🇬🇧 English"),
        Direction("en-tk", EN, TK, "🇬🇧 English → 🇹🇲 Türkmençe"),
        Direction("tk-ru", TK, RU, "🇹🇲 Türkmençe → 🇷🇺 Русский"),
        Direction("ru-tk", RU, TK, "🇷🇺 Русский → 🇹🇲 Türkmençe"),
    )
}
BY_LABEL: dict[str, Direction] = {d.label: d for d in DIRECTIONS.values()}
