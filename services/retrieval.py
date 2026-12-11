from database.operations import find_phrase, search_chunks
from embeddings import embed_texts


def search_documents(query: str, phrase: str | None) -> list[tuple[str, int, str]]:
    if phrase and phrase.strip():
        matches = find_phrase(phrase, None)
        if matches:
            return matches
    query = query.strip()
    return search_chunks(embed_texts([query])[0]) if query else []
