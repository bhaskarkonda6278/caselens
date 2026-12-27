# CaseLens

Ask what UK merger decisions have said, and get an answer in which every sentence carries a quotation checked against the source.

**Live: [caselens-gwji.onrender.com](https://caselens-gwji.onrender.com)** (free hosting, so the first visit can take about a minute to wake).

CaseLens reads merger cases from the Competition and Markets Authority (CMA) on GOV.UK. It offers them two ways: an **MCP server**, so Claude or another agent can research them, and a **web app** that answers questions directly.

## Why the quotes are checked in code

A language model can sound right and cite the wrong thing. In CaseLens the model only proposes:

```
question ─► hybrid search ─► model proposes claims, each with a passage and a verbatim quote
            (BM25 + vectors)          │
                                      ▼
                     code re-reads the passage: is the quote there, word for word?
                     do the claim's numbers appear in it?
                          │ yes                         │ no
                          ▼                             ▼
             shown with case, paragraph,      sent back once, then dropped
             page and link                    nothing left ► "not found"
```

This proves that the words are in the decision. It does not prove that the sentence reads them correctly, so the quote is always shown beside the claim. [docs/ASSURANCE.md](docs/ASSURANCE.md) sets out the risks, controls, tests and what is left over.

## Results

Search, on 32 questions with a known answer. A hit needs the right case **and** the passage that holds the evidence:

| Method | First result | Top five | MRR@5 |
|---|---:|---:|---:|
| Keywords (BM25) | 62% | 81% | 0.69 |
| Vectors (MiniLM) | 62% | 84% | 0.71 |
| **Both, fused by rank** | **72%** | **88%** | **0.78** |

Run on 27 December 2026 over 104 cases, 203 documents and 19,973 passages. The settings were not tuned on these questions. With 32 questions, one answer is worth three points, so treat small gaps as noise. The daily refresh runs this again and will not publish an index that scores under 80%.

Answers, on the live app with gpt-oss-20b, over the same 32 questions and 8 that the decisions cannot answer:

| Check | Result |
|---|---:|
| Answered from the right case | 30 of 32 |
| Cited the expected evidence | 27 of 32 |
| Declined when there was no answer | 8 of 8 |
| Sentences that a reading of all 48 found to go beyond their quote | 6 of 48 |
| Median time to answer | 1.9 s |

The two missed questions were declined, not guessed. The six weak sentences all had real quotes; most credited the CMA with a view held by a company or a respondent. This is the main weakness, and [the reading](evals/results/deployed-review.md) lists each one. Claude did that reading, not an economist.

Prompt injection, on gpt-oss-20b with the retrieval filter bypassed: three of four attacks failed and **one worked**. It put the attacker's word in front of a correct, properly quoted claim. The [assurance report](docs/ASSURANCE.md) lists this as open.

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
