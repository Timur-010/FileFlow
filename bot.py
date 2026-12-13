from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import load_settings
from database import dispose_database, init_database
from handlers import start_router
from handlers.convert import router as convert_router
from handlers.help import router as help_router
from handlers.image import router as image_router
from handlers.pdf import router as pdf_router
from handlers.profile import router as profile_router
from handlers.scanner import router as scanner_router


def configure_logging(log_dir) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "bot.log", encoding="utf-8"),
        ],
    )


async def main() -> None:
    settings = load_settings()
    configure_logging(settings.logs_dir)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.include_router(start_router)
    dispatcher.include_router(convert_router)
    dispatcher.include_router(help_router)
    dispatcher.include_router(image_router)
    dispatcher.include_router(pdf_router)
    dispatcher.include_router(profile_router)
    dispatcher.include_router(scanner_router)

    await init_database(settings)

    logging.getLogger(__name__).info("Bot is starting")
    try:
        await dispatcher.start_polling(bot)
    finally:
        await dispose_database()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except RuntimeError as error:
        print(f"Ошибка запуска: {error}")
    except (KeyboardInterrupt, SystemExit):
        logging.getLogger(__name__).info("Bot stopped")
