import pytest

from caselens.ingest import kind_of
from caselens.text import passages

LONG = "word " * 60


def paras(pages):
    return [(p.para, p.page) for p in passages(pages)]


def test_keeps_paragraph_and_page():
    assert paras([f"1. The {LONG}\n2. The {LONG}", f"3. The {LONG}"]) == [("1", 1), ("2", 1), ("3", 2)]


def test_footnotes_and_contents_are_dropped_and_sentences_rejoin():
    first = f"Overview .......... 3\n1. The {LONG} parties said\n1 CMA129, paragraph 8.44."
    out = passages([first, "that it was small (MAGs).2"])
    assert len(out) == 1
    assert out[0].text.endswith("parties said that it was small (MAGs).")


def test_dotted_headings_do_not_break_integer_paragraphs():
    pages = [f"5.4 Shares of supply\n88. The {LONG}\n89. The {LONG}\n5.5 Closeness\n90. The {LONG}"]
    before = "\n".join(f"{i}. The {LONG}" for i in range(1, 88))
    assert [p for p, _ in paras([before] + pages)][-3:] == ["88", "89", "90"]


def test_phase_2_reports_use_dotted_paragraphs():
    assert [p for p, _ in paras([f"1.1 The {LONG}\n1.2 The {LONG}\n2.1 The {LONG}"])] == ["1.1", "1.2", "2.1"]


def test_long_paragraph_is_split_but_keeps_its_number():
    assert paras(["7. x\n" + "1. The " + "word " * 400])[0][0] == "1"


@pytest.mark.parametrize("title,kind", [
    ("Full text decision (PDF, 474KB)", "full decision"),
    ("Final report and appendices (PDF, 1.1MB)", "final report"),
    ("Summary of final report (PDF, 122KB)", "summary"),
    ("Interim report summary (PDF 129KB)", "interim"),
    ("Appendices and glossary (PDF, 496KB)", None),
    ("Final Order (PDF, 348KB)", None),
    ("Parties' joint response (PDF, 296KB)", None),
    ("Decision to refer and not accept UILs (PDF, 122KB) ", None),
])
def test_document_kinds(title, kind):
    assert kind_of(title) == kind
