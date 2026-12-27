import os
import sqlite3
import hashlib
import hmac
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LOCAL_DB = BASE_DIR / "soulsync.db"

def get_db():
    url = os.getenv("TURSO_DATABASE_URL", "").strip()
    token = os.getenv("TURSO_AUTH_TOKEN", "").strip()

    try:
        import streamlit as st
        if not url:
            url = str(st.secrets.get("TURSO_DATABASE_URL", "")).strip()
        if not token:
            token = str(st.secrets.get("TURSO_AUTH_TOKEN", "")).strip()
    except Exception:
        pass

    if url or token:
        if not url or not token:
            raise RuntimeError("Turso URL or authentication token is missing.")
        try:
            import libsql
        except ImportError as exc:
            raise RuntimeError("Install libsql-py to use Turso.") from exc
        return libsql.connect(database=url, auth_token=token)

    return sqlite3.connect(str(LOCAL_DB), check_same_thread=False)

def setup_database():
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                content TEXT NOT NULL,
                result TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                theme TEXT DEFAULT 'dark',
                notifications INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_entries_username ON entries(username)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_entries_entry_type ON entries(entry_type)")
        conn.commit()
    finally:
        conn.close()

def _new_password_hash(password):
    iterations = 600_000
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"

def _verify_password(password, stored):
    try:
        if stored.startswith("pbkdf2_sha256$"):
            _, iterations, salt_hex, expected = stored.split("$")
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"),
                bytes.fromhex(salt_hex), int(iterations)
            ).hex()
            return hmac.compare_digest(actual, expected), False
        legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy, stored), True
    except (ValueError, TypeError):
        return False, False

def register_user(username, password):
    username = username.strip()
    if not username or len(username) > 40 or len(password) < 8:
        return False, "Username/password invalid. Password must be at least 8 characters."
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users(username,password) VALUES (?,?)",
            (username, _new_password_hash(password))
        )
        conn.commit()
        return True, "Account created. Please log in."
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            return False, "That username already exists."
        raise
    finally:
        conn.close()

def login_user(username, password):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id,password FROM users WHERE username=?",
            (username.strip(),)
        ).fetchone()
        if not row:
            return False
        user_id, stored = row
        valid, legacy = _verify_password(password, stored)
        if not valid:
            return False
        if legacy:
            conn.execute(
                "UPDATE users SET password=? WHERE id=?",
                (_new_password_hash(password), user_id)
            )
            conn.commit()
        return True
    finally:
        conn.close()

def save_entry(username, entry_type, content, result=""):
    from datetime import datetime, timezone
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO entries(username,entry_type,content,result,created_at)
               VALUES (?,?,?,?,?)""",
            (username, entry_type, content, result,
             datetime.now(timezone.utc).isoformat(timespec="seconds"))
        )
        conn.commit()
    finally:
        conn.close()

def get_entries(username, entry_type=None, limit=None):
    conn = get_db()
    try:
        sql = """SELECT content,result,created_at FROM entries WHERE username=?"""
        params = [username]
        if entry_type:
            sql += " AND entry_type=?"
            params.append(entry_type)
        sql += " ORDER BY id DESC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        return conn.execute(sql, tuple(params)).fetchall()
    finally:
        conn.close()

def get_user_theme(username):
    conn = get_db()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO user_settings(username,theme) VALUES (?,?)",
            (username, "dark")
        )
        row = conn.execute(
            "SELECT theme FROM user_settings WHERE username=?", (username,)
        ).fetchone()
        conn.commit()
        return row[0] if row else "dark"
    finally:
        conn.close()

def save_user_theme(username, theme):
    if theme not in ("dark", "light"):
        theme = "dark"
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO user_settings(username,theme) VALUES (?,?)
               ON CONFLICT(username) DO UPDATE SET theme=excluded.theme""",
            (username, theme)
        )
        conn.commit()
    finally:
        conn.close()

def export_user_data(username):
    import csv
    import io
    rows = get_entries(username)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Content", "Result", "Created At"])
    writer.writerows(rows)
    return output.getvalue()
