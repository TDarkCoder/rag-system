import hashlib
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import batched
from pathlib import Path

from database.operations import (
    add_chunks,
    begin_document,
    delete_document,
    finish_document,
    init_schema,
    list_documents,
    lock_document_sync,
)
from document_files import hash_file, iter_chunks, read_text_blocks, scan_docs
from embeddings import embed_texts

EMBED_BATCH_SIZE = 100


@dataclass(frozen=True)
class SyncResult:
    action: str
    filename: str
    chunk_count: int | None = None


def sync_documents(directory: Path) -> Iterator[SyncResult]:
    with lock_document_sync():
        files = scan_docs(directory)
        init_schema()
        stored = list_documents()

        for filename in sorted(stored.keys() - files.keys()):
            delete_document(filename)
            yield SyncResult("deleted", filename)

        for filename, path in files.items():
            if stored.get(filename) == hash_file(path):
                yield SyncResult("ok", filename)
                continue
            chunk_count = _sync_file(filename, path)
            action = "updated" if filename in stored else "added"
            yield SyncResult(action, filename, chunk_count)


def _sync_file(filename: str, path: Path) -> int:
    hasher = hashlib.sha256()
    chunks = iter_chunks(read_text_blocks(path, hasher))
    count = 0
    document_id = begin_document(filename)
    for batch in batched(chunks, EMBED_BATCH_SIZE):
        texts = list(batch)
        add_chunks(document_id, count, texts, embed_texts(texts))
        count += len(texts)
    finish_document(document_id, hasher.hexdigest())
    return count
