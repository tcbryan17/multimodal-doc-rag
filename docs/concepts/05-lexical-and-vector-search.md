# 5. Lexical and vector search

## What it does
There are two ways to find candidate chunks, and both live in SQL. Vector search embeds the question and finds the nearest chunk vectors by cosine distance (`<=>`), using a partial HNSW index built for one model. Keyword search uses Postgres full text: the question goes through `websearch_to_tsquery('english', ...)`, which accepts raw user input safely, and chunks are ranked by `ts_rank_cd` against a generated `tsvector` column that covers the context header and the content. Each search returns its top 30 chunk ids (the `candidates` default). Optional corpus and document filters are bound as parameters. The HNSW index knows nothing about those filters, so vector search turns on pgvector's iterative scan (`relaxed_order`) for the transaction, so a selective filter does not return too few rows.

## Where it lives
- `src/multimodal_doc_rag/search.py::vector_search`
- `src/multimodal_doc_rag/search.py::vector_search_query`
- `src/multimodal_doc_rag/search.py::keyword_search`
- `src/multimodal_doc_rag/search.py::has_vector_index`
- `src/multimodal_doc_rag/search.py::fetch_passages`
- `migrations/0001_init.sql` (`chunks.tsv`, `chunks_tsv_idx`, `embeddings_qwen3_8b_1024_hnsw`)

## What was chosen and why
ADR 0010. Raw SQL through psycopg 3 keeps the retrieval queries, the part an interviewer will ask about, in plain sight. The `embeddings` table is keyed by model, with one partial HNSW index per model, so 1,024- and 1,536-dimension vectors can sit side by side. A query only uses its index if it repeats the same cast and the same `WHERE model = ...` clause, which is why `vector_search_query` is exposed for a test to `EXPLAIN`. Full text uses the built-in `tsvector` and `ts_rank_cd`, which works on any Postgres host. It is not true BM25, because it does not weight terms by how rare they are across the corpus. The README calls it "keyword full-text search" for that reason.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| SQLAlchemy Core or ORM | Adds a layer over the SQL we want to show | A CRUD-heavy app |
| True BM25 with ParadeDB `pg_search` | Needs a different image, and host support was unchecked | If the eval showed keyword retrieval is the weak link |
| Vector search only | Misses exact terms such as names, numbers and form codes | Purely conceptual questions |
| Keyword search only | Misses paraphrases | A corpus with a controlled vocabulary |
| One shared HNSW index for all models | Dimensions differ, and the index needs a fixed cast | A single-model system |

## Evidence
- `tests/` includes db tests (marked `db`) that run against a real Postgres, including an `EXPLAIN` check on the vector query.
- Not measured yet: recall@5 for vector alone, keyword alone and fused. To measure it, add a retrieval-only eval mode that scores each list on its own. Also not measured: whether `ts_rank_cd` is the weak link, which is the condition ADR 0010 names for revisiting `pg_search`.

## Interview questions
1. Why is `ts_rank_cd` not BM25, and when would that matter on this corpus?

**Your answer:**

`ts_rank_cd` ranks by term frequency and how close the matching terms sit to each other (cover density). It has no inverse document frequency, so a rare term such as "10b5-1" counts no more than a common one such as "revenue", which is what BM25 adds. On this corpus that matters most for words that appear in nearly every chunk of a 10-K. Fusion by rank reduces the damage, and the reranker re-reads the top 30 anyway. I have not measured keyword-only recall. ADR 0010 names the condition for revisiting ParadeDB `pg_search`: the eval shows the keyword side is the weak link. A related limit: `websearch_to_tsquery` ANDs the terms, so a long natural-language question can match few or no chunks, and then fusion is effectively vector-only. I could count empty keyword results on dev to see how often.

2. Why does the vector query repeat the `::vector(1024)` cast and the `WHERE model = ...` clause? What happens if it does not?

**Your answer:**

The index is a partial expression index, `embedding::vector(1024)` with `WHERE model = 'qwen/qwen3-embedding-8b@1024'`. Postgres uses it only when the query's expression and `WHERE` clause match the index definition. If the cast or the model clause is missing, the planner falls back to a sequential scan. The results are still correct but slower, and at 3,449 chunks nobody would notice, which is exactly why a test runs `EXPLAIN` on `vector_search_query` and checks the index is used. The dimension in the cast has to be spliced in as a validated integer, because a cast's type modifier cannot be a bind parameter.

3. A corpus filter is applied after the HNSW index returns its nearest rows. What can go wrong, and what does iterative scan do about it?

**Your answer:**

HNSW returns its nearest rows first and the corpus or document filter is applied after, so a selective filter can leave fewer than `limit` rows, or none. With pgvector 0.8 iterative scan (`hnsw.iterative_scan = relaxed_order`) the index keeps walking until enough rows survive the filters. `relaxed_order` is the faster mode and may emit rows slightly out of order, so the outer `ORDER BY dist, chunk_id` fixes the order. It is set with `set_config(..., true)`, which is `SET LOCAL`, so it lasts only for that transaction. The binding eval run is unfiltered, so this matters mainly for the optional filter in the product.

4. What kind of question does keyword search win, and what kind does vector search win? Give one example of each from the handbook or a 10-K.

**Your answer:**

Keyword search wins exact terms: names, numbers, form codes and defined phrases. For example, "Amy Hood 10b5-1 trading plan" in Microsoft's 10-K (dev question `10k-dev-053`), where the unusual tokens are the signal. Vector search wins paraphrase and concept questions, such as a question about why stall speed rises in a steep turn, where the handbook may use different wording (for example "load factor" and "accelerated stall"). These are my expectations from how each method works. I have not measured recall for each list alone, and the way to do it is a retrieval-only eval mode that scores each list on its own.

5. `websearch_to_tsquery` is used for the keyword side. Why not `to_tsquery`, and what about SQL injection?

**Your answer:**

`to_tsquery` expects a strict query syntax with operators like `&`, `|` and `!`, and raises a syntax error on ordinary user input such as an unbalanced quote or a stray symbol. `websearch_to_tsquery` takes raw text the way a search box does (quotes, "or", a leading minus) and never raises on syntax. An empty or all-stopword query gives an empty query that matches nothing, so the result is an empty list. SQL injection is a separate matter. The question is always passed as a bound parameter (`%s`), and the only values spliced into SQL are the validated integer dimension and fixed filter fragments whose values are bound.

