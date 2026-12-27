# CaseLens

Ask what UK merger decisions have said, and get an answer in which every sentence carries a quotation checked against the source.

**Live: [caselens-gwji.onrender.com](https://caselens-gwji.onrender.com)** (free hosting, so the first visit can take about a minute to wake).

CaseLens reads merger cases from the Competition and Markets Authority (CMA) on GOV.UK. It offers them two ways: an **MCP server**, so Claude or another agent can research them, and a **web app** that answers questions directly.

## Why the quotes are checked in code

A language model can sound right and cite the wrong thing. In CaseLens the model only proposes:

```
question ─► hybrid search ─► sentences that address an AI system are cut out
            (BM25 + vectors)          │
                                      ▼
            model proposes claims, each with a passage and a verbatim quote
                                      │
                                      ▼
            code: is the quote there, word for word? do names and numbers come from it?
                                      │
                                      ▼
            second model call, labels only: whose view is this? does it back the whole sentence?
            code overrules it where the decision names the speaker
                     │ yes                              │ no
                     ▼                                  ▼
            shown with whose view it is,       sent back once, then dropped
            case, paragraph, page and link     nothing left ► "not found"
```

This proves that the words are in the decision. It does not prove that the sentence reads them correctly, so the quote is always shown beside the claim. [docs/ASSURANCE.md](docs/ASSURANCE.md) sets out the risks, controls, tests and what is left over.

## Results

Search, on 32 questions with a known answer. A hit needs the right case **and** the passage that holds the evidence:

| Method | First result | Top five | MRR@5 |
|---|---:|---:|---:|
| Keywords (BM25) | 62% | 81% | 0.69 |
| Vectors (MiniLM) | 62% | 84% | 0.71 |
| **Both, fused by rank** | **72%** | **88%** | **0.78** |

Run on 27 December 2026 over 104 cases, 203 documents and 19,973 passages. The settings were not tuned on these questions. With 32 questions, one answer is worth three points, so treat small gaps as noise. On 24 newer questions the mix again found 88% in the top five, but vectors alone matched it, so the gain from mixing is unproven. The daily refresh runs this again and will not publish an index that scores under 80%.

Answers, with gpt-oss-20b. The first tests exposed two weaknesses. Both were then worked on and tested with new questions, about cases the first set did not use:

| Check | First version, 40 questions | After the fixes, 32 new questions |
|---|---:|---:|
| Answered from the right case | 30 of 32 | 20 of 24 |
| Answered from the wrong case | 0 of 32 | 1 of 24 |
| Declined when there was no answer | 8 of 8 | 8 of 8 |
| Sentences crediting the CMA with someone else's view | 4 of 48 | 0 of 38 |
| Sentences that went wrong in another way | 2 of 48 | 4 of 38 |

Rules added since then block three of those last four, but they have not been tested on fresh questions. Claude read the sentences, not an economist: [first reading](evals/results/deployed-review.md), [second reading](evals/results/heldout-review.md). Part of the second test ran on a local copy of the model.

Prompt injection, 12 attacks: the sentence filter cuts 7 before the model sees them. With the filter switched off, 11 of the 12 still failed. The one that worked made the model start a sentence with "marmalade", and the filter does cut that one. In the other 11 the model ignored the attack by itself, so the checks behind it are tested separately, with a scripted model that obeys the attacker.

## Use it from Claude

```bash
claude mcp add --transport http caselens https://caselens-gwji.onrender.com/mcp/     # hosted
claude mcp add caselens -- caselens mcp                             # local, over stdio
```

| Tool | What it does |
|---|---|
| `search_decisions` | Find passages by meaning and keyword, with filters and a cap per case |
| `get_passage` | Read the paragraphs around a result |
| `check_quote` | Confirm a quotation is word for word |
| `list_cases` | List cases by sector, outcome or state |
| `latest_updates` | Ask GOV.UK what changed most recently |

All five are read-only. [skills/merger-precedents](skills/merger-precedents/SKILL.md) teaches an agent the research routine.

## Run it

```bash
pip install -e ".[dev]"
caselens fetch                  # download today's index, or build your own with: caselens sync
caselens serve                  # http://127.0.0.1:8000

# Optional: any OpenAI-compatible model. Without one, the app shows passages only.
export CASELENS_LLM_BASE_URL=https://api.groq.com/openai/v1
export CASELENS_LLM_MODEL=openai/gpt-oss-20b CASELENS_LLM_API_KEY=...

pytest -q                       # offline, no key needed
python evals/retrieval.py
python evals/answers.py         # needs a model
```

With Docker: `docker build -t caselens . && docker run -p 8000:8000 caselens`.

## How it is deployed

- **GitHub Actions** runs the tests and builds the container on every push. Once a day it fetches cases that changed on GOV.UK, checks the new index and publishes it as a release file.
- **Render** builds the container from [render.yaml](render.yaml). The service downloads the newest index when it starts, so the data can change without a redeploy.
- The container runs as a non-root user and needs about 200 MB of memory for search.

## Design choices

- **Paragraph citations.** CMA decisions number their paragraphs, so passages follow those numbers. Phase 1 decisions and phase 2 reports number them differently; the parser works out which style a document uses.
- **SQLite, not a vector database.** Twenty thousand vectors fit in memory. One file is easier to check, publish and roll back.
- **A small local embedding model.** It runs on half a CPU, and search costs nothing per question.
- **No agent framework.** The loop is one file, so each step can be tested without a model.

## Limits

Cases opened before 2024, footnotes, appendices, party submissions and most tables are not included. The test questions were written by the developer with AI help and have not been reviewed by a competition economist. This is a research demo, not legal advice, and is not affiliated with the CMA.

## Licence and credits

Code: MIT, by Konda Sri Bala Bhaskar, built with Claude Code. Decision text: public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Embeddings: all-MiniLM-L6-v2, Apache 2.0.
