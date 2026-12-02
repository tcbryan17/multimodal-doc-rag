# 4. Embedding

## What it does
An embedder turns text into a vector so that similar meaning means a nearby vector. We use `qwen/qwen3-embedding-8b` through OpenRouter, cut to 1,024 dimensions. The model returns more dimensions than that, so `truncate_and_normalize` keeps the first 1,024 and rescales them to unit length. Qwen3 embeddings are trained so the most important information sits in the leading dimensions (Matryoshka training), so little is lost. Re-normalising matters because cosine distance assumes unit vectors. The adapter always truncates and normalises, even if the provider honoured the `dimensions` request, as a safety net. Queries get a task instruction in front ("Instruct: ... Query: ..."). Documents do not. Only models trained with that instruction get it. Each vector is stored under a model key such as `qwen/qwen3-embedding-8b@1024`.

## Where it lives
- `src/multimodal_doc_rag/models/adapters.py::OpenRouterEmbedder`
- `src/multimodal_doc_rag/models/adapters.py::default_query_instruction`
- `src/multimodal_doc_rag/models/adapters.py::DEFAULT_QUERY_TASK`
- `src/multimodal_doc_rag/models/vectors.py::truncate_and_normalize`
- `src/multimodal_doc_rag/models/openrouter.py::PRIVACY_PROVIDER`
- `src/multimodal_doc_rag/config.py::Settings`
- `migrations/0001_init.sql` (the `embeddings` table and one HNSW index per model)

## What was chosen and why
ADR 0009. The rule is strict zero data retention, enforced twice: an account setting, and a `provider: {zdr: true, data_collection: "deny"}` field on every request. Among zero-retention text embedders, qwen3-embedding-8b costs $0.01 per million tokens. The whole corpus is about 1M tokens, so price barely matters. The 1,024 limit exists because pgvector's HNSW index supports at most 2,000 dimensions for the `vector` type. The eval baseline is `openai/text-embedding-3-small` at 1,536 dimensions. Model IDs live in config, never in code.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| `openai/text-embedding-3-small` as the main embedder | Not rejected as a model: it is the eval baseline | If the eval shows Qwen no better, since it is simpler and on Azure |
| bge-m3 | Listed in ADR 0009 as a zero-retention option at $0.01 per million tokens. The ADR records no separate reason: Qwen3 was chosen, and the eval baseline is text-embedding-3-small. | If the eval showed it beat Qwen3 on our questions |
| Free NVIDIA Nemotron, Cohere embed-5, Voyage | No zero-retention endpoint (checked 2026-11-07) | If the privacy rule were relaxed |
| Direct image embedding (Gemini Embedding 2, Titan Image) | Gemini keeps inputs briefly for abuse checks, Titan is limited to 128 tokens | If a zero-retention multimodal embedder appears |
| Full-size vectors | HNSW limit of 2,000 dimensions | A different index type, or a smaller corpus where a sequential scan is fine |

## Evidence
- ADR 0009 price table (checked 2026-11-07). Embedding the whole corpus is cents.
- All 3,449 chunks have a 1,024-dimension vector (index line in `evals/reports/20261115T141659Z-judge-smoke-figures.md`).
- Not measured yet: Qwen3 at 1,024 against text-embedding-3-small at 1,536, and the cost in recall of truncating from the full size. `scripts/embed_missing.py` adds a second model's vectors to the same chunks, so the comparison needs no re-ingest. It has not been run, because there is no dev baseline yet.

## Interview questions
1. Why truncate to 1,024 dimensions and then re-normalise? What goes wrong if you skip the second step?

**Your answer:**

Qwen3 returns more dimensions than 1,024, and pgvector's HNSW index supports at most 2,000 for the `vector` type, so I keep the first 1,024 (`truncate_and_normalize`). Matryoshka training puts the most important information in the leading dimensions, so little is lost, though I have not measured the recall cost against full size. After cutting, the vector is no longer unit length, so I rescale. If I skip it, the stored vectors have varying lengths. pgvector's cosine operator divides by the norms itself, so ranking would change little, but anything that assumes unit vectors (inner product, or comparing with a provider's normalised output) would be off. The repo's contract is unit vectors, and the adapter always does it as a safety net even when the provider honoured `dimensions`.

2. Why does the query get an instruction but the document does not? What happens to a model that was not trained with one?

**Your answer:**

Qwen3-Embedding was trained with a task instruction ("Instruct: ... Query: ...") in front of queries only. Documents are embedded bare, because they are not questions. The instruction tells the model what "relevant" means for this task. A model that was not trained with one, such as text-embedding-3-small, sees the prefix as noise in the text, which would handicap it in the comparison. So `default_query_instruction` returns the instruction only for model ids starting with `qwen/qwen3-embedding` (ADR 0017). I have not measured the lift in this repo. The claim comes from the model's training recipe, and I could test it by embedding queries with and without the prefix.

3. What does "strict zero data retention" mean here, and why send the provider fields on every request as well as setting the account switch?

**Your answer:**

Strict zero data retention means the provider may not store or train on my prompts, documents or figures (ADR 0009). The rule is enforced twice: an OpenRouter account setting, and `provider: {zdr: true, data_collection: "deny"}` added to every request in `_post`. Either layer alone is enough to stop a leak, so a misconfigured account or a coding mistake cannot expose data on its own. A test checks every public client method. The price is a smaller set of providers: for the reranker there is only one, so an outage costs quality instead of availability.

4. How would you compare two embedders fairly, and what could make the comparison unfair?

**Your answer:**

Index the same chunks with the same `embed_text` under both models (`scripts/embed_missing.py` adds a second model's vectors with no re-ingest), then run the dev eval with each, without the reranker (`--no-rerank`), and compare recall@5, MRR and nDCG with bootstrap intervals. Unfair comparisons: the dimensions differ (1,024 against 1,536); a query instruction given to one model only; a reranker that hides differences, because dev recall@5 is already 1.00 after reranking; and tuning on dev and reading the result there. I have not run this comparison, so I make no claim that Qwen3 is better than text-embedding-3-small. Price barely matters here, at about $0.01 per million tokens for a corpus of about 1M.

5. Embeddings are keyed by `model@dim`. Why, and what must you add to the database to serve a new embedder?

**Your answer:**

Dimensions differ between models, and an HNSW index needs one fixed cast, so the key `model@dim` (such as `qwen/qwen3-embedding-8b@1024`) lets vectors of different models and sizes sit in one table without mixing. To serve a new embedder I need three things. First, a vector for every chunk, through `embed_missing.py`. Second, a new numbered migration adding a partial HNSW index with the same cast and `WHERE model = '<key>'`, like the two in `0001_init.sql`. Third, the model id and dimension in config. `has_vector_index` tells me whether the index exists, and without one search still works but scans every vector.

