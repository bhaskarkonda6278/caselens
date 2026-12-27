"""Web app, JSON API and MCP endpoint in one process."""

import hashlib
import json
import logging
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from . import config
from .answer import LLMUnavailable, answer
from .mcp_server import index, mcp
from .search import Filters

audit = logging.getLogger("caselens.audit")
audit.setLevel(logging.INFO)
if not audit.handlers:
    audit.addHandler(logging.StreamHandler())

security = TransportSecuritySettings(
    enable_dns_rebinding_protection=bool(config.ALLOWED_HOSTS),
    allowed_hosts=config.ALLOWED_HOSTS, allowed_origins=[f"https://{h}" for h in config.ALLOWED_HOSTS],
)
mcp_app = mcp.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True,
                                  transport_security=security)


@asynccontextmanager
async def lifespan(app: FastAPI):
    index()  # load vectors before the first request
    async with mcp_app.router.lifespan_context(mcp_app):
        yield


app = FastAPI(title="CaseLens", version="0.1.0", lifespan=lifespan)
app.mount("/mcp", mcp_app)


class Limiter:
    """Per-caller and whole-service limits, so a public demo cannot run up a bill."""

    def __init__(self, per_minute: int, per_day: int):
        self.per_minute, self.per_day = per_minute, per_day
        self.calls: dict[str, deque] = defaultdict(deque)
        self.day, self.today = 0, 0
        self.lock = threading.Lock()

    def check(self, caller: str, now: float | None = None) -> str | None:
        now = time.time() if now is None else now
        with self.lock:
            if int(now // 86400) != self.day:
                self.day, self.today = int(now // 86400), 0
                self.calls.clear()
            recent = self.calls[caller]
            while recent and now - recent[0] > 60:
                recent.popleft()
            if len(recent) >= self.per_minute:
                return "Too many questions in a minute. Please wait."
            if self.today >= self.per_day:
                return "The demo has reached its daily limit. Search still works."
            recent.append(now)
            self.today += 1


limiter = Limiter(config.ASKS_PER_MINUTE, config.ASKS_PER_DAY)


class Ask(BaseModel):
    question: str = Field(min_length=8, max_length=500)
    sector: str | None = None
    opened_from: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


@app.post("/api/ask")
def ask(body: Ask, request: Request) -> dict:
    blocked = limiter.check(request.client.host if request.client else "unknown")
    if blocked:
        raise HTTPException(429, blocked)
    start = time.perf_counter()
    try:
        result = answer(index(), body.question, Filters(sector=body.sector, opened_from=body.opened_from))
    except LLMUnavailable as e:
        audit.info(json.dumps({"event": "llm_unavailable", "error": str(e)}))
        raise HTTPException(503, "The language model is not available. Search still works.") from e
    # Enough to audit behaviour, without keeping what anyone asked.
    audit.info(json.dumps({
        "event": "ask", "question_sha": hashlib.sha256(body.question.encode()).hexdigest()[:12],
        "status": result["status"], "passages": [p["passage_id"] for p in result["passages"]],
        "kept": len(result["claims"]), "rejected": [r["reason"] for r in result["rejected"]],
        "tokens": result["tokens"], "model": config.LLM_MODEL, "ms": round(1000 * (time.perf_counter() - start)),
    }))
    return result


@app.get("/api/search")
def search(q: str, limit: int = 8, sector: str | None = None) -> dict:
    if not 3 <= len(q) <= 500:
        raise HTTPException(422, "Use between 3 and 500 characters.")
    return {"passages": [h.as_dict() for h in index().search(q, max(1, min(limit, 15)), Filters(sector=sector))]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm": bool(config.LLM_BASE_URL), "model": config.LLM_MODEL or None, **index().stats()}


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")
