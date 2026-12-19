import os
import sqlite3
from pathlib import Path
from statistics import median
from contextlib import contextmanager

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "aviator.db")))

if not DB_PATH.is_absolute():
    DB_PATH = BASE_DIR / DB_PATH


@contextmanager
def connect():
    if DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
        try:
            yield conn
        finally:
            conn.close()
    else:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()


def init_db():
    with connect() as conn:
        if DATABASE_URL:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS rounds (
                    id BIGSERIAL PRIMARY KEY,
                    multiplier DOUBLE PRECISION NOT NULL,
                    source TEXT DEFAULT 'manual',
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
        else:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS rounds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    multiplier REAL NOT NULL,
                    source TEXT DEFAULT 'manual',
                    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
                )
            """)
        conn.commit()


def add_rounds(values, source="manual"):
    clean = []

    for value in values:
        try:
            v = round(float(value), 2)
            if 1 <= v <= 100000:
                clean.append((v, source))
        except (TypeError, ValueError):
            pass

    if not clean:
        return 0

    with connect() as conn:
        if DATABASE_URL:
            conn.executemany(
                "INSERT INTO rounds (multiplier, source) VALUES (%s, %s)",
                clean
            )
        else:
            conn.executemany(
                "INSERT INTO rounds (multiplier, source) VALUES (?, ?)",
                clean
            )
        conn.commit()

    return len(clean)


def get_rounds(limit=100):
    with connect() as conn:
        if DATABASE_URL:
            rows = conn.execute(
                "SELECT id,multiplier,source,created_at FROM rounds ORDER BY id DESC LIMIT %s",
                (max(1, int(limit)),)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id,multiplier,source,created_at FROM rounds ORDER BY id DESC LIMIT ?",
                (max(1, int(limit)),)
            ).fetchall()

    return [dict(r) for r in rows]


def get_total_count():
    with connect() as conn:
        row = conn.execute("SELECT COUNT(*) AS count FROM rounds").fetchone()
        return int(row["count"])


def get_stats():
    with connect() as conn:
        values = [
            float(r["multiplier"])
            for r in conn.execute("SELECT multiplier FROM rounds").fetchall()
        ]

    n = len(values)

    if not n:
        return {
            "count": 0,
            "average": 0,
            "median": 0,
            "highest": 0,
            "below_2_pct": 0,
            "two_to_five_pct": 0,
            "five_to_ten_pct": 0,
            "ten_plus_pct": 0
        }

    return {
        "count": n,
        "average": sum(values) / n,
        "median": median(values),
        "highest": max(values),
        "below_2_pct": sum(v < 2 for v in values) * 100 / n,
        "two_to_five_pct": sum(2 <= v < 5 for v in values) * 100 / n,
        "five_to_ten_pct": sum(5 <= v < 10 for v in values) * 100 / n,
        "ten_plus_pct": sum(v >= 10 for v in values) * 100 / n
    }