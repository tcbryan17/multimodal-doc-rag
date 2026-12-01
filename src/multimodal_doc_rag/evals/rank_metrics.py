"""Rank-aware retrieval metrics. REPORT ONLY: these must not become gates.

`recall_at_k` in `metrics.py` says whether a gold page is in the top k. It ignores where.
A system that puts the gold page at rank 1 and one that puts it at rank 5 score the same.
These metrics see rank. `gates.toml` is frozen (ADR 0016), so these appear in reports only,
and adding one as a gate needs a superseding ADR.

Options weighed:
- Reciprocal rank (mean over questions is MRR): 1 / rank of the first hit, else 0. Why it
  works: the first relevant passage is what a reader needs most. Simple, but it ignores
  every hit after the first.
- nDCG@k: sum of gain / log2(rank + 1), divided by the best possible sum. The log discount
  makes early ranks count more, and the division puts the score between 0 and 1.
- Recall at several k (1, 3, 5, 10): easy to explain and already in the eval. Coarse.

Gains. Binary (a passage covers a gold page or not) is what the gold set supports. Graded
gains would need the reviewer to rank pages by usefulness, which the gold set does not hold.

CHOSEN for multiple gold pages (ADR 0027): they are ALTERNATIVES, so a question has ONE
relevant item, its answer, which can be found at any of its gold pages. The reviewers added
extra gold pages where the same passage repeats ("added 7-33, which repeats the passage"),
not pages that are all needed. The rules rejected:
- "Find every gold page": an answer found at rank 1 would score 0.39 on an item with four
  alternative pages, and scores would depend on how many repeats each reviewer listed.
- "Every passage covering a gold page is a hit, ideal from the retrieved list": retrieving
  a second relevant passage at rank 5 would LOWER the score, a known pathology.
With one relevant item, the ideal ranking puts it at rank 1, so the ideal DCG is
1 / log2(2) = 1, and nDCG@k = 1 / log2(1 + rank of the first hit). It is a gentler discount
than reciprocal rank: rank 2 gives 0.63 (RR 0.5), rank 5 gives 0.39 (RR 0.2). That matches a
generator that reads all top-k passages better than RR's steep drop does.

Both functions take a question that has gold pages. Return 0.0 for no hit. Raise ValueError
when k < 1, like `recall_at_k`.
"""

import math
from collections.abc import Sequence

# Imported so these share the exact coverage rule with recall_at_k: the right document, and
# the gold page inside the passage's page range (a chunk may span a page break, ADR 0007).
from multimodal_doc_rag.evals.gold import GoldPage
from multimodal_doc_rag.evals.metrics import passage_covers
from multimodal_doc_rag.types import Passage


def _first_hit_rank(
    gold_pages: Sequence[GoldPage], passages: Sequence[Passage], k: int
) -> int | None:
    """1-based rank of the first of the top-k passages covering any gold page, else None."""
    if k < 1:
        raise ValueError("k must be >= 1")
    for rank, passage in enumerate(passages[:k], start=1):
        if any(passage_covers(passage, gold) for gold in gold_pages):
            return rank
    return None


def reciprocal_rank(
    gold_pages: Sequence[GoldPage], passages: Sequence[Passage], k: int = 5
) -> float:
    """1 / rank (1-based) of the first of the top-k passages covering any gold page, else 0.0."""
    rank = _first_hit_rank(gold_pages, passages, k)
    return 0.0 if rank is None else 1.0 / rank


def ndcg_at_k(gold_pages: Sequence[GoldPage], passages: Sequence[Passage], k: int = 5) -> float:
    """Binary-gain nDCG over the top-k passages, in [0, 1], with one relevant item (the
    answer, findable at any gold page): DCG of the first hit over the ideal DCG of 1."""
    rank = _first_hit_rank(gold_pages, passages, k)
    if rank is None:
        return 0.0
    ideal_dcg = 1.0 / math.log2(1 + 1)  # the answer at rank 1; written out, it equals 1.0
    return (1.0 / math.log2(rank + 1)) / ideal_dcg
