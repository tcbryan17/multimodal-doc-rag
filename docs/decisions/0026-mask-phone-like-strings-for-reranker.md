# 0026. Mask phone-number-like strings in the reranker's input

- **Status:** Accepted
- **Date:** 2026-12-01
- **Builds on:** 0009 (models and the reranker fallback). It does not supersede 0009.

## Context
The refusal tuning runs (ADR 0025) showed four answerable FAA dev questions (`faa-dev-001`, `003`, `005`, `053`) whose passages carried RRF scores (exactly 1/61, 1/62, ...) in both runs, so the reranker had failed on them. Re-sending one request directly gave:

> `OpenRouter /rerank failed (403): Request blocked by content filter: [PHONE]`

A content filter on the reranker's route now rejects a whole request if any text in it looks like a phone number. The same questions were reranked normally in the 2026-11-14 smoke run, so the filter is new. In the corpus, 13 of 3,449 chunks contain such strings:
- NOTAM date-time groups on PHAK pages 1-12 and 1-13, such as `0707300100` (YYMMDDHHMM, ten digits);
- FAA contact numbers (chapters 7, 14 and 16);
- the company phone number on each 10-K cover page.

One such passage among a question's 30 candidates blocks the call. The pipeline then falls back to RRF order (ADR 0009), which is correct behaviour but silent: about 3% of dev questions were ranked without the reranker, and reports don't record it.

## Options considered
- **(a) Mask phone-like strings in the text sent to the reranker (chosen).** One function before one call. Indexes don't change, so results map back unchanged. The generator still sees the original text.
- **(b) Drop the flagged passages from the rerank request and append them after the reranked ones.** Keeps their text intact, but a relevant passage that happens to contain a phone number could never rank first.
- **(c) Another reranker provider.** ADR 0009 found qwen3-reranker-8b to be the only zero-data-retention reranker, on one provider. Changing it reopens that decision.
- **(d) Accept the fallback and record it.** No code, but the baseline would measure a system that silently loses its reranker on some questions.

## Decision
`models/redact.py::mask_phone_like` replaces two shapes with `[number]`:
1. a formatted North American number, such as `(408) 996-1010`, `800-468-8185`, `425.882.8080` or `+1 425 882 8080`;
2. a bare run of 10 or more digits, such as NOTAM date-time groups and long reference numbers.

`OpenRouterReranker.rerank` masks the query and every document before sending them. Nothing else is masked: the generator, the stored chunks and the citations keep the original text, so an answer can still quote a NOTAM time.

The pattern is deliberately narrow. Years, amounts with commas, page references like `3-13`, seven-digit local numbers and nine-digit numbers are left alone (`tests/test_redact.py`), because a reranker can use them.

## Verification
- **Live, 2026-12-01:** the four failing questions were re-sent through the masked adapter, and each was reranked (rank-1 scores 0.996 to 1.0). For `faa-dev-001` the scores match its 2026-11-14 smoke run. Cost: $0.0095.
- **Tests:** `tests/test_redact.py` covers each shape and the numbers left alone. `tests/test_model_adapters.py` checks that only masked text is sent and that indexes still map back.

## Consequences
- **The filter's exact rule is unknown.** The pattern covers every string that triggered it in this corpus. A new document with another shape could trigger it again. The symptom is the same: RRF-signature scores in a report.
- **Reports still don't record a reranker fallback.** Recording it for each question would make the next such failure visible without reading scores.
- **Masked digits carry no relevance signal.** A question that hinges on a specific NOTAM time is ranked on the words around it. The generator still sees the full text.
- **Runs before this change** (the two refusal tuning runs) include the four fallbacks. The dev baseline comes after this change.
