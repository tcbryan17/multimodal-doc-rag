# Eval report: figures-caption-only

## Configuration

| setting | value |
|---|---|
| started (UTC) | 2026-12-01T19:27:06Z |
| git commit | 0af167b7e93cd2530c7a6398c5f097c3f7bcbf82 |
| corpus / split | faa / dev |
| generator | anthropic/claude-haiku-5.5 (reasoning off) |
| judge | openai/gpt-6-luna (fingerprint 0b2fb3f08bbe) |
| embedder | qwen/qwen3-embedding-8b |
| reranker | qwen/qwen3-reranker-8b |
| retrieval scope | all documents (the product default) |
| figure images | sent to the generator and the judge |
| text with figure images | caption |
| refusal floor (top rerank score) | 0.1 |
| top_k / recall_k / candidates | 5 / 5 / 30 |
| limit | none |
| question types | figure |
| database | rag |
| index | documents=25, chunks=3449, mean_chunk_chars=973.5, max_chunk_chars=3424, chunks_embedded=3449, embedding_key=qwen/qwen3-embedding-8b@1024 |
| cost cap | $0.50 |
| spend | $0.0459 of $0.50 cap over 52 calls (52 reported, 0 estimated from tokens, 0 charged the flat fallback) |

Questions answered: 13 of 13 attempted (0 errors, 0 judge failures).

## Metrics (mean, 95% bootstrap CI, n = questions where defined)

