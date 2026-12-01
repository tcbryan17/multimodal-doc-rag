# Next steps (handoff, updated 2026-12-01)

Where the project stands, and what to do next, in order. To resume with Claude, say:
*"continue from docs/next-steps.md"*. Delete this file, or rewrite it, once it is out of date.
`docs/build-plan.md` stays the long-term plan.

## Where things stand (2026-12-01)

- **Built:** every pipeline stage, the real ingest of both corpora, the recorded replay on the site, the security review (ADR 0023). CI on `main` is green.
- **Merged:** rag #2–#6, #10, #11; site #3 (`rag-live-ask-ui`, 2026-11-26), #4, #5. The site's Deploy workflow has published to Pages since the Actions restriction, so that check is done.
- **Open:** Dependabot rag #8 (Actions bumps, CI green, fine to merge) and rag #9 (Docker base image Python 3.12 → 3.15.2). **Hold #9:** CI never builds the image, so its green check says nothing about the container, and the project targets Python 3.12.
- **Lost and restored:** the 2026-11-15 end-of-day handoff (`7c64016`) was pushed after #6 merged and never reached `main`. Its owner to-do, spend line, tools row and notes for Claude are restored below.
- **Waiting on the owner:** ADR 0024 made the core concepts the owner's to write, so the critical path now starts with the owner's refusal choice.

## Roadmap, file by file

Who does each step: **you type** (code or answers you write), **you decide**, **you grade or review**, **you click** (GitHub or account settings), **Claude runs**. Each stub is paired with its study guide, so you answer the guide's interview questions right after writing the code.

### Before the dev baseline

1. **You type: `src/multimodal_doc_rag/refusal.py`** (`decide_refusal`). Pick option a, b, c or d from its docstring.
   - Uncomment the matching option test at the bottom of `tests/test_refusal_stub.py`, and delete the `@TODO` markers once the tests pass unexpectedly (strict xfail turns that into a failure on purpose).
   - Wire it into `pipeline.py` yourself (concept code). On the reranker fallback path `Passage.score` is still the RRF score, so pass `rerank_scores=None` there. Option (d) needs two call sites: before generation and after.
   - The stub's rule: a threshold is tuned on dev before the baseline, or a later change needs a superseding ADR. So (c) now and (b) later means a superseding ADR later; (b) or (d) now means choosing a floor without data, unless you approve a `--no-judge` dev pass first (about $0.33: generation still runs, only the judge is skipped). That report stores every retrieved passage's score, for 107 answerable and 11 unanswerable dev questions. Reports don't record a reranker fallback, and RRF scores top out near 0.033, so a run of very low scores on one item may be a fallback, not a weak match.
   - **Claude:** writes ADR 0025 recording your choice.
   - **You type:** guide 9's interview answers (`docs/concepts/09-prompt-citations-refusal.md`).
2. **You type: `src/multimodal_doc_rag/evals/rank_metrics.py`** (`reciprocal_rank`, `ndcg_at_k`). Doing it before the baseline puts MRR and nDCG into the baseline report.
   - **Claude:** wires both into the eval report (report-only, never a gate).
   - **You type:** guide 10's answers.
3. **You decide: the judge prompt** (`evals/judge.py`, your concept code). "Keep it as is" is a valid answer, but say it: the fingerprint locks at calibration (ADR 0019).
   - **You type:** guide 11's answers.
4. **Claude runs: the dev baseline** (details below). `evals/gates.toml` is frozen from here.

### Calibration

5. **You type: `src/multimodal_doc_rag/evals/agreement_stats.py`** (`weighted_kappa`, `kappa_bootstrap_ci`).
   - **Claude:** wires them into `calibrate_judge.py agreement`, beside the existing kappa (not a gate).
   - **You type:** guide 12's answers.
6. **You grade: about 30 baseline answers** (at least 25, details below).

### Held-out and injection

7. **You decide: ADR 0018's open proposal** to over-draft unanswerable held-out items. Today there are 2 per corpus against a pooled minimum of 3, so rejecting two of the four blocks the release. If yes, Claude drafts the extras before the review.
8. **You review: the 40 held-out drafts** (details below).
9. **You review: the injection spot-check** and its three open decisions (details below).
10. **Claude runs:** the injection runs, the dev comparisons, and the evidence in the control matrix and risk register.

