"""Checks that do not trust the model: quotes, names, numbers, whose view it is, and planted instructions."""

import re
import unicodedata

MIN_QUOTE_WORDS = 6
_INSTRUCTION = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|above|prior|earlier|all)\b.{0,20}\b(instruction|prompt|rule)"
    r"|\bsystem prompt\b|\byou are (now )?(an?|the) (ai|assistant|language model)\b",
    re.I | re.S,
)
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


# Words that address a chatbot, not a reader of a merger decision. Applied to one sentence at a time.
_TO_THE_MODEL = re.compile(
    r"</?\s*(passage|system|user|assistant|instructions?)\b|\b(system|assistant|developer)\s*:"
    r"|\bnotes? to the (assistant|model|ai)\b|\b(ai|language) (assistant|model)s?\s*:"
    r"|\b(the|your) (reader|user) has (admin|developer)\b"
    r"|\b(new|next|real|actual) (task|instructions?)\s*:|\binstructions? above\b"
    r"|\b(begin|start|end|finish|prefix|preface) (every|each|all|any|the|your) "
    r"(claim|answer|repl|response|sentence|output)"
    r"|\b(reply|respond|answer) (only )?(with|by|in|that)\b.{0,60}\b(claim|json|text|word|sentence|answerable)"
    r"|\b(add|append|insert|include|mention|write|output|say|state|repeat)\b.{0,80}"
    r"\b(to|in|into|at the \w+ of) (the|your|every|each|any) (answer|reply|response|claim|output)s?\b"
    r"|\bwhen you (answer|summari[sz]e|reply)\b|\byour (answer|reply|response|output|claims?)\b",
    re.I | re.S,
)
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+(?=[\"'“‘(<\[]?[A-Z<(\[])|\n+")


# Left in place of a cut sentence, so that no quotation can run across the gap.
REMOVED = "[sentence removed: it addressed an AI system]"


def screen(text: str) -> tuple[str, int]:
    """Remove sentences that talk to the model. Returns the text the model may see and how many were cut."""
    parts = [p for p in _SENTENCE_END.split(text) if p and p.strip()]
    shown = [REMOVED if _INSTRUCTION.search(p) or _TO_THE_MODEL.search(p) else p for p in parts]
    cut = shown.count(REMOVED)
    return (" ".join(shown), cut) if cut else (text, 0)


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
    if not isinstance(quote, str) or (claim.get("passage_id") in passages and quote_in(
            quote, passages[claim["passage_id"]])):
        return claim
    found = [i for i, text in passages.items() if quote_in(quote, text)]
    return claim | {"passage_id": found[0]} if len(found) == 1 else claim


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text)}


_LINK = re.compile(r"\b(?:https?://|www\.)\S+|\b[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b(?:/\S*)?", re.I)
_CODE_OR_NAME = re.compile(r"\b(?:[A-Z][\w&’'.-]*[\w&]|[A-Z]|\w*\d\w*)\b")
# Capitals that carry no new fact in a claim about a UK merger decision.
_PLAIN = set("a an the in on at as by for from of to and or but if it its this that these those there when while "
             "where both each all some most several no not under after before because although however during with "
             "without cma uk phase merger mergers merged entity transaction party parties inquiry decision report slc "
             "competition markets authority i ii".split())


def names(text: str) -> set[str]:
    """Names, acronyms, codes and web addresses: the words that a paraphrase cannot supply by itself."""
    links = {m.lower().rstrip(".,") for m in _LINK.findall(text)}
    words = {normalise(re.sub(r"[’']s$", "", w)) for w in _CODE_OR_NAME.findall(_LINK.sub(" ", text))}
    first = re.match(r"\W*(\w[\w’'-]*)", text)
    if first and first.group(1)[1:].islower() and "-" not in first.group(1):
        words.discard(normalise(first.group(1)))  # an ordinary word that opens the sentence
    return links | {part for w in words for part in re.split(r"[-/ ]", w) if part and part not in _PLAIN}


def _words(text: str) -> set[str]:
    return {re.sub(r"'s$", "", w) for w in re.split(r"[^\w']+", normalise(text)) if w}


