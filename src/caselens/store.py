"""One SQLite file holds cases, documents, passages, a full-text index and the vectors."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases(
  link TEXT PRIMARY KEY, title TEXT, description TEXT, state TEXT, outcome TEXT, sector TEXT,
  opened TEXT, closed TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS documents(
  url TEXT PRIMARY KEY, case_link TEXT REFERENCES cases(link), title TEXT, kind TEXT,
  updated TEXT, pages INTEGER);
CREATE TABLE IF NOT EXISTS passages(
  id INTEGER PRIMARY KEY, doc_url TEXT REFERENCES documents(url), case_link TEXT,
  page INTEGER, para TEXT, text TEXT, vec BLOB, flagged INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS passages_doc ON passages(doc_url);
CREATE INDEX IF NOT EXISTS passages_case ON passages(case_link);
CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts USING fts5(text, title, tokenize='porter unicode61');
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def connect(path: Path, readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        db = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True, check_same_thread=False)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path)
        db.executescript(SCHEMA)
    db.row_factory = sqlite3.Row
    return db


def delete_document(db: sqlite3.Connection, url: str) -> None:
    db.execute(
        "DELETE FROM passages_fts WHERE rowid IN (SELECT id FROM passages WHERE doc_url=?)", (url,)
    )
    db.execute("DELETE FROM passages WHERE doc_url=?", (url,))
    db.execute("DELETE FROM documents WHERE url=?", (url,))
