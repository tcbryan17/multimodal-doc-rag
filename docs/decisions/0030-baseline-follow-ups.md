# 0030. Dev baseline follow-ups: gold completeness, trust the image, stage timings

- **Status:** Accepted
- **Date:** 2026-12-01
- **Builds on:** 0011, 0016, 0020, 0022, 0026. No threshold in `gates.toml` changes; they froze with the baseline.

## Context
The dev baseline (`evals/reports/20261201T183141Z-baseline.md`, 118 questions, $0.32) passed every gate except two, both on the dev split, where gates are guidance only:
- **Citation accuracy:** 0.90 for 10-K (just under the 0.90 threshold) and 0.78 for FAA. 31 of the 32 low scores were answers citing the gold page *plus* other pages. A sample showed the extra pages often support the answer: the explanation continues onto the next page, which the gold set didn't list.
- **Latency p95:** 15.0 s (10-K) and 13.1 s (FAA), against 8 s. The same code had a p95 of 3.4 to 4.6 s an hour earlier. A 72-character answer took 16.7 s, and one embeddings request timed out. Reports didn't record time per stage, so the slow stage couldn't be named.

Two more findings:
- **The generator trusted a wrong figure description over the image.** `faa-dev-057` and `faa-dev-061` exist to test this (ADR 0022): their stored vision descriptions are wrong. It answered 20% instead of 40%, and 180–190 knots instead of 160.
- **One figure question was ambiguous.** `faa-dev-049` asked for "the takeoff distance table (maximum weight 2,400 lb)". The handbook has two such tables, and the answer read the one on page 11-22, not the gold Figure 12-9.

## Decisions (the owner chose each)
**A. Gold completeness.**
- **(a) The held-out review lists every page that supports the reference,** including the pages next to a page break. The rule for each page: its own text states a key fact of the reference answer. `evals/README.md` ("Reviewing a draft") now says so. The held-out set has not been run, so nothing is tuned to it.
- **(b) The dev gold set was audited against the baseline's extra citations** by the same rule, applied to the reference answer, not to the model's answer. Claude (Opus 5.5) checked each extra cited page in 31 items:
  - 19 pages were added to 18 items, each tagged `gold+=... (ADR 0030, reviewer=claude-opus-5-5)` in `notes`;
  - the rest were rejected as related but not stating the reference's facts;
  - one candidate (`faa-dev-013`, page 11-2) was dropped because PHAK chapter 11 is held out.

  These pages were added *after* seeing the system's citations. Dev citation accuracy is therefore optimistic from here on, and the held-out run is the real measure.
- **(c) Redefining the metric** (support rather than gold-page match) was rejected. It needs a superseding ADR, and it would replace a rule-based score with a judged one.

**B. Trust the image.** The generator's system prompt gains rule 7: a source followed by an image has a machine-written description that can be wrong; read values from the image, and trust the image when they disagree. A test pins the rule. Re-describing the two figures was rejected: it would hide the failure instead of fixing its cause. A figure-only dev re-run measures the effect.

**C. `faa-dev-049`'s question now names Figure 12-9.** It is a gold flaw, not a system fault. The owner verified the item (ADR 0022), and the edit is tagged in its notes.

**D. Stage timings and fallbacks in every report.**
- `ItemResult` records `stage_ms` (retrieve, rerank, figures, generate) from the pipeline trace, and `rerank_fallback`, which closes the ADR 0026 follow-up.
- Reports gain a "Latency by stage" table (p50 and p95 per stage) and a count of reranker fallbacks.
- A later latency check (about $0.27, judge off) will show whether p95 is back near 4 s.

## Consequences
- **The held-out run is the only clean measure** of citation accuracy and of latency against the gate.
- **The generator prompt changed after the baseline.** The final and injection runs use the new prompt (ADR 0017 requires the injection runs to match the final run's settings). The judge, and therefore calibration, is unaffected.
- **Old reports** have no stage timings, and their `rerank_fallback` reads false.

## Result of the figure re-run (2026-12-01)
`evals/reports/20261201T191430Z-figures-trust-image.md` (13 FAA figure questions, $0.046):
- **C worked:** `faa-dev-049` went from correctness 0 to 1 and now reads Figure 12-9 (1,075 and 1,920 ft).
- **D worked at once:** the stage table names the slow stage. Retrieval, which includes the query-embedding call, had a p50 of 328 ms and a p95 of 5,023 ms, while reranking (p95 1,039 ms) and generation (p95 2,313 ms) stayed fast. The embeddings endpoint is the latency risk, and it was also the endpoint that timed out in the baseline.
- **B was not enough.** `faa-dev-057` and `faa-dev-061` are still wrong. A diagnostic call ($0.002) separated the causes:
  - `057`: with the **image only**, the generator reads 40%, which is correct. With the description and the image it says 20%, which is wrong. **The wrong text overrides the image even with rule 7.**
  - `061`: with the image only it reads 200 kt and says the numbers are partly obscured. With both it says 180 kt. The answer is about 160 kt. **The model can't read this dial either way**: a vision limit, possibly the resolution of the rendered figure.
- Rule 7 is kept: it changed no other answer, and it states the intended behaviour. It does not fix a description the model trusts more than the image. The owner chooses the next step (a new ADR).
