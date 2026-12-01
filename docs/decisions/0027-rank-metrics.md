# 0027. Rank-aware retrieval metrics: MRR and nDCG, gold pages as alternatives

- **Status:** Accepted
- **Date:** 2026-12-01
- **Builds on:** 0011 (eval methodology), 0016 (gates). Report only: no gate changes. **Amends:** 0024 for this stub (the owner asked Claude to write it).

## Context
`recall_at_k` scores a hit at rank 1 the same as a hit at rank 5, so it can't tell a better ranker from a worse one when both put the answer somewhere in the top 5. ADR 0024 left `evals/rank_metrics.py` as a stub for MRR and nDCG@k. One question had to be settled first: **what do several gold pages on one question mean?**

The dev gold set has 25 answerable items with more than one gold page (FAA 16, 10-K 9). The reviewers' notes show most are **alternatives**, places where the same fact appears again ("added 7-33, which repeats the passage", "same ... passage repeats on ..."). A few are consecutive pages around a page break. They are not lists of pages that must all be retrieved.

## Options considered (for nDCG)
- **(i) Every passage covering a gold page is a hit, with the ideal computed from the retrieved list.** Rejected: retrieving a second relevant passage at rank 5 *lowers* the score (a known pathology), and it rewards a list that repeats one page.
- **(ii) Count each gold page once, ideal = all gold pages at the top.** Rejected for this gold set: it treats alternatives as required. An answer found at rank 1 scores 0.39 on an item with four alternative pages, and each item's score depends on how many repeats its reviewer listed.
- **(iii) One relevant item, the answer, findable at any gold page (chosen).** The ideal ranking puts it at rank 1, so the ideal DCG is 1 and nDCG@k = 1 / log2(1 + rank of the first hit).

## Decision
- `reciprocal_rank(gold, passages, k)`: 1 / rank of the first of the top k passages covering any gold page, else 0.
- `ndcg_at_k(gold, passages, k)`: option (iii). Both use `passage_covers`, the rule `recall_at_k` uses, through one helper (`_first_hit_rank`).
- Both are computed for answerable items at `k = recall_k`, stored per item as `reciprocal_rank` and `ndcg`, and shown in the report as **MRR@k** and **nDCG@k** columns with bootstrap intervals. Unanswerable items get `None`.
- They are never gates. `gates.toml` is unchanged.

## Why both, when (iii) is a function of the first-hit rank
They discount differently. Reciprocal rank halves at rank 2 (0.5) and falls to 0.2 at rank 5. nDCG gives 0.63 at rank 2 and 0.39 at rank 5. The generator reads all top-k passages, so a hit at rank 2 costs little, which nDCG reflects and MRR overstates. MRR is the standard number that people recognise. Reporting both shows how much the choice of discount matters.

## Evidence (illustration, not a gate)
Recomputed from the stored dev tuning report (`evals/reports/20261201T175052Z-refusal-tuning.json`, before ADR 0026's masking): recall@5 1.000, MRR@5 0.984, nDCG@5 0.988 over 107 answerable questions. The first hit was at rank 1 for 104, rank 2 for 2 and rank 4 for 1.

## Consequences
- **Dev retrieval is near the ceiling.** Recall can't separate rankers here, and MRR and nDCG separate them only a little. The dev questions were drafted from the chunks they are scored against (ADR 0018), so they are likely easier than real questions. The held-out run and the comparisons are where these metrics matter.
- **Questions that truly need two pages** would need a per-item flag in the gold schema and option (ii) for those items. Revisit if a multi-hop question set is added.
- **Older reports** lack the columns. They can be recomputed from each report's stored `retrieved` list, with no model calls.
