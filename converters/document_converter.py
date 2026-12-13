from __future__ import annotations

from pathlib import Path

from docx import Document
import fitz


def txt_to_docx(source: Path, target: Path) -> Path:
    text = source.read_text(encoding="utf-8")
    document = Document()
    for paragraph in text.splitlines():
        document.add_paragraph(paragraph)
    document.save(target)
    return target


def docx_to_txt(source: Path, target: Path) -> Path:
    document = Document(str(source))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    target.write_text("\n".join(paragraphs), encoding="utf-8")
    return target


def pdf_to_docx(source: Path, target: Path) -> Path:
    pdf_document = fitz.open(str(source))
    if pdf_document.needs_pass:
        pdf_document.close()
        raise ValueError("PDF защищён паролем")

    docx_document = Document()
    for page in pdf_document:
        text = page.get_text("text")
        for paragraph in text.split("\n"):
            if paragraph.strip():
                docx_document.add_paragraph(paragraph.strip())
    pdf_document.close()
    docx_document.save(target)
    return target
