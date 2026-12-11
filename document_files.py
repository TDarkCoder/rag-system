import codecs
import hashlib
from collections.abc import Iterable, Iterator
from pathlib import Path

SUPPORTED_SUFFIXES = {".txt", ".md"}
IGNORED_FILES = {"README.md"}  # describes the folder itself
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


def scan_docs(directory: Path) -> dict[str, Path]:
    return {
        path.relative_to(directory).as_posix(): path
        for path in sorted(directory.rglob("*"))
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_SUFFIXES
        and path.name not in IGNORED_FILES
        and not path.name.startswith(".")
    }
