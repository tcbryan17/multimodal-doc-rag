"""Refusal policy: when should the system say "I don't know" instead of answering?

CHOSEN: option (d), both checks (ADR 0025). `RagPipeline.run` calls `decide_refusal` twice:
before generation (`answer_text=None`: the reranker-score floor) and after it (the citation
check). The options below are kept as the record of what was weighed.

Before this module (ADR 0005, 0009): refusal was prompt-only. `answer.SYSTEM_PROMPT` rule 3
tells the model to reply with exactly `IDK` when the sources lack the answer. `pipeline.py`
returned IDK by itself only when retrieval found no passages at all. So a weak but non-empty
retrieval was left to the model's judgement, and models are known to answer anyway.

Options:
(a) Prompt-only (status quo). Zero code and one model call. But the refusal is only as good
    as the model's self-assessment, and an injected source can talk it out of refusing.
(b) Reranker-score floor before the model call. If the best reranker score is below a
    threshold, skip generation and return IDK. Why it works: the reranker scores how well a
    passage answers the question, so a low top score means retrieval found nothing relevant.
    It also saves the generation cost. Costs: the threshold must be tuned, and the reranker
    fallback path (ADR 0009, hybrid RRF order) has no comparable scores, so the floor cannot
    apply there. RRF scores are on a different scale and must never be compared to it.
(c) Post-hoc check: an answer with zero valid citations means IDK. Why it works: the prompt
    demands a citation for every claim, and `parse_citations` drops markers that do not match
    a provided passage. An answer that survives with no citation is unsupported by
    construction. Costs: the generation call is already paid, and a correct IDK has no
    citations either, so only non-IDK text with no citations should be turned into IDK.
(d) Both b and c. Cheap early exit for clearly irrelevant retrieval, plus a safety net for
    uncited answers. Two things to tune and explain instead of one.

Measurement. Two pre-registered gates in `evals/gates.toml` measure the choice:
`abstention` (unanswerable questions where the system declined, >= 0.80, pooled) and
`false_abstention` (answerable questions where it declined, <= 0.10, per corpus). They pull
in opposite directions: a higher floor raises abstention and also false abstention.

Tuning rule. Pick any threshold on the DEV set only, never on held-out (ADR 0011, 0016).
The gates are frozen once the dev baseline exists, so tune before that or write a superseding
ADR. Record the choice in a new ADR.

Wiring. `pipeline.py` passes `rerank_scores=None` when the reranker failed (the passages then
carry RRF scores, which must never meet the floor) and `floor=None` when reranking is off.
"""

from collections.abc import Sequence
from dataclasses import dataclass

# Same definition the abstention metric uses, so "the system refused" means one thing in the
# product and in the eval. (evals.metrics imports nothing from the pipeline: no import cycle.)
from multimodal_doc_rag.evals.metrics import is_abstention
from multimodal_doc_rag.types import Passage

# PROVISIONAL (ADR 0025). The minimum top reranker score (qwen3-reranker-8b, 0 to 1) worth
# asking the generator about. Set low on purpose: answerable smoke questions scored 0.996 to
# 1.0 at rank 1, so 0.10 should only catch retrieval that found nothing relevant. To be
# confirmed on the dev set before the baseline, by a run with `--refusal-floor 0`. A new
# reranker model means a new floor: scores are not comparable across rerankers.
RERANK_FLOOR = 0.10


@dataclass(frozen=True)
class RefusalDecision:
    refuse: bool
    reason: str  # short and stable, safe to log (never the question text, ADR 0021)


def decide_refusal(
    passages: Sequence[Passage],
    rerank_scores: Sequence[float] | None,
    answer_text: str | None,
    cited: Sequence[int],
    *,
    floor: float | None = RERANK_FLOOR,
) -> RefusalDecision:
    """Decide whether to refuse.

    passages: what the generator saw (or would see), best first.
    rerank_scores: one reranker score per passage, or None on the fallback path.
    answer_text: the generator's text, or None when deciding before the model call.
    cited: validated cited chunk ids (a subset of the passages' chunk ids).
    floor: minimum top reranker score; None turns the floor off (reranking disabled).
    """
    # 1. Nothing retrieved: nothing to answer from. Checked first, because max() of an
    #    empty list raises.
    if not passages:
        return RefusalDecision(refuse=True, reason="no passages")

    # 2. Option (b): the floor. Only with real reranker scores: `None` (reranker failed) and
    #    `[]` both skip it, so the fallback path degrades to the citation check alone.
    if floor is not None and rerank_scores and max(rerank_scores) < floor:
        return RefusalDecision(refuse=True, reason="below rerank floor")

    # 3. Before generation there is no answer to check yet: let the model try.
    if answer_text is None:
        return RefusalDecision(refuse=False, reason="passed rerank floor")

    # 4. The model refused by itself. Nothing to override, and its IDK has no citations,
    #    so this must come before the citation check or it would count as "uncited".
    if is_abstention(answer_text):
        return RefusalDecision(refuse=False, reason="model abstained")

    # 5. Option (c): an answer with no valid citation is unsupported by construction.
    if not cited:
        return RefusalDecision(refuse=True, reason="no valid citations")

    return RefusalDecision(refuse=False, reason="cited")
