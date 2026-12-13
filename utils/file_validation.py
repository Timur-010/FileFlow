from __future__ import annotations

from pathlib import Path


SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "jpg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "pdf": (b"%PDF-",),
    "docx": (b"PK\x03\x04",),
}


def detect_format(path: Path) -> str | None:
    with path.open("rb") as file:
        header = file.read(16)

    for extension, signatures in SIGNATURES.items():
        if any(header.startswith(signature) for signature in signatures):
            return extension

    if header.startswith(b"RIFF"):
        file_header = path.read_bytes()[:12]
        if b"WEBP" in file_header:
            return "webp"

    try:
        text = path.read_text(encoding="utf-8")
        if text.strip():
            return "txt"
    except (UnicodeDecodeError, OSError):
        pass

    return None


def safe_extension(filename: str | None) -> str:
    extension = Path(filename or "").suffix.lower().lstrip(".")
    return extension if extension.isalnum() else "bin"
