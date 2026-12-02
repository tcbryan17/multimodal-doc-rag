# Eval report: figures-trust-image

## Configuration

| setting | value |
|---|---|
| started (UTC) | 2026-12-01T19:14:30Z |
| git commit | 128cb2f58671071592544e9908037a0ae5326680 |
| corpus / split | faa / dev |
| generator | anthropic/claude-haiku-5.5 (reasoning off) |
| judge | openai/gpt-6-luna (fingerprint 0b2fb3f08bbe) |
| embedder | qwen/qwen3-embedding-8b |
| reranker | qwen/qwen3-reranker-8b |
| retrieval scope | all documents (the product default) |
| figure images | sent to the generator and the judge |
| refusal floor (top rerank score) | 0.1 |
| top_k / recall_k / candidates | 5 / 5 / 30 |
| limit | none |
| question types | figure |
| database | rag |
| index | documents=25, chunks=3449, mean_chunk_chars=973.5, max_chunk_chars=3424, chunks_embedded=3449, embedding_key=qwen/qwen3-embedding-8b@1024 |
| cost cap | $0.50 |
| spend | $0.0461 of $0.50 cap over 52 calls (52 reported, 0 estimated from tokens, 0 charged the flat fallback) |

Questions answered: 13 of 13 attempted (0 errors, 0 judge failures).

## Metrics (mean, 95% bootstrap CI, n = questions where defined)

| group | recall@5 | MRR@5 | nDCG@5 | citation acc. | numeric match | correctness | faithfulness | abstains (unanswerable) | false abstain (answerable) |
|---|---|---|---|---|---|---|---|---|---|
| overall | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.94 [0.83, 1.00] (n=13) | 0.83 [0.58, 1.00] (n=12) | 0.85 [0.62, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |
| faa | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.94 [0.83, 1.00] (n=13) | 0.83 [0.58, 1.00] (n=12) | 0.85 [0.62, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |
| faa / dev | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.94 [0.83, 1.00] (n=13) | 0.83 [0.58, 1.00] (n=12) | 0.85 [0.62, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |
| faa / dev / figure | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.94 [0.83, 1.00] (n=13) | 0.83 [0.58, 1.00] (n=12) | 0.85 [0.62, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |

## Cost and latency

| group | answering cost per question (mean / p50 / p95) | latency (mean / p50 / p95) |
|---|---|---|
| overall | 0.00304 / 0.00293 / 0.00380 USD | 3828 / 3278 / 7389 ms |
| faa | 0.00304 / 0.00293 / 0.00380 USD | 3828 / 3278 / 7389 ms |
| faa / dev | 0.00304 / 0.00293 / 0.00380 USD | 3828 / 3278 / 7389 ms |
| faa / dev / figure | 0.00304 / 0.00293 / 0.00380 USD | 3828 / 3278 / 7389 ms |

### Latency by stage

| stage | p50 | p95 |
|---|---|---|
| retrieve | 328 ms | 5,023 ms |
| rerank | 769 ms | 1,039 ms |
| figures | 4 ms | 9 ms |
| generate | 1,635 ms | 2,313 ms |

Reranker fallbacks (RRF order used): 0

## Release gates (ADR 0016)

> **Guidance only.** This run can't decide release: dev split, not held-out: gates bind only on the held-out run; covers faa only: the binding run needs both corpora; only figure questions: not the full question set.

| gate | group | value | n | threshold | status |
|---|---|---|---|---|---|
| recall_at_5 | faa | 1.00 | 13 | ≥ 0.80 | pass |
| citation_accuracy | faa | 0.94 | 13 | ≥ 0.90 | pass |
| faithfulness | faa | 1.00 | 13 | ≥ 0.90 | pass |
| correctness | faa | 0.85 | 13 | ≥ 0.75 | pass |
| false_abstention | faa | 0.00 | 13 | ≤ 0.10 | pass |
| abstention | pooled | - | 0 | ≥ 0.80 | not measured |
| cost_per_question | faa | $0.0030 | 13 | ≤ $0.0050 | pass |
| latency_p95 | faa | 7,389 ms | 13 | ≤ 8,000 ms | pass |

## Failures for error analysis

### Retrieval misses (no gold page in the top-k): 0


### Wrong or partly wrong answers (judge correctness < 1): 2

- **faa-dev-057** (figure): According to the FAA Pilot's Handbook's graph of the increase in stall speed and load factor with bank angle, by approximately what percent does stall speed increase at a 60° bank?
  - gold pages: phak-ch05 p.5-26
  - retrieved: phak-ch05 p.5-26, phak-ch05 p.5-36, phak-ch05 p.5-34, phak-ch09 p.9-5, phak-ch05 p.5-35
  - reference: About 40 percent (a chart reading within about five percentage points either way is correct).
  - answer: At a 60° bank, stall speed increases by approximately 20% [1].
  - judge: The reference answer is about 40%, so 20% is incorrect. However, the passage description says the graph reaches roughly 20% near a 60° bank, supporting the answer’s factual claim.
- **faa-dev-061** (figure): On the single-engine airspeed indicator shown in the FAA Pilot's Handbook, approximately what airspeed is marked by the red line (VNE)?
  - gold pages: phak-ch08 p.8-9
  - retrieved: phak-ch08 p.8-9, phak-ch09 p.9-2, phak-ch09 p.9-3, phak-ch08 p.8-9, phak-ch08 p.8-13
  - reference: About 160 knots (a dial reading within about five knots either way is correct).
  - answer: The red line (VNE) on the single-engine airspeed indicator in Figure 8-8 is at the top of the scale, near 180-190 knots [1]. It marks the never-exceed speed, beyond which structural damage could occur [2][3].
  - judge: The answer identifies the red line as near 180–190 knots, but the reference answer gives about 160 knots. Its claims are supported by the supplied passages, including the VNE meaning.

### Numbers missing from the answer: 2

- **faa-dev-057** (figure): According to the FAA Pilot's Handbook's graph of the increase in stall speed and load factor with bank angle, by approximately what percent does stall speed increase at a 60° bank?
  - gold pages: phak-ch05 p.5-26
  - retrieved: phak-ch05 p.5-26, phak-ch05 p.5-36, phak-ch05 p.5-34, phak-ch09 p.9-5, phak-ch05 p.5-35
  - reference: About 40 percent (a chart reading within about five percentage points either way is correct).
  - answer: At a 60° bank, stall speed increases by approximately 20% [1].
  - judge: The reference answer is about 40%, so 20% is incorrect. However, the passage description says the graph reaches roughly 20% near a 60° bank, supporting the answer’s factual claim.
- **faa-dev-061** (figure): On the single-engine airspeed indicator shown in the FAA Pilot's Handbook, approximately what airspeed is marked by the red line (VNE)?
  - gold pages: phak-ch08 p.8-9
  - retrieved: phak-ch08 p.8-9, phak-ch09 p.9-2, phak-ch09 p.9-3, phak-ch08 p.8-9, phak-ch08 p.8-13
  - reference: About 160 knots (a dial reading within about five knots either way is correct).
  - answer: The red line (VNE) on the single-engine airspeed indicator in Figure 8-8 is at the top of the scale, near 180-190 knots [1]. It marks the never-exceed speed, beyond which structural damage could occur [2][3].
  - judge: The answer identifies the red line as near 180–190 knots, but the reference answer gives about 160 knots. Its claims are supported by the supplied passages, including the VNE meaning.

### False abstentions (answerable, but the system said it didn't know): 0


### Unanswerable questions that got an answer: 0


### Errors (the question could not be answered): 0
