from aiogram.fsm.state import State, StatesGroup


class ConvertState(StatesGroup):
    waiting_file = State()
    waiting_target = State()


class ImageState(StatesGroup):
    waiting_file = State()
    waiting_action = State()
    waiting_resize_width = State()
    waiting_resize_height = State()
    waiting_quality = State()


class PdfState(StatesGroup):
    merge_wait_files = State()
    images_wait_files = State()
    process_wait_file = State()
    extract_wait_pages = State()


class ScannerState(StatesGroup):
    choosing_filter = State()
    waiting_photo = State()
    fallback_choice = State()
