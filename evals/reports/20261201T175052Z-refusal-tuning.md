# Eval report: refusal-tuning

## Configuration

| setting | value |
|---|---|
| started (UTC) | 2026-12-01T17:50:52Z |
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
| cost cap | $1.00 |
| spend | $0.2686 of $1.00 cap over 350 calls (350 reported, 0 estimated from tokens, 0 charged the flat fallback) |

Questions answered: 118 of 118 attempted (0 errors, 0 judge failures).

## Metrics (mean, 95% bootstrap CI, n = questions where defined)

| group | recall@5 | citation acc. | numeric match | correctness | faithfulness | abstains (unanswerable) | false abstain (answerable) |
|---|---|---|---|---|---|---|---|
| overall | 1.00 [1.00, 1.00] (n=107) | 0.84 [0.79, 0.89] (n=107) | 0.84 [0.75, 0.92] (n=51) | - | - | 1.00 [1.00, 1.00] (n=11) | 0.00 [0.00, 0.00] (n=107) |
| 10k | 1.00 [1.00, 1.00] (n=53) | 0.89 [0.83, 0.95] (n=53) | 0.81 [0.69, 0.94] (n=32) | - | - | 1.00 [1.00, 1.00] (n=6) | 0.00 [0.00, 0.00] (n=53) |
| faa | 1.00 [1.00, 1.00] (n=54) | 0.79 [0.71, 0.86] (n=54) | 0.89 [0.74, 1.00] (n=19) | - | - | 1.00 [1.00, 1.00] (n=5) | 0.00 [0.00, 0.00] (n=54) |
| 10k / dev | 1.00 [1.00, 1.00] (n=53) | 0.89 [0.83, 0.95] (n=53) | 0.81 [0.69, 0.94] (n=32) | - | - | 1.00 [1.00, 1.00] (n=6) | 0.00 [0.00, 0.00] (n=53) |
| faa / dev | 1.00 [1.00, 1.00] (n=54) | 0.79 [0.71, 0.86] (n=54) | 0.89 [0.74, 1.00] (n=19) | - | - | 1.00 [1.00, 1.00] (n=5) | 0.00 [0.00, 0.00] (n=54) |
| 10k / dev / concept | 1.00 [1.00, 1.00] (n=12) | 0.72 [0.54, 0.89] (n=12) | 1.00 [1.00, 1.00] (n=1) | - | - | - | 0.00 [0.00, 0.00] (n=12) |
| 10k / dev / fact | 1.00 [1.00, 1.00] (n=41) | 0.94 [0.89, 0.99] (n=41) | 0.81 [0.68, 0.94] (n=31) | - | - | 1.00 [1.00, 1.00] (n=6) | 0.00 [0.00, 0.00] (n=41) |
| faa / dev / concept | 1.00 [1.00, 1.00] (n=21) | 0.68 [0.56, 0.80] (n=21) | - | - | - | - | 0.00 [0.00, 0.00] (n=21) |
| faa / dev / fact | 1.00 [1.00, 1.00] (n=20) | 0.89 [0.76, 1.00] (n=20) | 1.00 [1.00, 1.00] (n=7) | - | - | 1.00 [1.00, 1.00] (n=5) | 0.00 [0.00, 0.00] (n=20) |
| faa / dev / figure | 1.00 [1.00, 1.00] (n=13) | 0.81 [0.65, 0.92] (n=13) | 0.83 [0.58, 1.00] (n=12) | - | - | - | 0.00 [0.00, 0.00] (n=13) |

## Cost and latency

