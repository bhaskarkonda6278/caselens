# Reading the live answers

All 48 sentences from the 27 December 2026 run (`deployed.jsonl`) were read beside their quotes, and doubtful ones beside the full passage. Claude did this reading, so treat it as a first pass, not an expert review.

**42 of 48 held up. Six went further than their evidence,** although every quote was real. Four of the six credit the CMA with somebody else's view.

| Question | What the sentence says | What the source says |
|---|---|---|
| Hovis exit | "The CMA concluded that AB had no prospect of returning to profitability" | Part of ABF's submission to the CMA, not a CMA conclusion |
| East Anglia feed mills | "The CMA found that barriers to entry ... were high" | "Most respondents indicated barriers to entry were high" |
| Home oxygen | "The CMA said that a very limited number of home oxygen providers ..." | An Air Liquide internal email that the CMA quotes |
| Used vehicle auctions | "The CMA and vendors view proprietary platforms as a moderate or weak alternative" | Only vendors are described as holding this view |
| Home oxygen | "... but the CMA said that fewer suppliers would still limit choice" | The quote covers only the parties' argument, not the CMA's reply |
| Care homes | "... focusing on operators rather than building ownership" | The quote says only that competition is local |

The likely fix is to make the model state whose view each quote is (the CMA, the parties or a third party) and to check that against the passage. It should be tested on new questions, not on these.
