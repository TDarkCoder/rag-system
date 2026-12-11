from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from pgvector import Vector

from database.connection import get_shared_connection, register_connection

EMBEDDING_DIM = 1536  # must match the embedding model (text-embedding-3-small)
MAX_COSINE_DISTANCE = 0.7
DOCUMENT_SYNC_LOCK = (1918986033, 1)  # application advisory lock namespace and key
PENDING_HASH = ""  # content_hash of a document whose sync has not finished


def get_pgvector_version() -> str | None:
    row = get_shared_connection().execute(
        "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
    ).fetchone()
    return row[0] if row else None


def init_schema() -> None:
    conn = get_shared_connection()
    with conn.transaction():
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id           BIGSERIAL PRIMARY KEY,
                filename     TEXT NOT NULL UNIQUE,
                content_hash TEXT NOT NULL,
                synced_at    TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS chunks (
                id          BIGSERIAL PRIMARY KEY,
                document_id BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                chunk_index INT NOT NULL,
                content     TEXT NOT NULL,
                embedding   vector({EMBEDDING_DIM}) NOT NULL,
                UNIQUE (document_id, chunk_index)
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS chunks_embedding_idx
                ON chunks USING hnsw (embedding vector_cosine_ops)
            """
        )


def list_documents() -> dict[str, str]:
    rows = get_shared_connection().execute(
        "SELECT filename, content_hash FROM documents"
    ).fetchall()
    return dict(rows)


def search_chunks(embedding: Sequence[float]) -> list[tuple[str, int, str]]:
    return get_shared_connection().execute(
        """
        SELECT documents.filename, chunks.chunk_index, chunks.content
        FROM chunks
        JOIN documents ON documents.id = chunks.document_id
        WHERE documents.content_hash <> %s
          AND (chunks.embedding <=> %s) <= %s
        ORDER BY chunks.embedding <=> %s, documents.filename, chunks.chunk_index
        LIMIT 12
        """,
        (PENDING_HASH, Vector(embedding), MAX_COSINE_DISTANCE, Vector(embedding)),
    ).fetchall()


def find_phrase(phrase: str, document: str | None) -> list[tuple[str, int, str]]:
    return get_shared_connection().execute(
        """
        SELECT documents.filename, chunks.chunk_index, chunks.content
        FROM chunks
        JOIN documents ON documents.id = chunks.document_id
        WHERE documents.content_hash <> %s
          AND (%s::text IS NULL OR documents.filename = %s)
          AND strpos(lower(regexp_replace(chunks.content, '[[:space:]]+', ' ', 'g')),
                     lower(%s)) > 0
        ORDER BY documents.filename, chunks.chunk_index
        LIMIT 12
        """,
        (PENDING_HASH, document, document, " ".join(phrase.split())),
    ).fetchall()


def read_context(document: str, end_index: int) -> list[tuple[str, int, str]]:
    return get_shared_connection().execute(
        """
        SELECT documents.filename, chunks.chunk_index, chunks.content
        FROM chunks
        JOIN documents ON documents.id = chunks.document_id
        WHERE documents.content_hash <> %s AND documents.filename = %s
          AND chunks.chunk_index BETWEEN %s AND %s
        ORDER BY chunks.chunk_index
        """,
        (PENDING_HASH, document, max(0, end_index - 11), end_index),
    ).fetchall()


def begin_document(filename: str) -> int:
    conn = get_shared_connection()
    with conn.transaction():
        document_id = conn.execute(
            """
            INSERT INTO documents (filename, content_hash)
            VALUES (%s, %s) ON CONFLICT (filename)
            DO
            UPDATE SET content_hash = EXCLUDED.content_hash, synced_at = now()
                RETURNING id
            """,
            (filename, PENDING_HASH),
        ).fetchone()[0]
        conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
    return document_id


def add_chunks(
        document_id: int,
        start_index: int,
        chunks: Sequence[str],
        embeddings: Sequence[Sequence[float]],
) -> None:
    rows = [
        (document_id, start_index + index, text, embedding)
        for index, (text, embedding) in enumerate(zip(chunks, embeddings, strict=True))
    ]
    conn = get_shared_connection()
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (document_id, chunk_index, content, embedding) "
            "VALUES (%s, %s, %s, %s)",
            rows,
        )


def finish_document(document_id: int, content_hash: str) -> None:
    get_shared_connection().execute(
        "UPDATE documents SET content_hash = %s, synced_at = now() WHERE id = %s",
        (content_hash, document_id),
    )


def delete_document(filename: str) -> None:
    get_shared_connection().execute(
        "DELETE FROM documents WHERE filename = %s", (filename,)
    )


@contextmanager
def lock_document_sync() -> Iterator[None]:
    # Hold the lock on a separate session so indexing can commit each batch.
    with register_connection(autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s, %s)", DOCUMENT_SYNC_LOCK)
        yield
