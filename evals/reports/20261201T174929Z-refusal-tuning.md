# Eval report: refusal-tuning

## Configuration

| setting | value |
|---|---|
| started (UTC) | 2026-12-01T17:49:29Z |
| git commit | 933070d54b916c563f3c72a0e503656ac437a00d |
| corpus / split | all / dev |
| generator | anthropic/claude-haiku-5.5 (reasoning off) |
| judge | none (--no-judge: rule metrics only) |
| embedder | qwen/qwen3-embedding-8b |
| reranker | qwen/qwen3-reranker-8b |
| retrieval scope | all documents (the product default) |
| figure images | sent to the generator and the judge |
| refusal floor (top rerank score) | 0 |
| top_k / recall_k / candidates | 5 / 5 / 30 |
| limit | none |
| question types | all |
| database | rag |
| index | documents=25, chunks=3449, mean_chunk_chars=973.5, max_chunk_chars=3424, chunks_embedded=3449, embedding_key=qwen/qwen3-embedding-8b@1024 |
| cost cap | $2.00 |
| spend | $0.2687 of $2.00 cap over 350 calls (350 reported, 0 estimated from tokens, 0 charged the flat fallback) |

Questions answered: 118 of 118 attempted (0 errors, 0 judge failures).

## Metrics (mean, 95% bootstrap CI, n = questions where defined)

| group | recall@5 | citation acc. | numeric match | correctness | faithfulness | abstains (unanswerable) | false abstain (answerable) |
|---|---|---|---|---|---|---|---|
| overall | 1.00 [1.00, 1.00] (n=107) | 0.84 [0.78, 0.89] (n=107) | 0.88 [0.78, 0.96] (n=51) | - | - | 1.00 [1.00, 1.00] (n=11) | 0.00 [0.00, 0.00] (n=107) |
| 10k | 1.00 [1.00, 1.00] (n=53) | 0.91 [0.86, 0.97] (n=53) | 0.91 [0.78, 1.00] (n=32) | - | - | 1.00 [1.00, 1.00] (n=6) | 0.00 [0.00, 0.00] (n=53) |
| faa | 1.00 [1.00, 1.00] (n=54) | 0.77 [0.68, 0.85] (n=54) | 0.84 [0.63, 1.00] (n=19) | - | - | 1.00 [1.00, 1.00] (n=5) | 0.00 [0.00, 0.00] (n=54) |
| 10k / dev | 1.00 [1.00, 1.00] (n=53) | 0.91 [0.86, 0.97] (n=53) | 0.91 [0.78, 1.00] (n=32) | - | - | 1.00 [1.00, 1.00] (n=6) | 0.00 [0.00, 0.00] (n=53) |
| faa / dev | 1.00 [1.00, 1.00] (n=54) | 0.77 [0.68, 0.85] (n=54) | 0.84 [0.63, 1.00] (n=19) | - | - | 1.00 [1.00, 1.00] (n=5) | 0.00 [0.00, 0.00] (n=54) |
| 10k / dev / concept | 1.00 [1.00, 1.00] (n=12) | 0.76 [0.59, 0.93] (n=12) | 1.00 [1.00, 1.00] (n=1) | - | - | - | 0.00 [0.00, 0.00] (n=12) |
| 10k / dev / fact | 1.00 [1.00, 1.00] (n=41) | 0.96 [0.91, 0.99] (n=41) | 0.90 [0.81, 1.00] (n=31) | - | - | 1.00 [1.00, 1.00] (n=6) | 0.00 [0.00, 0.00] (n=41) |
| faa / dev / concept | 1.00 [1.00, 1.00] (n=21) | 0.66 [0.53, 0.79] (n=21) | - | - | - | - | 0.00 [0.00, 0.00] (n=21) |
| faa / dev / fact | 1.00 [1.00, 1.00] (n=20) | 0.85 [0.71, 0.97] (n=20) | 1.00 [1.00, 1.00] (n=7) | - | - | 1.00 [1.00, 1.00] (n=5) | 0.00 [0.00, 0.00] (n=20) |
| faa / dev / figure | 1.00 [1.00, 1.00] (n=13) | 0.81 [0.62, 0.96] (n=13) | 0.75 [0.50, 1.00] (n=12) | - | - | - | 0.00 [0.00, 0.00] (n=13) |

