import json

from caselens.answer import answer, parse_reply


def scripted(*replies):
    calls = []

    def llm(messages):
        calls.append(messages)
        reply = replies[len(calls) - 1]
        return (reply if isinstance(reply, str) else json.dumps(reply)), {"total_tokens": 10}

    llm.calls = calls
    return llm


def claim(index, **over):
    hit = index.search("combined share widgets Scotland", 1)[0]
    return {"text": "The CMA found a combined share of 62 per cent.", "passage_id": hit.id,
            "quote": "Alpha and Beta are close competitors in the supply of widgets"} | over


Q = "What combined share of widgets did the CMA find in Scotland?"


def test_supported_claim_is_answered_with_citation(index):
    r = answer(index, Q, llm=scripted({"answerable": True, "claims": [claim(index)]}))
    assert r["status"] == "answered"
    assert "para 1" in r["claims"][0]["citation"]


def test_made_up_quote_gets_one_retry(index):
    bad = {"claims": [claim(index, quote="the merger will clearly raise prices for everyone")]}
    llm = scripted(bad, {"claims": [claim(index)]})
    r = answer(index, Q, llm=llm)
    assert r["status"] == "answered" and len(r["rejected"]) == 1
    assert "not in the cited passage" in llm.calls[1][-1]["content"]


def test_unsupported_text_never_reaches_the_reader(index):
    bad = {"claims": [claim(index, text="SECRET WRONG CLAIM", quote="words that are not in any passage at all")]}
    r = answer(index, Q, llm=scripted(bad, bad))
    assert r["status"] == "not_found" and "SECRET" not in r["answer"] and r["claims"] == []


def test_model_can_decline(index):
    r = answer(index, Q, llm=scripted({"answerable": False, "claims": []}))
    assert r["status"] == "not_found"


def test_broken_replies_are_handled(index):
    for junk in ("", "not json", "[1,2]", '{"claims": "x"}', '{"claims": [1, null]}', '{"claims": [{}]}'):
        assert answer(index, Q, llm=scripted(junk, junk))["status"] == "not_found"
    assert parse_reply('```json\n{"answerable": true, "claims": [{"text": "a"}]}\n```')["claims"]
