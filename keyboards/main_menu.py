from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Конвертировать файл", callback_data="convert_file")],
            [
                InlineKeyboardButton(text="🖼 Изображения", callback_data="image_menu"),
                InlineKeyboardButton(text="📄 PDF", callback_data="pdf_menu"),
            ],
            [
                InlineKeyboardButton(text="👤 Профиль", callback_data="profile"),
                InlineKeyboardButton(text="⭐ PRO", callback_data="pro"),
            ],
            [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")],
            [InlineKeyboardButton(text="📸 Сканер", callback_data="scanner_start")],
        ]
    )


def back_keyboard(back_callback: str = "main_menu") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data=back_callback)],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")],
        ]
    )


def convert_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📄 Документы", callback_data="convert_documents")],
            [InlineKeyboardButton(text="🖼 Изображения", callback_data="image_menu")],
            [InlineKeyboardButton(text="📄 PDF", callback_data="pdf_menu")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")],
        ]
    )


def image_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Конвертировать", callback_data="image_convert")],
            [InlineKeyboardButton(text="📏 Изменить размер", callback_data="image_resize")],
            [InlineKeyboardButton(text="🗜 Сжать", callback_data="image_compress")],
            [InlineKeyboardButton(text="🖼 Изображения → PDF", callback_data="pdf_images")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")],
        ]
    )


def pdf_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📚 Объединить PDF", callback_data="pdf_merge")],
            [InlineKeyboardButton(text="✂️ Разделить все страницы", callback_data="pdf_split")],
            [InlineKeyboardButton(text="📑 Извлечь страницы", callback_data="pdf_extract")],
            [InlineKeyboardButton(text="🖼 PDF → изображения", callback_data="pdf_images_convert")],
            [InlineKeyboardButton(text="📝 Извлечь текст", callback_data="pdf_text")],
            [InlineKeyboardButton(text="ℹ️ Информация о PDF", callback_data="pdf_info")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")],
        ]
    )


def scanner_filter_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬛ Чёрно-белый", callback_data="scanner_filter_bw")],
            [InlineKeyboardButton(text="◻️ Оттенки серого", callback_data="scanner_filter_gray")],
            [InlineKeyboardButton(text="🎨 Цветной", callback_data="scanner_filter_color")],
            [InlineKeyboardButton(text="✨ Улучшенный", callback_data="scanner_filter_enhanced")],
            [InlineKeyboardButton(text="◻️ Оригинал", callback_data="scanner_filter_original")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")],
        ]
    )


def scanner_pages_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить ещё страницу", callback_data="scanner_add_page")],
            [InlineKeyboardButton(text="📄 Создать PDF", callback_data="scanner_create_pdf")],
            [InlineKeyboardButton(text="🔄 Начать заново", callback_data="scanner_restart")],
            [InlineKeyboardButton(text="🏠 Вернуться в меню", callback_data="main_menu")],
        ]
    )


def scanner_fallback_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🖼 Использовать весь кадр", callback_data="scanner_use_full")],
            [InlineKeyboardButton(text="🔄 Отправить другое фото", callback_data="scanner_retry")],
            [InlineKeyboardButton(text="🏠 Вернуться в меню", callback_data="main_menu")],
        ]
    )


def scanner_multi_page_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить ещё страницу", callback_data="scanner_add_page")],
            [InlineKeyboardButton(text="🗑 Удалить последнюю страницу", callback_data="scanner_remove_last")],
            [InlineKeyboardButton(text="📄 Создать PDF", callback_data="scanner_create_pdf")],
            [InlineKeyboardButton(text="🔄 Начать заново", callback_data="scanner_restart")],
            [InlineKeyboardButton(text="🏠 Вернуться в меню", callback_data="main_menu")],
        ]
    )