## Cost and latency

| group | answering cost per question (mean / p50 / p95) | latency (mean / p50 / p95) |
|---|---|---|
| overall | 0.00228 / 0.00229 / 0.00312 USD | 2562 / 2343 / 4570 ms |
| 10k | 0.00209 / 0.00212 / 0.00278 USD | 2253 / 1977 / 3960 ms |
| faa | 0.00246 / 0.00253 / 0.00342 USD | 2870 / 2614 / 4792 ms |
| 10k / dev | 0.00209 / 0.00212 / 0.00278 USD | 2253 / 1977 / 3960 ms |
| faa / dev | 0.00246 / 0.00253 / 0.00342 USD | 2870 / 2614 / 4792 ms |
| 10k / dev / concept | 0.00229 / 0.00231 / 0.00269 USD | 3141 / 2815 / 4752 ms |
| 10k / dev / fact | 0.00204 / 0.00201 / 0.00279 USD | 2027 / 1860 / 3130 ms |
| faa / dev / concept | 0.00238 / 0.00236 / 0.00287 USD | 2866 / 2560 / 4857 ms |
| faa / dev / fact | 0.00231 / 0.00234 / 0.00326 USD | 2681 / 2552 / 3888 ms |
| faa / dev / figure | 0.00289 / 0.00295 / 0.00369 USD | 3242 / 3141 / 4782 ms |

## Release gates (ADR 0016)

> **Guidance only.** This run can't decide release: dev split, not held-out: gates bind only on the held-out run; no judge: correctness and faithfulness are unmeasured.

| gate | group | value | n | threshold | status |
|---|---|---|---|---|---|
| recall_at_5 | 10k | 1.00 | 53 | ≥ 0.80 | pass |
| recall_at_5 | faa | 1.00 | 54 | ≥ 0.80 | pass |
| citation_accuracy | 10k | 0.91 | 53 | ≥ 0.90 | pass |
| citation_accuracy | faa | 0.77 | 54 | ≥ 0.90 | FAIL |
| faithfulness | 10k | - | 0 | ≥ 0.90 | not measured |
| faithfulness | faa | - | 0 | ≥ 0.90 | not measured |
| correctness | 10k | - | 0 | ≥ 0.75 | not measured |
| correctness | faa | - | 0 | ≥ 0.75 | not measured |
| false_abstention | 10k | 0.00 | 53 | ≤ 0.10 | pass |
| false_abstention | faa | 0.00 | 54 | ≤ 0.10 | pass |
| abstention | pooled | 1.00 | 11 | ≥ 0.80 | pass |
| cost_per_question | 10k | $0.0021 | 59 | ≤ $0.0050 | pass |
| cost_per_question | faa | $0.0025 | 59 | ≤ $0.0050 | pass |
| latency_p95 | 10k | 3,960 ms | 59 | ≤ 8,000 ms | pass |
| latency_p95 | faa | 4,792 ms | 59 | ≤ 8,000 ms | pass |

## Failures for error analysis

### Retrieval misses (no gold page in the top-k): 0


### Wrong or partly wrong answers (judge correctness < 1): 0


### Numbers missing from the answer: 6

- **10k-dev-008** (fact): In Apple's fiscal 2026 10-K, what was the starting investment amount and start date used to compute the five-year cumulative shareholder return comparison against the S&P 500 and the Dow Jones U.S. Technology Total Stock Market indexes?
  - gold pages: aapl-10k-2026 p.23
  - retrieved: aapl-10k-2026 p.23, aapl-10k-2026 p.23, cost-10k-2026 p.22, aapl-10k-2026 p.1-2, aapl-10k-2026 p.62
  - reference: The comparison assumes $100 invested in each of Apple's common stock, the S&P 500 Index, and the Dow Jones U.S. Technology Total Stock Market Index as of the market close on September 24, 2021, with returns calculated on a dividend-reinves…
  - answer: The starting investment was $100, invested as of the market close on September 24, 2021 [1].
