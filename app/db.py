import os
import sqlite3

SQLITE_PATH = os.getenv("SQLITE_PATH", "/app/app/data/app.db")

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn