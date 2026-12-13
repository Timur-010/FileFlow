from __future__ import annotations

import asyncio
import cv2
import numpy as np
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

from database.repository import record_operation
from handlers.states import ScannerState
from keyboards.main_menu import (
    scanner_fallback_keyboard,
    scanner_filter_keyboard,
    scanner_pages_keyboard,
)
from services.file_service import cleanup_directory, create_user_temp_dir, semaphore
from services.scanner import apply_filter, create_scan_pdf, process_scan

router = Router(name="scanner")


def _get_directory(telegram_id: int) -> Path:
    return create_user_temp_dir(Path(__file__).resolve().parents[1] / "temp", telegram_id)


@router.callback_query(F.data == "scanner_start")
async def scanner_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(ScannerState.choosing_filter)
    if callback.message:
        await callback.message.edit_text(
            "📸 <b>Smart Scanner</b>\n\n"
            "Сделайте фотографию документа ровно сверху. "
            "Сведите фон и тени к минимуму, а лист — полностью поместите в кадр.",
            reply_markup=scanner_filter_keyboard(),
        )
    await callback.answer()


@router.callback_query(ScannerState.choosing_filter, F.data.startswith("scanner_filter_"))
async def scanner_choose_filter(callback: CallbackQuery, state: FSMContext) -> None:
    filter_name = callback.data.removeprefix("scanner_filter_")
    await state.update_data(filter_name=filter_name, pages=[])
    await state.set_state(ScannerState.waiting_photo)

    names = {
        "original": "оригинал",
        "bw": "чёрно-белый",
        "gray": "оттенки серого",
        "grayscale": "оттенки серого",
        "color": "цветной",
        "enhanced": "улучшенный",
    }
    if callback.message:
        await callback.message.edit_text(
            f"✨ Выбран фильтр: <b>{names[filter_name]}</b>.\n\n"
            "Отправьте фотографию документа.",
        )
    await callback.answer()


async def _download_scanner_photo(message: Message, directory: Path) -> Path:
    source = directory / "source.jpg"

    if message.photo:
        if message.photo[-1].file_size and message.photo[-1].file_size > 20 * 1024 * 1024:
            raise ValueError("Максимальный размер входного фото — 20 МБ")
        await message.bot.download(message.photo[-1], destination=source)
        return source

    if message.document:
        if message.document.file_size and message.document.file_size > 20 * 1024 * 1024:
            raise ValueError("Максимальный размер входного файла — 20 МБ")
        name = (message.document.file_name or "").lower()
        if not (name.endswith(".jpg") or name.endswith(".jpeg") or name.endswith(".png") or name.endswith(".webp")):
            raise ValueError("Отправьте фотографию JPG, JPEG, PNG или WEBP")
        await message.bot.download(message.document, destination=source)
        return source

    raise ValueError("Отправьте фотографию документа или изображение в виде файла")


async def _process_photo(
    message: Message,
    state: FSMContext,
    force_full_frame: bool = False,
) -> None:
    data = await state.get_data()
    telegram_id = message.from_user.id if message.from_user else 0
    directory = Path(data["directory"]) if data.get("directory") else _get_directory(telegram_id)

    await state.update_data(directory=str(directory))
    await message.answer("⏳ <b>Ищу границы документа и улучшаю изображение…</b>")

    try:
        source = await _download_scanner_photo(message, directory)
        await state.update_data(pending_source=str(source))

        async with semaphore:
            if force_full_frame:
                pages = data.get("pages", [])
                target = directory / f"page_{len(pages) + 1}.jpg"
                await asyncio.to_thread(
                    _process_full_frame,
                    source,
                    target,
                    data["filter_name"],
                )
                pages.append(str(target))
                await state.update_data(pages=pages)
            else:
                pages = data.get("pages", [])
                target = directory / f"page_{len(pages) + 1}.jpg"
                document_found, saved = await asyncio.to_thread(
                    process_scan,
                    source,
                    target,
                    data["filter_name"],
                )

                if not saved:
                    raise ValueError("Не удалось сохранить отсканированную страницу")

                if not document_found:
                    await state.set_state(ScannerState.fallback_choice)
                    await message.answer(
                        "⚠️ Не удалось надёжно найти границы документа. "
                        "Можно отправить другое фото или обработать весь кадр.",
                        reply_markup=scanner_fallback_keyboard(),
                    )
                    return

                pages.append(str(target))
                await state.update_data(pages=pages)

        data = await state.get_data()
        pages = [Path(path) for path in data.get("pages", [])]
        await message.answer_photo(
            FSInputFile(pages[-1]),
            caption=f"✅ Страница обработана ({len(pages)} шт.)",
            reply_markup=scanner_pages_keyboard(),
        )
        await state.set_state(ScannerState.waiting_photo)
    except Exception as error:
        await message.answer(
            f"❌ Не удалось обработать фотографию: {error}\n"
            "Отправьте другое фото или выберите «Начать заново»."
        )


