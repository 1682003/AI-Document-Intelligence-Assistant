import pytest

from app.services.chunking_service import split_text_into_chunks


def test_empty_text_is_rejected():
    with pytest.raises(ValueError):
        split_text_into_chunks("   ")


def test_invalid_chunk_size_is_rejected():
    with pytest.raises(ValueError):
        split_text_into_chunks("Some document text", chunk_size=0)


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError):
        split_text_into_chunks(
            "Some document text",
            chunk_size=100,
            overlap=100
        )


def test_document_is_split_into_chunks():
    text = "A" * 2500

    chunks = split_text_into_chunks(
        text,
        chunk_size=1000,
        overlap=100
    )

    assert len(chunks) > 1
    assert all(chunk["text"] for chunk in chunks)
    assert chunks[0]["chunk_number"] == 1
    assert chunks[1]["chunk_number"] == 2


def test_section_headings_are_preserved():
    text = (
        "SUMMARY\n"
        "Python developer\n"
        "EDUCATION\n"
        "Computer Science degree\n"
    )

    chunks = split_text_into_chunks(text)

    sections = [chunk["section"] for chunk in chunks]

    assert "SUMMARY" in sections
    assert "EDUCATION" in sections


def test_chunk_metadata_contains_required_fields():
    chunks = split_text_into_chunks("SUMMARY\nPython developer")

    chunk = chunks[0]

    assert "chunk_number" in chunk
    assert "section" in chunk
    assert "text" in chunk
    assert "start_index" in chunk
    assert "end_index" in chunk
    assert "character_count" in chunk
