TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "start": (
            "Привет! Я перевожу между туркменским, русским и английским.\n\n"
            "Выберите направление перевода кнопкой ниже, затем отправьте текст. "
            "Сменить направление можно командой /setlang.\n\n"
            "Лимит: {limit} символов в сутки."
        ),
        "choose_direction": "Выберите направление перевода:",
        "need_direction": "Сначала выберите направление перевода:",
        "direction_set": (
            "Направление: {label}\n"
            "Отправьте текст для перевода. Осталось сегодня: {remaining} из {limit} символов."
        ),
        "help": (
            "Отправьте текст, и я переведу его в выбранном направлении.\n\n"
            "Команды:\n/setlang — выбрать направление\n/help — справка\n\n"
            "Направление: {label}\n"
            "Осталось сегодня: {remaining} из {limit} символов "
            "(сброс в 00:00, {tz})."
        ),
        "no_direction": "не выбрано",
        "empty": "Отправьте текст для перевода.",
        "unsupported": "Я понимаю только текстовые сообщения.",
        "unknown_command": "Неизвестная команда. Доступно: /setlang, /help.",
        "too_long": "Текст слишком длинный (максимум {max} символов). Сократите его и отправьте снова.",
        "wrong_script": (
            "Выбрано направление с туркменского, но текст написан кириллицей. "
            "Туркменский пишется латиницей. Проверьте текст или смените направление: /setlang.\n"
            "Лимит не потрачен."
        ),
        "limit": (
            "Не хватает дневного лимита: в тексте {n} символов, а осталось {remaining} из {limit}. "
            "Сократите текст или попробуйте завтра (сброс в 00:00, {tz})."
        ),
        "api_error": "Перевод временно недоступен. Попробуйте чуть позже. Лимит не потрачен.",
    },
    "en": {
        "start": (
            "Hi! I translate between Turkmen, Russian and English.\n\n"
            "Pick a translation direction with the buttons below, then send your text. "
            "You can change the direction anytime with /setlang.\n\n"
            "Limit: {limit} characters per day."
        ),
        "choose_direction": "Choose the translation direction:",
        "need_direction": "Please choose the translation direction first:",
        "direction_set": (
            "Direction: {label}\n"
            "Send the text to translate. Left today: {remaining} of {limit} characters."
        ),
        "help": (
            "Send text and I will translate it in the selected direction.\n\n"
            "Commands:\n/setlang — choose direction\n/help — this help\n\n"
            "Direction: {label}\n"
            "Left today: {remaining} of {limit} characters (resets at 00:00, {tz})."
        ),
        "no_direction": "not selected",
        "empty": "Send some text to translate.",
        "unsupported": "I only understand text messages.",
        "unknown_command": "Unknown command. Available: /setlang, /help.",
        "too_long": "The text is too long (max {max} characters). Please shorten it and try again.",
        "wrong_script": (
            "The direction is from Turkmen, but the text is in Cyrillic. "
            "Turkmen is written in Latin script. Check the text or change the direction: /setlang.\n"
            "Your limit was not used."
        ),
        "limit": (
            "Not enough of your daily limit: the text has {n} characters, {remaining} of {limit} left. "
            "Shorten the text or try tomorrow (resets at 00:00, {tz})."
        ),
        "api_error": "Translation is temporarily unavailable. Please try again later. Your limit was not used.",
    },
}


def pick_ui_lang(language_code: str | None, default: str = "ru") -> str:
    if language_code and language_code.lower().startswith("en"):
        return "en"
    return default if default in TEXTS else "ru"


def t(lang: str, key: str, **kwargs) -> str:
    table = TEXTS.get(lang) or TEXTS["ru"]
    return table[key].format(**kwargs)
