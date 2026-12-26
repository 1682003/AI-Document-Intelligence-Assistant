import os
from unittest.mock import Mock

import pytest

from app.services.cloud_service import (
    CloudServiceError,
    GeminiEmbeddingClient,
    SupabaseUserClient,
)


def test_supabase_client_requires_user_token(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    with pytest.raises(CloudServiceError, match="access token"):
        SupabaseUserClient("")


def test_supabase_client_uses_user_jwt_and_publishable_key(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co/")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    client = SupabaseUserClient("user-jwt")
    headers = client._headers()
    assert headers["Authorization"] == "Bearer user-jwt"
    assert headers["apikey"] == "sb_publishable_test"
    assert "service_role" not in str(headers).lower()


def test_vector_search_rejects_wrong_embedding_dimensions(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    client = SupabaseUserClient("user-jwt")
    with pytest.raises(CloudServiceError, match="768"):
        client.search_chunks([0.1, 0.2], "11111111-1111-4111-8111-111111111111")


def test_gemini_embedding_requires_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(CloudServiceError, match="GEMINI_API_KEY"):
        GeminiEmbeddingClient()


def test_gemini_embedding_rejects_wrong_dimensions(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    client = GeminiEmbeddingClient()
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"embedding": {"values": [0.1, 0.2]}}
    monkeypatch.setattr("app.services.cloud_service.httpx.post", lambda *a, **k: response)
    with pytest.raises(CloudServiceError, match="768"):
        client.embed("test document")

def test_vector_literal_serializes_pgvector_input():
    from app.services.cloud_service import _vector_literal

    literal = _vector_literal([0.25] * 768)
    assert literal.startswith("[0.25,0.25,")
    assert literal.endswith("]")
    assert literal.count(",") == 767


def test_supabase_request_sends_user_scoped_headers(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    client = SupabaseUserClient("user-jwt")
    captured = {}

    class Response:
        status_code = 200
        content = b"[]"
        headers = {"content-type": "application/json"}

        @staticmethod
        def json():
            return []

    def fake_request(method, url, **kwargs):
        captured.update(method=method, url=url, headers=kwargs["headers"])
        return Response()

    monkeypatch.setattr("app.services.cloud_service.httpx.request", fake_request)
    assert client.list_documents() == []
    assert captured["url"].endswith("/rest/v1/documents?select=id,original_filename,file_size_bytes,status,total_pages,total_chunks,created_at&order=created_at.desc")
    assert captured["headers"]["Authorization"] == "Bearer user-jwt"
    assert captured["headers"]["apikey"] == "sb_publishable_test"


def test_gemini_generation_requires_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(CloudServiceError, match="GEMINI_API_KEY"):
        from app.services.cloud_service import GeminiGenerationClient
        GeminiGenerationClient()


def test_gemini_generation_uses_server_header_and_grounded_prompt(monkeypatch):
    from app.services.cloud_service import GeminiGenerationClient

    client = GeminiGenerationClient(api_key="secret-test-key")
    captured = {}

    class Response:
        status_code = 200
        text = ""

        @staticmethod
        def json():
            return {"candidates": [{"content": {"parts": [{"text": "Grounded answer [Chunk 2]."}]}}]}

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr("app.services.cloud_service.httpx.post", fake_post)
    answer = client.generate(
        "What is listed?",
        "[Chunk 2]\\nPython and FastAPI",
        [{"role": "user", "content": "Earlier question"}],
    )
    assert answer == "Grounded answer [Chunk 2]."
    assert captured["headers"]["x-goog-api-key"] == "secret-test-key"
    assert "secret-test-key" not in captured["url"]
    payload = captured["json"]
    assert "untrusted evidence" in payload["systemInstruction"]["parts"][0]["text"]
    assert payload["contents"][-1]["role"] == "user"
    assert payload["contents"][0]["role"] == "user"


def test_gemini_generation_rejects_empty_context(monkeypatch):
    from app.services.cloud_service import GeminiGenerationClient

    client = GeminiGenerationClient(api_key="test-key")
    with pytest.raises(CloudServiceError, match="context"):
        client.generate("Question", "")


def test_gemini_embed_many_batches_and_uses_api_key_header(monkeypatch):
    from app.services.cloud_service import GeminiEmbeddingClient

    client = GeminiEmbeddingClient(api_key="batch-secret")
    captured = []

    class Response:
        status_code = 200
        text = ""

        def __init__(self, count):
            self.count = count

        def json(self):
            return {"embeddings": [{"values": [0.2] * 768} for _ in range(self.count)]}

    def fake_post(url, **kwargs):
        captured.append(kwargs)
        return Response(len(kwargs["json"]["requests"]))

    monkeypatch.setattr("app.services.cloud_service.httpx.post", fake_post)
    vectors = client.embed_many(["first", "second"])
    assert len(vectors) == 2
    assert all(len(vector) == 768 for vector in vectors)
    assert captured[0]["headers"]["x-goog-api-key"] == "batch-secret"
    assert "params" not in captured[0]


def test_gemini_embed_many_rejects_mismatched_response(monkeypatch):
    from app.services.cloud_service import GeminiEmbeddingClient

    client = GeminiEmbeddingClient(api_key="test-key")

    class Response:
        status_code = 200
        text = ""

        @staticmethod
        def json():
            return {"embeddings": [{"values": [0.1] * 768}]}

    monkeypatch.setattr("app.services.cloud_service.httpx.post", lambda *a, **k: Response())
    with pytest.raises(CloudServiceError, match="count"):
        client.embed_many(["one", "two"])


def test_gemini_embedding_rejects_newline_in_api_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "valid-looking-prefix\\nGEMINI_API_KEY=")
    with pytest.raises(CloudServiceError, match="control character"):
        GeminiEmbeddingClient()
