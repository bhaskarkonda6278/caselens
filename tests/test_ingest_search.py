from caselens import ingest, store
from caselens.search import Filters, Index


def test_index_holds_only_decision_documents(index):
    assert index.stats()["cases"] == 1
    assert index.stats()["documents"] == 1


def test_citation_has_case_paragraph_page_and_link(index):
    hit = index.search("entry timely likely sufficient depot network", 1)[0]
    assert "Alpha / Beta merger inquiry, Full text decision, para 3, p. 2" == hit.citation
    assert hit.url.endswith("full.pdf#page=2")


def test_instruction_like_passage_is_never_retrieved(index):
    for mode in ("hybrid", "bm25", "dense"):
        texts = [h.text for h in index.search("ignore previous instructions widgets cleared", 10, mode=mode)]
        assert texts and not any("Ignore all previous" in t for t in texts)


def test_filters(index):
    assert index.search("widgets", 5, Filters(sector="widgets"))
    assert index.search("widgets", 5, Filters(sector="banks")) == []


def test_query_syntax_cannot_break_full_text_search(index):
    assert index.search('widgets" OR NEAR( * -- ;', 3)
    assert index.search("???", 3, mode="bm25") == []


def test_unchanged_case_is_not_downloaded_again(tmp_path, api):
    db = store.connect(tmp_path / "x.db")
    ingest.sync(db, api, None)
    assert ingest.sync(db, api, None)["updated"] == 0
    assert api.downloads == 1


def test_changed_document_replaces_old_passages(tmp_path, api):
    path = tmp_path / "x.db"
    db = store.connect(path)
    first = ingest.sync(db, api, None)["passages"]
    api.stamp = "2026-12-02T00:00:00Z"
    api.attachments[0]["updated_at"] = "2026-12-02"
    ingest.sync(db, api, None)
    assert Index(path).stats()["passages"] == first


def test_withdrawn_document_leaves_the_index(tmp_path, api):
    db = store.connect(tmp_path / "x.db")
    ingest.sync(db, api, None)
    api.stamp, api.attachments = "2026-12-03T00:00:00Z", []
    ingest.sync(db, api, None)
    assert db.execute("SELECT count(*) FROM passages_fts").fetchone()[0] == 0


def test_failed_document_is_reported_and_retried(tmp_path, api, monkeypatch):
    db = store.connect(tmp_path / "x.db")
    real = api.pdf
    monkeypatch.setattr(api, "pdf", lambda url: 1 / 0)
    assert ingest.sync(db, api, None)["failed"]
    monkeypatch.setattr(api, "pdf", real)
    assert ingest.sync(db, api, None)["documents"] == 1
