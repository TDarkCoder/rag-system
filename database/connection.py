import atexit
import os

import psycopg
from pgvector.psycopg import register_vector

_shared: psycopg.Connection | None = None


def register_connection() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3)
    register_vector(conn)
    return conn


def get_shared_connection() -> psycopg.Connection:
    global _shared
    if _shared is None or _shared.closed or _shared.broken:
        _shared = register_connection()
        _shared.autocommit = True
    return _shared


@atexit.register
def _close_shared() -> None:
    if _shared is not None and not _shared.closed:
        _shared.close()