@router.message(ScannerState.waiting_photo, F.photo)
async def scanner_receive_photo(message: Message, state: FSMContext) -> None:
    await _process_photo(message, state)


@router.message(ScannerState.waiting_photo, F.document)
async def scanner_receive_document(message: Message, state: FSMContext) -> None:
    await _process_photo(message, state)


@router.callback_query(ScannerState.fallback_choice, F.data == "scanner_retry")
async def scanner_retry(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ScannerState.waiting_photo)
    if callback.message:
        await callback.message.edit_text("🔄 Отправьте другое фото документа.")
    await callback.answer()


@router.callback_query(ScannerState.fallback_choice, F.data == "scanner_use_full")
async def scanner_use_full(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    pending = data.get("pending_source")
    if not pending:
        await callback.answer("Сначала отправьте фотографию", show_alert=True)
        return

    directory = Path(data["directory"])
    pages = data.get("pages", [])
    target = directory / f"page_{len(pages) + 1}.jpg"

    try:
        async with semaphore:
            await asyncio.to_thread(
                _process_full_frame,
                Path(pending),
                target,
                data["filter_name"],
            )

        pages.append(str(target))
        await state.update_data(pages=pages)
        await state.set_state(ScannerState.waiting_photo)
        if callback.message:
            await callback.message.answer_photo(
                FSInputFile(target),
                caption=f"✅ Страница добавлена в весь кадр ({len(pages)} шт.)",
                reply_markup=scanner_pages_keyboard(),
            )
        await callback.answer()
    except Exception as error:
        await callback.answer(f"Ошибка: {error}", show_alert=True)


@router.callback_query(ScannerState.waiting_photo, F.data == "scanner_add_page")
async def scanner_add_page(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.message:
        await callback.message.answer("📸 Отправьте следующую фотографию документа.")
    await callback.answer()


@router.callback_query(ScannerState.waiting_photo, F.data == "scanner_restart")
async def scanner_restart(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if data.get("directory"):
        cleanup_directory(Path(data["directory"]))
    await state.clear()
    await state.set_state(ScannerState.choosing_filter)
    if callback.message:
        await callback.message.answer(
            "📸 Выберите фильтр для нового сканирования:",
            reply_markup=scanner_filter_keyboard(),
        )
    await callback.answer()


@router.callback_query(ScannerState.waiting_photo, F.data == "scanner_create_pdf")
async def scanner_create_pdf(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    pages = [Path(path) for path in data.get("pages", [])]

    if not pages:
        await callback.answer("Сначала добавьте хотя бы одну страницу", show_alert=True)
        return

    directory = Path(data["directory"])
    target = directory / "FileBox_Scan.pdf"

    await callback.answer("Создаю PDF…")
    if callback.message:
        await callback.message.answer("⏳ <b>Создаю многостраничный PDF в формате A4…</b>")

    try:
        async with semaphore:
            await asyncio.to_thread(create_scan_pdf, pages, target)
        await callback.message.answer_document(
            FSInputFile(target),
            caption="✅ Готово: отсканированный PDF",
        )
        await record_operation(callback.from_user.id, "smart_scanner", "image", "pdf", True)
    except Exception as error:
        await callback.message.answer(f"❌ Не удалось создать PDF: {error}")
        await record_operation(callback.from_user.id, "smart_scanner", "image", "pdf", False)
    finally:
        cleanup_directory(directory)
        await state.clear()


def _process_full_frame(source: Path, target: Path, filter_name: str) -> Path:
    image = cv2.imdecode(np.fromfile(str(source), dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Не удалось прочитать изображение")

    filtered = apply_filter(image, filter_name)
    encode_success = cv2.imwrite(
        str(target),
        filtered,
        [cv2.IMWRITE_JPEG_QUALITY, 94],
    )
    if not encode_success:
        raise ValueError("Не удалось сохранить обработанное изображение")
    return target


@router.callback_query(ScannerState.waiting_photo, F.data == "scanner_remove_last")
async def scanner_remove_last(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    pages = [Path(path) for path in data.get("pages", [])]

    if not pages:
        await callback.answer("Страниц для удаления нет", show_alert=True)
        return

    removed = pages.pop()
    removed.unlink(missing_ok=True)
    await state.update_data(pages=[str(path) for path in pages])

    if callback.message:
        await callback.message.answer(
            f"🗑 Последняя страница удалена. Осталось: {len(pages)}.",
            reply_markup=scanner_pages_keyboard(),
        )
    await callback.answer()
