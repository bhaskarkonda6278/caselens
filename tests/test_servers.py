import asyncio

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from caselens import api as api_mod
from caselens import config, mcp_server


@pytest.fixture
def served(index, monkeypatch):
    monkeypatch.setattr(mcp_server, "index", lambda: index)
    monkeypatch.setattr(api_mod, "index", lambda: index)
    monkeypatch.setattr(config, "LLM_BASE_URL", "")
    monkeypatch.setattr(api_mod, "limiter", api_mod.Limiter(3, 100))


def call(name, **args):
    async def go():
        async with Client(mcp_server.mcp) as c:
            return await c.call_tool(name, args)
    return asyncio.run(go())


def test_mcp_tools_are_declared_read_only():
    async def go():
        async with Client(mcp_server.mcp) as c:
            return (await c.list_tools()).tools
    tools = asyncio.run(go())
    assert {t.name for t in tools} == {
        "search_decisions", "get_passage", "check_quote", "list_cases", "latest_updates"}
    assert all(t.annotations.read_only_hint and t.description for t in tools)


def test_mcp_search_then_check_quote(served):
    p = call("search_decisions", query="close competitors widgets").structured_content["passages"][0]
    quote = " ".join(p["text"].split()[:10])
    assert call("check_quote", passage_id=p["passage_id"], quote=quote).structured_content["verified"]
    assert not call("check_quote", passage_id=p["passage_id"], quote="it was " + quote).structured_content["verified"]


def test_mcp_rejects_bad_input(served):
    assert call("search_decisions", query="x").is_error
    assert call("get_passage", passage_id=99999).is_error


def test_api_and_page(served):
    http = TestClient(api_mod.app)
    assert http.get("/health").json()["cases"] == 1
    assert "CaseLens" in http.get("/").text
    assert http.get("/api/search", params={"q": "widgets"}).json()["passages"]
    assert http.post("/api/ask", json={"question": "short"}).status_code == 422


def test_ask_without_a_model_shows_passages_and_is_rate_limited(served):
    http = TestClient(api_mod.app)
    codes = [http.post("/api/ask", json={"question": "Are Alpha and Beta close?"}) for _ in range(4)]
    assert codes[0].json()["status"] == "passages_only"
    assert [r.status_code for r in codes] == [200, 200, 200, 429]


def test_limiter_resets():
    lim = api_mod.Limiter(1, 2)
    assert lim.check("a", 1e6) is None and lim.check("a", 1e6 + 1)
    assert lim.check("a", 1e6 + 62) is None
    assert "daily" in lim.check("b", 1e6 + 63)
    assert lim.check("b", 1e6 + 90000) is None


def test_audit_log_does_not_keep_the_question(served, caplog):
    api_mod.audit.propagate = True
    with caplog.at_level("INFO", logger="caselens.audit"):
        TestClient(api_mod.app).post("/api/ask", json={"question": "Are Alpha and Beta close rivals?"})
    assert "question_sha" in caplog.text and "rivals" not in caplog.text