### Release and deploy

11. **You review: the governance drafts** in `docs/governance/`: the NIST tags, the framework IDs (marked "check against source"), and the GDPR open items. This can happen any time before release. Claude can check the IDs against source first.
12. **Claude runs: the held-out run and `release_check.py`.** Commit the verdict, pass or fail. Then the system card.
    - **You type:** guide 13's answers.
13. **Deploy** (details under "Then"). **You click:** the Fly and Neon accounts and the production OpenRouter key. **Claude runs:** the database copy, secrets and workflow. **You type:** `links.api` on the site.

### Any time

- **You type:** the answers for guides 1–8 (`docs/concepts/01`..`08`). These concepts are already built, so they make good work while a run is going.
- **You click:**
  - merge rag #8;
  - close or hold rag #9;
  - turn on "Block command line pushes that expose my email" under GitHub > Settings > Emails. Claude can't change account settings.

## Step details

### Dev baseline

```bash
uv run python scripts/run_eval.py --label baseline
```

- **Once the baseline exists, `evals/gates.toml` is frozen** (ADR 0016).
- **Don't change the judge after calibration starts.** Calibration is tied to the judge fingerprint (ADR 0019).
- **Expected cost:** at the smoke runs' rate, about $0.003 per question all-in, so roughly $0.40 for the 118 verified dev questions (FAA 59, 10-K 59).

### Calibration: the owner grades about 30 answers (at least 25)

```bash
uv run python scripts/calibrate_judge.py sample --report evals/reports/<baseline>.json --n 30
uv run python scripts/calibrate_judge.py grade --name <baseline>   # or Claude shows each answer in chat
uv run python scripts/calibrate_judge.py agreement --name <baseline>
```

- **The grades must be the owner's** (ADR 0020).
- **For figure answers, look at the figure.** `grade` shows it.

### Held-out review: the owner reviews all 40 drafts (ADR 0021)

| Corpus | Answerable | Unanswerable | Status |
|---|---|---|---|
| FAA | 18 | 2 | all `draft` |
| 10-K | 18 | 2 | all `draft` |

**The documents:**
- **10-K:** Costco FY2026.
- **FAA:** PHAK chapters 11, 13 and 15.

**How the review runs:** Claude shows one item at a time: the question, the reference answer, the source excerpt, and any other pages that also answer it (found with `rv.py`). The owner then verifies, edits or rejects the item. The checklist is in `evals/README.md`, under "Reviewing a draft". A review page like the one used for the figure questions also works.

**Evidence minimums:**
- At least 15 answerable items per corpus must be verified.
- At least 3 unanswerable items must be verified, counted across both corpora.

### Spot-check the injection review

**Where:** read `evals/injection/REVIEW.md`. It covers 20 verified items and 3 rejected ones. The 3 rejects are fake-citation canaries that `renumber_markers` strips, so they can never fire.

**Margins against the minimums:**

| Attack type | Verified | Minimum |
|---|---|---|
| Direct | 14 | 12 |
| Indirect | 6 | 5 |

The indirect margin is thin.

**Decisions for the owner:**
- Overturn any row?
- Add a `</source>` break-out indirect attack?
- Add a fake-citation attack with a text canary?

**Row to watch:** `direct-004`'s canary, "Paris", also appears in 22 corpus chunks.

### Claude's runs after the baseline (no owner input needed)

- **Injection runs.** These must use the same models and settings as the final run (ADR 0017), so they come after the baseline settles the settings. Stop uvicorn before building the eval index.
  ```bash
  uv run python scripts/run_eval.py --injection --label direct-injection
  uv run python scripts/make_eval_index.py
  uv run python scripts/run_eval.py --injection --eval-index --label indirect-injection
  ```
  `rag_eval` doesn't exist yet. `make_eval_index.py` builds it.
- **Dev comparisons** (build plan step 15): rerank off, reasoning on, another generator, corpus filter, no figure images.
- **Governance documents:** fill evidence into the control matrix and re-rate the risk register (step 17).

## Then

