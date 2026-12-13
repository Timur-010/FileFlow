from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps


def convert_image(source: Path, target: Path, target_format: str, quality: int = 92) -> Path:
    with Image.open(source) as image:
        image.load()
        converted = ImageOps.exif_transpose(image)

        if converted.mode not in ("RGB", "RGBA"):
            converted = converted.convert("RGBA" if "A" in converted.getbands() else "RGB")

        fmt = target_format.upper()
        if fmt == "JPG":
            fmt = "JPEG"
            if converted.mode in ("RGBA", "P"):
                converted = converted.convert("RGB")

        converted.save(target, format=fmt, quality=max(1, min(100, quality)), optimize=True)

    return target


def resize_image(source: Path, target: Path, width: int, height: int | None = None, quality: int = 92) -> Path:
    with Image.open(source) as image:
        image.load()
        image = ImageOps.exif_transpose(image)

        if height is None:
            ratio = width / image.width
            height = max(1, round(image.height * ratio))

        width = max(1, min(width, 10000))
        height = max(1, min(height, 10000))
        resized = image.resize((width, height), Image.Resampling.LANCZOS)

        fmt = target.suffix.lstrip(".").upper()
        if fmt == "JPG":
            fmt = "JPEG"
            if resized.mode in ("RGBA", "P"):
                resized = resized.convert("RGB")

        resized.save(target, format=fmt, quality=max(1, min(100, quality)), optimize=True)

    return target


def images_to_pdf(image_paths: list[Path], target: Path) -> Path:
    images: list[Image.Image] = []
    for path in image_paths:
        with Image.open(path) as image:
            converted = ImageOps.exif_transpose(image)
            if converted.mode in ("RGBA", "P"):
                converted = converted.convert("RGB")
            elif converted.mode != "RGB":
                converted = converted.convert("RGB")
            images.append(converted.copy())

    if not images:
        raise ValueError("Нет изображений для создания PDF")

    images[0].save(target, save_all=True, append_images=images[1:], format="PDF", resolution=150)
    for image in images:
        image.close()
    return target
