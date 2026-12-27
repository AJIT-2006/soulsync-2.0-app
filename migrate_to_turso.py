import os
import sqlite3
import libsql

LOCAL_DB = os.getenv("LOCAL_DB_PATH", "soulsync.db")
URL = os.environ["TURSO_DATABASE_URL"]
TOKEN = os.environ["TURSO_AUTH_TOKEN"]

src = sqlite3.connect(LOCAL_DB)
src.row_factory = sqlite3.Row
dst = libsql.connect(database=URL, auth_token=TOKEN)

schema = [
"""CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL
)""",
"""CREATE TABLE IF NOT EXISTS entries (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, entry_type TEXT NOT NULL,
 content TEXT NOT NULL, result TEXT DEFAULT '', created_at TEXT NOT NULL
)""",
"""CREATE TABLE IF NOT EXISTS user_settings (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
 theme TEXT DEFAULT 'dark', notifications INTEGER DEFAULT 1,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
)""",
"CREATE INDEX IF NOT EXISTS idx_entries_username ON entries(username)",
"CREATE INDEX IF NOT EXISTS idx_entries_entry_type ON entries(entry_type)"
]
for statement in schema:
    dst.execute(statement)

for table, columns in [
    ("users", "id, username, password"),
    ("entries", "id, username, entry_type, content, result, created_at"),
    ("user_settings", "id, username, theme, notifications, created_at")
]:
    try:
        rows = src.execute(f"SELECT {columns} FROM {table}").fetchall()
    except sqlite3.OperationalError:
        rows = []
    if not rows:
        print(f"{table}: 0 rows")
        continue
    placeholders = ",".join(["?"] * len(rows[0].keys()))
    names = ",".join(rows[0].keys())
    sql = f"INSERT OR REPLACE INTO {table} ({names}) VALUES ({placeholders})"
    for row in rows:
        dst.execute(sql, tuple(row))
    print(f"{table}: migrated {len(rows)} rows")

dst.commit()
src.close()
dst.close()
print("Migration finished. Verify row counts in Turso before switching the live app.")