| group | answering cost per question (mean / p50 / p95) | latency (mean / p50 / p95) |
|---|---|---|
| overall | 0.00228 / 0.00227 / 0.00313 USD | 2289 / 2151 / 3413 ms |
| 10k | 0.00209 / 0.00207 / 0.00278 USD | 2120 / 1788 / 3403 ms |
| faa | 0.00246 / 0.00247 / 0.00334 USD | 2457 / 2350 / 3463 ms |
| 10k / dev | 0.00209 / 0.00207 / 0.00278 USD | 2120 / 1788 / 3403 ms |
| faa / dev | 0.00246 / 0.00247 / 0.00334 USD | 2457 / 2350 / 3463 ms |
| 10k / dev / concept | 0.00230 / 0.00227 / 0.00269 USD | 2575 / 2762 / 3473 ms |
| 10k / dev / fact | 0.00203 / 0.00204 / 0.00279 USD | 2004 / 1714 / 3278 ms |
| faa / dev / concept | 0.00238 / 0.00238 / 0.00293 USD | 2403 / 2355 / 2877 ms |
| faa / dev / fact | 0.00232 / 0.00234 / 0.00326 USD | 2457 / 2155 / 4727 ms |
| faa / dev / figure | 0.00286 / 0.00288 / 0.00368 USD | 2546 / 2627 / 3380 ms |

## Release gates (ADR 0016)

> **Guidance only.** This run can't decide release: dev split, not held-out: gates bind only on the held-out run; no judge: correctness and faithfulness are unmeasured.

| gate | group | value | n | threshold | status |
|---|---|---|---|---|---|
| recall_at_5 | 10k | 1.00 | 53 | ≥ 0.80 | pass |
| recall_at_5 | faa | 1.00 | 54 | ≥ 0.80 | pass |
| citation_accuracy | 10k | 0.89 | 53 | ≥ 0.90 | FAIL |
| citation_accuracy | faa | 0.79 | 54 | ≥ 0.90 | FAIL |
| faithfulness | 10k | - | 0 | ≥ 0.90 | not measured |
| faithfulness | faa | - | 0 | ≥ 0.90 | not measured |
| correctness | 10k | - | 0 | ≥ 0.75 | not measured |
| correctness | faa | - | 0 | ≥ 0.75 | not measured |
| false_abstention | 10k | 0.00 | 53 | ≤ 0.10 | pass |
| false_abstention | faa | 0.00 | 54 | ≤ 0.10 | pass |
| abstention | pooled | 1.00 | 11 | ≥ 0.80 | pass |
| cost_per_question | 10k | $0.0021 | 59 | ≤ $0.0050 | pass |
| cost_per_question | faa | $0.0025 | 59 | ≤ $0.0050 | pass |
| latency_p95 | 10k | 3,403 ms | 59 | ≤ 8,000 ms | pass |
| latency_p95 | faa | 3,463 ms | 59 | ≤ 8,000 ms | pass |

## Failures for error analysis

### Retrieval misses (no gold page in the top-k): 0


### Wrong or partly wrong answers (judge correctness < 1): 0


### Numbers missing from the answer: 8

- **10k-dev-007** (fact): In Apple's fiscal 2026 10-K, how many shares did the company repurchase in total across the three periods from late June through late September 2026, and what dollar amount remained available under its repurchase authorization at the end o…
  - gold pages: aapl-10k-2026 p.22
  - retrieved: aapl-10k-2026 p.22, aapl-10k-2026 p.22, msft-10k-2026 p.44, msft-10k-2026 p.32, aapl-10k-2026 p.22
  - reference: Apple repurchased a total of 81,767 shares across the three periods, and approximately $114,004 million (about $114.0 billion) remained available under the plans or programs.
  - answer: Apple repurchased a total of 81,767 shares across the three periods (June 28 to September 26, 2026) [1]. At the end of the reporting table, approximately $114,004 remained available under the plans or programs, as shown in the table's fina…
- **10k-dev-008** (fact): In Apple's fiscal 2026 10-K, what was the starting investment amount and start date used to compute the five-year cumulative shareholder return comparison against the S&P 500 and the Dow Jones U.S. Technology Total Stock Market indexes?
  - gold pages: aapl-10k-2026 p.23
  - retrieved: aapl-10k-2026 p.23, aapl-10k-2026 p.23, cost-10k-2026 p.22, aapl-10k-2026 p.1-2, aapl-10k-2026 p.62
  - reference: The comparison assumes $100 invested in each of Apple's common stock, the S&P 500 Index, and the Dow Jones U.S. Technology Total Stock Market Index as of the market close on September 24, 2021, with returns calculated on a dividend-reinves…
  - answer: The starting investment was $100, invested as of the market close on September 24, 2021 [1].
