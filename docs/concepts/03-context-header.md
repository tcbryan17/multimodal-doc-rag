# 3. Context header and embed text

## What it does
Each chunk carries a context header, built from the document title and the section path: `Apple 10-K FY2026 › Item 7 › Liquidity`. `context_header` joins them with " › ", or gives just the title if there is no path. The header is not stored inside `content`. It is a separate column. `embed_text` puts the header first and the content after a blank line, and that string is what gets embedded. The same header is also part of the generated `tsvector` column, so keyword search sees it too. The reranker and the generator receive `content` only, plus the document title and pages as attributes on the source block. Embedding always goes through the one function `embed_text`, so old and new vectors stay comparable.

## Where it lives
- `src/multimodal_doc_rag/chunking.py::context_header`
- `src/multimodal_doc_rag/types.py::embed_text`
- `src/multimodal_doc_rag/types.py::Chunk`
- `src/multimodal_doc_rag/db/repository.py::index_document`
- `migrations/0001_init.sql` (the `tsv` generated column)
- `src/multimodal_doc_rag/models/adapters.py::OpenRouterEmbedder`

## What was chosen and why
ADR 0007. A deterministic header is free and instant, and "It increased 12%" stops being anonymous once the chunk says which company, year and section it is from. ADR 0017 adds that the Qwen query instruction is applied only to models trained with one, so the embedder comparison is fair (see guide 4). The LLM-written header (Anthropic's "contextual retrieval") was kept as a later eval comparison, and ADR 0017 deferred it. It would cost one model call for each of about 3,450 chunks plus a fourth index.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| LLM-written header per chunk | One model call per chunk at index time, and the gain is unmeasured here. Deferred in ADR 0017. | If the eval showed weak retrieval that the deterministic header could not fix |
| No header, embed content only | Chunks lose where they came from | A corpus where every chunk is self-explanatory |
| Put the header inside `content` | The generator and reranker would read it too, and quoted snippets would carry it | If we wanted the generator to see the section path |

## Evidence
- `tests/test_chunking.py` checks the header format and that the title and section path appear.
- Not measured yet: how much the header helps recall@5. To measure it, build a second index that embeds `content` alone and run the same eval against both. The LLM-written header comparison is also not done.

## Interview questions
1. Why prepend a header before embedding rather than store more context in the text the user sees?

**Your answer:**

A chunk such as "It increased 12%" is meaningless alone. The header "Apple 10-K FY2026 › Item 7 › Liquidity" says which company, year and section it comes from, so the vector carries that. If I put the header inside `content`, the generator and reranker would read it too and quoted snippets would carry it (ADR 0007). So the header lives in its own column, and `embed_text` joins header and content only for embedding. The text the user sees stays exactly what the document says, and the header costs nothing to build because it comes from the title and section path.

2. The header is also in the `tsvector`. What does that do to keyword search, good and bad?

**Your answer:**

Good: the header words are searchable, so a query naming "Apple", "Item 7" or a section title can match chunks whose body never repeats those words. Bad: the same words occur in every chunk of that section or document, so they carry little selectivity. `ts_rank_cd` has no inverse-document-frequency weighting, so repeated header terms can add rank without adding evidence. I have not measured the net effect. To measure it I would build a second index with the header left out of `tsv` and compare keyword-only recall on the dev set.

3. Why does the reranker get `content` only? Would you change that?

**Your answer:**

The reranker is asked how well a passage answers the question, and the passage text is what answers it, so the header was left out of its input. The generator also gets the document title and pages as attributes on the source block, so it knows where text came from. What the reranker misses is the company, year and section. That could matter when two companies' passages read alike, such as the same Item in Apple's and Microsoft's 10-K. In the dev run, retrieval included passages from other companies (the retrieved list for `10k-dev-007` has `msft-10k-2026` pages), yet the gold page was still top-ranked. I would not change it without a test. The test: send `embed_text` to the reranker instead of `content`, and compare MRR and citation accuracy on dev.

4. What is "contextual retrieval", why did you defer it, and what would you need to see to bring it back?

**Your answer:**

Contextual retrieval is Anthropic's technique where an LLM writes a short note placing each chunk in its document, and that note is prepended before embedding. I deferred it in ADR 0017 because it needs one model call per chunk (about 3,450) and a fourth index. The deterministic header is free, and I had no evidence it was insufficient. I would bring it back if dev or held-out results showed retrieval misses that trace to vague chunks that the title and section path cannot disambiguate. Today the dev run has no retrieval misses at all (recall@5 1.00 on 107 answerable questions), so there is nothing for it to fix yet. The comparison would use recall@30 and MRR, since recall@5 has no headroom.

5. Why is there exactly one definition of `embed_text`, and what breaks if the indexer and the re-embedder disagree?

**Your answer:**

`embed_text` is the only place that decides what text becomes a vector. If the indexer and the re-embedder (`scripts/embed_missing.py`) built the text differently, the same chunk would get two different vectors. The system would raise no error, because both have the same dimensions. Rankings would simply drift, and part of the index would no longer match the query-side behaviour. One function means vectors stay comparable across models and across runs. It also means a change to the header format is a deliberate change that needs a re-embed.

