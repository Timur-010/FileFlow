from __future__ import annotations

import zipfile
from pathlib import Path

import fitz
from pypdf import PdfReader, PdfWriter


def merge_pdfs(source_paths: list[Path], target: Path) -> Path:
    if not source_paths:
        raise ValueError("Нет PDF-файлов для объединения")

    writer = PdfWriter()
    for path in source_paths:
        reader = PdfReader(str(path), strict=False)
        if reader.is_encrypted:
            raise ValueError("PDF защищён паролем")
        writer.append(reader)

    with target.open("wb") as output:
        writer.write(output)
    return target


def extract_pdf_pages(source: Path, target: Path, page_spec: str) -> Path:
    reader = PdfReader(str(source), strict=False)
    if reader.is_encrypted:
        raise ValueError("PDF защищён паролем")

    selected: set[int] = set()
    for item in page_spec.replace(" ", "").split(","):
        if not item:
            continue
        if "-" in item:
            start_text, end_text = item.split("-", 1)
            start = int(start_text)
            end = int(end_text)
            if start < 1 or end < start:
                raise ValueError("Некорректный диапазон страниц")
            selected.update(range(start - 1, min(end, len(reader.pages))))
        else:
            page_number = int(item)
            if page_number < 1:
                raise ValueError("Номер страницы должен начинаться с 1")
            if page_number <= len(reader.pages):
                selected.add(page_number - 1)

    if not selected:
        raise ValueError("Указанные страницы не найдены")

    writer = PdfWriter()
    for index in sorted(selected):
        writer.add_page(reader.pages[index])

    with target.open("wb") as output:
        writer.write(output)
    return target


def split_pdf(source: Path, output_dir: Path) -> Path:
    reader = PdfReader(str(source), strict=False)
    if reader.is_encrypted:
        raise ValueError("PDF защищён паролем")

    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / "split_pages.zip"

    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for page_index, page in enumerate(reader.pages, start=1):
            page_file = output_dir / f"page_{page_index}.pdf"
            writer = PdfWriter()
            writer.add_page(page)
            with page_file.open("wb") as output:
                writer.write(output)
            zip_file.write(page_file, arcname=page_file.name)
            page_file.unlink(missing_ok=True)

    return archive


def pdf_to_images(source: Path, output_dir: Path, dpi: int = 150) -> Path:
    document = fitz.open(str(source))
    if document.needs_pass:
        document.close()
        raise ValueError("PDF защищён паролем")

    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / "pdf_images.zip"

    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zip_file:
        scale = dpi / 72
        matrix = fitz.Matrix(scale, scale)
        for page_index, page in enumerate(document, start=1):
            image_path = output_dir / f"page_{page_index}.png"
            page.get_pixmap(matrix=matrix, alpha=False).save(str(image_path))
            zip_file.write(image_path, arcname=image_path.name)
            image_path.unlink(missing_ok=True)

    document.close()
    return archive


def extract_pdf_text(source: Path, target: Path) -> Path:
    document = fitz.open(str(source))
    if document.needs_pass:
        document.close()
        raise ValueError("PDF защищён паролем")

    chunks = [page.get_text("text") for page in document]
    document.close()
    target.write_text("\n\n".join(chunks).strip(), encoding="utf-8")
    return target


def pdf_info(source: Path) -> dict[str, int | str]:
    document = fitz.open(str(source))
    if document.needs_pass:
        document.close()
        raise ValueError("PDF защищён паролем")

    metadata = document.metadata or {}
    info: dict[str, int | str] = {
        "pages": document.page_count,
        "size_bytes": source.stat().st_size,
        "title": str(metadata.get("title") or "Не указано"),
        "author": str(metadata.get("author") or "Не указано"),
    }
    document.close()
    return info
