import hashlib
import json
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


DB_PATH = Path(__file__).resolve().parent / "roleready.db"


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with closing(get_connection()) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS interviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                target_role TEXT NOT NULL,
                interview_mode TEXT NOT NULL,
                overall_score REAL NOT NULL,
                answers_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )
        connection.commit()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, digest_hex = stored_hash.split("$", 1)
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), salt.encode(), 200_000
        ).hex()
        return secrets.compare_digest(candidate, digest_hex)
    except (ValueError, AttributeError):
        return False


def create_user(name: str, email: str, password: str) -> Optional[dict]:
    email = email.strip().lower()
    with closing(get_connection()) as connection:
        existing = connection.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing:
            return None
        cursor = connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name.strip(), email, hash_password(password)),
        )
        connection.commit()
        return {"id": cursor.lastrowid, "name": name.strip(), "email": email}


def authenticate_user(email: str, password: str) -> Optional[dict]:
    email = email.strip().lower()
    with closing(get_connection()) as connection:
        row = connection.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
    if row and verify_password(password, row["password_hash"]):
        return {"id": row["id"], "name": row["name"], "email": row["email"]}
    return None


def save_interview(
    user_id: int,
    target_role: str,
    interview_mode: str,
    answers: list[dict],
) -> int:
    if not answers:
        raise ValueError("An interview needs at least one answer before it can be saved.")

    overall_score = sum(float(answer["score"]) for answer in answers) / len(answers)
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(get_connection()) as connection:
        cursor = connection.execute(
            """
            INSERT INTO interviews
                (user_id, target_role, interview_mode, overall_score, answers_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                target_role.strip(),
                interview_mode,
                overall_score,
                json.dumps(answers, ensure_ascii=False),
                created_at,
            ),
        )
        connection.commit()
        return int(cursor.lastrowid)


def get_interview_stats(user_id: int) -> dict:
    with closing(get_connection()) as connection:
        summary = connection.execute(
            "SELECT COUNT(*) AS total, AVG(overall_score) AS average FROM interviews WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        history = connection.execute(
            """
            SELECT id, target_role, interview_mode, overall_score, created_at
            FROM interviews
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 5
            """,
            (user_id,),
        ).fetchall()
        scores = connection.execute(
            """
            SELECT overall_score
            FROM interviews
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 10
            """,
            (user_id,),
        ).fetchall()

    return {
        "total": int(summary["total"]),
        "average": float(summary["average"]) if summary["average"] is not None else None,
        "history": [dict(row) for row in history],
        "trend": [float(row["overall_score"]) for row in reversed(scores)],
    }
