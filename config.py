from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    admin_ids: tuple[int, ...]
    database_url: str
    base_dir: Path
    temp_dir: Path
    data_dir: Path
    logs_dir: Path
    free_daily_limit: int
    max_file_size_mb: int
    max_concurrent_tasks: int
    support_username: str


def _parse_admin_ids(raw_value: str) -> tuple[int, ...]:
    return tuple(
        int(value.strip())
        for value in raw_value.split(",")
        if value.strip().isdigit()
    )


def load_settings() -> Settings:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token or bot_token == "replace_with_real_bot_token":
        raise RuntimeError(
            "BOT_TOKEN не задан. Скопируйте .env.example в .env и вставьте токен BotFather."
        )

    base_dir = BASE_DIR
    temp_dir = base_dir / "temp"
    data_dir = base_dir / "data"
    logs_dir = base_dir / "logs"

    for directory in (temp_dir, data_dir, logs_dir):
        directory.mkdir(parents=True, exist_ok=True)

    return Settings(
        bot_token=bot_token,
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        database_url=os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{data_dir / 'bot.db'}"),
        base_dir=BASE_DIR,
        temp_dir=temp_dir,
        data_dir=data_dir,
        logs_dir=logs_dir,
        free_daily_limit=int(os.getenv("FREE_DAILY_LIMIT", "10")),
        max_file_size_mb=int(os.getenv("MAX_FILE_SIZE_MB", "20")),
        max_concurrent_tasks=int(os.getenv("MAX_CONCURRENT_TASKS", "3")),
        support_username=os.getenv("SUPPORT_USERNAME", "").strip().lstrip("@"),
    )
