from __future__ import annotations

import asyncio
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

from converters.image_converter import convert_image, resize_image
from database.repository import record_operation
from handlers.states import ImageState
from services.file_service import cleanup_directory, create_user_temp_dir, download_document, download_photo, semaphore
from utils.file_validation import detect_format

router = Router(name="image")


def format_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="JPG", callback_data="image_format_jpg"),
            InlineKeyboardButton(text="PNG", callback_data="image_format_png"),
            InlineKeyboardButton(text="WEBP", callback_data="image_format_webp"),
        ],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="image_menu")],
    ])


async def prepare_image(message: Message, state: FSMContext) -> None:
    telegram_id = message.from_user.id if message.from_user else 0
    if message.document:
        extension = (message.document.file_name or "").lower().rsplit(".", 1)[-1]
        if extension not in {"jpg", "jpeg", "png", "webp"}:
            await message.answer("❌ Поддерживаются только JPG, JPEG, PNG и WEBP.")
            return
        if message.document.file_size and message.document.file_size > 20 * 1024 * 1024:
            await message.answer("❌ Максимальный размер файла — 20 МБ.")
            return

    if not message.document and not message.photo:
        await message.answer("📷 Отправьте изображение файлом или фотографией.")
        return

    directory = create_user_temp_dir(Path(__file__).resolve().parents[1] / "temp", telegram_id)
    try:
        if message.document:
            source, extension = await download_document(message, message.document, directory)
        else:
            source, extension = await download_photo(message, message.photo[-1], directory)

        detected = detect_format(source)
        if detected not in {"jpg", "png", "webp"}:
            await message.answer("❌ Реальный формат файла не является поддерживаемым изображением.")
            cleanup_directory(directory)
            return

        data = await state.get_data()
        action = data["action"]
        await state.update_data(directory=str(directory), source=str(source), source_format=detected)

        if action == "resize":
            await state.set_state(ImageState.waiting_resize_width)
            await message.answer("📏 Введите новую ширину в пикселях (например, 1280):")
        elif action == "compress":
            await state.set_state(ImageState.waiting_quality)
            await message.answer("🗜 Введите качество от 10 до 100 (рекомендуется 80):")
        else:
            await state.set_state(ImageState.waiting_action)
            await message.answer("Выберите формат результата:", reply_markup=format_keyboard())
    except Exception as error:
        await message.answer(f"❌ Не удалось прочитать изображение: {error}")
        cleanup_directory(directory)


@router.callback_query(F.data.in_({"image_convert", "image_resize", "image_compress"}))
async def begin_image(callback: CallbackQuery, state: FSMContext) -> None:
    action = {
        "image_convert": "convert",
        "image_resize": "resize",
        "image_compress": "compress",
    }[callback.data]
    await state.set_state(ImageState.waiting_file)
    await state.update_data(action=action)
    names = {"convert": "конвертацию", "resize": "изменение размера", "compress": "сжатие"}
    await callback.answer("Отправьте изображение")
    if callback.message:
        await callback.message.edit_text(f"🖼 Отправьте изображение для {names[action]}.")


@router.message(ImageState.waiting_file)
async def receive_image(message: Message, state: FSMContext) -> None:
    await prepare_image(message, state)


@router.callback_query(ImageState.waiting_action, F.data.startswith("image_format_"))
async def convert_image_format(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    source = Path(data["source"])
    directory = Path(data["directory"])
    source_format = data["source_format"]
    target_format = callback.data.removeprefix("image_format_")
    target_extension = "jpg" if target_format == "jpg" else target_format
    target = directory / f"result.{target_extension}"

    await callback.answer("Обработка…")
    if callback.message:
        await callback.message.edit_text("⏳ <b>Конвертирую изображение…</b>")

    try:
        async with semaphore:
            await asyncio.to_thread(convert_image, source, target, target_format, 92)
        await callback.message.answer_document(FSInputFile(target), caption="✅ Изображение готово")
        await record_operation(callback.from_user.id, "image_convert", source_format, target_format, True)
    except Exception as error:
        await callback.message.answer(f"❌ Не удалось конвертировать изображение: {error}")
        await record_operation(callback.from_user.id, "image_convert", source_format, target_format, False)
    finally:
        cleanup_directory(directory)
        await state.clear()


@router.message(ImageState.waiting_resize_width)
async def resize_width(message: Message, state: FSMContext) -> None:
    try:
        width = int(message.text or "")
        if width < 1 or width > 10000:
            raise ValueError
    except ValueError:
        await message.answer("Введите целое число ширины от 1 до 10000.")
        return

    await state.update_data(width=width)
    await state.set_state(ImageState.waiting_resize_height)
    await message.answer("Введите высоту в пикселях или отправьте `-` для автоматического сохранения пропорций.")


@router.message(ImageState.waiting_resize_height)
async def resize_height(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = (message.text or "").strip()
    height: int | None = None
    if text != "-":
        try:
            height = int(text)
            if height < 1 or height > 10000:
                raise ValueError
        except ValueError:
            await message.answer("Введите высоту от 1 до 10000 или символ `-`.")
            return

    await process_resize(message, state, data, height)


async def process_resize(message: Message, state: FSMContext, data: dict, height: int | None) -> None:
    source = Path(data["source"])
    directory = Path(data["directory"])
    source_format = data["source_format"]
    width = data["width"]
    target = directory / f"resized.{source_format if source_format != 'jpg' else 'jpg'}"

    await message.answer("⏳ <b>Изменяю размер…</b>")
    try:
        async with semaphore:
            await asyncio.to_thread(resize_image, source, target, width, height, 92)
        await message.answer_document(FSInputFile(target), caption="✅ Размер изменён")
        await record_operation(message.from_user.id if message.from_user else 0, "image_resize", source_format, source_format, True)
    except Exception as error:
        await message.answer(f"❌ Не удалось изменить размер: {error}")
        await record_operation(message.from_user.id if message.from_user else 0, "image_resize", source_format, source_format, False)
    finally:
        cleanup_directory(directory)
        await state.clear()


@router.message(ImageState.waiting_quality)
async def compress_image(message: Message, state: FSMContext) -> None:
    try:
        quality = int(message.text or "")
        if quality < 10 or quality > 100:
            raise ValueError
    except ValueError:
        await message.answer("Введите качество от 10 до 100.")
        return

    data = await state.get_data()
    source = Path(data["source"])
    directory = Path(data["directory"])
    source_format = data["source_format"]
    target = directory / f"compressed.{source_format}"

    await message.answer("⏳ <b>Сжимаю изображение…</b>")
    try:
        async with semaphore:
            await asyncio.to_thread(convert_image, source, target, source_format, quality)
        await message.answer_document(FSInputFile(target), caption="✅ Изображение сжато")
        await record_operation(message.from_user.id if message.from_user else 0, "image_compress", source_format, source_format, True)
    except Exception as error:
        await message.answer(f"❌ Не удалось сжать изображение: {error}")
        await record_operation(message.from_user.id if message.from_user else 0, "image_compress", source_format, source_format, False)
    finally:
        cleanup_directory(directory)
        await state.clear()
