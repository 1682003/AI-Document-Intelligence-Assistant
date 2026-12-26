from pathlib import Path
import sqlite3

DB_PATH = Path("app_data") / "conversations.db"


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_memory():
    with _connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS conversation_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversation_session
            ON conversation_messages(session_id, document_id, id)
        """)


def get_conversation_history(
    session_id: str,
    document_id: str,
    limit: int = 8
) -> list:
    initialize_memory()

    with _connect() as connection:
        rows = connection.execute("""
            SELECT role, content
            FROM conversation_messages
            WHERE session_id = ? AND document_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (session_id, document_id, limit)).fetchall()

    return [
        {"role": row["role"], "content": row["content"]}
        for row in reversed(rows)
    ]


def save_conversation_turn(
    session_id: str,
    document_id: str,
    question: str,
    answer: str
):
    initialize_memory()

    with _connect() as connection:
        connection.execute("""
            INSERT INTO conversation_messages
                (session_id, document_id, role, content)
            VALUES (?, ?, 'user', ?)
        """, (session_id, document_id, question))

        connection.execute("""
            INSERT INTO conversation_messages
                (session_id, document_id, role, content)
            VALUES (?, ?, 'assistant', ?)
        """, (session_id, document_id, answer))

        # Keep only the latest 20 messages for this session.
        connection.execute("""
            DELETE FROM conversation_messages
            WHERE session_id = ? AND document_id = ?
            AND id NOT IN (
                SELECT id
                FROM conversation_messages
                WHERE session_id = ? AND document_id = ?
                ORDER BY id DESC
                LIMIT 20
            )
        """, (
            session_id, document_id,
            session_id, document_id
        ))
