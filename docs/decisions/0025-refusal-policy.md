# 0025. Refusal policy: a reranker-score floor before generation and a citation check after

- **Status:** Accepted
- **Date:** 2026-12-01
- **Amends:** 0024, for this one stub only: the owner chose the option and Claude wrote the code (see "Who wrote it").

## Context
Until now the only thing that made the system say "I don't know" (`IDK`) was rule 3 of the system prompt. The pipeline refused by itself only when retrieval returned nothing. A model that answers from its training data (Haiku has seen Apple's and Microsoft's financials) or that is argued out of refusing by injected text had nothing in code to stop it.

Two pre-registered gates measure refusal and pull against each other: `abstention` (≥ 0.80 of unanswerable questions declined, pooled) and `false_abstention` (≤ 0.10 of answerable questions declined, per corpus). Both freeze at the dev baseline (ADR 0016), so the policy has to be settled before it.

## Options considered
- **(a) Prompt only (the status quo).** No code and no tuning. Rejected: refusal is only as good as the model's self-assessment, and nothing catches an uncited answer from memory.
- **(b) A reranker-score floor before generation.** If the best reranker score is below a threshold, skip the model and return `IDK`. Catches retrieval that found nothing relevant, and saves the generation cost. On its own it needs a tuned threshold and misses on-topic unanswerable questions (their passages score high but don't hold the answer).
- **(c) A citation check after generation.** A non-`IDK` answer with no valid citation becomes `IDK`. No threshold, and it works on the reranker fallback path. On its own the generation is always paid for, and it misses an answer that cites a passage which doesn't support it.
- **(d) Both (chosen).** The cheap early exit from (b) plus the safety net from (c).
- **Rejected beyond these:** an LLM call that checks each claim against its cited passage (a second model call per answer, as guide 9 records), and CRAG-style web search on low scores (the system answers only from its corpus).

## Decision
`refusal.decide_refusal` is called twice by `RagPipeline.run`:

1. **Before generation** (`answer_text=None`): refuse with reason `no passages` when retrieval returned nothing, or `below rerank floor` when the best reranker score is under `RERANK_FLOOR`. The model is not called. The passages are kept in `PipelineRun`, so the eval still scores retrieval.
2. **After generation:** an answer that `is_abstention` recognises as `IDK` passes unchanged (`model abstained`). A non-`IDK` answer with no valid citation becomes `IDK` (`no valid citations`). `generated_text` is then `None`, so the eval judge grades the `IDK` the reader saw.

The rules that keep it correct:
- **The floor applies only to real reranker scores.** On the reranker fallback path (ADR 0009) the passages carry RRF scores (around 0.03), which would fail any reranker floor. `_rerank` returns `None` scores there, and the floor is skipped. With `--no-rerank` the eval passes `floor=None`.
- **"Is this IDK?" has one definition.** The refusal check imports `evals.metrics.is_abstention`, the function the abstention metric uses, so the product and the eval can't disagree.
- **Reasons are short fixed strings,** so they are safe in the trace and in logs (never the question text, ADR 0021).

## The floor value is provisional
`RERANK_FLOOR = 0.10`, chosen without data. Answerable smoke questions scored 0.996 to 1.0 at rank 1, so 0.10 should only catch retrieval that found nothing relevant. The smoke runs had no unanswerable questions, so they say nothing about where those score.

**Before the dev baseline**, confirm or change it on dev only (never held-out, ADR 0011):

```bash
uv run python scripts/run_eval.py --no-judge --refusal-floor 0 --label refusal-tuning
```

`--refusal-floor 0` turns the floor off, so every question reaches the model. The report records each passage's score and whether the answer was `IDK`, so the effect of any floor can be worked out from it without another run. Choose the value that keeps `false_abstention` well under 0.10 while catching what it can of the 11 unanswerable dev questions, and record it in this ADR's successor if it changes. After the baseline the value is frozen with the gates; changing it needs a superseding ADR.

The baseline and final runs use the default floor. A run with `--refusal-floor` set to anything else is a comparison. The report's configuration table records the floor used.

## Who wrote it
ADR 0024 says the owner writes the concept code. For this stub the owner studied the options and trade-offs, chose (d), and then asked Claude to write the code. Claude wrote `refusal.py`, the two call sites in `pipeline.py`, the eval flag and the tests. The other two stubs (`rank_metrics.py`, `agreement_stats.py`) stay the owner's.

## Consequences
- **Uncited answers from memory are now refused.** An answer that cites a passage which doesn't support it is still not caught. The judge's faithfulness score is what measures that.
- **The generation is still paid for** when the after-check refuses.
- **A new reranker model needs a new floor.** Reranker scores are not comparable across models.
- **Error analysis:** when the after-check refuses, the discarded model text is not kept in the report. Add a field to `PipelineRun` if the baseline shows many such refusals and their text is needed.
- **The API contract is unchanged.** A refusal returns the usual `IDK` answer with no citations. The trace's `generate` step names the reason.
