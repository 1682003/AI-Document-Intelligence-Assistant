import pytest
from fastapi.testclient import TestClient

import app.main as main


client = TestClient(main.app)


def setup_module():
    main.app.dependency_overrides[main.get_current_user] = lambda: {
        "user_id": "11111111-1111-4111-8111-111111111111",
        "claims": {"role": "authenticated"},
    }


def teardown_module():
    main.app.dependency_overrides.clear()


def test_document_api_rejects_missing_authentication():
    main.app.dependency_overrides.clear()
    response = client.get("/api/documents")
    assert response.status_code == 401
    main.app.dependency_overrides[main.get_current_user] = lambda: {
        "user_id": "11111111-1111-4111-8111-111111111111",
        "claims": {"role": "authenticated"},
    }


def test_document_owner_check_hides_other_users_documents(tmp_path, monkeypatch):
    import json
    from fastapi import HTTPException

    monkeypatch.setattr(main, "DOCUMENT_DIR", tmp_path)
    doc_id = "22222222-2222-4222-8222-222222222222"
    (tmp_path / f"{doc_id}.pdf").write_bytes(b"%PDF-test")
    (tmp_path / f"{doc_id}.meta.json").write_text(
        json.dumps({"user_id": "33333333-3333-4333-8333-333333333333"}),
        encoding="utf-8",
    )
    try:
        main.require_document_owner(doc_id, "11111111-1111-4111-8111-111111111111")
        assert False, "Another user's document must not be accessible"
    except HTTPException as exc:
        assert exc.status_code == 404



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


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("get", "/api/documents", {}),
        ("post", "/api/documents/upload", {"files": {"file": ("sample.pdf", b"%PDF-1.4 test", "application/pdf")}}),
        ("delete", "/api/documents/08878936-f678-440a-93c3-56abec9c7636", {}),
        ("post", "/api/documents/08878936-f678-440a-93c3-56abec9c7636/extract", {}),
        ("post", "/api/documents/08878936-f678-440a-93c3-56abec9c7636/chunk", {}),
        ("post", "/api/documents/08878936-f678-440a-93c3-56abec9c7636/index", {}),
        ("post", "/api/documents/08878936-f678-440a-93c3-56abec9c7636/search", {"json": {"query": "test"}}),
        ("post", "/api/documents/08878936-f678-440a-93c3-56abec9c7636/chat", {"json": {"query": "test"}}),
        ("delete", "/api/documents/08878936-f678-440a-93c3-56abec9c7636/sessions/08878936-f678-440a-93c3-56abec9c7636", {}),
    ],
)
def test_all_document_endpoints_require_authentication(method, path, kwargs):
    main.app.dependency_overrides.clear()
    try:
        response = getattr(client, method)(path, **kwargs)
        assert response.status_code == 401
    finally:
        main.app.dependency_overrides[main.get_current_user] = lambda: {
            "user_id": "11111111-1111-4111-8111-111111111111",
            "claims": {"role": "authenticated"},
        }


def test_cloud_pdf_text_extracts_text_without_writing_local_files(monkeypatch):
    class FakePage:
        def extract_text(self):
            return "Cloud PDF text"

    class FakeReader:
        is_encrypted = False
        pages = [FakePage(), FakePage()]

    monkeypatch.setattr(main, "PdfReader", lambda source: FakeReader())
    result = main.cloud_pdf_text(b"%PDF-fake")
    assert result["total_pages"] == 2
    assert result["pages_with_text"] == 2
    assert "Cloud PDF text" in result["extracted_text"]


def test_cloud_pdf_text_rejects_scanned_pdf(monkeypatch):
    class FakePage:
        def extract_text(self):
            return ""

    class FakeReader:
        is_encrypted = False
        pages = [FakePage()]

    monkeypatch.setattr(main, "PdfReader", lambda source: FakeReader())
    with pytest.raises(ValueError, match="scanned or image-only"):
        main.cloud_pdf_text(b"%PDF-fake")


def test_cloud_mode_is_opt_in(monkeypatch):
    monkeypatch.delenv("DOCUMIND_DATA_BACKEND", raising=False)
    assert main.cloud_mode() is False
    monkeypatch.setenv("DOCUMIND_DATA_BACKEND", "supabase")
    assert main.cloud_mode() is True
