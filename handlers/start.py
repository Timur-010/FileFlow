from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest

from database.repository import get_or_create_user
from keyboards.main_menu import (
    convert_menu_keyboard,
    image_menu_keyboard,
    main_menu_keyboard,
    pdf_menu_keyboard,
)
from handlers.states import ConvertState

router = Router(name="start")


@router.message(CommandStart())
async def start(message: Message) -> None:
    if message.from_user:
        await get_or_create_user(
            message.from_user.id,
            message.from_user.username,
            message.from_user.full_name,
        )

    await message.answer(
        "👋 <b>Добро пожаловать в FileBox!</b>\n\n"
        "Выберите действие или отправьте файл для обработки.",
        reply_markup=main_menu_keyboard(),
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "ℹ️ <b>Справка по FileBox</b>\n\n"
        "Отправьте файл и выберите нужное действие.\n"
        "Поддерживаются изображения, PDF, TXT и DOCX.",
        reply_markup=main_menu_keyboard(),
    )


@router.callback_query(F.data == "main_menu")
async def back_to_main_menu(callback: CallbackQuery) -> None:
    if callback.message is None:
        await callback.answer()
        return

    try:
        await callback.message.edit_text(
            "🏠 <b>Главное меню</b>",
            reply_markup=main_menu_keyboard(),
        )
    except TelegramBadRequest:
        await callback.message.answer(
            "🏠 <b>Главное меню</b>",
            reply_markup=main_menu_keyboard(),
        )
    await callback.answer()


@router.callback_query(F.data == "convert_file")
async def convert_menu(callback: CallbackQuery) -> None:
    if callback.message is None:
        await callback.answer()
        return
    await callback.message.edit_text(
        "🔄 <b>Конвертация файлов</b>\n\n"
        "Выберите категорию или отправьте файл для определения формата.",
        reply_markup=convert_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "convert_documents")
async def convert_documents(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.message is None:
        await callback.answer()
        return
    await callback.message.edit_text(
        "📄 <b>Конвертация документов</b>\n\n"
        "Отправьте DOCX, TXT или PDF-документ.",
    )
    await callback.answer("Теперь отправьте документ", show_alert=True)
    await state.set_state(ConvertState.waiting_file)


@router.callback_query(F.data == "image_menu")
async def image_menu(callback: CallbackQuery) -> None:
    if callback.message is None:
        await callback.answer()
        return
    await callback.message.edit_text("🖼 <b>Работа с изображениями</b>", reply_markup=image_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "pdf_menu")
async def pdf_menu(callback: CallbackQuery) -> None:
    if callback.message is None:
        await callback.answer()
        return
    await callback.message.edit_text("📄 <b>Работа с PDF</b>", reply_markup=pdf_menu_keyboard())
    await callback.answer()
