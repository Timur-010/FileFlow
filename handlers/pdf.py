from __future__ import annotations

import asyncio
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

from converters.image_converter import images_to_pdf
from converters.pdf_converter import (
    extract_pdf_pages,
    extract_pdf_text,
    merge_pdfs,
    pdf_info,
    pdf_to_images,
    split_pdf,
)
from database.repository import record_operation
from handlers.states import PdfState
from services.file_service import cleanup_directory, create_user_temp_dir, download_document, semaphore
from utils.file_validation import detect_format

router = Router(name="pdf")


def collection_keyboard(done_callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Готово", callback_data=done_callback)],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="pdf_menu")],
    ])


async def download_pdf(message: Message, directory: Path) -> Path:
    if not message.document:
        raise ValueError("Отправьте PDF-файл документом")
    if message.document.file_size and message.document.file_size > 20 * 1024 * 1024:
        raise ValueError("Максимальный размер файла — 20 МБ")

    source, _ = await download_document(message, message.document, directory)
    if detect_format(source) != "pdf":
        raise ValueError("Файл не является настоящим PDF")
    return source


@router.callback_query(F.data.in_({"pdf_merge", "pdf_split", "pdf_extract", "pdf_images_convert", "pdf_text", "pdf_info"}))
async def begin_pdf_action(callback: CallbackQuery, state: FSMContext) -> None:
    action = {
        "pdf_merge": "merge",
        "pdf_split": "split",
        "pdf_extract": "extract",
        "pdf_images_convert": "images",
        "pdf_text": "text",
        "pdf_info": "info",
    }[callback.data]

    telegram_id = callback.from_user.id
    directory = create_user_temp_dir(Path(__file__).resolve().parents[1] / "temp", telegram_id)
    await state.update_data(action=action, directory=str(directory), paths=[])

    if action == "merge":
        await state.set_state(PdfState.merge_wait_files)
        text = "📚 <b>Объединение PDF</b>\n\nОтправляйте PDF-файлы по одному. После добавления нажмите «Готово»."
    else:
        await state.set_state(PdfState.process_wait_file)
        text = "📄 Отправьте PDF-файл для обработки."

    await callback.answer("Отправьте PDF")
    if callback.message:
        await callback.message.edit_text(text)


