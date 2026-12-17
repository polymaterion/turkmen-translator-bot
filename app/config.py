from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # обязательные
    bot_token: str
    tahrirchi_api_key: str
    admin_id: int

    # лимиты и время
    daily_char_limit: int = 2500
    timezone: str = "Asia/Ashgabat"
    max_text_chars: int = 5000  # ограничение API на один запрос

    # API перевода
    api_url: str = "https://websocket.tahrirchi.uz/translate-v2"
    api_timeout: float = 15.0
    translation_model: str = "sayqalchi"
    price_per_char_uzs: float = 0.35  # только для оценки расходов в /stats

    # интерфейс
    default_ui_lang: str = "ru"

    # хранение
    db_path: str = "data/bot.db"
    backup_dir: str = "data/backups"
    backup_keep: int = 7
    backup_hour: int = 3  # час локального времени (TIMEZONE)

    # выгрузка
    export_chunk_bytes: int = 20 * 1024 * 1024
