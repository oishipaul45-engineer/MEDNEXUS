"""Native sqlite3 connection management and schema lifecycle utilities."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from app.core.config import get_settings
from app.db.schema import ALL_TABLES_DROP_ORDER, INDEX_STATEMENTS, SCHEMA_STATEMENTS


def create_connection(db_path: Path | None = None, *, read_only: bool = False) -> sqlite3.Connection:
    """Create a configured native sqlite3 connection."""
    target = Path(db_path) if db_path is not None else get_settings().resolved_db_path
    if not read_only:
        target.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(target), check_same_thread=False)
    else:
        uri = f"{target.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)

    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    if not read_only:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None, *, read_only: bool = False) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a sqlite3 connection and closing it cleanly."""
    conn = create_connection(db_path=db_path, read_only=read_only)
    try:
        yield conn
    finally:
        conn.close()


def initialize_schema(conn: sqlite3.Connection, *, reset: bool = False) -> None:
    """Create all normalized tables and indexes, optionally dropping existing data."""
    if reset:
        conn.execute("PRAGMA foreign_keys = OFF;")
        for table in ALL_TABLES_DROP_ORDER:
            conn.execute(f"DROP TABLE IF EXISTS {table};")
        conn.execute("PRAGMA foreign_keys = ON;")

    for ddl in SCHEMA_STATEMENTS:
        conn.execute(ddl)
    for idx in INDEX_STATEMENTS:
        conn.execute(idx)
    conn.commit()


def ensure_database_initialized(db_path: Path | None = None) -> Path:
    """Ensure the SQLite database file and schema exist without generating rows."""
    target = Path(db_path) if db_path is not None else get_settings().resolved_db_path
    with db_session(target) as conn:
        initialize_schema(conn, reset=False)
    return target
