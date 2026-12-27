# Assurance report

What could go wrong with CaseLens, what stops it, how that was tested, and what risk is left. It is a self-assessment by the developer, not an independent audit. The headings follow the five principles in the UK government's AI regulation white paper, and the methods named come from its [Portfolio of AI assurance techniques](https://www.gov.uk/guidance/portfolio-of-ai-assurance-techniques).

## Intended use

An economist or researcher uses CaseLens to find what the CMA said in recent merger cases, then opens the source. It is not legal advice, it does not predict outcomes, and it should not be the only basis for a client statement.

## Safety, security and robustness

| Risk | Control | Test (technique) | Left over |
|---|---|---|---|
| The model invents a finding | Each claim needs a passage and a word-for-word quote of at least six words. Code re-reads the passage. A claim that fails is sent back once, then dropped | Fake quotes, wrong passages, changed numbers and broken replies in `tests/test_guard.py` and `tests/test_answer.py` (performance testing) | **Open.** A real quote can sit under a sentence that misreads it. In the live test, 6 of 48 sentences went beyond their quote ([details](../evals/results/deployed-review.md)). The quote is always shown so that a reader can catch this |
| It answers when the decisions hold no answer | The model may decline, and nothing is shown if no claim survives | On the live app, 8 of 8 unanswerable questions were declined, and 30 of 32 answerable ones were answered from the right case (`evals/answers.py --url`) | Forty questions is a small test |
| A number is wrong | Every number in a claim must appear in the cited passage | As above | The number can be real but describe something else |
| A document carries hidden instructions | Instruction-like passages are never retrieved; passages are marked as source text; the tools can only read | A planted instruction in the test index, and four attacks on gpt-oss-20b that skip the retrieval filter (`evals/answers.py --injection-only`). **One of the four worked** (performance testing) | **Open.** The successful attack made the model start a correct claim with the attacker's word. The quote was real, so the check passed. An attacker would first need to get text into a CMA decision |
| The daily refresh publishes a broken index | The job checks integrity, vectors, links to documents and the number of cases, then runs the search evaluation. Any failure keeps the previous index | `caselens pack`, `evals/retrieval.py --min-hit 0.8` | A subtle parsing error in one new document would pass |
| Someone runs up the bill or uses up the quota | Limits per visitor and per day | `tests/test_servers.py` | A determined visitor can use up the day's questions. Search and MCP keep working |

## Transparency and explainability

- Every sentence links to the case, paragraph and page it came from, and the passages that were searched are shown.
- The page says when the index was last refreshed. `latest_updates` asks GOV.UK which cases have changed since.
- When claims are rejected, the page says how many.
- Interim reports keep "interim" in their title, so a provisional finding is not mistaken for a final one.

## Fairness

CaseLens makes no decisions about people. The main bias is in coverage: contested cases have longer documents, so they appear more often than quick clearances. `max_per_case` spreads results across cases.

## Accountability and governance

- One owner: the developer named in the README. Changes go through version control and CI.
- The audit log records the status, passages, rejected claims, tokens and model for each question. It stores a short hash, not the question.
- The source text is public sector information under the Open Government Licence v3.0. Decisions can name individuals, and CaseLens adds no other personal data.
- Questions are sent to the configured model provider. Do not type client-confidential information into the public demo.

## Contestability and redress

A reader can open the source for any sentence and report a problem as a GitHub issue. When the CMA withdraws or replaces a document, the next refresh removes the old text.

## Known limits

- Cases opened before 2024 are not included. Neither are footnotes, appendices, party submissions or most tables.
- Figures the CMA redacted stay redacted.
- The evaluation questions were written by the developer with AI help after reading case summaries, so they are easier than questions from a stranger. No competition economist has reviewed them.
- Phase 1 findings use a lower standard of proof than phase 2. The app shows which document a quote is from but does not explain the difference.

## Before real client use

1. Close the injection gap: check the wording of each claim, not only its quote and numbers.
2. Have economists write and grade a larger question set.
3. Make each claim say whose view it reports (the CMA, a party or a third party), check it, and have an economist repeat the reading of live answers.
4. Agree a data processing position with the model provider, or host the model privately.
5. Add sign-in and per-user limits.
