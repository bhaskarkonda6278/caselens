"""Does search find the passage that answers the question? No language model involved.

A hit means one of the top five passages is from the right case AND contains the expected evidence.
"""

import argparse
import json
import re
from pathlib import Path

from caselens.search import Index

QUESTIONS = [json.loads(x) for x in (Path(__file__).parent / "questions.jsonl").read_text().splitlines()]


def rank_of(hits, q) -> int | None:
    for i, h in enumerate(hits, 1):
        if h.case_link.startswith("/cma-cases/" + q["case"]) and re.search(q["evidence"], h.text):
            return i
    return None


def run(index: Index, mode: str, k: int = 5) -> dict:
    answerable = [q for q in QUESTIONS if q["case"]]
    ranks = {q["q"]: rank_of(index.search(q["q"], k, mode=mode), q) for q in answerable}
    found = [r for r in ranks.values() if r]
    return {"mode": mode, "questions": len(ranks), "hit@1": sum(r == 1 for r in found) / len(ranks),
            "hit@5": len(found) / len(ranks), "mrr@5": sum(1 / r for r in found) / len(ranks),
            "missed": [q for q, r in ranks.items() if not r]}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--min-hit", type=float, default=0.0, help="fail if hybrid hit@5 is below this")
    p.add_argument("--json", type=Path)
    args = p.parse_args()
    index = Index()
    results = [run(index, m) for m in ("bm25", "dense", "hybrid")]
    for r in results:
        print(f"{r['mode']:7} hit@1 {r['hit@1']:.0%}  hit@5 {r['hit@5']:.0%}  "
              f"MRR@5 {r['mrr@5']:.2f}  n={r['questions']}")
    print("hybrid missed:", *results[-1]["missed"], sep="\n  ")
    if args.json:
        args.json.write_text(json.dumps({"index": index.stats(), "results": results}, indent=2) + "\n")
    if results[-1]["hit@5"] < args.min_hit:
        raise SystemExit(f"hybrid hit@5 is below {args.min_hit:.0%}")
