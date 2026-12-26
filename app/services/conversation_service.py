import os
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(
    os.getenv("CONVERSATION_DB_PATH", "vector_store/conversations.sqlite3")
)


def _connect():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(DATABASE_PATH), timeout=15)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS conversation_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            document_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_conversation_session
        ON conversation_messages(session_id, document_id, id)
    """)
    connection.commit()
    return connection


def get_history(session_id: str, document_id: str, limit: int = 8):
    connection = _connect()
    try:
        rows = connection.execute(
            """
            SELECT role, content
            FROM conversation_messages
            WHERE session_id = ? AND document_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, document_id, limit)
        ).fetchall()

        return [
            {"role": role, "content": content}
            for role, content in reversed(rows)
        ]
    finally:
        connection.close()


def save_turn(
    session_id: str,
    document_id: str,
    question: str,
    answer: str
):
    connection = _connect()
    try:
        connection.execute(
            """
            INSERT INTO conversation_messages
            (session_id, document_id, role, content)
            VALUES (?, ?, 'user', ?)
            """,
            (session_id, document_id, question)
        )

        connection.execute(
            """
            INSERT INTO conversation_messages
            (session_id, document_id, role, content)
            VALUES (?, ?, 'assistant', ?)
            """,
            (session_id, document_id, answer)
        )

        connection.commit()
    finally:
        connection.close()


def clear_history(session_id: str, document_id: str):
    connection = _connect()
    try:
        cursor = connection.execute(
            """
            DELETE FROM conversation_messages
            WHERE session_id = ? AND document_id = ?
            """,
            (session_id, document_id)
        )
        connection.commit()
        return cursor.rowcount
    finally:
        connection.close()


def delete_document_history(document_id: str):
    connection = _connect()
    try:
        cursor = connection.execute(
            "DELETE FROM conversation_messages WHERE document_id = ?",
            (document_id,)
        )
        connection.commit()
        return cursor.rowcount
    finally:
        connection.close()
