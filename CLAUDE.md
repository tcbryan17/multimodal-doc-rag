# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

It's also written as context for anyone (human or AI) working in this repo.

## What this is
A multimodal RAG system that answers questions over public documents (SEC 10-Ks and the FAA *Pilot's Handbook of Aeronautical Knowledge*), including content found only in images and charts, with page-level citations. See `README.md` for scope, pipeline, and the `/ask` API contract.

**This is a portfolio project for AI engineering job applications.** The owner needs to understand and be able to defend every significant choice in an interview. Building it is only half the goal.

## How we work together
- **The owner's understanding and decisions come first.** Don't optimise for speed at the cost of their understanding.
- **Small choices: just decide.** Examples: lint rules, file names, test layout, helper functions, dependency versions. Mention what you picked in one line so nothing is hidden.
- **Architectural or significant choices: ask before acting.** Examples: databases and hosting, PDF parsing, embedding and reranker models, chunking strategy, frameworks (LangChain/LlamaIndex vs hand-rolled), eval methodology, deployment. Lay out the options and tradeoffs, give a recommendation with reasons, then let the owner choose.
- **Record each architectural decision** in `docs/decisions/` (see the template there), including the options that were rejected and why. These records count as portfolio material too. Never edit an accepted record: write a new one that supersedes it, mark the old one's status, and update the index table in `docs/decisions/README.md`.
- The owner is new to Docker: explain container concepts when they come up.
- When adding something non-obvious, explain *why* it works, not just *what* it does.

## Commands
```bash
cp .env.example .env          # first time only
docker compose up -d --wait   # start local Postgres + pgvector (needs OrbStack running)
docker compose down           # stop it (data is kept in the pgdata volume)
uv sync                 # install deps into .venv
uv run python -m multimodal_doc_rag.db.migrate   # apply SQL migrations to DATABASE_URL
uv run pytest           # tests (DeprecationWarning is already an error via pyproject; live tests skipped)
uv run pytest -m live   # live tests: real OpenRouter calls that cost money, never run by default
uv run python scripts/fetch_corpus.py           # download the corpus into data/
uv run python scripts/ingest_corpus.py --dry-run   # parse + chunk + cost estimate, no models (see --help)
uv run python scripts/run_eval.py --help        # evals; workflow in evals/README.md
uv run python scripts/embed_missing.py --dry-run   # count chunks lacking a vector for EMBEDDING_MODEL (no calls)
uv run python scripts/make_chunk_index.py --help   # chunk-size comparison database rag_chunk<N> (embeddings only)
uv run python scripts/release_check.py --help   # release gates verdict (ADR 0016); exit 0 = ready
uv run python scripts/save_replay.py --help     # record replay/sample-run.json (a real /ask, a few cents)
uv run python scripts/export_site_replay.py --site-dir ../portfolio-site   # replay -> site events + figure PNGs
uv run pre-commit install   # one-time: run lint/format/mypy/tests automatically before each commit
uv run pytest tests/test_api.py::test_health    # a single test
uv run mypy src tests scripts evals   # type check (strict)
uv run ruff check .     # lint
uv run ruff format .    # format
uv run python scripts/code_graph_overview.py docs/code-graph/graph.json   # README code-map diagram (rebuild: docs/code-graph/README.md)
uv run uvicorn multimodal_doc_rag.api:app --reload   # dev server
```
Before calling work done, run pytest, mypy, and ruff check. All of them pass right now.

## Conventions
- Python 3.12, managed by `uv`. Src layout: code lives in `src/multimodal_doc_rag/`.
- Secrets go in `.env` (gitignored). Keep `.env.example` up to date when adding config.
- **Claude must never read, print, edit or source `.env`** (or `.env.local` / `.env.*.local`) anywhere in `ai-portfolio`. This is enforced, not just requested: `Read`/`Edit` deny rules plus a Bash `PreToolUse` hook (`~/.claude/hooks/block-env-bash.sh`) in the owner's `~/.claude/settings.json`. `.env.example` stays readable. When a config value is needed, ask the owner or read it through `settings` in code.
- Downloaded source documents go in `data/` (gitignored). Fetch them with a script and never commit them. Public documents only; never personal data.
- Use `httpx2`, not `httpx`, for HTTP. Starlette's TestClient deprecated `httpx`, and httpx2 is its drop-in successor from Pydantic. Model calls go through our own thin client, not a provider SDK (see ADR 0002).
- Settings live in `config.py` (pydantic-settings) as a module-level `settings` singleton. Secrets are `SecretStr` so they never show up in logs; call `.get_secret_value()` only at the point of use. `openrouter_api_key` is optional so tests and `/health` run without it, which means model-calling code must fail fast when it's `None`.
- mypy runs in strict mode. `filterwarnings = ["error::DeprecationWarning"]` in `pyproject.toml` keeps deprecations at zero. Tests marked `db` need Postgres (skipped when unreachable); tests marked `live` call OpenRouter and only run with `-m live`. CI runs everything except `live`.
- The `/ask` response shape in `README.md` is a contract with the portfolio site, which replays `replay/sample-run.json`. Don't change the shape without updating both.

## Environment notes
- Postgres 18 + pgvector 0.8.7 runs in Docker (OrbStack) on **localhost:5433**, bound to 127.0.0.1 only. Port 5433 avoids a Homebrew Postgres on 5432. Credentials are local-dev defaults from `.env`.
- `docker/initdb/*.sql` runs only when the `pgdata` volume is first created. To re-run it, wipe the volume with `docker compose down -v` (this deletes all data).
- Postgres 18 images mount data at `/var/lib/postgresql`, not `/var/lib/postgresql/data`.
- If the repo folder is moved or renamed, `.venv` breaks because it stores absolute paths. Delete `.venv` and run `uv sync`.

## Current status (update as things change)
**Resume here:** `docs/next-steps.md` is the handoff, updated 2026-12-01. It has the file-by-file roadmap (who does each step: the owner types, decides, grades or clicks, or Claude runs), the step details, deploy notes, and sandbox notes for Claude. `main` is protected in both repos: every change goes through a PR.

**Done:** decision records 0001–0033; build-plan steps 0–14 and 16: every pipeline stage, the real ingest of both corpora, the recorded replay on the portfolio site, end-to-end `/ask` tests (text and figures), both parsers validated on the real corpus, fetch scripts; plus the step 14–16 tooling (see Build plan); pre-registered release gates and the data card (ADR 0016); the eval-validity fixes and comparison tooling (ADR 0017).

**Decided** (read the ADR before working in its area; details and rejected options are in `docs/decisions/`):
- 0001: our own retrieval pipeline, with no LangChain or LlamaIndex.
- 0002: all model calls go through OpenRouter with a capped, project-only key.
- 0003: Docker Compose locally. Build against replay first, then a capped live `/ask`.
- 0004 / 0013: SEC 10-Ks (Apple, Microsoft, J&J; Costco held out) and FAA-H-8083-25C (all chapters; ~3 held out).
- 0005: v1 handles fact, figure and concept questions; figure answers show the figure; everything is searched by default with an optional filter. **Citations use printed page labels (`page: str`).**
- 0006: EDGAR HTML is parsed by hand with BeautifulSoup; the FAA PDF uses **PyMuPDF** with our own layout rules (most figures are vector, so regions are found and rendered, not extracted).
- 0007: structure-aware chunks that may span pages, a deterministic context header, and a size tuned by the eval.
- 0008: a vision-model description makes each figure findable; the image itself goes to the generator when answering; decorative images are filtered; failures degrade and are reported.
- 0009: **strict zero-data-retention.** Every OpenRouter request must send `provider: {zdr: true, data_collection: "deny"}`. qwen3-embedding-8b @1024 dims, qwen3-reranker-8b with a fallback, and Claude Haiku 5.5 as the default generator. The key exists (see Build plan below); the live calls ran in the real ingest.
- 0010: psycopg 3 with raw SQL; numbered SQL migrations; an `embeddings` table keyed by model; RRF hybrid search; figures stored as `bytea`.
- 0011: evals run outside pytest; 60 dev + 20 held-out questions per corpus; an LLM judge calibrated against human grades; injection sets.
- 0012: a walking skeleton; contract tests over fake and real implementations; db tests in a rolled-back transaction; GitHub Actions + pre-commit.
- 0014: the eval judge is **`openai/gpt-6-luna`** (outside the Claude/Gemma/Qwen generator families, ZDR via Azure; a reasoning model, so the judge's output cap is 2,000 tokens).
- 0015: **hidden reasoning is off** for figure descriptions and `/ask` answers (`VISION_REASONING`, `GENERATION_REASONING`); output caps 3,000 / 1,200; the client records `finish_reason` so truncation is named. Eval compares generator reasoning on vs off.
- 0016: **governance**: NIST AI RMF + GenAI Profile (AI 600-1) for structure, OWASP LLM Top 10 (2026) for security controls. **Release gates are pre-registered** in `evals/gates.toml`, pinned by `tests/test_evals_gates.py`, and frozen once the dev baseline exists (a change needs a superseding ADR). The gates bind only on the held-out final run; `scripts/release_check.py` exits non-zero unless every gate passes, and missing evidence counts as "not measured", which blocks. Artifacts live in `docs/governance/`: the data card is done; the control matrix and risk register are drafted (owner review pending; evidence and ratings get filled in from the eval); the system card comes after the held-out run. In the control matrix, never mark a deployment control implemented before it exists.

- 0017: **eval validity** (amends 0011 and 0016; thresholds unchanged). The judge is sent the figure images the generator saw (`PipelineRun.figures`), and `calibrate_judge.py grade` shows them to the owner. **Binding runs search every document**; `--corpus-filter` is a comparison. `gates.toml` has an `[evidence]` table of minimums (15 answerable held-out per corpus, 3 unanswerable, 25 hand grades, 12 direct and 5 reached indirect attacks), and injection runs must match the final run's models and settings. Comparison indexes live in their own databases (`rag_chunk<N>`), never in `rag`. The LLM-written-header comparison is deferred.
- 0018: **gold set drafting.** Haiku drafts (the same-model risk is accepted and recorded); `phak-index` and `phak-front` never seed drafts; FAA dev = 12 figure questions (became 13, Claude-drafted and owner-verified: 0022) + 48 drafted, 10-K dev = 60 drafted. Drafts must name the company and fiscal year; the drafter turns reasoning off; unanswerable sources are a random subset, not the tail of the sample. Held-out is not drafted yet. *Proposed, not decided:* over-draft and hand-add 1–2 unanswerables per corpus, since `plan_counts(20)` gives 2 per corpus against a pooled minimum of 3.
- 0020: **the dev gold set was reviewed by Claude, not the owner** (demo shortcut, owner's call; amends 0011/0018 for dev only). FAA by Opus 5.5, 10-K by Sonnet 5.5 subagents; every item is tagged `reviewer=...` in `notes`. Calibration hand grades must still be the owner's. Held-out review is decided in 0021 (the owner reviews every item).
- 0021: **Fly.io + Neon** hosting; **question text is never logged** (no setting turns it on); the **owner reviews every held-out item**; **injection items are reviewed by Claude** with an owner spot-check.
- 0022: **the FAA figure questions were drafted by Claude (Opus 5.5) and verified by the owner** (amends 0011/0018). Stored as `origin: llm_draft`, `status: verified`, notes tag `drafter=claude-opus-5-5, verifier=owner`. 13 kept (`faa-dev-049`..`061`). Tolerances on chart reads are written in words, because `numeric_match` needs every digit in the reference.
- 0023: **pre-deploy security review** (C38–C43). Bodies over 8 KB get 413 and a missing `Content-Length` gets 411; security headers on every response; `/docs`, `/redoc`, `/openapi.json` only with `API_DOCS=true`; DB pool timeout gives 503; `fly.toml` keeps one machine always on (the spend cap and limits are in memory) and limits concurrency; production uses its own OpenRouter key with its own credit limit; Actions pinned to commit SHAs, Dependabot on; `main` changes only through a PR with passing CI. See `SECURITY.md`.
- 0019: **calibration is tied to one judge** (amends 0011 and 0016). Each run records a judge fingerprint (hash of model, output cap and the rendered prompt); calibration grades copy it, and `release_check.py` blocks when it is missing or differs from the final run's. So: settle the judge prompt, then calibrate, then don't touch the judge before the held-out run.
- 0024: **concept ownership and governance crosswalks** (builds on 0016, does not supersede it). Agents write boilerplate only; the owner writes the core concepts, and existing concept code is never overwritten. Each concept has a study guide in `docs/concepts/` (link-checked by a test); gaps are `TODO(human)` stubs in new files. NIST stays the anchor; ISO/IEC 42001 and GDPR crosswalks are added for awareness. `gates.toml` is unchanged.
- 0025: **refusal, option (d)** (amends 0024 for this stub: the owner chose, Claude wrote the code). `decide_refusal` runs twice in `RagPipeline.run`: before generation it refuses on no passages or a top reranker score below `RERANK_FLOOR` (0.10, confirmed on dev 2026-12-01: 11/11 unanswerables refused, 0/107 answerables, lowest answerable top score 0.53); after generation a non-IDK answer with no valid citation becomes IDK. The floor is skipped on the reranker fallback path (RRF scores) and with `--no-rerank`.
- 0026: **mask phone-number-like strings for the reranker.** A provider content filter (`403 ... [PHONE]`) blocked rerank requests whose candidates held NOTAM date-time groups, FAA contact numbers or 10-K cover-page phone numbers, so those questions silently fell back to RRF order. `models/redact.py::mask_phone_like` masks the query and documents sent to the reranker only; the generator and citations keep the original text. Symptom if it recurs: scores of exactly 1/61, 1/62, ... in a report.
- 0027: **MRR and nDCG@k, report only** (amends 0024 for this stub: Claude wrote it at the owner's request). Multiple gold pages are **alternatives** (where the answer repeats), so a question has one relevant item and nDCG@k = 1 / log2(1 + first-hit rank). Shown as MRR@k / nDCG@k columns at k = recall_k; never gates.
- 0028: **the judge grades against what the question asks** (reference detail the question doesn't ask for is not required). Fingerprint `0b2fb3f08bbe`; the judge prompt is now fixed for the baseline, calibration and the held-out run. Framing-sentence and figure text-vs-image clarifications were deferred to calibration.
- 0029: **weighted kappa (quadratic) and a 95% bootstrap interval on kappa**, shown beside the `judge_kappa` gate in `calibrate_judge.py agreement`; never the gate. One core (`agreement_stats._kappa`) with nominal / linear / quadratic weights; nominal reproduces `cohens_kappa`.
- 0030: **dev baseline follow-ups** (`evals/reports/20261201T183141Z-baseline.md`, 2026-12-01; `gates.toml` frozen since). Held-out review lists every page whose text states a key fact of the reference, including pages across a page break; 19 such pages were added to 18 dev items after the baseline (tagged, so dev citation accuracy is optimistic now). Generator prompt rule 7: trust a figure's image over its machine-written description. `faa-dev-049` names Figure 12-9. Reports record `stage_ms` and `rerank_fallback`.
- 0031: **figure text and resolution tested, neither adopted.** Caption-only with the image (`GENERATION_FIGURE_TEXT=caption`, `--figure-text`) scored worse on the 13 figure questions (correctness 0.73 vs 0.85), so `description` stays the default. Re-rendering at 300 dpi did not fix `faa-dev-061`. `057`/`061` remain known figure failures for the system card.
- 0032: **two hand-added unanswerable held-out items per corpus** (amends 0018): 8 unanswerables against a pooled minimum of 3; written by Claude, absence unverified, owner reviews.
- 0033: **`X-AI-Generated: true` header on every `/ask` 200** (EU AI Act Art. 50(2); CORS exposes it; body contract unchanged) and **uvicorn `--no-access-log`** so visitor IPs stay out of app logs.

`docs/concepts/` holds the concept map, 13 study guides with interview answers, and the boundary of what agents may edit. All three ADR 0024 stubs are done, written by Claude at the owner's request: `refusal.py` (ADR 0025), `rank_metrics.py` (ADR 0027) and `agreement_stats.py` (ADR 0029). The interview answers in each guide (65 in all) were drafted by Claude on 2026-12-02 at the owner's request, because this project mirrors something he already built at work; the owner should read and correct them before interviews. New governance drafts in `docs/governance/` (NIST crosswalk, ISO 42001 crosswalk, GDPR, system card, incident response, human oversight) await owner review.

**Build plan:** `docs/build-plan.md` lists the ordered, test-first steps. Tick each one off as it lands. Steps 0–13 are done. The tooling for steps 14–16 is built and tested with fakes: corpus ingest (`scripts/ingest_corpus.py`), the eval harness (`src/multimodal_doc_rag/evals/`, CLIs in `scripts/`, data and workflow in `evals/`), and the replay writer (`scripts/save_replay.py`). Every model-calling run goes through a `CostMeter` cap (`models/cost.py`). The OpenRouter key is in `.env` ($5 credit limit; our $3/$2 caps trip first). Tests never use it: `tests/conftest.py` blanks it for everything except `-m live`. **Gold set:** dev is reviewed (ADR 0020): FAA 46 verified + 2 rejected plus 13 figure questions (ADR 0022), 10-K 59 verified + 1 rejected. Held-out is drafted (44 items, all `draft`, owner to review; 4 unanswerable per corpus, ADR 0032). The injection set is reviewed (`evals/injection/REVIEW.md`: 19 direct and 9 indirect verified, 3 rejected; owner to spot-check). The text and figure judge smoke runs passed (`evals/reports/20261114T161029Z-judge-smoke.md`, `evals/reports/20261115T141659Z-judge-smoke-figures.md`; the judge's ZDR endpoint accepts images). **Next:** the owner's refusal choice (`refusal.py`, before the baseline) and the rank-metrics stub, then settle the judge prompt, the dev baseline (freezes `gates.toml`), calibration from the owner's hand grades, the held-out review and the injection runs, with the control matrix and risk register alongside (build plan step 17). Then the held-out run and release check (step 18), then deployment (step 19). Core types live in `types.py`, seams in `protocols.py`, fakes in `fakes.py`, contract suites in `tests/contracts/`.

**Deployment** (decided in ADR 0021, merged 2026-11-15): API hardening (CORS, per-IP rate limits, daily spend cap, `/stats`); Dockerfile, read-only role, deploy gate and runbook (`docs/deployment.md`); the site's ask UI with the AI notice (portfolio-site, dormant until `links.api` is set). The pre-deploy security review is done (ADR 0023). At deploy time the owner still creates the production OpenRouter key and checks per-visitor rate limiting. Still to do: the Fly and Neon accounts (owner), the flyctl version and checksum in `deploy.yml` (it fails closed until filled), then the database copy (`scripts/copy_db_to_neon.sh`) and secrets. Deployment must run `release_check.py`, so it waits for the held-out run.
