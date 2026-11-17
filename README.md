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

The `docs/` folder is for files to be synced into the vector DB for searching.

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
