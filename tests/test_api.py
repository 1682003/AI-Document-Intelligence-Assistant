from fastapi.testclient import TestClient

import app.main as main


client = TestClient(main.app)


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "Running"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_upload_rejects_non_pdf():
    response = client.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", b"not a PDF", "text/plain")}
    )

    assert response.status_code == 400


def test_upload_rejects_invalid_pdf_content():
    response = client.post(
        "/api/documents/upload",
        files={"file": ("fake.pdf", b"not a PDF", "application/pdf")}
    )

    assert response.status_code == 400


def test_upload_rejects_empty_pdf():
    response = client.post(
        "/api/documents/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")}
    )

    assert response.status_code == 400


def test_extract_rejects_invalid_document_id():
    response = client.post("/api/documents/not-a-uuid/extract")

    assert response.status_code == 400


def test_chunk_rejects_invalid_document_id():
    response = client.post("/api/documents/not-a-uuid/chunk")

    assert response.status_code == 400


def test_index_rejects_invalid_document_id():
    response = client.post("/api/documents/not-a-uuid/index")

    assert response.status_code == 400


def test_search_rejects_invalid_document_id():
    response = client.post(
        "/api/documents/not-a-uuid/search",
        json={"query": "Python"}
    )

    assert response.status_code == 400


def test_chat_rejects_invalid_document_id():
    response = client.post(
        "/api/documents/not-a-uuid/chat",
        json={"query": "What is in this document?"}
    )

    assert response.status_code == 400

def test_chat_rejects_missing_query():
    response = client.post(
        "/api/documents/08878936-f678-440a-93c3-56abec9c7636/chat",
        json={}
    )

    assert response.status_code == 422


def test_chat_rejects_empty_query():
    response = client.post(
        "/api/documents/08878936-f678-440a-93c3-56abec9c7636/chat",
        json={"query": ""}
    )

    assert response.status_code == 422


def test_chat_rejects_query_longer_than_limit():
    response = client.post(
        "/api/documents/08878936-f678-440a-93c3-56abec9c7636/chat",
        json={"query": "A" * 1001}
    )

    assert response.status_code == 422


def test_chat_rejects_invalid_top_k():
    response = client.post(
        "/api/documents/08878936-f678-440a-93c3-56abec9c7636/chat",
        json={"query": "Tell me about education", "top_k": 10}
    )

    assert response.status_code == 422


def test_chat_accepts_valid_request_schema():
    from app.main import ChatRequest

    request = ChatRequest(
        query="What is my educational qualification?",
        top_k=4
    )

    assert request.query == "What is my educational qualification?"
    assert request.top_k == 4