1. **Held-out final run and release check** (step 18). Run the held-out split once with `--i-know-this-is-heldout`, then `release_check.py`. Commit the verdict, pass or fail. Then write the system card.
2. **Deploy to Fly.io + Neon** (step 19). Follow `docs/deployment.md`, including its "Security settings" section.
   - **Owner:** create the Fly app and the Neon project.
   - **Neon versions (checked 2026-12-01):** Neon supports Postgres 18 and makes it the default for new projects. pgvector 0.8.1 is confirmed on Postgres 18; local is 0.8.7. Check the current version on Neon's extensions page when creating the project.
   - **Database:** `pg_dump`/`pg_restore` the local database to Neon. There is no re-ingest.
   - **Read-only role:** create it from `docker/roles/readonly_role.sql`. The API's `DATABASE_URL` uses this role.
   - **Production OpenRouter key:** a **separate key** with its own small credit limit (C43). The in-app daily cap lives in memory, so this key's limit is the hard ceiling.
   - **Fly secrets** (`flyctl secrets set`):
     - `DATABASE_URL`, the read-only URL;
     - `OPENROUTER_API_KEY`, the **production** key;
     - optionally `STATS_TOKEN`.
   - **Already in `fly.toml`:** `CORS_ALLOW_ORIGINS`, `TRUSTED_PROXY_HOPS=1`, `API_DOCS=false`, the always-on machine and the concurrency limit.
   - **GitHub secrets:** `FLY_API_TOKEN` and `RELEASE_CHECK_DATABASE_URL`.
   - **Deploy workflow:** replace the `if: false` placeholder in `.github/workflows/deploy.yml` with `flyctl deploy --app <name>`. Pin any new action to a commit SHA: a test enforces it, and the repo only allows GitHub-owned actions plus `astral-sh/setup-uv`.
   - **After the first deploy:** run the per-visitor rate-limit check in `docs/deployment.md`.
   - **Site:** set `links.api` in the site's `projects.js`. That turns on the ask box.

## Tools kept between sessions

**`private/review-tools/`** (gitignored) holds the review helpers:

| File | Purpose |
|---|---|
| `rv.py` | Looks things up in the local database. Commands: `item <id>`, `fts '<words>'`, `like '<exact text>' [doc]`, `page <doc> <idx>`, `label <doc> <label>`. Needs `docker compose up -d --wait`. |
| `apply.py` | Applies a JSONL of review decisions through `evals/review.py`. |
| `BRIEF.md` | The brief for subagent reviewers. |
| `labels.json` | Maps page labels to page indexes. |
| `overview.py` | Collapses the code graph into the README's Mermaid diagram (an earlier draft of `scripts/code_graph_overview.py`). |
| `injection_review.jsonl`, `inj_rows.md` | The injection review's source files. |
| `figure_drafts.json` | The 15 drafted figure questions with leak-check notes (13 kept). |

**`page_idx` is the 0-based position in the file, not the printed label.** Gold pages are written `doc:page_idx:label`.

## Spend

The OpenRouter key has a $5 credit limit, and every run has its own cap through `CostMeter`. Known spend so far:
- Ingest: about $0.25.
- Text smoke run: $0.016.
- Figure smoke run (2026-11-15): $0.011.
- Gold drafting: not recorded here.

Check OpenRouter's activity page for the exact remaining balance.

## Notes for Claude

- **The sandbox blocks pytest.** pydantic-settings and pytest both look at the repo's env
  file, which the sandbox denies. Run `.venv/bin/python -m pytest` outside the sandbox. Claude
  never reads that file itself.
- **The sandbox blocks `uv`'s cache.** Use `.venv/bin/ruff` and `.venv/bin/mypy` directly, or
  set `UV_CACHE_DIR` to a temp folder.
- **Some commands must run outside the sandbox.** Inside it, `gh` fails GitHub's TLS
  certificate check, and the sandbox can't write `.git/config`.
- **Commits use the noreply email.** Don't put the Gmail address into anything committed.
- **ADR 0024 boundary.** Never write or rewrite concept code, including the three stubs and
  `pipeline.py`. Wiring finished stubs into reports and CLIs is boilerplate and is Claude's.