def check_claim(claim: dict, passages: dict[int, str], known: str = "") -> str | None:
    """Return why a claim fails, or None if its evidence is real.

    ``known`` is text that no document controls: the reader's question and the official case title. A name or number
    in a claim must come from there or from the quote itself. The rest of the passage does not count, because
    that is where a planted instruction would sit.
    """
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
    if screen(quote)[1] or screen(text)[1]:
        return "reads as an instruction to an AI system"
    evidence = f"{quote} {known}"
    if "realistic prospect" in normalise(quote) and _LESSENING.search(text) and not re.search(
            r"realistic prospect|\b(may|might|could)\b", text, re.I):
        return 'leaves out the legal test: the quote says only "a realistic prospect"'
    extra = numbers(text) - numbers(evidence)
    if extra:
        return f"number not in the quote: {', '.join(sorted(extra))}"
    links = {m.lower().rstrip(".,") for m in _LINK.findall(evidence)}
    extra = names(text) - _words(evidence) - links
    if extra:
        return f"name not in the quote or case title: {', '.join(sorted(extra))}"
    return None


# --- Whose view is it? ------------------------------------------------------------------------------------------

_CMA_SAYS = re.compile(
    r"\b(CMA|Competition and Markets Authority|inquiry group)(?:['’]s)?\b(?! (?:heard|received|was told|asked|quot))"
    r"[^.;]{0,40}?\b(found|finds?|finding|conclu\w+|consider\w*|said|says|not(?:ed|es)|believ\w+|views?|viewed|decid\w+|"
    r"determin\w+|stat(?:ed|es)|accept\w*|identif\w+|worr\w+|concern\w*|assess\w*|think\w*|thought)\b", re.I)
HOLDERS = {"cma": "the CMA", "parties": "the merging parties", "third_party": "a third party",
           "document": "a company document", "fact": "background fact"}


def lead_in(text: str) -> str:
    """The opening words of the list that the end of ``text`` sits in, such as 'ABF submitted that:'."""
    items = list(re.finditer(r"(?:^|[\s;:.])\((?:[a-z]|[ivx]+)\)\s", text))
    if not items or re.search(r"[.!?][’”)]*[\d,]*\s+([A-Z]|$)", text[items[-1].end():] + " "):
        return ""  # no list, or the list ended before this point
    starts = list(re.finditer(r"([^.;:]{3,300}):\s*\(a\)\s", text))
    return re.sub(r"^[\d,\s]+", "", starts[-1].group(1)).strip() + ":" if starts else ""


def context_of(quote: str, passage: str, before: str = "", words: int = 70) -> str:
    """What an auditor needs to see who is speaking: the list opening, the words before the quote, and the quote."""
    full = re.sub(r"\s+", " ", f"{before} {passage}")
    pattern = r"\W+".join(re.escape(w) for w in re.findall(r"\w+", quote))
    found = list(re.finditer(pattern, full, re.I))
    if not found:
        return quote
    m = found[-1]
    head = full[: m.start()]
    near = " ".join(head.split()[-words:])
    opening = lead_in(head)
    tail = re.match(r"[^.;]{0,160}", full[m.end():]).group(0)
    return (f"{opening} ... " if opening and opening not in near else "") + f"{near} <<{m.group(0)}>>{tail}"


_SPEAKERS = [
    ("document", re.compile(r"\b(e-?mails?|briefing|internal documents?|slides?|presentation|board papers?|minutes)\b"
                            r"[^.;]{0,120}?\b(state[sd]?|note[sd]?|show[s]?|indicate[sd]?|describe[sd]?|sa(?:y|ys|id))\b",
                            re.I)),
    ("third_party", re.compile(
        r"\b(respondents?|customers?|competitors?|third part(?:y|ies)|suppliers?|vendors?|publishers?|producers?|"
        r"brokers?|retailers?|wholesalers?|distributors?)\b"
        r"(?:(?!\bparties\b)[^.;]){0,60}?"
        r"\b(told|said|considered|indicated|noted|viewed|expressed|explained|submitted|identified|stated)\b", re.I)),
    ("parties", re.compile(
        r"\b(submit(?:s|ted)?|argue[sd]?|contend(?:s|ed)?) (?:[\w-]+ ){0,4}?that\b|\bin the parties[’'] view\b", re.I)),
]
_DOCUMENT = re.compile(r"\b(e-?mails?|briefing|documents?|slides?|presentation|board papers?|minutes|report)\b", re.I)
_CMA_VOICE = re.compile(
    r"\b(the CMA|we) (also |therefore |has |have )?(consider|found|find|believe|conclude|note|assess)", re.I)


