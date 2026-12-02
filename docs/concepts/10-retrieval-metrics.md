# 10. Retrieval metrics

## What it does
Retrieval is scored by page, not by text. `passage_covers` is true when a retrieved passage is from the gold page's document and its page-index range includes the gold page. A chunk may span a page break, so it is a range. `recall_at_k` is a hit if any of the first k passages covers any gold page (k = 5, the gate's value). So recall here is a hit rate per question, not the share of gold pages found. `citation_accuracy` is the share of the answer's cited passages that cover a gold page, or `None` if the answer cites nothing. Pages are compared by 0-based index, never by printed label, because labels such as "4-9" and "4-12" do not sort and some pages have none. Scores are averaged with `mean_ci`, a percentile bootstrap: 2,000 resamples, seed 0, 95% interval. The interval is wide with about 60 questions, which is the honest picture. Two rank-aware metrics are reported beside recall (ADR 0027, never gates): `reciprocal_rank` (1 / rank of the first hit; its mean is MRR) and `ndcg_at_k`. Multiple gold pages are alternatives, places where the answer appears, so a question has one relevant item and nDCG@k = 1 / log2(1 + rank of the first hit).

## Where it lives
- `src/multimodal_doc_rag/evals/metrics.py::passage_covers`
- `src/multimodal_doc_rag/evals/metrics.py::recall_at_k`
- `src/multimodal_doc_rag/evals/metrics.py::citation_accuracy`
- `src/multimodal_doc_rag/evals/metrics.py::item_metrics`
- `src/multimodal_doc_rag/evals/metrics.py::mean_ci`
- `src/multimodal_doc_rag/evals/metrics.py::metric_table`
- `src/multimodal_doc_rag/evals/rank_metrics.py::reciprocal_rank`
- `src/multimodal_doc_rag/evals/rank_metrics.py::ndcg_at_k`

## What was chosen and why
ADR 0011 defines recall@5 as "a gold page falls within a top-5 chunk's page-index range", and ADR 0007 is why a range is needed. The gold set stores page references, not chunk ids, so the score survives a change of chunk size. That is what lets the 256 / 512 / 1024 comparison work. The gate is recall@5 at or above 0.80 per corpus, set before any result (ADR 0016). The bootstrap interval is reported next to every number, and a gate passes on the point estimate. Recall@5 cannot tell a better ranker from a worse one when both put the answer somewhere in the top 5, so ADR 0027 adds MRR and nDCG to reports. The gold set decided nDCG's form: reviewers listed extra gold pages where the same passage repeats, so the pages are alternatives, not a list that must all be found. Counting each gold page would score an answer found at rank 1 as 0.39 on an item with four alternative pages.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| Match by chunk id | Gold would break whenever chunking changes | A fixed chunking with a stable id scheme |
| Match by text overlap | Not in the ADRs. Fuzzy, and hard to explain | Gold built from passages, not pages |
| Compare printed labels | Labels do not sort and some are missing | Never |
| Gate on the lower CI bound | Close to unpassable with about 20 held-out questions (ADR 0016) | A much larger held-out set |
| MRR or nDCG as a gate | The gates were pre-registered on recall@5 (ADR 0016); a new gate needs a superseding ADR | If ranker comparisons come out too close to call on recall@5 |
| nDCG counting every gold page | Treats alternative pages as required; scores depend on how many repeats a reviewer listed (ADR 0027) | A gold set whose questions need several pages |

## Evidence
- `tests/test_evals_metrics.py` pins the metric functions.
- Figure smoke run: recall@5 of 1.00 over 3 questions (`evals/reports/20261115T141659Z-judge-smoke-figures.md`). That is too small to mean anything.
- Not measured yet: recall@5 on the full dev set (118 verified questions), and every comparison that depends on it. The dev baseline (`scripts/run_eval.py --label baseline`) is next in `docs/next-steps.md`.

## Interview questions
1. Why is recall@5 judged by page range and not by chunk id? What does that buy you in the chunk-size comparison?

**Your answer:**

The gold set stores a document and a page, not a chunk id. Chunk ids change whenever the chunk size or rules change, so a gold set tied to ids would break at each re-chunk. With pages, the same questions score any chunking, which is what makes the 256 / 512 / 1,024 comparison possible (ADR 0011, 0007). The price is that a hit means "a passage covering the page", not "the exact passage". A chunk spanning two pages counts for either, so recall is slightly lenient.

2. A question has two gold pages and the top 5 hold one of them. Is that a hit? Why did you choose "any" on both sides?

**Your answer:**

Yes, it is a hit. `recall_at_k` is true if any of the first k passages covers any gold page. In the gold set the extra pages are alternatives, places where the answer repeats (ADR 0027), or one chunk can span two pages. The reader needs only one of them to answer. This makes recall a hit rate per question, not the share of gold pages found. If a question truly needed two pages together, "any" would overstate recall, so I checked at review time that extra pages were alternatives.

3. Recall@5 scores a hit at rank 1 the same as at rank 5. What metric fixes that, and what does it need from the gold set?

**Your answer:**

Reciprocal rank (its mean is MRR) and nDCG@k fix it. A hit at rank 1 gives 1, at rank 5 gives 0.2, and nDCG@5 gives 1 against 1 / log2(6) = 0.39. They need from the gold set only that relevance is defined, and here a question has one relevant item, the first rank where any gold page is covered. They are reported beside recall and never gate (ADR 0027), since the gates were pre-registered on recall@5. Dev recall@5 is 1.00 for both corpora (n=107), so only the rank-aware metrics can show differences between rerankers or chunk sizes.

4. What does the 95% bootstrap interval say about a run of 20 held-out questions, and why not gate on its lower bound?

**Your answer:**

With 20 questions, one question is 5 percentage points. The bootstrap interval is wide: for 18 hits in 20 I get a mean of 0.90 and a 95% interval of about 0.75 to 1.00, and for 16 hits about 0.60 to 0.95 (my own bootstrap with the same method as `mean_ci`: 2,000 resamples, seed 0). So a pass at 0.80 can be consistent with a true rate near 0.65. I did not gate on the lower bound because it is close to unpassable at this sample size (ADR 0016), so the gate passes on the point estimate and the interval is printed beside it so the result is not oversold.

5. Retrieval is unfiltered in the binding run. How does that change what recall@5 measures, and why is it the right choice?

**Your answer:**

An unfiltered run searches all 25 documents, so the question has to be found among the other company's and other chapters' passages, as it would be in use. A corpus or document filter would shrink the haystack and make recall easier, which would not measure the product's default behaviour. ADR 0017 makes the binding run unfiltered, and `--corpus-filter` is only a comparison. The dev report shows the effect in real data: the retrieved list for the Apple question `10k-dev-007` includes Microsoft and Costco passages, and the gold page was still found.

