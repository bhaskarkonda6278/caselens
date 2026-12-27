"""Move the index between the daily refresh job and the running service, as one gzipped file.

The refresh job publishes it as a GitHub release asset; the service loads the newest one when it starts.
"""

import gzip
import logging
import os
import sqlite3
import time
from pathlib import Path

import httpx

from . import config

URL = os.getenv(
    "CASELENS_INDEX_URL",
    "https://github.com/bhaskarkonda6278/caselens/releases/download/index/caselens.db.gz",
)
log = logging.getLogger("caselens.release")


def check(path: Path, before: int = 0) -> int:
    """Refuse an index that is damaged or has lost cases. Returns the number of cases."""
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("index is damaged")
        cases = db.execute("SELECT count(*) FROM cases").fetchone()[0]
        empty = db.execute("SELECT count(*) FROM passages WHERE vec IS NULL OR length(vec) != 768").fetchone()[0]
        unlinked = db.execute(
            "SELECT count(*) FROM passages WHERE doc_url NOT IN (SELECT url FROM documents)").fetchone()[0]
    finally:
        db.close()
    if not cases or cases < before * 0.95:
        raise RuntimeError(f"index has {cases} cases, down from {before}; not publishing it")
    if empty or unlinked:
        raise RuntimeError(f"index has {empty} passages without vectors and {unlinked} without a document")
    return cases


def fetch(target: Path = config.DB_PATH, tries: int = 3) -> None:
    for attempt in range(tries):
        try:
            blob = httpx.get(URL, timeout=120, follow_redirects=True).raise_for_status().content
            break
        except httpx.HTTPError as e:
            log.warning("index download failed: %s", type(e).__name__)
            if attempt + 1 == tries:
                if target.exists():
                    log.warning("keeping the index already on disk")
                    return
                raise SystemExit("no index available: run 'caselens sync' first or set CASELENS_INDEX_URL") from e
            time.sleep(2**attempt)
    target.parent.mkdir(parents=True, exist_ok=True)
    new = target.with_suffix(".new")
    new.write_bytes(gzip.decompress(blob))
    log.info("loaded an index of %d cases", check(new))
    new.replace(target)


def pack(source: Path = config.DB_PATH) -> Path:
    out = source.with_suffix(".db.gz")
    db = sqlite3.connect(source)
    db.execute("VACUUM")
    db.close()
    out.write_bytes(gzip.compress(source.read_bytes(), 6, mtime=0))
    return out
