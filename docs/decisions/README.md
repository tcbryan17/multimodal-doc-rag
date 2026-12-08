# Architecture Decision Records

One short file per significant decision, numbered in order (`0001-short-title.md`). Write a record when the decision changes the system's shape or would be costly to reverse. Skip small choices.

A record is never edited after the fact. If a decision changes, write a new record that supersedes the old one, and update the old record's status.

## Template

```markdown
# NNNN. Title

- **Status:** Proposed | Accepted | Superseded by NNNN
- **Date:** YYYY-MM-DD

## Context
The problem and the constraints that matter here.

## Options considered
- **Option A**: pros / cons
- **Option B**: pros / cons

## Decision
What we chose.

## Why
The reasoning, including what we're trading away.

## Consequences
What this makes easier or harder later, and what would make us revisit it.
```

## Index
| # | Decision | Status |
|---|----------|--------|
| [0001](0001-hand-rolled-retrieval.md) | Write our own retrieval pipeline (no LangChain/LlamaIndex) | Accepted |
| [0002](0002-openrouter-for-all-model-calls.md) | Route all model calls through OpenRouter | Accepted |
| [0003](0003-docker-local-and-live-demo.md) | Docker Compose locally; replay first, then a capped live demo | Accepted |
| [0004](0004-corpora-10k-and-faa-handbook.md) | Corpora: SEC 10-Ks and the FAA Pilot's Handbook | Accepted |
| [0005](0005-ux-and-ask-contract.md) | User experience and the `/ask` contract | Accepted |
| [0006](0006-parsing.md) | Parsing: hand-rolled HTML for EDGAR; PyMuPDF for the PDF | Accepted (PDF: PyMuPDF) |
| [0007](0007-chunking.md) | Chunking: structure-aware, page-spanning, deterministic context headers | Accepted |
| [0008](0008-image-handling.md) | Image handling: describe for retrieval, send the image for answering | Accepted |
| [0009](0009-models-and-privacy.md) | Models and privacy: strict zero data retention | Accepted |
| [0010](0010-database-access-schema-search.md) | Database access, schema and hybrid search | Accepted |
| [0011](0011-eval-methodology.md) | Eval methodology | Accepted (amended by 0017, 0019, 0020) |
| [0012](0012-testing-strategy-and-ci.md) | Testing strategy and CI | Accepted |
| [0013](0013-corpus-specifics.md) | Corpus specifics | Accepted |
| [0014](0014-judge-model.md) | The eval judge model: GPT-6 Luna | Accepted |
| [0015](0015-reasoning-off-and-output-caps.md) | Hidden reasoning off for figure descriptions and answers; truncation detected | Accepted |
| [0016](0016-governance-and-release-gates.md) | Governance: NIST AI RMF + OWASP mapping, pre-registered release gates | Accepted (amended by 0017, 0019) |
| [0017](0017-eval-validity.md) | Eval validity: the judge sees figure images, binding runs are unfiltered, evidence minimums | Accepted |
| [0018](0018-gold-set-drafting.md) | Drafting the gold set: source documents, figure share, drafter model, sampling fixes | Accepted (amended by 0020, 0022, 0032) |
| [0019](0019-calibration-tied-to-judge.md) | Calibration is tied to one judge configuration (fingerprint checked at release) | Accepted |
| [0020](0020-dev-gold-set-reviewed-by-claude.md) | The dev gold set is reviewed by Claude, not the owner (demo shortcut) | Accepted |
| [0021](0021-deployment-hosting-logging-and-review-owners.md) | Deployment on Fly.io + Neon; question text never logged; owner reviews held-out, Claude reviews injection | Accepted |
| [0022](0022-figure-questions-drafted-by-claude.md) | The FAA figure questions are drafted by Claude and verified by the owner | Accepted |
| [0023](0023-pre-deploy-security-review.md) | Pre-deploy security review and hardening | Accepted |
| [0024](0024-concept-ownership-and-governance-crosswalks.md) | Concept ownership (study guides, TODO(human) stubs) and governance crosswalks (NIST tags, ISO 42001, GDPR) | Accepted |
| [0025](0025-refusal-policy.md) | Refusal: a reranker-score floor before generation and a citation check after (option d) | Accepted |
| [0026](0026-mask-phone-like-strings-for-reranker.md) | Mask phone-number-like strings in the reranker's input (a provider content filter blocked those requests) | Accepted |
| [0027](0027-rank-metrics.md) | Rank-aware retrieval metrics (MRR, nDCG@k), report only; multiple gold pages are alternatives | Accepted |
| [0028](0028-judge-grades-against-the-question.md) | The judge grades against what the question asks, not the whole reference; prompt fixed before the baseline | Accepted |
| [0029](0029-agreement-statistics.md) | Weighted kappa and a bootstrap interval reported beside the calibration gate | Accepted |
| [0030](0030-baseline-follow-ups.md) | Dev baseline follow-ups: complete gold pages, trust the image over its description, stage timings in reports | Accepted |
| [0031](0031-figure-text-and-resolution-tested.md) | Caption-only figure text and higher render resolution tested; neither adopted (descriptions help most figures) | Accepted |
| [0032](0032-extra-heldout-unanswerables.md) | Two hand-added unanswerable held-out items per corpus, so rejecting some does not block the release | Accepted |
| [0033](0033-ai-marking-header-and-no-access-log.md) | Art. 50(2) marking with an `X-AI-Generated` header on every `/ask` 200; uvicorn access log off | Accepted |
| [0034](0034-cloud-faa-snapshot.md) | Private, pinned FAA snapshot for Cloud dev evals | Accepted |