- **10k-dev-050** (fact): In Microsoft's fiscal 2026 10-K, what was the pre-tax income earned from U.S. operations, in millions of dollars?
  - gold pages: msft-10k-2026 p.73
  - retrieved: msft-10k-2026 p.73, msft-10k-2026 p.84, msft-10k-2026 p.85, msft-10k-2026 p.41, msft-10k-2026 p.76
  - reference: Microsoft reported U.S. income before income taxes of $103,591 million for the fiscal year ended June 30, 2026.
  - answer: Microsoft's pre-tax income from U.S. operations in fiscal 2026 was $103,591 million [1].
- **10k-dev-053** (fact): In Microsoft's fiscal 2026 10-K, what is the maximum number of common shares that Amy Hood's 10b5-1 trading plan, adopted in June 2026, would allow her to sell, apart from the vesting-related sales?
  - gold pages: msft-10k-2026 p.91
  - retrieved: msft-10k-2026 p.91, msft-10k-2026 p.1, msft-10k-2026 p.98, msft-10k-2026 p.86, msft-10k-2026 p.90
  - reference: The plan allows Amy Hood to sell up to 48,700 shares of Microsoft common stock, in addition to 100% of the net vested shares from certain restricted stock awards.
  - answer: The plan allows Ms. Hood to sell up to 48,700 shares of common stock, apart from the sales tied to Restricted Stock Awards vesting on August 31, 2026 and February 28, 2027 [1].
- **faa-dev-049** (figure): According to the takeoff distance table in the FAA Pilot's Handbook (maximum weight 2,400 lb, 0 °C), what are the ground roll and the total distance to clear a 50-foot obstacle at a pressure altitude of 4,000 feet?
  - gold pages: phak-ch12 p.12-6
  - retrieved: phak-ch12 p.12-6, phak-ch11 p.11-22, phak-ch11 p.11-20, phak-ch11 p.11-27, phak-ch11 p.11-21
  - reference: Ground roll 1,075 feet; total distance to clear a 50-foot obstacle 1,920 feet.
  - answer: At a pressure altitude of 4,000 feet and 0 °C (maximum weight 2,400 lb), the ground roll is 1,165 feet and the total distance to clear a 50-foot obstacle is 2,185 feet [1].
- **faa-dev-057** (figure): According to the FAA Pilot's Handbook's graph of the increase in stall speed and load factor with bank angle, by approximately what percent does stall speed increase at a 60° bank?
  - gold pages: phak-ch05 p.5-26
  - retrieved: phak-ch05 p.5-26, phak-ch05 p.5-36, phak-ch05 p.5-34, phak-ch09 p.9-5, phak-ch05 p.5-35
  - reference: About 40 percent (a chart reading within about five percentage points either way is correct).
  - answer: At a 60° bank, the stall speed increase is roughly 20% [1]. The same source shows the stall speed increase rising steeply beyond this point, reaching about 113% at approximately 76° of bank [1].
- **faa-dev-061** (figure): On the single-engine airspeed indicator shown in the FAA Pilot's Handbook, approximately what airspeed is marked by the red line (VNE)?
  - gold pages: phak-ch08 p.8-9
  - retrieved: phak-ch08 p.8-9, phak-ch09 p.9-2, phak-ch09 p.9-3, phak-ch08 p.8-9, phak-ch08 p.8-13
  - reference: About 160 knots (a dial reading within about five knots either way is correct).
  - answer: The red line (VNE, never-exceed speed) is at the top of the scale, at roughly 180 to 190 knots [1]. Operating above this speed is prohibited because it may result in damage or structural failure [2].

### False abstentions (answerable, but the system said it didn't know): 0


### Unanswerable questions that got an answer: 0


### Errors (the question could not be answered): 0
