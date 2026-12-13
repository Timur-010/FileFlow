from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from database.repository import get_user

router = Router(name="profile")


@router.callback_query(F.data == "profile")
async def show_profile(callback: CallbackQuery) -> None:
    user = await get_user(callback.from_user.id)
    if user is None:
        await callback.answer("Профиль не найден", show_alert=True)
        return

    registered = user.registered_at.strftime("%d.%m.%Y")
    tariff = "PRO" if user.is_pro else "FREE"
    text = (
        "👤 <b>Мой профиль</b>\n\n"
        f"Telegram ID: <code>{user.telegram_id}</code>\n"
        f"Имя: {user.full_name or 'Не указано'}\n"
        f"Username: @{user.username if user.username else 'не указан'}\n"
        f"Дата регистрации: {registered}\n"
        f"Обработано файлов: {user.processed_files_count}\n"
        f"Успешных конвертаций: {user.conversions_count}\n"
        f"Тариф: <b>{tariff}</b>"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")],
    ])

    if callback.message:
        await callback.message.edit_text(text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "pro")
async def show_pro(callback: CallbackQuery) -> None:
    text = (
        "⭐ <b>PRO-подписка</b>\n\n"
        "<b>Преимущества будущего PRO:</b>\n"
        "• большее число конвертаций в день\n"
        "• увеличение лимита файла\n"
        "• пакетная обработка\n"
        "• дополнительные форматы\n\n"
        "Сейчас оплата не подключена. Нажатие не активирует PRO автоматически."
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="ℹ️ Узнать о PRO", callback_data="pro_demo")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")],
    ])
    if callback.message:
        await callback.message.edit_text(text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "pro_demo")
async def pro_demo(callback: CallbackQuery) -> None:
    await callback.answer(
        "Оплата Telegram Stars будет подключена только после настройки официального платежного провайдера.",
        show_alert=True,
    )
