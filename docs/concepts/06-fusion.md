# 6. Fusion

## What it does
Fusion merges the vector list and the keyword list into one ranking. We use Reciprocal Rank Fusion. Each chunk scores `1 / (k + rank)` in every list it appears in, with `k = 60` and rank starting at 1, and the scores are added. A chunk in both lists beats a chunk in one. With rankings `[[7, 3], [3, 9]]`, chunk 3 scores 1/62 + 1/61 = 0.03252, chunk 7 scores 0.01639 and chunk 9 scores 0.01613. Ties break by first appearance, so output is deterministic. `hybrid_search` runs both searches, fuses them, keeps the top 30 and loads the passages. The score stored on each passage is the RRF score.

## Where it lives
- `src/multimodal_doc_rag/search.py::rrf`
- `src/multimodal_doc_rag/search.py::hybrid_search`
- `src/multimodal_doc_rag/search.py::fetch_passages`
- `src/multimodal_doc_rag/pipeline.py::RagPipeline.run`

## What was chosen and why
ADR 0010. RRF works on ranks, not scores. Cosine distances live in [0, 2], and `ts_rank_cd` values are unbounded and depend on document length. Adding or normalising them would let one list dominate arbitrarily, while a rank means the same thing in any list. RRF is standard and needs no tuning. Because fusion is by rank, the quirks of `ts_rank_cd` scoring matter less. The reranker then takes the top 30 fused candidates (see guide 7).

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| Weighted sum of normalised scores | Not listed in ADR 0010. The ADR's reasoning applies: the two score scales are incomparable, and a weight needs tuning. | If we had a labelled set big enough to tune the weight |
| Vector only | Misses exact-term matches | A purely semantic corpus |
| Learned fusion | Not listed in ADR 0010. More moving parts, and we already rerank after fusion. | If fusion were the measured bottleneck |
| A different `k` | Not tried and not in the ADR. A larger `k` flattens the gap between top ranks. | If the eval showed the top ranks of one list were too dominant |

## Evidence
- `rrf` has a worked example in its docstring, and unit tests cover ties and determinism.
- Not measured yet: recall@5 and recall@30 for fused against each list alone, and whether `k = 60` is better than another value. To measure it, run the eval with each ranking list switched off and with `k` swept over a few values on the dev split only.

## Interview questions
1. Why fuse ranks instead of scores? Walk through the example with chunks 3, 7 and 9.

**Your answer:**

Cosine distances live in [0, 2], and `ts_rank_cd` is unbounded and depends on document length. Adding or normalising them would let one list dominate arbitrarily, while a rank means the same in any list. With rankings `[[7, 3], [3, 9]]` and k = 60: chunk 3 is rank 2 in the first list and rank 1 in the second, so 1/62 + 1/61 = 0.03252. Chunk 7 is rank 1 in one list only, 1/61 = 0.01639. Chunk 9 is rank 2 in one list only, 1/62 = 0.01613. So the order is 3, 7, 9: appearing in both lists beats a top place in one.

2. What does `k = 60` do? What changes if you set it to 1 or 1,000?

**Your answer:**

`k` controls how steeply the score falls with rank. With k = 1, rank 1 scores 1/2 and rank 2 scores 1/3, so top places dominate and one list's first hit can outweigh a chunk that is middling in both. With k = 1,000 every rank scores about 0.001, so the difference between positions almost vanishes and the result is mostly "how many lists contain it". k = 60 is the common default and needs no tuning. I have not tried other values. To test, I would sweep k on the dev split only, with the reranker off so its correction does not hide the effect.

3. A chunk is rank 1 in the vector list and absent from the keyword list. Another is rank 5 in both. Which wins, and is that what you want?

**Your answer:**

Rank 1 in one list only scores 1/61 = 0.01639. Rank 5 in both scores 2/65 = 0.03077, so the second chunk wins. That is what I want for a default: two independent methods agreeing is stronger evidence than one method's top place. It can be wrong when an exact-term hit is the true answer and the other list simply cannot see it. Here that risk is limited because both chunks are among the 30 candidates passed to the reranker, which reads question and passage together and decides the final order.

4. How would you show that hybrid beats vector alone on this corpus, with the eval you have?

**Your answer:**

I would run the dev eval three ways: vector list only, keyword list only and fused, and compare recall@30 and MRR with bootstrap intervals. Dev recall@5 is already 1.00 on 107 answerable questions after reranking (`evals/reports/20261201T175052Z-refusal-tuning.md`), so recall@5 after the reranker cannot show a difference. I would measure before the reranker (recall@30) or with `--no-rerank`. I have not run this, so I do not claim hybrid beats vector alone. The ADRs say only that exact terms need the keyword side.

5. Why does the pipeline fuse 30 candidates when only 5 reach the generator?

**Your answer:**

The two stages do different jobs. Fusion is cheap and recall-oriented: I want the answer somewhere in the 30. The reranker is costlier per candidate and precision-oriented, and the generator pays for every passage and image I give it, so 5 is the budget I chose (`top_k`). Ten candidates risk missing an answer that sat at fused rank 15, and 100 candidates mean more reranker cost and latency for little gain. I have not swept the candidate count, so those effects are my expectations, not measurements. Dev p95 latency is 3.4 s and mean answering cost $0.0023 per question (`evals/reports/20261201T175052Z-refusal-tuning.md`), so there is headroom against the gates of 8 s and $0.005.

