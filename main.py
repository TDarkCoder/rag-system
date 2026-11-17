import os
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as conn:
    row = conn.execute(
        "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
    ).fetchone()

print(f"Connected. pgvector: {row[0] if row else 'NOT INSTALLED'}")
