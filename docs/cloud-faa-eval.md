# Run the FAA dev eval in Codex Cloud

The saved `multimodal-doc-rag` environment needs the repository revision containing this guide,
Python 3.12 and its locked dependencies, and Docker Compose with PostgreSQL 18 and pgvector 0.8.7.
The loader starts the existing pinned Compose image and uses a dedicated database on that server.

## Configure the saved environment once

Add two non-secret runtime variables with the private release asset API URLs:

| Variable | Private GitHub asset |
|---|---|
| `FAA_SNAPSHOT_MANIFEST_URL` | Release asset API URL for `manifest.json` |
| `FAA_SNAPSHOT_DUMP_URL` | Release asset API URL for `faa-index.dump` |

Use URLs of the form `https://api.github.com/repos/OWNER/REPO/releases/assets/ASSET_ID`.

Grant `api.github.com` and `release-assets.githubusercontent.com` for the asset download and GitHub's
signed HTTPS redirect. Use a fine-grained GitHub token with **Contents: read** scoped to the private
artifact repository. Set it as the host-scoped `FAA_ARTIFACT_TOKEN` for `api.github.com` on the
asset GET routes. The loader sends the binary response header and only attaches a GitHub bearer
credential to `api.github.com`. GitHub documents the [asset API and read permission][github-assets].

Set a dedicated `OPENROUTER_API_KEY` as a host-scoped network secret for `openrouter.ai`, with a
provider-side spending limit set in OpenRouter. The eval uses POSTs to `/api/v1/embeddings`,
`/api/v1/rerank`, and `/api/v1/chat/completions`. Its preflight GETs `/api/v1/key` to confirm
spending is limited and credit remains. The runner's per-run budget is $0.25. Keep credential
values in Cloud settings and save and publish the environment settings for future tasks.
The [OpenRouter key endpoint][openrouter-key] documents the limit fields.

Keep the environment's checkout and dependency-install grants. Reuse the PostgreSQL image from
environment setup where available. This workflow needs no connection to the Mac, source PDFs,
SSH keys, or production database.

## Load, verify, and run

From a fresh Cloud workspace on the reviewed revision, run the load command twice. After the
environment's dependencies are installed, either the agent or the startup instructions can use
the same command. The command makes no model calls.

```bash
uv run --locked python scripts/load_faa_snapshot.py
uv run --locked python scripts/load_faa_snapshot.py
```

The first command prints `Restored`. The second prints `Reused` after rechecking the manifest,
embedding coverage and dimension, figure count and PNG digest. The database name contains the
dump checksum prefix. The private assets live in the gitignored checkout cache under
`data/cloud-faa/`. A failed database import rolls back its table rows, and the same command
can retry it. Concurrent loaders for the same digest wait for the database lock.

When you want the FAA latency eval:

```bash
uv run --locked python scripts/load_faa_snapshot.py --run-eval
```

This validates and loads or reuses the index, checks the provider-side spend limit, and runs
`scripts/run_eval.py --corpus faa --split dev --no-judge --budget 0.25 --label cloud-faa-latency`.
The runner prints the generated paths under `evals/reports/`:

- `<UTC timestamp>-cloud-faa-latency.md` has p95, the 8-second FAA threshold, stage distributions,
  retry totals and total reported or estimated spend.
- `<UTC timestamp>-cloud-faa-latency.json` has per-question `latency_ms`, `stage_ms`,
  `model_retries`, and `cost_usd`. Keep reports with retrieved text in the private workspace.

The FAA-only snapshot omits the SEC corpus. The December 8 Mac baseline searched both corpora,
so capture a Cloud run on the same pin before using it to compare changes. The 59 dev questions
provide a latency diagnostic. Release decisions require the held-out eval and its release gates.

## Snapshot provenance

[`evals/faa-snapshot.json`][snapshot-lock] pins the data-only archive and manifest by SHA-256
and byte size. It records migrations `0001_init` and `0002_ingest_failure_resolution`, PostgreSQL
18, pgvector 0.8.7, and `qwen/qwen3-embedding-8b@1024`. To build this snapshot, we opened the
source database read-only, copied the FAA rows for the four retrieval tables into a fresh
migrated database, and exported only those tables and their identity counters. The manifest's
21 document IDs, titles, source URLs and source hashes match the restored database. The export
contains 2,050 chunks and existing vectors, and 496 figure PNGs checked for pixel dimensions.
It contains source text, source attribution, generated descriptions and image pixels. The FAA
credits third-party contributors in the [handbook acknowledgments][faa-credits], so the assets
are stored in the approved private release.

The loader also accepts `--from-dir` for local verification with the pinned files
`faa-index.dump` and `manifest.json`. To reuse a running development Compose container, set
`COMPOSE_PROJECT_NAME` to its Compose project and pass `--existing-db`.

[github-assets]: https://docs.github.com/en/rest/releases/assets#get-a-release-asset
[openrouter-key]: https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key
[snapshot-lock]: ../evals/faa-snapshot.json
[faa-credits]: https://www.faa.gov/sites/faa.gov/files/FAA-H-8083-25C.pdf#page=5
