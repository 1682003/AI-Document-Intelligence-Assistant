FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    APP_DOCUMENT_DIR=/app/data/documents \
    CHROMA_PERSIST_DIR=/app/data/vector_store \
    CONVERSATION_DB_PATH=/app/data/vector_store/conversations.sqlite3

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY app ./app

RUN mkdir -p /app/data/documents /app/data/vector_store

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
