from unittest.mock import Mock

from app.services import cloud_rag_service


def test_cloud_rag_retrieves_generates_and_persists(monkeypatch):
    events = []

    class FakeSupabase:
        def __init__(self, token):
            assert token == "verified-user-token"

        def get_document(self, document_id):
            return {"id": document_id}

        def search_chunks(self, embedding, document_id, top_k):
            assert embedding == [0.1] * 768
            assert top_k == 3
            return [{
                "chunk_number": 7,
                "content": "Python and FastAPI are listed.",
                "section": "Skills",
                "similarity": 0.82,
            }]

        def get_history(self, session_id, document_id, limit):
            return [
                {"role": "assistant", "content": "Earlier answer"},
                {"role": "user", "content": "Earlier question"},
            ]

        def save_turn(self, **kwargs):
            events.append(kwargs)

    class FakeEmbeddings:
        def embed(self, question, task_type):
            assert task_type == "RETRIEVAL_QUERY"
            return [0.1] * 768

    class FakeGeneration:
        model = "gemini-test"

        def generate(self, question, context, history):
            assert "[Chunk 7]" in context
            assert [item["role"] for item in history] == ["user", "assistant"]
            return "FastAPI is listed [Chunk 7]."

    monkeypatch.setattr(cloud_rag_service, "SupabaseUserClient", FakeSupabase)
    monkeypatch.setattr(cloud_rag_service, "GeminiEmbeddingClient", FakeEmbeddings)
    monkeypatch.setattr(cloud_rag_service, "GeminiGenerationClient", FakeGeneration)

    result = cloud_rag_service.answer_cloud_document_question(
        access_token="verified-user-token",
        user_id="user-1",
        document_id="doc-1",
        session_id="session-1",
        question="Which framework?",
        top_k=3,
    )

    assert result["answer"] == "FastAPI is listed [Chunk 7]."
    assert result["sources"][0]["chunk_number"] == 7
    assert result["model"] == "gemini-test"
    assert events[0]["user_id"] == "user-1"


def test_cloud_rag_returns_not_found_when_rls_hides_document(monkeypatch):
    class FakeSupabase:
        def __init__(self, token):
            pass

        def get_document(self, document_id):
            return None

    monkeypatch.setattr(cloud_rag_service, "SupabaseUserClient", FakeSupabase)
    try:
        cloud_rag_service.answer_cloud_document_question(
            access_token="token",
            user_id="user-1",
            document_id="other-users-doc",
            session_id="session-1",
            question="Question?",
        )
    except LookupError as exc:
        assert str(exc) == "Document not found"
    else:
        raise AssertionError("Expected a hidden document to return not found")
