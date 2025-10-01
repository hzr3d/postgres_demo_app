import os
import time
from contextlib import contextmanager
from typing import Optional
from psycopg_pool import ConnectionPool

# Works in Compose even without .env
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@db:5432/appdb",
)

_pool: Optional[ConnectionPool] = None

def _create_pool():
    # Do not connect at import time
    return ConnectionPool(conninfo=DATABASE_URL, min_size=1, max_size=10, kwargs={"autocommit": False})

def get_pool(retries: int = 30, delay: float = 1.0) -> ConnectionPool:
    """Create pool lazily and verify a connection once before returning it."""
    global _pool
    if _pool is not None:
        return _pool
    last_err = None
    for _ in range(retries):
        try:
            _pool = _create_pool()
            with _pool.connection() as _:
                pass
            return _pool
        except Exception as e:
            last_err = e
            time.sleep(delay)
    raise last_err

@contextmanager
def get_conn():
    pool = get_pool()
    with pool.connection() as conn:
        yield conn

SCHEMA_SQL_PATH = os.path.join(os.path.dirname(__file__), "sql", "init.sql")

_initialized = False
def ensure_schema(retries: int = 30, delay: float = 1.0):
    """Idempotent schema init, safe to call from endpoints."""
    global _initialized
    if _initialized:
        return
    last_err = None
    for _ in range(retries):
        try:
            with open(SCHEMA_SQL_PATH, "r", encoding="utf-8") as f:
                sql = f.read()
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                conn.commit()
            _initialized = True
            return
        except Exception as e:
            last_err = e
            time.sleep(delay)
    raise last_err

