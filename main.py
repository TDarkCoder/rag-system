import hashlib
import os
from itertools import batched
from pathlib import Path
from random import choice

from database.operations import (
    add_chunks,
    begin_document,
    delete_document,
    finish_document,
    get_pgvector_version,
    init_schema,
    list_documents,
)
from embeddings import embed_texts, hash_file, iter_chunks, read_text_blocks

DOCS_DIR = Path(os.environ.get("DOCS_DIR", "docs"))
SUPPORTED_SUFFIXES = {".txt", ".md"}
IGNORED_FILES = {"README.md"}  # describes the folder itself, not searchable content
EMBED_BATCH_SIZE = 100  # chunks embedded and committed per step


def scan_docs() -> dict[str, Path]:
    return {
        path.relative_to(DOCS_DIR).as_posix(): path
        for path in sorted(DOCS_DIR.rglob("*"))
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_SUFFIXES
        and path.name not in IGNORED_FILES
        and not path.name.startswith(".")
    }


def sync_docs() -> None:
    files = scan_docs()

    init_schema()
    stored = list_documents()

    for filename in sorted(stored.keys() - files.keys()):
        delete_document(filename)
        print(f"deleted  {filename}")

    for filename, path in files.items():
        if stored.get(filename) == hash_file(path):
            print(f"ok       {filename} (unchanged)")
            continue
        n_chunks = sync_file(filename, path)
        action = "updated" if filename in stored else "added"
        print(f"{action:8} {filename} ({n_chunks} chunks)")


def sync_file(filename: str, path: Path) -> int:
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


def main() -> None:
    actions = ['sync', 'ask']
    version = get_pgvector_version()
    print(f"Connected. pgvector: {version or 'NOT INSTALLED'}")

    user_data = input(f"Which command you want to run ({', '.join(actions)}):")

    match user_data:
        case 'sync':
            sync_docs()
        case 'ask':
            print('In the process of being added')
        case _:
            print(f'Please choose one of following commands: {", ".join(actions)}')


if __name__ == "__main__":
    main()
