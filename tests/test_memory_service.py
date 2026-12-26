import app.services.memory_service as memory


def test_conversation_history_is_saved_and_returned_in_order(tmp_path, monkeypatch):
    monkeypatch.setattr(
        memory,
        "DB_PATH",
        tmp_path / "test_memory.db"
    )

    memory.save_conversation_turn(
        "session-1", "document-1",
        "Where did I work?",
        "IT technology Indore."
    )

    memory.save_conversation_turn(
        "session-1", "document-1",
        "What was my role?",
        "Data Scientist Intern."
    )

    history = memory.get_conversation_history(
        "session-1", "document-1"
    )

    assert len(history) == 4
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"
    assert history[2]["content"] == "What was my role?"
    assert history[3]["content"] == "Data Scientist Intern."


def test_conversations_are_isolated_by_session(tmp_path, monkeypatch):
    monkeypatch.setattr(
        memory,
        "DB_PATH",
        tmp_path / "test_memory.db"
    )

    memory.save_conversation_turn(
        "session-1", "document-1", "Question one", "Answer one"
    )

    history = memory.get_conversation_history(
        "session-2", "document-1"
    )

    assert history == []


def test_conversations_are_isolated_by_document(tmp_path, monkeypatch):
    monkeypatch.setattr(
        memory,
        "DB_PATH",
        tmp_path / "test_memory.db"
    )

    memory.save_conversation_turn(
        "session-1", "document-1", "Question one", "Answer one"
    )

    history = memory.get_conversation_history(
        "session-1", "document-2"
    )

    assert history == []


def test_old_messages_are_trimmed(tmp_path, monkeypatch):
    monkeypatch.setattr(
        memory,
        "DB_PATH",
        tmp_path / "test_memory.db"
    )

    for number in range(12):
        memory.save_conversation_turn(
            "session-1",
            "document-1",
            f"Question {number}",
            f"Answer {number}"
        )

    history = memory.get_conversation_history(
        "session-1", "document-1", limit=30
    )

    assert len(history) == 20
    assert history[0]["content"] == "Question 2"
    assert history[-1]["content"] == "Answer 11"
