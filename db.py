import sqlite3
import hashlib
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "code_reviewer.db")


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            username     TEXT NOT NULL,
            snippet_name TEXT,
            language     TEXT,
            code         TEXT,
            score        REAL,
            created_at   TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.commit()
    conn.close()


def register_user(username: str, password: str) -> bool:
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username.strip(), _hash(password))
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False


def login_user(username: str, password: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    row  = conn.execute(
        "SELECT password FROM users WHERE username = ?",
        (username.strip(),)
    ).fetchone()
    conn.close()
    return row is not None and row[0] == _hash(password)


def save_history(username: str, snippet_name: str, language: str, code: str, score: float):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO history (username, snippet_name, language, code, score) VALUES (?,?,?,?,?)",
        (username, snippet_name, language, code, score)
    )
    conn.commit()
    conn.close()


def get_history(username: str):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT * FROM history WHERE username = ? ORDER BY created_at DESC LIMIT 50",
        (username,)
    ).fetchall()
    conn.close()
    return rows
