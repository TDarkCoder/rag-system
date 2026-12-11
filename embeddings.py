import codecs
import hashlib
import os
from collections.abc import Iterable, Iterator
from functools import cache
from pathlib import Path

from openai import OpenAI

EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")
READ_BLOCK_BYTES = 256 * 1024
HASH_BLOCK_BYTES = 1024 * 1024


def read_text_blocks(path: Path, hasher: "hashlib._Hash") -> Iterator[str]:
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    with path.open("rb") as f:
        while raw := f.read(READ_BLOCK_BYTES):
            hasher.update(raw)
            if text := decoder.decode(raw):
                yield text
    if tail := decoder.decode(b"", final=True):
        yield tail


def hash_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        while raw := f.read(HASH_BLOCK_BYTES):
            hasher.update(raw)
    return hasher.hexdigest()


def iter_chunks(blocks: Iterable[str], size: int = 1000, overlap: int = 200) -> Iterator[str]:
    it = iter(blocks)
    buf, pos, exhausted = "", 0, False
    while True:
        while len(buf) - pos < size and not exhausted:
            nxt = next(it, None)
            if nxt is None:
                exhausted = True
            else:
                buf, pos = buf[pos:] + nxt, 0
        remaining = len(buf) - pos
        if remaining <= 0:
            return
        if remaining <= size and exhausted:
            if piece := buf[pos:].strip():
                yield piece
            return
        end = pos + size
        for sep in ("\n\n", "\n", ". ", " "):
            cut = buf.rfind(sep, pos + size // 2, end)
            if cut != -1:
                end = cut + len(sep)
                break
        if piece := buf[pos:end].strip():
            yield piece
        pos = max(end - overlap, pos + 1)


@cache
def get_openai_client() -> OpenAI:
    return OpenAI()


def embed_texts(texts: list[str]) -> list[list[float]]:
    response = get_openai_client().embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in response.data]
