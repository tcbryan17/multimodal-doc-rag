# 0030. Two hand-added unanswerable held-out items per corpus

- **Status:** Accepted
- **Date:** 2026-12-02
- **Amends:** 0018, for the held-out unanswerable count only. Sizes, splits, the gates and the review rule in 0021 are unchanged. This accepts the proposal 0018 left open.

## Context
`plan_counts(20)` drafted 2 unanswerable held-out questions per corpus, 4 in all. The abstention gate is pooled, and `gates.toml [evidence]` needs at least 3 verified unanswerables (`heldout_unanswerable_pooled = 3`). The owner reviews every held-out item (0021) and may reject some. Rejecting two of the four leaves 2, below the minimum, and `release_check.py` would report "not measured" and block the release. The gates are pre-registered and frozen (0016), so the fix has to be more evidence, not a lower bar.

## Options considered
- **Add 2 hand-written unanswerables per corpus (chosen).** 4 per corpus, 8 in all. That leaves a margin of 5 over the minimum, so the owner can reject up to 5 and still release. The cost is a few cents of reading and no model spend.
- **Draft more with the model, at random.** The drafter's unanswerables use a random chunk only as inspiration (0018). Doing it again would also work, but it spends the capped key, and one of the 2 drafted per corpus is already weak (for example an invented "2024 Q3 reporting period"). A hand-written item can target a plausible near-miss on purpose.
- **Lower the minimum in `gates.toml`.** Rejected. The minimums are frozen with the gates and changing them needs a superseding ADR written after seeing results, which defeats pre-registration.
- **Do nothing and hope the owner rejects fewer than two.** Rejected: it leaves a single point of failure at the end of the project.

## Decision
- Four items are added, two per corpus, ids `faa-heldout-021` and `-022`, `10k-heldout-021` and `-022`. Claude wrote them, not the drafter model.
- **Provenance is stated plainly.** `origin` stays `llm_draft` because the schema allows only `llm_draft` and `owner`, and `owner` would claim the owner wrote them. `notes` carries `drafter=claude-sonnet-5-5` and says the item was hand-added under this ADR and not sampled from a chunk.
- **Status is `draft`.** The owner reviews all 44 held-out items (0021), these four included.
- **What a good one is.** A plausible question on a topic the document covers, asking for a figure or detail a reader would expect and the document does not give. For example a 10-K split the filing doesn't disclose, or a numeric criterion a handbook chapter doesn't state. Not an absurd question, and not one about another company's filing.
- **Absence is unverified.** The network was blocked when these were written, so the documents could not be fetched and searched. Each item's `notes` says so. Before verifying, the owner checks the whole collection (the checklist in `evals/README.md`, "Check that unanswerable questions really are unanswerable"). An item whose answer turns up should be rejected, not fixed, and counts against the margin.
- `source_excerpt` is empty for these four, because no chunk seeded them.

## Why
- **The gate is the constraint.** Everything else about the release check was frozen so results could not move it. Adding evidence is the only change that is consistent with that.
- **The same-model risk stays small.** The items are checked by the owner, and the judge is outside the Claude family (0014).

## Consequences
- Held-out is 44 items: 18 answerable plus 4 unanswerable per corpus (22 each), all `draft`. Unanswerables are 8 in all against a pooled minimum of 3.
- The unanswerable share rises from 10% to 18% of held-out. The abstention rate is pooled, so this does not change what it means. It does make abstention a larger part of the answerable-versus-unanswerable mix, which the system card should state.
- The data card and system card should say 4 of the 8 held-out unanswerables were hand-added by Claude after the drafting run.
