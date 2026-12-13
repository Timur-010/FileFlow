from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path

from aiogram.types import Document, Message, PhotoSize


semaphore = asyncio.Semaphore(3)


def create_user_temp_dir(base_temp_dir: Path, telegram_id: int) -> Path:
    directory = base_temp_dir / str(telegram_id) / uuid.uuid4().hex
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def cleanup_directory(directory: Path) -> None:
    shutil.rmtree(directory, ignore_errors=True)


async def download_document(
    message: Message,
    document: Document,
    destination_dir: Path,
) -> tuple[Path, str]:
    extension = Path(document.file_name or "file").suffix.lower().lstrip(".") or "bin"
    destination = destination_dir / f"source.{extension}"

    if document.file_size is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)

    await message.bot.download(document, destination=destination)
    return destination, extension


async def download_photo(
    message: Message,
    photo: PhotoSize,
    destination_dir: Path,
) -> tuple[Path, str]:
    destination = destination_dir / "source.jpg"
    await message.bot.download(photo, destination=destination)
    return destination, "jpg"