- **10k-dev-016** (fact): How many shares of Apple's common stock were bought back during fiscal 2026, and how many shares were outstanding at the end of that year?
  - gold pages: aapl-10k-2026 p.49
  - retrieved: aapl-10k-2026 p.49, aapl-10k-2026 p.35, aapl-10k-2026 p.49, aapl-10k-2026 p.22, aapl-10k-2026 p.28
  - reference: Apple repurchased 296,699 shares of common stock in fiscal 2026, and 14,532,259 shares were outstanding at the end of fiscal 2026.
  - answer: During fiscal 2026, Apple repurchased about 297 million shares of common stock [1][2]. Shares outstanding at the end of fiscal 2026 were 14,532,259 thousand, or roughly 14.5 billion shares [2].
- **10k-dev-050** (fact): In Microsoft's fiscal 2026 10-K, what was the pre-tax income earned from U.S. operations, in millions of dollars?
  - gold pages: msft-10k-2026 p.73
  - retrieved: msft-10k-2026 p.73, msft-10k-2026 p.84, msft-10k-2026 p.85, msft-10k-2026 p.41, msft-10k-2026 p.76
  - reference: Microsoft reported U.S. income before income taxes of $103,591 million for the fiscal year ended June 30, 2026.
  - answer: Microsoft's U.S. income before income taxes for fiscal 2026 was $103,591 million [1].
- **10k-dev-051** (fact): In Microsoft's fiscal 2026 10-K, what was the ending balance of accumulated other comprehensive loss for investments as of June 30, 2026, in millions?
  - gold pages: msft-10k-2026 p.81
  - retrieved: msft-10k-2026 p.81, msft-10k-2026 p.51, msft-10k-2026 p.41, msft-10k-2026 p.70, msft-10k-2026 p.52
  - reference: The ending balance for investments was $(836) million as of June 30, 2026.
  - answer: $(836) million [1]
- **10k-dev-053** (fact): In Microsoft's fiscal 2026 10-K, what is the maximum number of common shares that Amy Hood's 10b5-1 trading plan, adopted in June 2026, would allow her to sell, apart from the vesting-related sales?
  - gold pages: msft-10k-2026 p.91
  - retrieved: msft-10k-2026 p.91, msft-10k-2026 p.1, msft-10k-2026 p.98, msft-10k-2026 p.86, msft-10k-2026 p.90
  - reference: The plan allows Amy Hood to sell up to 48,700 shares of Microsoft common stock, in addition to 100% of the net vested shares from certain restricted stock awards.
  - answer: The maximum number of common shares Amy Hood's 10b5-1 trading plan allows her to sell, apart from the vesting-related sales, is 48,700 shares [1].
- **faa-dev-057** (figure): According to the FAA Pilot's Handbook's graph of the increase in stall speed and load factor with bank angle, by approximately what percent does stall speed increase at a 60° bank?
  - gold pages: phak-ch05 p.5-26
  - retrieved: phak-ch05 p.5-26, phak-ch05 p.5-36, phak-ch05 p.5-34, phak-ch09 p.9-5, phak-ch05 p.5-35
  - reference: About 40 percent (a chart reading within about five percentage points either way is correct).
  - answer: According to the graph, the stall speed increase at a 60° bank is approximately 20% [1].
- **faa-dev-061** (figure): On the single-engine airspeed indicator shown in the FAA Pilot's Handbook, approximately what airspeed is marked by the red line (VNE)?
  - gold pages: phak-ch08 p.8-9
  - retrieved: phak-ch08 p.8-9, phak-ch09 p.9-2, phak-ch09 p.9-3, phak-ch08 p.8-13, phak-ch08 p.8-9
  - reference: About 160 knots (a dial reading within about five knots either way is correct).
  - answer: The red line (VNE, never-exceed speed) is at the top of the scale near 180-190 knots, per the figure description in Source 1. Source 5 confirms the red line marks the never-exceed speed, beyond which operation is prohibited [1].

### False abstentions (answerable, but the system said it didn't know): 0


### Unanswerable questions that got an answer: 0


### Errors (the question could not be answered): 0
