# 7. Reranking

## What it does
Hybrid search returns 30 candidates. The reranker reads the question together with each candidate and scores how well it answers, which is more accurate than comparing two separately made vectors. We use `qwen/qwen3-reranker-8b` through OpenRouter. `OpenRouterReranker.rerank` sorts the provider's scores again and caps the result to `top_n` locally, so it does not trust the provider to honour the cap. The pipeline keeps the top 5 (`top_k`) and replaces the RRF score with the reranker score. If the reranker fails, the pipeline falls back to the hybrid order, takes the first 5, and writes "rerank skipped: <error type>" in the trace. A spending-cap error is the one exception: it is re-raised, so a budget limit stops the run instead of quietly degrading it. The reranker sees `content` only, not the context header.

## Where it lives
- `src/multimodal_doc_rag/pipeline.py::RagPipeline._rerank`
- `src/multimodal_doc_rag/pipeline.py::RagPipeline.run`
- `src/multimodal_doc_rag/models/adapters.py::OpenRouterReranker`
- `src/multimodal_doc_rag/models/redact.py::mask_phone_like` (ADR 0026: the provider's content filter)
- `src/multimodal_doc_rag/models/openrouter.py::OpenRouterClient.rerank`
- `src/multimodal_doc_rag/models/cost.py::BudgetExceededError`

## What was chosen and why
ADR 0009. qwen3-reranker-8b is the only zero-retention reranker in the catalogue checked on 2026-11-07, and it sits on a single provider (Fireworks). Its price showed as "0", most likely meaning unlisted, and the ADR says to verify it. Because there is one provider, an outage must cost quality, not availability. That is why `_rerank` catches any exception and falls back. The eval measures recall@5 with and without reranking, so the choice is tested, not assumed.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| An LLM as reranker | Slower and dearer per call than a purpose-built reranker (reasoning in ADR 0009's option list, not a measured result) | If no private reranker existed |
| No reranker in v1 | The eval is meant to measure what reranking adds, so we keep it and compare | If the eval showed recall@5 unchanged |
| Fail the request when the reranker fails | One provider means one outage breaks `/ask` | Never for a live demo |
| A second reranker provider | None with zero retention existed on 2026-11-07 | If one appears (ADR 0009 says to revisit) |

## Evidence
- `tests/test_pipeline.py` has a test that reranker scores replace RRF scores and that `top_k` applies, plus the fallback path.
- Not measured yet: recall@5 with the reranker on against off. The pipeline has a `top_k` and a candidate count, but there is no "reranker off" switch in the eval runner today. Add one, run it on dev, and compare.
- Not measured yet: the reranker's real price. The figure smoke run's answering cost was $0.0031 per question, which includes it, but it is not broken out.

## Interview questions
1. Why rerank at all if hybrid search already ranks? What can a cross-encoder see that two separate vectors cannot?

**Your answer:**

A bi-encoder compresses the question and each chunk into separate vectors, so a chunk's vector cannot depend on the question. A cross-encoder reads the question and the candidate together, so it can use word-by-word interaction: negation, which number answers which question, or whether a chunk about "Apple repurchases" gives the quarter asked for. It is slower, so it runs only on the 30 candidates hybrid search returns. Hybrid ranking finds likely chunks cheaply, and reranking picks the best 5. I have not run the on-and-off comparison yet. The eval runner has `--no-rerank`, so I can run dev both ways and compare MRR and recall@5, though recall@5 with the reranker is already 1.00 on dev.

2. Why does a reranker failure produce "rerank skipped" and not an error, while a budget error is re-raised?

**Your answer:**

The reranker is an optimisation. If it fails, the answer is still possible from hybrid order, so `_rerank` falls back and records "rerank skipped: <error type>" in the trace. With one provider, an outage must cost quality, not availability (ADR 0009). A budget error is different: `BudgetExceededError` is a spending cap, and swallowing it would let the run continue past the limit, so it is deliberately not an `OpenRouterError` and `_rerank` re-raises it. The same rule holds for figure descriptions during ingest.

3. Why fetch 30 candidates and keep 5? What goes wrong with 10 candidates, or with 100?

**Your answer:**

30 candidates give the reranker enough room to find an answer that fusion placed lower, while keeping its cost and latency small. With 10, an answer at fused rank 15 is never seen. With 100 I pay more for reranking, add latency, and give the reranker more near-duplicates to confuse it. The 5 passages kept are what the generator reads, and each one costs tokens and adds noise. I have not swept these numbers, so the claims about 10 and 100 are expectations. The sweep would run the dev set at a few candidate and `--top-k` values.

4. The reranker only sees `content`. What does it miss because of that, and what would you test?

**Your answer:**

It misses the context header: the company, year and section path. When two companies' passages look alike, the reranker cannot tell them apart from the text alone, though the query usually names the company, which helps. It also misses the document title. In the dev run the reranker still put the gold page first for every answerable question (recall@5 1.00, n=107), so I have no evidence of harm. The test: send `embed_text` (header plus content) to the reranker and compare MRR and citation accuracy on dev against content only. Citation accuracy is the better signal, at 0.84 overall and 0.79 on FAA.

5. There is one zero-retention reranker provider. How does that shape the design, and what would you change if it went away?

**Your answer:**

With one provider (Fireworks, ADR 0009), the design assumes the reranker can fail: the pipeline falls back to the hybrid order, and the refusal floor is skipped on that path, because RRF scores are not reranker scores (ADR 0025). If the provider went away, I would have three options. Keep the fallback as the product and accept the quality drop. Use an LLM as the reranker if a zero-retention one is cheap enough. Or host a reranker myself. Whichever I picked, I would redo the refusal floor, since scores are not comparable across rerankers (0.10 was chosen for qwen3-reranker-8b), and I would re-run the dev eval. I would also record the choice in a new ADR.

