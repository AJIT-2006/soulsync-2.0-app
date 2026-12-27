import os
import sqlite3
import sys
import libsql

local_db = os.environ.get("LOCAL_DB_PATH", "soulsync.db")
url = os.environ["TURSO_DATABASE_URL"]
token = os.environ["TURSO_AUTH_TOKEN"]

src = sqlite3.connect(local_db)
src.row_factory = sqlite3.Row

def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

dst = libsql.connect(database=url, auth_token=token)

tables = {
    "users": "id, username, password",
    "entries": "id, username, entry_type, content, result, created_at",
    "user_settings": "id, username, theme, notifications, created_at"
}

try:
    integrity = src.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"Local database integrity check failed: {integrity}")

    print("LOCAL DATABASE:")
    source_counts = {}
    for table in tables:
        source_counts[table] = count(src, table)
        print(f"{table}: {source_counts[table]}")

    schema = [
        """CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            entry_type TEXT NOT NULL,
            content TEXT NOT NULL,
            result TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS user_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            theme TEXT DEFAULT 'dark',
            notifications INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_entries_username ON entries(username)",
        "CREATE INDEX IF NOT EXISTS idx_entries_entry_type ON entries(entry_type)"
    ]

    for statement in schema:
        dst.execute(statement)

    remote_counts = {table: count(dst, table) for table in tables}

    print("\nTURSO BEFORE MIGRATION:")
    for table, number in remote_counts.items():
        print(f"{table}: {number}")

    if any(remote_counts.values()):
        raise RuntimeError(
            "Turso already contains records. Migration stopped to prevent overwriting data."
        )

    for table, columns in tables.items():
        rows = src.execute(f"SELECT {columns} FROM {table}").fetchall()
        if rows:
            placeholders = ",".join(["?"] * len(rows[0]))
            sql = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
            dst.executemany(sql, [tuple(row) for row in rows])
        print(f"Migrated {table}: {len(rows)}")

    dst.commit()

    print("\nTURSO AFTER MIGRATION:")
    for table, expected in source_counts.items():
        actual = count(dst, table)
        print(f"{table}: {actual}")
        if actual != expected:
            raise RuntimeError(
                f"Verification failed for {table}: expected {expected}, got {actual}"
            )

    print("\nSUCCESS: All database records verified.")

finally:
    src.close()
    dst.close()
