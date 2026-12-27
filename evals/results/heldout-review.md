# Reading the answers to new questions

`evals/questions_heldout.jsonl` holds 32 questions, 24 answerable and 8 not, written after the main fixes to `guard.py` and `answer.py` and before seeing any answer. They come from cases that the first question set did not use. All were run on 27 December 2026 with gpt-oss-20b:

- The first 15 ran on the live app (`heldout-live-part1.jsonl`), until the free model's daily limit stopped the run.
- The other 17 ran on a local, compressed copy of the same model (`heldout-local.jsonl`), after two rules had been added in response to the first 15.

| Check | Result |
|---|---:|
| Answered from the right case | 20 of 24 |
| Declined although the answer exists | 3 of 24 |
| Answered from the wrong case | 1 of 24 |
| Declined when there was no answer | 8 of 8 |

Claude read all 38 sentences beside the source. This is a first pass, not an expert review. **None credited the CMA with somebody else's view,** the main fault in the [first reading](deployed-review.md). **Four went wrong in other ways:**

| Question | Fault | Now |
|---|---|---|
| McCormick / Unilever | "Would likely lead to" a loss of competition. The CMA found only "a realistic prospect", a lower test | Blocked by a rule |
| IBM / HashiCorp | The CMA's own words credited to HashiCorp | Blocked by a rule |
| Aviva / Direct Line | "Compete closely", stated as fact. The source is the parties calling the market "fiercely competitive" | Blocked by a rule |
| Suzano / Kimberly-Clark | The CMA's own point about switching credited to tissue producers | **Open** |

The wrong-case answer is also **open**: asked about offshore fabric maintenance, it described offshore catering, from another case. The case name beside the sentence is the only warning.

The three rules were written after seeing these answers, so they still need testing on questions that are new again.
