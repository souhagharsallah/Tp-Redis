import os
from werkzeug.security import generate_password_hash
from .db import get_conn, SQLITE_PATH

DEFAULT_USERS = [
    ("admin", "admin123"),
    ("user1", "pass123"),
    ("user2", "pass123"),
]

def init_db():
    os.makedirs(os.path.dirname(SQLITE_PATH), exist_ok=True)

    conn = get_conn()
    cur = conn.cursor()

    # Table users
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    )
    """)

    # Insert des users initiaux (si absents)
    for username, plain_pwd in DEFAULT_USERS:
        cur.execute("SELECT id FROM users WHERE username = ?", (username,))
        if cur.fetchone() is None:
            cur.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(plain_pwd))
            )

    conn.commit()
    conn.close()