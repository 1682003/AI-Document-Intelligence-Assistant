from unittest.mock import patch

from app.services import langgraph_rag_service as rag


DOCUMENT_ID = "08878936-f678-440a-93c3-56abec9c7636"


def sample_match():
    return {
        "id": f"{DOCUMENT_ID}_chunk_5",
        "text": "SKILLS\nTools: Git, GitHub\nLibraries: Pandas, NumPy",
        "metadata": {
            "document_id": DOCUMENT_ID,
            "section": "SKILLS",
            "chunk_number": 5,
        },
        "relevance_score": 0.73,
    }


def test_retrieval_returns_matching_chunks():
    with patch.object(
        rag,
        "search_document_chunks",
        return_value={"matches": [sample_match()]},
    ):
        result = rag.retrieve_node({
            "document_id": DOCUMENT_ID,
            "question": "Which tools are listed?",
            "top_k": 4,
        })

    assert len(result["retrieved_chunks"]) == 1
    assert "[Chunk 5]" in result["context"]
    assert result["sources"][0]["chunk_number"] == 5


def test_graph_abstains_when_no_chunks_found():
    with patch.object(
        rag,
        "search_document_chunks",
        return_value={"matches": []},
    ):
        result = rag.rag_graph.invoke({
            "document_id": DOCUMENT_ID,
            "question": "What is the person's salary?",
            "top_k": 4,
            "conversation_history": [],
        })

    assert result["retrieved_chunks"] == []
    assert result["sources"] == []
    assert "could not find relevant information" in result["answer"].lower()


def test_graph_generates_answer_from_retrieved_context():
    with (
        patch.object(
            rag,
            "search_document_chunks",
            return_value={"matches": [sample_match()]},
        ),
        patch.object(
            rag,
            "answer_chain",
            new=type(
                "FakeChain",
                (),
                {
                    "invoke": lambda self, values:
                    "The listed tools are Git and GitHub [Chunk 5]."
                },
            )(),
        ),
    ):
        result = rag.rag_graph.invoke({
            "document_id": DOCUMENT_ID,
            "question": "Which tools are listed?",
            "top_k": 4,
            "conversation_history": [],
        })

    assert "Git and GitHub" in result["answer"]
    assert len(result["retrieved_chunks"]) == 1
    assert result["sources"][0]["chunk_number"] == 5


def test_history_is_formatted():
    history = [
        {"role": "user", "content": "What skills are listed?"},
        {"role": "assistant", "content": "The document lists technical skills."},
    ]

    formatted = rag.format_history(history)

    assert "user:" in formatted
    assert "assistant:" in formatted
