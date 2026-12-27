---
name: merger-precedents
description: Research how the UK CMA has treated an issue in recent merger cases, using the CaseLens MCP server. Use for questions about UK merger decisions, precedents, theories of harm, market definition or remedies.
---

# Merger precedents

1. Turn the request into two or three search phrases: the economic concept, the statutory term, and the plain-English version.
2. Call `search_decisions` for each phrase. Use `max_per_case: 2` when comparing cases, and `case_link` when the question is about one case.
3. Call `get_passage` with `context: 2` before relying on a passage. The CMA often sets out the parties' argument first and rejects it in the next paragraph.
4. Run `check_quote` on every quotation. If it fails, copy the text again or drop the quotation.
5. Write the finding first, then the case, outcome, citation and link. Mark each view as the CMA's, the parties' or a third party's.
6. Say what the search did not find. The index starts in 2024 and leaves out footnotes, appendices and redacted figures.

Phase 1 asks whether there is a "realistic prospect" of harm. Phase 2 asks whether harm is more likely than not. Do not present a phase 1 finding as a final one.
