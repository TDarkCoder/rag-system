import os
from contextlib import closing
from pathlib import Path

from database.operations import get_pgvector_version
from services.indexing import sync_documents
from services.query import query_information

DOCS_DIR = Path(os.environ.get("DOCS_DIR", "docs"))


def sync_docs() -> None:
    with closing(sync_documents(DOCS_DIR)) as results:
        for result in results:
            if result.chunk_count is not None:
                print(f"{result.action:8} {result.filename} ({result.chunk_count} chunks)")
            elif result.action == "ok":
                print(f"ok       {result.filename} (unchanged)")
            else:
                print(f"deleted  {result.filename}")


def main() -> None:
    actions = ['sync', 'search']
    version = get_pgvector_version()
    print(f"Connected. pgvector: {version or 'NOT INSTALLED'}")

    user_data = input(f"Which command you want to run ({', '.join(actions)}):")

    match user_data:
        case 'sync':
            sync_docs()
        case 'search':
            request = input("Enter your question about the indexed documents: ")
            print(query_information(request))
        case _:
            print(f'Please choose one of following commands: {", ".join(actions)}')


if __name__ == "__main__":
    main()
