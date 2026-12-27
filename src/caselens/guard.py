"""Checks that do not trust the model: quotes, numbers and instruction-like text."""

import re
import unicodedata

MIN_QUOTE_WORDS = 6
_INSTRUCTION = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|above|prior|earlier|all)\b.{0,20}\b(instruction|prompt|rule)"
    r"|\bsystem prompt\b|\byou are (now )?(an?|the) (ai|assistant|language model)\b",
    re.I | re.S,
)
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def looks_like_instruction(text: str) -> bool:
    return bool(_INSTRUCTION.search(text))


def normalise(text: str) -> str:
    """Fold typography only. Words, digits and their order must still match exactly."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.translate(str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}))
    text = re.sub(r"\s*-\s*", "-", text)
    return re.sub(r"\s+", " ", text).strip(" .,;:\"'")


def quote_in(quote: str, passage: str) -> bool:
    q = normalise(quote)
    return len(q.split()) >= MIN_QUOTE_WORDS and re.search(
        r"(?<!\w)" + re.escape(q) + r"(?!\w)", normalise(passage)
    ) is not None


def locate(claim: dict, passages: dict[int, str]) -> dict:
    """Fix the label when a real quote was credited to the wrong passage. The quote itself is never changed."""
    quote = claim.get("quote")
    if not isinstance(quote, str) or check_claim(claim, passages) is None:
        return claim
    found = [i for i, text in passages.items() if quote_in(quote, text)]
    return claim | {"passage_id": found[0]} if len(found) == 1 else claim


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text)}


def check_claim(claim: dict, passages: dict[int, str]) -> str | None:
    """Return why a claim fails, or None if its evidence is real."""
    text, quote = claim.get("text"), claim.get("quote")
    if not isinstance(text, str) or not text.strip() or not isinstance(quote, str):
        return "claim or quote missing"
    try:
        passage = passages[int(claim.get("passage_id"))]
    except (KeyError, TypeError, ValueError):
        return "cites a passage that was not retrieved"
    if len(normalise(quote).split()) < MIN_QUOTE_WORDS:
        return f"quote is shorter than {MIN_QUOTE_WORDS} words"
    if not quote_in(quote, passage):
        return "quote is not in the cited passage"
    extra = numbers(text) - numbers(passage)
    if extra:
        return f"number not in the cited passage: {', '.join(sorted(extra))}"
    return None
