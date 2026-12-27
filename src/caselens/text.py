"""PDF text to citable passages.

CMA decisions number their paragraphs ("38. For the CMA to accept..." or "4.12 ..."), so a passage
is one or more whole paragraphs and can be cited the way an economist would: paragraph and page.
"""

import re
from dataclasses import dataclass

MAX_WORDS = 170  # MiniLM reads 256 tokens; legal English runs at about 1.4 tokens a word
MIN_WORDS = 45

# "12. Text" or "4.12 Text". A bare "12 Text" is a footnote in these documents, not a paragraph.
PARA = re.compile(r"^(\d{1,3}\.\d{1,3}|\d{1,3}(?=\.\s))\.?\s+(?=\S)")
FOOTNOTE = re.compile(r"^(\d{1,3})\s+(?=[A-Z(‘“'\"\[])")
MARKER = re.compile(r"(?:(?<=[A-Za-z)’”\]%][.,;:)’”])|(?<=[a-z][a-z]))\d{1,3}(?=\s|$)")  # "director.130" -> "director."
CONTENTS = re.compile(r"\.{5,}")


@dataclass
class Passage:
    text: str
    page: int
    para: str  # "" when the document has no paragraph numbers


def clean(text: str) -> str:
    text = text.replace("\u00ad", "").replace("\u00a0", " ")
    return re.sub(r"[ \t]+", " ", text)


def _paragraphs(pages: list[str]) -> list[Passage]:
    """Split pages at paragraph numbers that go up; a stray '12. March' does not start a paragraph.

    Footnotes and contents pages are dropped. Footnotes mostly point to evidence the reader cannot
    open, and left in, they cut sentences in half at every page break.
    """
    # Phase 1 decisions number paragraphs "89." and headings "5.4"; phase 2 reports number
    # paragraphs "5.125". Follow whichever series runs through the document.
    found = [m.group(1) for page in pages for ln in clean(page).split("\n") if (m := PARA.match(ln.strip()))]
    dotted = sum("." in n for n in found) > len(found) / 2
    out: list[Passage] = []
    last: tuple[int, ...] = (0, 0) if dotted else (0,)
    note = 0
    for number, page in enumerate(pages, 1):
        in_notes = False
        for ln in (x.strip() for x in clean(page).split("\n")):
            if not ln or ln == str(number) or CONTENTS.search(ln):
                continue
            f = FOOTNOTE.match(ln)
            if f and 0 < int(f.group(1)) - note <= 2:
                note, in_notes = int(f.group(1)), True
                continue
            m = PARA.match(ln)
            key = tuple(int(x) for x in m.group(1).split(".")) if m else ()
            if m and len(key) == len(last) and _follows(last, key):
                last, in_notes = key, False
                out.append(Passage(ln[m.end():], number, m.group(1)))
            elif in_notes:
                continue
            elif out:
                out[-1].text += " " + ln
            else:
                out.append(Passage(ln, number, ""))
    return out


def _follows(last: tuple[int, ...], key: tuple[int, ...]) -> bool:
    if len(key) == 1:
        return 0 < key[0] - last[0] <= 3
    return (key[0] == last[0] and 0 < key[1] - last[1] <= 3) or (key[0] - last[0] in (1, 2) and key[1] <= 2)


def passages(pages: list[str]) -> list[Passage]:
    """Merge short paragraphs and split long ones, keeping the first paragraph number and page."""
    out: list[Passage] = []
    for p in _paragraphs(pages):
        words = MARKER.sub("", p.text).split()
        p.text = " ".join(words)
        if out and len(out[-1].text.split()) < MIN_WORDS and len(words) < MAX_WORDS - MIN_WORDS:
            prev = out[-1]
            prev.text += " " + p.text
            if p.para:
                first = prev.para.split("–")[0]
                prev.para = f"{first}–{p.para}" if first else p.para
            continue
        for i in range(0, max(len(words), 1), MAX_WORDS):
            part = " ".join(words[i : i + MAX_WORDS])
            if part:
                out.append(Passage(part, p.page, p.para))
    return [p for p in out if len(p.text) > 40]
