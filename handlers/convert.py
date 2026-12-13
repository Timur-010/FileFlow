from __future__ import annotations

from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from converters.document_converter import docx_to_txt, pdf_to_docx, txt_to_docx
from database.repository import record_operation
from handlers.states import ConvertState
from services.file_service import cleanup_directory, create_user_temp_dir, download_document, semaphore
from utils.file_validation import detect_format, safe_extension

router = Router(name="convert")


def target_keyboard(source_format: str) -> InlineKeyboardMarkup:
    if source_format == "docx":
        options = [("TXT", "convert_to_txt")]
    elif source_format == "txt":
        options = [("DOCX", "convert_to_docx")]
    elif source_format == "pdf":
        options = [("TXT", "convert_to_txt"), ("DOCX", "convert_to_docx")]
    else:
        options = []

    rows = [[InlineKeyboardButton(text=f"➡️ {label}", callback_data=data)] for label, data in options]
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="convert_file")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data == "convert_documents")
async def choose_document(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ConvertState.waiting_file)
    await state.update_data()
    await callback.answer("Отправьте файл")
    if callback.message:
        await callback.message.edit_text(
            "📄 <b>Отправьте документ</b>\n\nПоддерживаются TXT, DOCX и PDF.",
        )


@router.message(ConvertState.waiting_file)
async def receive_document(message: Message, state: FSMContext) -> None:
    if not message.document:
        await message.answer("Пожалуйста, отправьте документ как файл, а не как обычное фото.")
        return

    telegram_id = message.from_user.id if message.from_user else 0
    size_limit = 20 * 1024 * 1024
    if message.document.file_size and message.document.file_size > size_limit:
        await message.answer("❌ Файл больше 20 МБ. Уменьшите его размер или отправьте другой файл.")
        return

    directory = create_user_temp_dir(Path(__file__).resolve().parents[1] / "temp", telegram_id)
    try:
        source, extension = await download_document(message, message.document, directory)
        detected = detect_format(source)
        if detected not in {"docx", "txt", "pdf"}:
            await message.answer("❌ Формат не распознан. Поддерживаются TXT, DOCX и PDF.")
            await record_operation(telegram_id, "document_convert", extension, None, False)
            return

        await state.update_data(directory=str(directory), source=str(source), source_format=detected)
        await state.set_state(ConvertState.waiting_target)
        await message.answer(
            f"📄 Файл распознан как <b>{detected.upper()}</b>.\nВыберите формат результата:",
            reply_markup=target_keyboard(detected),
        )
    except Exception as error:
        await message.answer(f"❌ Не удалось прочитать файл: {error}")
        cleanup_directory(directory)


@router.callback_query(ConvertState.waiting_target, F.data.in_({"convert_to_txt", "convert_to_docx"}))
async def convert_document(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.message is None:
        await callback.answer()
        return

    data = await state.get_data()
    source = Path(data["source"])
    source_format = data["source_format"]
    directory = Path(data["directory"])
    telegram_id = callback.from_user.id

    target_format = "txt" if callback.data == "convert_to_txt" else "docx"
    target = directory / f"result.{target_format}"

    await callback.answer("Обработка…")
    await callback.message.edit_text("⏳ <b>Выполняется конвертация…</b>")

    try:
        async with semaphore:
            if source_format == "txt" and target_format == "docx":
                await __import__("asyncio").to_thread(txt_to_docx, source, target)
            elif source_format == "docx" and target_format == "txt":
                await __import__("asyncio").to_thread(docx_to_txt, source, target)
            elif source_format == "pdf" and target_format == "txt":
                from converters.pdf_converter import extract_pdf_text
                await __import__("asyncio").to_thread(extract_pdf_text, source, target)
            elif source_format == "pdf" and target_format == "docx":
                await __import__("asyncio").to_thread(pdf_to_docx, source, target)
            else:
                raise ValueError("Выбранное направление пока не поддерживается")

        await callback.message.answer_document(
            __import__("aiogram").types.FSInputFile(target),
            caption="✅ Конвертация завершена",
        )
        await record_operation(telegram_id, "document_convert", source_format, target_format, True)
    except Exception as error:
        await callback.message.answer(f"❌ Не удалось выполнить конвертация: {error}")
        await record_operation(telegram_id, "document_convert", source_format, target_format, False)
    finally:
        cleanup_directory(directory)
        await state.clear()
