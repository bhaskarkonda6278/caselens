"""Pull merger cases from GOV.UK and index their decision documents.

Incremental: a case is fetched again only if GOV.UK's public timestamp moved, and a document is
parsed again only if its own timestamp moved.
"""

import io
import json
import logging
import re
import sqlite3
from datetime import UTC, datetime

import pypdf

from . import store
from .embed import embed
from .govuk import GovUk
from .guard import looks_like_instruction
from .text import passages

log = logging.getLogger("caselens.ingest")

SKIP = re.compile(
    r"^appendi|^annex|glossary$|response|submission|notice|\border\b|questionnaire|terms of ref|derogation|"
    r"proposed|draft|not accept|to refer",
    re.I,
)
KINDS = [  # first match wins, so an interim document is never labelled as a final one
    ("interim", re.compile(r"(interim|provisional).*(report|findings|decision)", re.I)),
    ("summary", re.compile(r"summary.*(decision|report)|(decision|report).*summary", re.I)),
    ("final report", re.compile(r"final (report|decision)", re.I)),
    ("full decision", re.compile(r"full[- ]text|full decision|phase 1 decision|undertakings might be accepted", re.I)),
    ("remedies", re.compile(r"(decision|acceptance).*undertakings in lieu|undertakings in lieu.*decision", re.I)),
]


def clean_title(title: str) -> str:
    return re.sub(r"\s*\((PDF\b.*?|[\d.]+\s*[KM]B)\)", "", title).strip()


def kind_of(title: str) -> str | None:
    """Which documents carry the CMA's reasoning. Party submissions are left out on purpose."""
    title = clean_title(title)
    if SKIP.search(title):
        return None
    return next((kind for kind, pattern in KINDS if pattern.search(title)), None)


def parse(pdf: bytes) -> list[str]:
    return [p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(pdf)).pages]


def index_document(db: sqlite3.Connection, case: dict, doc: dict, pages: list[str]) -> int:
    store.delete_document(db, doc["url"])
    items = passages(pages)
    # The case name is embedded with each passage: "the Parties" alone does not say which merger.
    vectors = embed([f"{case['title']}. {p.text}" for p in items])
    db.execute(
        "INSERT INTO documents VALUES(?,?,?,?,?,?)",
        (doc["url"], case["link"], doc["title"], doc["kind"], doc["updated"], len(pages)),
    )
    for p, v in zip(items, vectors, strict=True):
        cur = db.execute(
            "INSERT INTO passages(doc_url,case_link,page,para,text,vec,flagged) VALUES(?,?,?,?,?,?,?)",
            (doc["url"], case["link"], p.page, p.para, p.text, v.astype("float16").tobytes(),
             int(looks_like_instruction(p.text))),
        )
        db.execute("INSERT INTO passages_fts(rowid,text,title) VALUES(?,?,?)", (cur.lastrowid, p.text, case["title"]))
    return len(items)


def _first(value) -> str:
    return (value[0] if value else "") if isinstance(value, list) else (value or "")


def sync(db: sqlite3.Connection, api: GovUk, opened_from: str | None, limit: int | None = None) -> dict:
    stats = {"seen": 0, "updated": 0, "documents": 0, "passages": 0, "failed": []}
    for hit in api.merger_cases(opened_from, limit):
        stats["seen"] += 1
        old = db.execute("SELECT updated FROM cases WHERE link=?", (hit["link"],)).fetchone()
        if old and old["updated"] == hit["public_timestamp"]:
            continue
        ok = True
        try:
            content = api.case(hit["link"])
        except Exception as e:  # one bad case must not stop the refresh; it is reported and retried next run
            log.warning("case failed %s: %s", hit["link"], e)
            stats["failed"].append(hit["link"])
            continue
        case = {"link": hit["link"], "title": hit["title"]}
        wanted = set()
        for a in content["details"].get("attachments", []):
            kind = kind_of(a["title"])
            if not kind or a.get("content_type") != "application/pdf":
                continue
            wanted.add(a["url"])
            doc = {"url": a["url"], "title": clean_title(a["title"]), "kind": kind,
                   "updated": a.get("updated_at", "")}
            known = db.execute("SELECT updated FROM documents WHERE url=?", (a["url"],)).fetchone()
            if known and known["updated"] == doc["updated"]:
                continue
            try:
                stats["passages"] += index_document(db, case, doc, parse(api.pdf(a["url"])))
                stats["documents"] += 1
            except Exception as e:
                log.warning("document failed %s: %s", a["url"], e)
                stats["failed"].append(a["url"])
                ok = False
        for row in db.execute("SELECT url FROM documents WHERE case_link=?", (hit["link"],)).fetchall():
            if row["url"] not in wanted:  # withdrawn or replaced by the CMA
                store.delete_document(db, row["url"])
        db.execute(
            "INSERT OR REPLACE INTO cases VALUES(?,?,?,?,?,?,?,?,?)",
            (hit["link"], hit["title"], content.get("description", ""), _first(hit.get("case_state")),
             _first(hit.get("outcome_type")).replace("mergers---", ""), _first(hit.get("market_sector")),
             hit.get("opened_date", ""), hit.get("closed_date", ""), hit["public_timestamp"] if ok else ""),
        )
        db.commit()
        stats["updated"] += 1
        log.info("%s", hit["title"])
    db.execute("INSERT OR REPLACE INTO meta VALUES('synced_at',?)", (datetime.now(UTC).isoformat(timespec="seconds"),))
    db.execute("INSERT OR REPLACE INTO meta VALUES('last_sync',?)", (json.dumps(stats),))
    db.commit()
    return stats
