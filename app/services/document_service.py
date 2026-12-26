import os
from pathlib import Path
from pypdf import PdfReader


DOCUMENT_DIR = Path(os.getenv("APP_DOCUMENT_DIR", "documents"))


def extract_pdf_text(document_id: str) -> dict:
    pdf_path = DOCUMENT_DIR / f"{document_id}.pdf"

    if not pdf_path.exists():
        raise FileNotFoundError("Document not found")

    try:
        reader = PdfReader(str(pdf_path))

        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported yet")

        pages = []

        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""

            pages.append({
                "page_number": page_number,
                "text": text.strip()
            })

        full_text = "\n\n".join(
            f"--- Page {page['page_number']} ---\n{page['text']}"
            for page in pages
            if page["text"]
        )

        if not full_text.strip():
            raise ValueError(
                "No extractable text found. This PDF may be scanned or image-only."
            )

        text_path = DOCUMENT_DIR / f"{document_id}.txt"
        text_path.write_text(full_text, encoding="utf-8")

        return {
            "document_id": document_id,
            "total_pages": len(reader.pages),
            "pages_with_text": sum(1 for page in pages if page["text"]),
            "total_characters": len(full_text),
            "extracted_text": full_text,
            "text_file": str(text_path)
        }

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not read PDF: {exc}") from exc
