# 2. Chunking

## What it does
Chunking cuts the parsed elements into the units we embed, retrieve and cite. `chunk_document` walks the elements in order. Small text paragraphs in the same section are merged with a blank line until adding the next one would pass `max_tokens` (default 500). A section change always starts a new chunk. A paragraph over the budget is split at sentence boundaries by `_split_paragraph`, and a sentence with no boundary is cut every `max_tokens * 4` characters. A table is its own chunk. If it is too big, `_split_table` splits it by rows and repeats the header row and separator in every piece. A single row bigger than the budget is kept whole. Each figure is its own chunk. A chunk may span a page break and records the start and end page. Tokens are counted as the number of characters divided by 4, rounded up.

## Where it lives
- `src/multimodal_doc_rag/chunking.py::chunk_document`
- `src/multimodal_doc_rag/chunking.py::_split_paragraph`
- `src/multimodal_doc_rag/chunking.py::_split_table`
- `src/multimodal_doc_rag/chunking.py::_hard_split`
- `src/multimodal_doc_rag/chunking.py::count_tokens`
- `src/multimodal_doc_rag/types.py::Chunk`
- `src/multimodal_doc_rag/evals/chunk_index.py` (the 256 / 512 / 1024 comparison index builder, boilerplate)

## What was chosen and why
ADR 0007. Structure-aware splitting keeps each chunk about one thing, so overlap is mostly unnecessary. Tables stay whole with their header, because a fact lookup needs the column names. Chunks may cross a page break so that paragraphs stay whole, and citations then read as a range. Chunk size is a setting, not a constant, so the eval can decide it. The `chars / 4` count is an approximation on purpose: every model tokenises differently, so exactness would be false precision.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| Fixed-size windows with overlap | Cuts through tables and sentences | Unstructured text with no usable headings, or a quick baseline |
| Semantic chunking (split where embedding similarity drops) | Opaque, and costs extra embedding calls | Long, unstructured prose where headings are missing |
| Never cross a page | Print layout makes half-paragraphs | If citations had to be to exactly one page and a slightly worse recall was acceptable |
| Fix a chunk size now | No evidence for any number | When the eval has already settled it |

## Evidence
- Index stats from `evals/reports/20261115T141659Z-judge-smoke-figures.md`: 3,449 chunks, mean 973.5 characters, maximum 3,424 characters.
- Unit tests in `tests/test_chunking.py` pin the rules, including that no text is lost across random inputs.
- Not measured yet: whether 256, 512 or 1024 is best. The tooling exists (`scripts/make_chunk_index.py`, `run_eval.py --chunk-tokens N`), but no dev baseline has run. ADR 0017 notes that `ingest_corpus.py` has no chunk-size option, so a winner could not be applied without a re-ingest decision.

## Interview questions
1. Why structure-aware chunks instead of fixed windows with overlap? What do you lose?

**Your answer:**

Fixed windows cut through tables and sentences, and the chunk then has no clear topic or page range. Structure-aware chunks follow the document's own sections, so one chunk is about one thing and overlap is mostly unnecessary (ADR 0007). What I lose is simplicity and uniformity. The chunker depends on the parser's headings being right, and sizes vary: the index has 3,449 chunks with a mean of 973.5 characters and a maximum of 3,424. An answer that straddles a section boundary can be split across two chunks, which fixed overlap would partly cover. I have not measured that cost.

2. A table is too big for one chunk. What does `_split_table` do, and why repeat the header row in every piece?

**Your answer:**

`_split_table` splits a table that is over `max_tokens` by rows. Each piece repeats the header row and the separator line. A fact lookup needs the column names: a piece that starts at row 40 of a 10-K table is just numbers without "FY2026 | FY2025" above them, and neither the embedder nor the generator could say what a number means. A single row bigger than the budget is kept whole, because a broken row is worse than an oversized one. A table with three lines or fewer is also left whole.

3. Chunks can span a page break. How does that change citations and the recall@5 check?

**Your answer:**

A chunk records `page_start` and `page_end`, and the citation shows a range, with the optional `page_end` field in the contract (ADR 0005). Retrieval scoring has to match, so `passage_covers` checks whether the gold page's index lies inside the passage's index range, not whether it equals the start page. The effect is slightly more lenient: a chunk on pages 22 to 23 counts as a hit for a gold page on either one. I accept that, because the reader gets the right neighbourhood and the alternative, never crossing a page, cuts paragraphs in half. I have not measured how many chunks span a break.

4. You count tokens as `chars / 4`. When would that bite you, and why is it acceptable here?

**Your answer:**

`count_tokens` is `ceil(chars / 4)`. It would bite where real tokenisers produce more tokens per character, for example number-heavy tables, symbols and non-English text, so a table chunk could be bigger than the estimate. Nothing depends on the exact count here. The chunk size is a tuned setting, every model tokenises differently, and the largest chunk is 3,424 characters, far below any embedding input limit I know of. An exact count would be false precision (ADR 0007). If I needed a hard limit for one model I would use that model's tokeniser for that check.

5. How will you choose the chunk size, and what result would make you keep 500?

**Your answer:**

I would build the 256, 512 and 1,024 comparison indexes with `scripts/make_chunk_index.py` (separate databases `rag_chunk<N>`, ADR 0017) and run the dev eval against each with `--chunk-tokens`. The comparison would be recall@5, MRR and nDCG (ADR 0027), correctness from the judge, and cost per question, all with bootstrap intervals. I keep 500 unless another size wins by more than the interval. One caution: the mean chunk is only about 243 estimated tokens, because section and table boundaries end most chunks early, so `max_tokens` only changes the long ones and the differences may be small. Dev recall@5 is already 1.00 after reranking (`evals/reports/20261201T175052Z-refusal-tuning.md`), so recall@5 alone will not separate the sizes. Also, ADR 0017 notes that `ingest_corpus.py` has no chunk-size option, so applying a winner needs a re-ingest decision.

