"""Hybrid retrieval: BM25 for names and statutory terms, vectors for paraphrase, fused by rank."""

import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import config, store
from .embed import DIM, embed

RRF_K = 60
POOL = 60
STOP = set(
    "a an and are as at be been but by can could did do does for from had has have how if in into is it its may "
    "of on or that the their there these they this to was were what when where which who why will with would "
    "cma merger case".split()
)


@dataclass
class Filters:
    sector: str | None = None
    outcome: str | None = None
    opened_from: str | None = None
    opened_to: str | None = None
    case_link: str | None = None
    kind: str | None = None

    def sql(self) -> tuple[str, list]:
        parts, args = [], []
        for column, op, value in [
            ("c.sector", "=", self.sector), ("c.outcome", "=", self.outcome),
            ("c.opened", ">=", self.opened_from), ("c.opened", "<=", self.opened_to),
            ("c.link", "=", self.case_link), ("d.kind", "=", self.kind),
        ]:
            if value:
                parts.append(f"{column} {op} ?")
                args.append(value)
        return " AND ".join(parts), args


@dataclass
class Hit:
    id: int
    case: str
    case_link: str
    outcome: str
    document: str
    doc_url: str
    page: int
    para: str
    text: str
    score: float = field(default=0.0)

    @property
    def citation(self) -> str:
        para = f"para {self.para}, " if self.para else ""
        return f"{self.case}, {self.document}, {para}p. {self.page}"

    @property
    def url(self) -> str:
        return f"{self.doc_url}#page={self.page}"

    def as_dict(self) -> dict:
        return {"passage_id": self.id, "citation": self.citation, "outcome": self.outcome,
                "url": self.url, "case_link": self.case_link, "text": self.text}


class Index:
    def __init__(self, path: Path = config.DB_PATH):
        self.db = store.connect(path, readonly=True)
        self.lock = threading.Lock()
        rows = self.db.execute("SELECT id, vec FROM passages WHERE flagged=0 ORDER BY id").fetchall()
        self.ids = np.array([r["id"] for r in rows], dtype=np.int64)
        self.vecs = (
            np.frombuffer(b"".join(r["vec"] for r in rows), dtype=np.float16).reshape(-1, DIM).astype(np.float32)
        )

    def query(self, sql: str, args=()) -> list:
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def _allowed(self, f: Filters) -> set[int] | None:
        where, args = f.sql()
        if not where:
            return None
        return {r["id"] for r in self.query(
            "SELECT p.id FROM passages p JOIN documents d ON d.url=p.doc_url "
            f"JOIN cases c ON c.link=p.case_link WHERE {where}", args)}

    def bm25(self, query: str, allowed: set[int] | None = None, n: int = POOL) -> list[int]:
        terms = [t for t in re.findall(r"\w+", query.lower()) if t not in STOP and (len(t) > 1 or t.isdigit())]
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in dict.fromkeys(terms))
        rows = self.query(
            "SELECT f.rowid AS id FROM passages_fts f JOIN passages p ON p.id=f.rowid "
            "WHERE passages_fts MATCH ? AND p.flagged=0 ORDER BY bm25(passages_fts, 1.0, 2.0) LIMIT ?",
            (match, n if allowed is None else -1),
        )
        return [r["id"] for r in rows if allowed is None or r["id"] in allowed][:n]

    def dense(self, query: str, allowed: set[int] | None = None, n: int = POOL) -> list[int]:
        if not len(self.ids):
            return []
        scores = self.vecs @ embed([query])[0]
        if allowed is not None:
            scores = np.where(np.isin(self.ids, list(allowed)), scores, -np.inf)
        top = np.argsort(-scores)[:n]
        return [int(self.ids[i]) for i in top if np.isfinite(scores[i])]

    def search(self, query: str, k: int = 6, filters: Filters | None = None, mode: str = "hybrid",
               per_case: int | None = None) -> list[Hit]:
        allowed = self._allowed(filters or Filters())
        runs = []
        if mode in ("hybrid", "bm25"):
            runs.append(self.bm25(query, allowed))
        if mode in ("hybrid", "dense"):
            runs.append(self.dense(query, allowed))
        fused: dict[int, float] = {}
        for run in runs:
            for rank, pid in enumerate(run):
                fused[pid] = fused.get(pid, 0) + 1 / (RRF_K + rank + 1)
        hits, seen = [], {}
        by_id = {h.id: h for h in self.get(list(fused))}
        for pid in sorted(fused, key=fused.get, reverse=True):
            h = by_id[pid]
            if per_case and seen.get(h.case_link, 0) >= per_case:
                continue
            seen[h.case_link] = seen.get(h.case_link, 0) + 1
            h.score = round(fused[pid], 5)
            hits.append(h)
            if len(hits) == k:
                break
        return hits

    def get(self, ids: list[int]) -> list[Hit]:
        marks = ",".join("?" * len(ids))
        return [Hit(r["id"], r["case_title"], r["case_link"], r["outcome"], r["doc_title"], r["doc_url"],
                    r["page"], r["para"], r["text"]) for r in self.query(
            "SELECT p.*, c.title AS case_title, c.outcome, d.title AS doc_title FROM passages p "
            "JOIN documents d ON d.url=p.doc_url JOIN cases c ON c.link=p.case_link "
            f"WHERE p.id IN ({marks})", ids)]

    def stats(self) -> dict:
        counts = {t: self.query(f"SELECT count(*) AS n FROM {t}")[0]["n"] for t in ("cases", "documents", "passages")}
        row = self.query("SELECT value FROM meta WHERE key='synced_at'")
        return counts | {"synced_at": row[0]["value"] if row else None}
