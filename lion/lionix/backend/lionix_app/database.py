"""
Database Connectivity Module for Lionix Portal.
Uses SQLite with a thread-safe connection pool for local development.
Provides a PooledConnection wrapper compatible with the reference codebase.
"""
import os
import sqlite3
import threading
import logging
from .config import Config

logger = logging.getLogger(__name__)

_db_path = None
_lock = threading.Lock()
_pool = []
_pool_lock = threading.Lock()
MAX_POOL_SIZE = 20

def _get_db_path():
    global _db_path
    if _db_path is None:
        url = Config.DATABASE_URL
        if url.startswith("sqlite:///"):
            _db_path = url.replace("sqlite:///", "")
        elif url.startswith("sqlite://"):
            _db_path = url.replace("sqlite://", "")
        else:
            _db_path = "lionix.db"
        if not os.path.isabs(_db_path):
            _db_path = os.path.join(Config.BASE_DIR, _db_path)
    return _db_path

def _create_connection():
    path = _get_db_path()
    conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

class PooledConnection:
    """Wrapper that returns connections to the pool on close()."""
    def __init__(self, conn):
        self._conn = conn
    def __getattr__(self, name):
        return getattr(self._conn, name)
    def cursor(self, *args, **kwargs):
        return self._conn.cursor(*args, **kwargs)
    def commit(self):
        self._conn.commit()
    def rollback(self):
        self._conn.rollback()
    def close(self):
        if self._conn:
            with _pool_lock:
                if len(_pool) < MAX_POOL_SIZE:
                    _pool.append(self._conn)
                else:
                    self._conn.close()
            self._conn = None

def get_connection():
    """Checkout a connection from the pool (or create a new one)."""
    with _pool_lock:
        if _pool:
            conn = _pool.pop()
            try:
                conn.execute("SELECT 1")
                return PooledConnection(conn)
            except Exception:
                conn.close()
    return PooledConnection(_create_connection())

def init_db(app=None):
    """Initialize the database by running schema.sql."""
    path = _get_db_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    schema_path = os.path.join(Config.BASE_DIR, "schema.sql")
    conn = _create_connection()
    try:
        if os.path.exists(schema_path):
            with open(schema_path, "r") as f:
                conn.executescript(f.read())
        conn.commit()
    except Exception as e:
        logger.error(f"Schema init error: {e}")
        conn.rollback()
    finally:
        conn.close()