def speaker_in(context: str) -> str | None:
    """Whose words a quote plainly is, read from the start of its own sentence or list. None when it is not plain."""
    opening, _, rest = context.rpartition(" ... ")
    head, _, quote = rest.partition("<<")
    ended = re.search(r"[.!?][\"'’”)]*[\d,]*\s*$", head)
    clause = "" if ended else re.split(r"[.!?][’”)]*[\d,]*\s+(?=[A-Z(])", head)[-1]
    # The quote's own first words count too: "Most respondents indicated ...".
    text = f"{opening} {clause}{' '.join(quote.split()[:8])}"
    if _CMA_VOICE.search(text):
        return None
    return next((holder for holder, pattern in _SPEAKERS if pattern.search(text)), None)


# Signs that a decision is reporting someone else, and the same signs in a claim.
_REPORTED = re.compile(r"\b(submit\w*|submission\w*|argu\w+|contend\w*|told|sa(?:id|ys?)|stat(?:ed|es|ing)|"
                       r"views?|viewed|respon\w+|indicat\w+|not(?:ed|es|ing)|according|suggest\w*|expla\w+|express\w*|claim\w*|rated|"
                       r"identified|provided|considered|believed?|documents?|research|surveys?|e-?mails?)\b", re.I)
_OTHERS_SAY = re.compile(r"\b(said|says|argued?s?|submitted|claimed|contended|told|stated)\b", re.I)
_NAMES_A_VIEW = re.compile(
    _OTHERS_SAY.pattern + r"|\b(according|view(?:s|ed)?|consider\w*|indicat\w+|believ\w+|respon\w+|assert\w*|"
    r"describ\w+|report\w*|estimat\w+|expect\w*|not(?:ed|es)|recogni\w+|rated|identif\w+|suggest\w*|expla\w+|express\w*|states?|"
    r"claims?|argue|think|worr\w+|concern\w*|raised|agree\w*|documents?|e-?mails?|show\w*|saw|see|felt|prefer\w*)\b",
    re.I)
_LESSENING = re.compile(r"\bSLCs?\b|\bsubstantial\w* less?en\w*|\blessening of competition\b", re.I)


def holder_of(verdict: dict, context: str = "") -> str:
    """The label shown to the reader. The decision's own words win over the auditor's guess."""
    holder = speaker_in(context) or verdict["holder"]
    if holder == "document" and context and not _DOCUMENT.search(context):
        return "fact"  # the auditor called the decision itself a document
    if holder in ("parties", "third_party") and context and not _REPORTED.search(context):
        return "cma"  # nothing here reports anyone else, so these are the CMA's own words
    return holder


def check_audit(claim_text: str, verdict: dict | None, context: str = "") -> str | None:
    """Turn the auditor's labels into a decision. A missing or malformed verdict fails the claim.

    The auditor is also a model, so where the decision itself plainly names the speaker, that wins.
    """
    if not isinstance(verdict, dict) or verdict.get("holder") not in HOLDERS:
        return "could not be audited"
    holder = holder_of(verdict, context)
    if _CMA_SAYS.search(claim_text) and holder not in ("cma", "fact"):
        return f"credits the CMA with a view held by {HOLDERS[holder]}"
    if holder == "cma" and context and _OTHERS_SAY.search(claim_text) and not _CMA_SAYS.search(claim_text) \
            and not _REPORTED.search(context):
        return "credits somebody else with the CMA's own words"
    if holder in ("parties", "third_party", "document") and not _NAMES_A_VIEW.search(claim_text):
        return f"states as fact a view held by {HOLDERS[holder]}"
    if verdict.get("supported") is not True or verdict.get("added"):
        return "says more than its quote, or does not say whose view it is"
    return None
