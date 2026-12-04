"""Storage and optional bearer authentication shared by the HTTP services."""

import json
import os
import secrets
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from dotenv import dotenv_values
from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


class SubmissionConflict(Exception):
    """A caller reused a request key for a different payload."""


def fingerprint(model, *, added_defaults=()):
    # Preserve stored request signatures when optional fields are added.
    omit = {
        name for name in added_defaults
        if getattr(model, name) == type(model).model_fields[name].default
    }
    body = json.dumps(model.model_dump(mode="json", exclude=omit), sort_keys=True, separators=(",", ":"))
    return sha256(body.encode()).hexdigest()


def read_settings() -> dict[str, str]:
    file_settings = dotenv_values(Path.cwd() / ".env", interpolate=False)
    return {**os.environ, **{key: value or "" for key, value in file_settings.items()}}


def require_token(token: str | None):
    bearer = HTTPBearer(auto_error=False)

    def check(credentials: HTTPAuthorizationCredentials | None = Security(bearer)):
        if token and (
            not credentials
            or not secrets.compare_digest(credentials.credentials.encode(), token.encode())
        ):
            raise HTTPException(401, "A valid bearer token is required.", headers={"WWW-Authenticate": "Bearer"})

    return check


def token_headers(token: str | None):
    return {"Authorization": f"Bearer {token}"} if token else {}


class Store:
    def __init__(self, path):
        self.path = Path(path)

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS records (
                    id TEXT PRIMARY KEY,
                    request_key TEXT UNIQUE,
                    fingerprint TEXT NOT NULL,
                    record TEXT NOT NULL
                )
            """)

    def submit(self, record, key, signature):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if key is not None:
                existing = db.execute(
                    "SELECT fingerprint, record FROM records WHERE request_key = ?", (key,)
                ).fetchone()
                if existing:
                    if existing[0] != signature:
                        raise SubmissionConflict
                    return json.loads(existing[1]), False
            db.execute(
                "INSERT INTO records VALUES (?, ?, ?, ?)",
                (record["id"], key, signature, json.dumps(record)),
            )
        return record, True

    def get(self, record_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT record FROM records WHERE id = ?", (str(record_id),)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, record):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE records SET record = ? WHERE id = ?", (json.dumps(record), record["id"]))

    def incomplete(self):
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                "SELECT record FROM records WHERE json_extract(record, '$.status') IN ('queued','running')"
            ).fetchall()
        return [json.loads(row[0]) for row in rows]
