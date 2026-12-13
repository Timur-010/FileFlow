from handlers.convert import router as convert_router
from handlers.help import router as help_router
from handlers.image import router as image_router
from handlers.pdf import router as pdf_router
from handlers.profile import router as profile_router
from handlers.start import router as start_router
from handlers.scanner import router as scanner_router

__all__ = [
    "start_router",
    "convert_router",
    "help_router",
    "image_router",
    "pdf_router",
    "profile_router",
    "scanner_router",
]
