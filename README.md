# rag-system

A RAG (retrieval-augmented generation) project running in Docker Compose:

| Service   | Description                                              | Port |
|-----------|----------------------------------------------------------|------|
| `db`      | PostgreSQL 18 with the [pgvector](https://github.com/pgvector/pgvector) extension | 5432 |
| `app`     | Python 3.15 container (dependencies managed with [uv](https://docs.astral.sh/uv/)), kept alive for running commands | -    |
| `pgadmin` | pgAdmin 4 web GUI for the database                       | 5050 |

Database data and pgAdmin settings persist in the named volumes `pgdata` and `pgadmin_data`.

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) with the Compose plugin (`docker compose`)

## Installation

1. Create your environment file:

   ```bash
   cp .env.example .env
   ```

   Edit `.env` and change the passwords. `.env` is git-ignored.

2. Build the images:

   ```bash
   docker compose build
   ```

Python dependencies live in `pyproject.toml` and are installed with uv during the image build. After changing them, rebuild with `docker compose build app`.

## Run

Start everything in the background:

```bash
docker compose up -d --build
```

Check status:

```bash
docker compose ps
docker compose logs -f db      # follow logs of one service
```

### Use the services

- **Run commands in the app container:**

  ```bash
  docker compose exec app bash
  docker compose exec app python main.py   # verifies the DB connection and pgvector
  ```

- **pgAdmin:** open <http://localhost:5050>. The `rag-system` server is pre-registered; when prompted, enter `POSTGRES_PASSWORD` from `.env`.
- **psql:**

  ```bash
  docker compose exec db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
  ```

  (Load the variables first with `set -a; source .env; set +a`, or write the values directly.)
- **From the host:** connect to `localhost:5432` with the credentials in `.env`.

### Sync files into the vector DB

Set `OPENAI_API_KEY` in `.env` before starting the app. Put `.txt` and `.md` files in `docs/` on the host. Compose mounts this directory read-only at `/app/docs`, so edits to documents are visible in the container as soon as you save them.

```bash
docker compose exec app python main.py
```

At the `Which command you want to run (sync, search):` prompt, enter `sync`. Run it again whenever you want to apply changes from `docs/` to the database.

Sync scans `docs/` recursively, skips `README.md` and files whose names start with `.`, and identifies documents by their paths relative to `docs/`.

- `added` means the file was split into chunks, embedded, and stored.
- `updated` means the file's previous chunks were removed and replaced with newly embedded chunks.
- `ok` means the file's SHA-256 hash matched the stored hash, so its embeddings were reused.
- `deleted` means the file was absent from the scan and its document row and chunks were removed.

Sync creates the `documents` and `chunks` tables if needed. It streams each file and commits up to 100 chunks per batch. If a sync is interrupted, the file's `content_hash` stays empty and the next run processes it again.

The default embedding model is OpenAI's `text-embedding-3-small`, and `chunks.embedding` stores 1,536-dimensional vectors. If you change the model, regenerate the stored embeddings. If the new model uses a different vector size, also update `EMBEDDING_DIM` in `database/operations.py` and migrate the column to the new size.

### Ask questions about indexed documents

Run `docker compose exec app python main.py`, choose `search`, and enter a question in your own words. The app uses OpenAI tool calls to retrieve evidence from PostgreSQL and prints an answer with a verbatim excerpt and source filename. When the indexed passages do not support an answer, it prints `Information was not found.`

## Stop

Stop the containers (data is kept):

```bash
docker compose stop        # stop, keep containers
docker compose down        # stop and remove containers and network
```

Start again later with `docker compose up -d`.

### Reset all data

This deletes the named volumes, including **all database data**:

```bash
docker compose down -v
```

The next `up` re-initializes an empty database and re-runs `docker/postgres/init.sql` (which enables the `vector` extension).
