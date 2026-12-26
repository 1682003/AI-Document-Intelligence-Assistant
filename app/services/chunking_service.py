import os
from pathlib import Path

DOCUMENT_DIR = Path(os.getenv("APP_DOCUMENT_DIR", "documents"))

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 120

SECTION_HEADINGS = {
    "SUMMARY",
    "EDUCATION",
    "WORK EXPERIENCE",
    "SKILLS",
    "TECHNICAL PROJECTS",
    "PROBLEM SOLVING & DATA STRUCTURES",
    "COMMUNICATION & MENTORING",
    "CERTIFICATIONS",
}


def split_text_into_chunks(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP
) -> list[dict]:

    if not text or not text.strip():
        raise ValueError("Cannot create chunks from empty text")

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Overlap must be smaller than chunk size")

    sections = []
    current_section = "DOCUMENT"
    current_start = 0
    current_lines = []
    current_position = 0

    for line in text.splitlines(keepends=True):
        heading = line.strip().upper()

        if heading in SECTION_HEADINGS:
            if current_lines:
                sections.append({
                    "section": current_section,
                    "start": current_start,
                    "text": "".join(current_lines)
                })

            current_section = heading
            current_start = current_position
            current_lines = [line]

        else:
            current_lines.append(line)

        current_position += len(line)

    if current_lines:
        sections.append({
            "section": current_section,
            "start": current_start,
            "text": "".join(current_lines)
        })

    chunks = []
    chunk_number = 1

    for section in sections:
        section_text = section["text"]
        section_start = section["start"]
        section_name = section["section"]

        start = 0

        while start < len(section_text):
            end = min(start + chunk_size, len(section_text))

            if end < len(section_text):
                newline_boundary = section_text.rfind(
                    "\n", start + chunk_size // 2, end
                )

                if newline_boundary > start:
                    end = newline_boundary

                else:
                    space_boundary = section_text.rfind(
                        " ", start + chunk_size // 2, end
                    )

                    if space_boundary > start:
                        end = space_boundary

            raw_chunk = section_text[start:end]
            chunk_text = raw_chunk.strip()

            if chunk_text:
                chunks.append({
                    "chunk_number": chunk_number,
                    "section": section_name,
                    "text": chunk_text,
                    "start_index": section_start + start,
                    "end_index": section_start + end,
                    "character_count": len(chunk_text)
                })

                chunk_number += 1

            if end >= len(section_text):
                break

            next_start = end - overlap

            if next_start <= start:
                next_start = end

            start = next_start

    return chunks


def process_document_chunks(document_id: str) -> dict:

    text_path = DOCUMENT_DIR / f"{document_id}.txt"

    if not text_path.exists():
        raise FileNotFoundError(
            "Extracted text not found. Extract the PDF first."
        )

    extracted_text = text_path.read_text(encoding="utf-8")

    chunks = split_text_into_chunks(extracted_text)

    chunks_path = DOCUMENT_DIR / f"{document_id}_chunks.txt"

    with chunks_path.open("w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(
                f"\n{'=' * 30}\n"
                f"CHUNK {chunk['chunk_number']}\n"
                f"SECTION: {chunk['section']}\n"
                f"{'=' * 30}\n"
                f"{chunk['text']}\n"
            )

    return {
        "document_id": document_id,
        "total_chunks": len(chunks),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "total_characters": len(extracted_text),
        "chunks_file": str(chunks_path),
        "chunks": chunks
    }