@router.message(PdfState.merge_wait_files)
async def add_pdf_for_merge(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    directory = Path(data["directory"])

    try:
        source = await download_pdf(message, directory)
        paths = data.get("paths", [])
        unique_source = directory / f"part_{len(paths) + 1}.pdf"
        source.rename(unique_source)
        paths.append(str(unique_source))
        await state.update_data(paths=paths)
        await message.answer(
            f"✅ PDF добавлен ({len(paths)} шт.). Отправьте ещё или нажмите «Готово».",
            reply_markup=collection_keyboard("pdf_merge_done"),
        )
    except Exception as error:
        await message.answer(f"❌ {error}")


@router.callback_query(PdfState.merge_wait_files, F.data == "pdf_merge_done")
async def finish_merge(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    paths = [Path(path) for path in data.get("paths", [])]
    directory = Path(data["directory"])

    if len(paths) < 2:
        await callback.answer("Добавьте минимум два PDF", show_alert=True)
        return

    target = directory / "merged.pdf"
    await callback.answer("Обработка…")
    if callback.message:
        await callback.message.edit_text("⏳ <b>Объединяю PDF-файлы…</b>")

    try:
        async with semaphore:
            await asyncio.to_thread(merge_pdfs, paths, target)
        await callback.message.answer_document(FSInputFile(target), caption="✅ PDF-файлы объединены")
        await record_operation(callback.from_user.id, "pdf_merge", "pdf", "pdf", True)
    except Exception as error:
        await callback.message.answer(f"❌ Не удалось объединить PDF: {error}")
        await record_operation(callback.from_user.id, "pdf_merge", "pdf", "pdf", False)
    finally:
        cleanup_directory(directory)
        await state.clear()


@router.message(PdfState.process_wait_file)
async def process_pdf(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    action = data["action"]
    directory = Path(data["directory"])

    try:
        source = await download_pdf(message, directory)
    except Exception as error:
        await message.answer(f"❌ {error}")
        return

    if action == "extract":
        await state.update_data(source=str(source))
        await state.set_state(PdfState.extract_wait_pages)
        await message.answer("📑 Введите номера страниц или диапазоны, например: `1-3,5,8-10`")
        return

    await message.answer("⏳ <b>Выполняю обработку PDF…</b>")

    try:
        async with semaphore:
            if action == "split":
                target = await asyncio.to_thread(split_pdf, source, directory)
                await message.answer_document(FSInputFile(target), caption="✅ Страницы разделены")
                target_format = "zip"
            elif action == "images":
                target = await asyncio.to_thread(pdf_to_images, source, directory, 150)
                await message.answer_document(FSInputFile(target), caption="✅ Изображения готовые в архиве")
                target_format = "png"
            elif action == "text":
                target = directory / "extracted.txt"
                await asyncio.to_thread(extract_pdf_text, source, target)
                await message.answer_document(FSInputFile(target), caption="✅ Текст извлечён")
                target_format = "txt"
            else:
                info = await asyncio.to_thread(pdf_info, source)
                await message.answer(
                    "ℹ️ <b>Информация о PDF</b>\n\n"
                    f"Страниц: {info['pages']}\n"
                    f"Размер: {round(int(info['size_bytes']) / 1024, 1)} КБ\n"
                    f"Название: {info['title']}\n"
                    f"Автор: {info['author']}"
                )
                target_format = "info"

        await record_operation(message.from_user.id if message.from_user else 0, f"pdf_{action}", "pdf", target_format, True)
    except Exception as error:
        await message.answer(f"❌ Не удалось обработать PDF: {error}")
        await record_operation(message.from_user.id if message.from_user else 0, f"pdf_{action}", "pdf", None, False)
    finally:
        if action != "extract":
            cleanup_directory(directory)
            await state.clear()


@router.message(PdfState.extract_wait_pages)
async def extract_pages(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    source = Path(data["source"])
    directory = Path(data["directory"])
    target = directory / "selected_pages.pdf"

    await message.answer("⏳ <b>Извлекаю страницы…</b>")
    try:
        async with semaphore:
            await asyncio.to_thread(extract_pdf_pages, source, target, message.text or "")
        await message.answer_document(FSInputFile(target), caption="✅ Страницы извлечены")
        await record_operation(message.from_user.id if message.from_user else 0, "pdf_extract", "pdf", "pdf", True)
    except (ValueError, Exception) as error:
        await message.answer(f"❌ Не удалось извлечь страницы: {error}")
        await record_operation(message.from_user.id if message.from_user else 0, "pdf_extract", "pdf", "pdf", False)
    finally:
        cleanup_directory(directory)
        await state.clear()


@router.callback_query(F.data == "pdf_images")
async def begin_images_to_pdf(callback: CallbackQuery, state: FSMContext) -> None:
    telegram_id = callback.from_user.id
    directory = create_user_temp_dir(Path(__file__).resolve().parents[1] / "temp", telegram_id)
    await state.set_state(PdfState.images_wait_files)
    await state.update_data(directory=str(directory), paths=[])
    await callback.answer("Отправьте изображения")
    if callback.message:
        await callback.message.edit_text("🖼 Отправляйте JPG или PNG по одному. Затем нажмите «Готово»." )


@router.message(PdfState.images_wait_files)
async def add_image_to_pdf(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    directory = Path(data["directory"])

    try:
        if message.document:
            if message.document.file_size and message.document.file_size > 20 * 1024 * 1024:
                raise ValueError("Максимальный размер файла — 20 МБ")
            source, _ = await download_document(message, message.document, directory)
        elif message.photo:
            from services.file_service import download_photo
            source, _ = await download_photo(message, message.photo[-1], directory)
        else:
            raise ValueError("Отправьте изображение как фото или документ")

        extension = source.suffix.lower()
        if extension not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise ValueError("Поддерживаются JPG, JPEG, PNG и WEBP")

        paths = data.get("paths", [])
        unique_source = directory / f"image_{len(paths) + 1}{extension}"
        source.rename(unique_source)
        paths.append(str(unique_source))
        await state.update_data(paths=paths)
        await message.answer(
            f"✅ Изображение добавлено ({len(paths)} шт.).",
            reply_markup=collection_keyboard("pdf_images_done"),
        )
    except Exception as error:
        await message.answer(f"❌ {error}")


@router.callback_query(PdfState.images_wait_files, F.data == "pdf_images_done")
async def finish_images_to_pdf(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    paths = [Path(path) for path in data.get("paths", [])]
    directory = Path(data["directory"])

    if not paths:
        await callback.answer("Добавьте минимум одно изображение", show_alert=True)
        return

    target = directory / "images.pdf"
    await callback.answer("Обработка…")
    if callback.message:
        await callback.message.edit_text("⏳ <b>Создаю PDF…</b>")

    try:
        async with semaphore:
            await asyncio.to_thread(images_to_pdf, paths, target)
        await callback.message.answer_document(FSInputFile(target), caption="✅ PDF создан")
        await record_operation(callback.from_user.id, "images_to_pdf", "image", "pdf", True)
    except Exception as error:
        await callback.message.answer(f"❌ Не удалось создать PDF: {error}")
        await record_operation(callback.from_user.id, "images_to_pdf", "image", "pdf", False)
    finally:
        cleanup_directory(directory)
        await state.clear()