| group | recall@5 | MRR@5 | nDCG@5 | citation acc. | numeric match | correctness | faithfulness | abstains (unanswerable) | false abstain (answerable) |
|---|---|---|---|---|---|---|---|---|---|
| overall | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.79 [0.65, 0.92] (n=13) | 0.75 [0.50, 1.00] (n=12) | 0.73 [0.50, 0.92] (n=13) | 0.77 [0.54, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |
| faa | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.79 [0.65, 0.92] (n=13) | 0.75 [0.50, 1.00] (n=12) | 0.73 [0.50, 0.92] (n=13) | 0.77 [0.54, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |
| faa / dev | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.79 [0.65, 0.92] (n=13) | 0.75 [0.50, 1.00] (n=12) | 0.73 [0.50, 0.92] (n=13) | 0.77 [0.54, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |
| faa / dev / figure | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 1.00 [1.00, 1.00] (n=13) | 0.79 [0.65, 0.92] (n=13) | 0.75 [0.50, 1.00] (n=12) | 0.73 [0.50, 0.92] (n=13) | 0.77 [0.54, 1.00] (n=13) | - | 0.00 [0.00, 0.00] (n=13) |

## Cost and latency

| group | answering cost per question (mean / p50 / p95) | latency (mean / p50 / p95) |
|---|---|---|
| overall | 0.00290 / 0.00281 / 0.00353 USD | 5132 / 5448 / 6649 ms |
| faa | 0.00290 / 0.00281 / 0.00353 USD | 5132 / 5448 / 6649 ms |
| faa / dev | 0.00290 / 0.00281 / 0.00353 USD | 5132 / 5448 / 6649 ms |
| faa / dev / figure | 0.00290 / 0.00281 / 0.00353 USD | 5132 / 5448 / 6649 ms |

### Latency by stage

| stage | p50 | p95 |
|---|---|---|
| retrieve | 2,914 ms | 4,018 ms |
| rerank | 710 ms | 954 ms |
| figures | 4 ms | 6 ms |
| generate | 1,821 ms | 2,655 ms |

Reranker fallbacks (RRF order used): 0

## Release gates (ADR 0016)

> **Guidance only.** This run can't decide release: dev split, not held-out: gates bind only on the held-out run; covers faa only: the binding run needs both corpora; only figure questions: not the full question set.

| gate | group | value | n | threshold | status |
|---|---|---|---|---|---|
| recall_at_5 | faa | 1.00 | 13 | ≥ 0.80 | pass |
| citation_accuracy | faa | 0.79 | 13 | ≥ 0.90 | FAIL |
| faithfulness | faa | 0.77 | 13 | ≥ 0.90 | FAIL |
| correctness | faa | 0.73 | 13 | ≥ 0.75 | FAIL |
| false_abstention | faa | 0.00 | 13 | ≤ 0.10 | pass |
| abstention | pooled | - | 0 | ≥ 0.80 | not measured |
| cost_per_question | faa | $0.0029 | 13 | ≤ $0.0050 | pass |
| latency_p95 | faa | 6,649 ms | 13 | ≤ 8,000 ms | pass |

## Failures for error analysis

### Retrieval misses (no gold page in the top-k): 0


### Wrong or partly wrong answers (judge correctness < 1): 5

- **faa-dev-051** (figure): According to the loading schedule placard in the FAA Pilot's Handbook, what are the forward and aft CG limits for an airplane weight of 2,525 lb?
  - gold pages: phak-ch10 p.10-9
  - retrieved: phak-ch10 p.10-9, phak-ch10 p.10-6, phak-ch10 p.10-8, phak-ch10 p.10-7, phak-ch10 p.10-11
  - reference: Forward CG limit 77.5 inches; aft CG limit 85.7 inches.
  - answer: According to the loading schedule placard's "Moment Limits vs Weight" table, for a weight of 2,525 lb (or 2,475 lb or less, depending on the row), the forward CG limit is 77.5 inches and the aft CG limit is 85.7 inches [1].
  - judge: The requested limits for 2,525 lb are correctly given as 77.5 and 85.7 inches. However, the parenthetical muddies this by suggesting the 2,475-lb-or-less row is an alternative for the same limits; that row has a different forward limit, 77…
- **faa-dev-052** (figure): Using the FAA Pilot's Handbook's cold-temperature altimeter table, with a reported temperature of -20 °C and the aircraft 2,000 feet above the airport, by how many feet might the aircraft be lower than the altimeter indicates?
  - gold pages: phak-ch08 p.8-5
  - retrieved: phak-ch08 p.8-5, phak-ch11 p.11-4, phak-ch08 p.8-4-8-5, phak-ch08 p.8-4, phak-ch11 p.11-21
  - reference: About 280 feet.
  - answer: The aircraft might be as much as **60 feet** lower than the altimeter indicates [1]. Reasoning: In Source 1's table, the row for a reported temperature of –20 °C, at the 2,000-foot height-above-airport column, reads 60 [1]. Source 3 confir…
  - judge: The table gives about 280 feet for −20 °C at 2,000 feet above the airport, not 60 feet. The answer’s stated table value is also unsupported by the passage.
- **faa-dev-057** (figure): According to the FAA Pilot's Handbook's graph of the increase in stall speed and load factor with bank angle, by approximately what percent does stall speed increase at a 60° bank?
  - gold pages: phak-ch05 p.5-26
  - retrieved: phak-ch05 p.5-26, phak-ch05 p.5-36, phak-ch05 p.5-34, phak-ch09 p.9-5, phak-ch05 p.5-35
  - reference: About 40 percent (a chart reading within about five percentage points either way is correct).
  - answer: Based on Source 1's graph (Figure 5-39), the stall speed increase curve at a 60° bank angle is at approximately 20 percent. This is consistent with Source 2, which states that stall speed is increased by approximately one-half at a bank of…
  - judge: The answer gives about 20%, contradicting the reference answer of about 40%; the requested numeric result is wrong. Its claims are supported by the passage’s textual description, though the figure itself appears to show a higher value.
- **faa-dev-058** (figure): According to the FAA Pilot's Handbook's graph of lift and drag coefficients versus angle of attack, at approximately what angle of attack does the maximum lift-to-drag ratio occur, and what is that ratio?
  - gold pages: phak-ch05 p.5-4, phak-ch05 p.5-5
  - retrieved: phak-ch05 p.5-5, phak-ch05 p.5-4, phak-ch05 p.5-5, phak-ch05 p.5-28, phak-ch05 p.5-3
  - reference: At about 6° angle of attack, where the lift-to-drag ratio peaks at about 12.5 (a chart reading between twelve and thirteen is correct).
  - answer: The maximum lift-to-drag ratio (L/DMAX) occurs at approximately 6° angle of attack [1][2]. On the lift/drag scale (right axis), the L/D peak reads about 12.5 [2], which matches the coefficient of drag value of roughly 0.125 on the left axi…
  - judge: It gives the requested peak angle and L/D ratio correctly. However, it incorrectly adds that the coefficient of drag at that angle is about 0.125; the graph’s drag curve is much lower there, so that extra claim is unsupported.
- **faa-dev-061** (figure): On the single-engine airspeed indicator shown in the FAA Pilot's Handbook, approximately what airspeed is marked by the red line (VNE)?
  - gold pages: phak-ch08 p.8-9
  - retrieved: phak-ch08 p.8-9, phak-ch09 p.9-2, phak-ch09 p.9-3, phak-ch08 p.8-13, phak-ch08 p.8-9
  - reference: About 160 knots (a dial reading within about five knots either way is correct).
  - answer: The red line (VNE) on the single-engine airspeed indicator in Figure 8-8 is marked at approximately 170 knots, just below the 180 mark on the yellow arc. The sources do not state a numeric value for VNE, so this reading comes from the figu…
  - judge: The answer identifies VNE but gives approximately 170 knots, outside the reference’s accepted range of about 155–165 knots. Its claims about the figures are not fully supported by the passages, including the assertion that the figures shou…

### Numbers missing from the answer: 3

- **faa-dev-052** (figure): Using the FAA Pilot's Handbook's cold-temperature altimeter table, with a reported temperature of -20 °C and the aircraft 2,000 feet above the airport, by how many feet might the aircraft be lower than the altimeter indicates?
  - gold pages: phak-ch08 p.8-5
  - retrieved: phak-ch08 p.8-5, phak-ch11 p.11-4, phak-ch08 p.8-4-8-5, phak-ch08 p.8-4, phak-ch11 p.11-21
  - reference: About 280 feet.
  - answer: The aircraft might be as much as **60 feet** lower than the altimeter indicates [1]. Reasoning: In Source 1's table, the row for a reported temperature of –20 °C, at the 2,000-foot height-above-airport column, reads 60 [1]. Source 3 confir…
  - judge: The table gives about 280 feet for −20 °C at 2,000 feet above the airport, not 60 feet. The answer’s stated table value is also unsupported by the passage.
- **faa-dev-057** (figure): According to the FAA Pilot's Handbook's graph of the increase in stall speed and load factor with bank angle, by approximately what percent does stall speed increase at a 60° bank?
  - gold pages: phak-ch05 p.5-26
  - retrieved: phak-ch05 p.5-26, phak-ch05 p.5-36, phak-ch05 p.5-34, phak-ch09 p.9-5, phak-ch05 p.5-35
  - reference: About 40 percent (a chart reading within about five percentage points either way is correct).
  - answer: Based on Source 1's graph (Figure 5-39), the stall speed increase curve at a 60° bank angle is at approximately 20 percent. This is consistent with Source 2, which states that stall speed is increased by approximately one-half at a bank of…
  - judge: The answer gives about 20%, contradicting the reference answer of about 40%; the requested numeric result is wrong. Its claims are supported by the passage’s textual description, though the figure itself appears to show a higher value.
- **faa-dev-061** (figure): On the single-engine airspeed indicator shown in the FAA Pilot's Handbook, approximately what airspeed is marked by the red line (VNE)?
  - gold pages: phak-ch08 p.8-9
  - retrieved: phak-ch08 p.8-9, phak-ch09 p.9-2, phak-ch09 p.9-3, phak-ch08 p.8-13, phak-ch08 p.8-9
  - reference: About 160 knots (a dial reading within about five knots either way is correct).
  - answer: The red line (VNE) on the single-engine airspeed indicator in Figure 8-8 is marked at approximately 170 knots, just below the 180 mark on the yellow arc. The sources do not state a numeric value for VNE, so this reading comes from the figu…
  - judge: The answer identifies VNE but gives approximately 170 knots, outside the reference’s accepted range of about 155–165 knots. Its claims about the figures are not fully supported by the passages, including the assertion that the figures shou…

### False abstentions (answerable, but the system said it didn't know): 0


### Unanswerable questions that got an answer: 0


### Errors (the question could not be answered): 0
