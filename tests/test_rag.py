import json
import urllib.error

import pytest

import app.services.rag_service as rag


def test_no_relevant_chunks_returns_without_calling_ollama(monkeypatch):
    def fake_search(**kwargs):
        return {"matches": []}

    def unexpected_ollama_call(*args, **kwargs):
        raise AssertionError("Ollama should not be called without retrieved chunks.")

    monkeypatch.setattr(rag, "search_document_chunks", fake_search)
    monkeypatch.setattr(rag.urllib.request, "urlopen", unexpected_ollama_call)

    result = rag.answer_document_question(
        document_id="test-document",
        question="What is this document about?"
    )

    assert result["retrieved_chunks"] == 0
    assert result["sources"] == []
    assert "could not find relevant information" in result["answer"].lower()


def test_rag_sends_retrieved_context_to_ollama(monkeypatch):
    captured = {}

    def fake_search(**kwargs):
        assert kwargs["document_id"] == "test-document"
        assert kwargs["query"] == "Where did the person work?"
        return {
            "matches": [
                {
                    "text": "Worked at Example Technologies as a Python intern.",
                    "metadata": {"chunk_number": 2},
                    "distance": 0.25
                }
            ]
        }

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self):
            return json.dumps({
                "message": {
                    "content": "The person worked at Example Technologies. [Chunk 2]"
                }
            }).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(rag, "search_document_chunks", fake_search)
    monkeypatch.setattr(rag.urllib.request, "urlopen", fake_urlopen)

    result = rag.answer_document_question(
        document_id="test-document",
        question="Where did the person work?"
    )

    payload = json.loads(captured["request"].data.decode("utf-8"))
    user_message = payload["messages"][1]["content"]

    assert "Example Technologies" in user_message
    assert "Where did the person work?" in user_message
    assert payload["model"] == rag.MODEL_NAME
    assert payload["stream"] is False
    assert captured["timeout"] == 180

    assert "Example Technologies" in result["answer"]
    assert result["retrieved_chunks"] == 1
    assert result["sources"][0]["chunk_number"] == 2
    assert result["model"] == rag.MODEL_NAME


def test_rag_handles_ollama_connection_failure(monkeypatch):
    def fake_search(**kwargs):
        return {
            "matches": [
                {
                    "text": "Python developer experience.",
                    "metadata": {"chunk_number": 1},
                    "distance": 0.2
                }
            ]
        }

    def failed_connection(*args, **kwargs):
        raise urllib.error.URLError("Connection refused")

    monkeypatch.setattr(rag, "search_document_chunks", fake_search)
    monkeypatch.setattr(rag.urllib.request, "urlopen", failed_connection)

    with pytest.raises(RuntimeError, match="Cannot connect to local Ollama"):
        rag.answer_document_question(
            document_id="test-document",
            question="What experience is mentioned?"
        )
