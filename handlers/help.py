from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from config import load_settings

router = Router(name="help")


@router.callback_query(F.data == "help_full")
async def full_help(callback: CallbackQuery) -> None:
    settings = load_settings()
    text = (
        "ℹ️ <b>Помощь по FileBox</b>\n\n"
        "<b>Как пользоваться:</b>\n"
        "1. Выберите раздел.\n"
        "2. Отправьте файл.\n"
        "3. Выберите формат или действие.\n"
        "4. Получите готовый результат.\n\n"
        "<b>Форматы:</b> JPG, JPEG, PNG, WEBP, PDF, TXT, DOCX.\n"
        f"<b>Лимит файла:</b> до {settings.max_file_size_mb} МБ.\n\n"
        "<b>FAQ:</b>\n"
        "• Защищённый паролем PDF обработать нельзя.\n"
        "• Повреждённые файлы отклоняются.\n"
        "• Исходные файлы удаляются после обработки."
    )

    rows: list[list[InlineKeyboardButton]] = []
    if settings.support_username:
        rows.append([InlineKeyboardButton(text="💬 Написать администрацию", url=f"https://t.me/{settings.support_username}")])
    else:
        rows.append([InlineKeyboardButton(text="💬 Связь с администратором не настроена", callback_data="support_unavailable")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")])

    if callback.message:
        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data == "support_unavailable")
async def support_unavailable(callback: CallbackQuery) -> None:
    await callback.answer("Администратор пока не настроил контактную ссылку", show_alert=True)


@router.callback_query(F.data == "help")
async def help_short(callback: CallbackQuery) -> None:
    await full_help(callback)
