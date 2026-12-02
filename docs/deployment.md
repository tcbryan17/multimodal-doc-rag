# Deployment

Nothing is deployed yet. This page lists what is already built, what is left, and the order
to do it in. The deploy workflow and the database copy script are now written; what remains
is account steps only you can do. **Hosting is decided** ([ADR 0021](decisions/0021-deployment-hosting-logging-and-review-owners.md)):
Fly.io runs the API container and Neon hosts Postgres + pgvector. The pieces below are still
host-agnostic; the Fly-specific steps are written when the Fly app is created.

## What exists

| Piece | File | Control |
|---|---|---|
| API container image: multi-stage, pinned base, runs as a non-root user, `HEALTHCHECK` on `/health`, listens on `$PORT` (default 8000) | `Dockerfile`, `.dockerignore` | C31 |
| Read-only database role (SELECT on `documents`, `chunks`, `embeddings`, `figures` only) | `docker/roles/readonly_role.sql`, `tests/test_readonly_role.py` | C31 |
| Manual deploy gate: full checks, then `release_check.py`, then a pinned flyctl, `flyctl deploy` and a `/health` smoke test | `.github/workflows/deploy.yml`, `tests/test_deploy_workflow.py` | C37 |
| Database copy to Neon (dump, restore, read-only role, row-count check) | `scripts/copy_db_to_neon.sh` | C31 |
| This runbook, including monitoring and incident response | `docs/deployment.md` | C27 |
| Fly config: one always-on machine, request concurrency limit, health check, proxy and CORS settings | `fly.toml` | C40, C43 |
| Pre-deploy hardening: body size limit, security headers, docs off, pool timeout, SHA-pinned Actions, Dependabot | `api.py`, `.github/` | C38–C42 (ADR 0023) |

All of these stay **planned** in the [control matrix](governance/control-matrix.md) until a
real deployment exists and has been checked.

### Docker in five lines

- An **image** is a frozen filesystem plus a start command; a **container** is a running copy.
- The `Dockerfile` has two stages: a *builder* installs dependencies with `uv`, and the final
  stage copies only the finished virtualenv. Smaller, and no build tools to attack.
- `.dockerignore` keeps `.env*`, `data/`, `private/`, `evals/` and `reports/` out of the image.
- Config and secrets are passed as **environment variables at run time**, never baked in.
- The container runs as user `app` (uid 10001), not root.

Try it locally (needs OrbStack running and the compose database up):

```bash
docker build -t mdr-api:test .
# Inside a container "localhost" is the container itself, so reach the compose database via
# the host: host.docker.internal works on OrbStack and Docker Desktop.
docker run --rm -p 8000:8000 \
  -e DATABASE_URL=postgresql://rag:rag-dev-only@host.docker.internal:5433/rag \
  mdr-api:test
curl localhost:8000/health        # {"status":"ok"}
```

## What is left, in order

Why this order: the database must exist and be loaded before the app can start, the app's
secrets must exist before the first deploy, and the deploy workflow refuses to deploy until
the release check passes, so it goes last.

1. **Create the accounts (owner).** A Fly.io app (`flyctl apps create <name>`, or the
   dashboard) and a Neon project. Neon supports Postgres 18 and pgvector 0.8; check the
   versions on its extensions page. Create the Neon project in a region near the Fly region.
2. **Set the repository values (owner).** Settings > Secrets and variables > Actions:
   - variable `FLY_APP_NAME`: the Fly app name;
   - secret `FLY_API_TOKEN`: from `flyctl tokens create deploy --app <name>` (a deploy token
     limited to this one app, not your account token);
   - secret `RELEASE_CHECK_DATABASE_URL`: the **read-only** Neon URL (known after step 3, so
     add it then).
   Optional but recommended: Settings > Environments > `production` > required reviewers,
   so every deploy waits for your click.
3. **Copy the database (Claude or owner, on the owner's machine).** The corpus is ingested
   locally; you copy it, with no re-ingest and no model credit:

   ```bash
   docker compose up -d --wait
   export TARGET_DATABASE_URL='<Neon admin URL from the console>'   # never as an argument
   scripts/copy_db_to_neon.sh --dry-run    # shows the plan only
   scripts/copy_db_to_neon.sh
   ```

   It dumps, restores, creates the read-only role from `docker/roles/readonly_role.sql`,
   checks pgvector, and compares row counts (it fails if they differ). The read-only
   password is saved to `./rag_readonly.password` (mode 600): build the read-only URL from
   it, put it in the secret stores, then delete the file.
4. **Set the Fly secrets** (values never go in the repo):

   ```bash
   flyctl secrets set --app <name> \
     DATABASE_URL='postgresql://rag_readonly:<password>@<neon-host>/rag?sslmode=require' \
     OPENROUTER_API_KEY='<the separate production key>' \
     STATS_TOKEN='<random string, optional>'
   ```

   Use Neon's direct (non-pooled) host for `DATABASE_URL`: the app keeps its own pool of 4.
5. **Pin flyctl in the workflow (owner, once).** In `.github/workflows/deploy.yml`, fill
   `FLYCTL_VERSION` and `FLYCTL_SHA256` in the "Install flyctl" step from the release page
   (https://github.com/superfly/flyctl/releases, file `flyctl_<version>_checksums.txt`, the
   line for `Linux_x86_64.tar.gz`). Until you do, the step fails on purpose. We download and
   hash-check flyctl by hand because the repo only allows GitHub-owned actions plus
   `astral-sh/setup-uv`.
6. **Run the Deploy gate workflow** (Actions > Deploy gate > Run workflow, with the held-out
   evidence). It runs checks, the release check, then installs flyctl, deploys, and curls
   `https://<name>.fly.dev/health` until it gets 200. It only works after the held-out run.
7. **Check per-visitor rate limiting** (below), then set up monitoring (C27) and set
   `links.api` in the portfolio site.

Also built and tracked in the matrix: per-IP rate limits, a daily spend cap,
CORS and `/stats` (C26/C27); the question-logging policy (C20,
below: never logged); the EU AI Act Art. 50 AI notice and answers rendered as text only (the
portfolio site's ask UI, dormant until the API URL is set).
On Fly, `TRUSTED_PROXY_HOPS=1` is set in `fly.toml` (one platform proxy), or every visitor
would share one rate-limit bucket. **Check it after the first deploy:** send 6 `/ask` requests
in a minute from one network and confirm the 6th gets 429, then confirm a request from a
different network (e.g. your phone on mobile data) still gets through. If everyone is limited
together, the hop count is wrong. If nobody is ever limited, `X-Forwarded-For` is being
trusted too far.

## Copy the database from local to production

`pg_dump` writes the database to a file; `pg_restore` loads it elsewhere. This copies the
rows that already exist, embeddings included, so there are no model calls and no cost.

Use a `pg_dump` that matches the server's major version (the local server is Postgres 18;
a Homebrew `pg_dump` 14 will refuse). Running it inside the compose container guarantees a
match:

```bash
# 1. Dump the local database to a custom-format file (compressed, restorable selectively).
#    --no-owner/--no-acl: don't copy local user names or grants; the new server sets its own.
docker compose exec -T db pg_dump -U rag -d rag --format=custom --no-owner --no-acl > rag.dump

# 2. On the production server, enable pgvector once if the host does not do it for you:
psql "$PROD_ADMIN_URL" -c 'CREATE EXTENSION IF NOT EXISTS vector;'

# 3. Restore. --exit-on-error stops at the first problem instead of half-loading.
#    Use a pg_restore of version >= the dump's (e.g. from a postgres:18 container if needed).
pg_restore --no-owner --no-acl --exit-on-error -d "$PROD_ADMIN_URL" rag.dump

# 4. Sanity check: row counts match the local database.
psql "$PROD_ADMIN_URL" -c 'SELECT (SELECT count(*) FROM documents) d, (SELECT count(*) FROM chunks) c, (SELECT count(*) FROM embeddings) e, (SELECT count(*) FROM figures) f;'
```

The dump includes `schema_migrations`, so the restored database is already at the right
schema version; running `python -m multimodal_doc_rag.db.migrate` afterwards is a no-op.
The dump contains the whole corpus index (public documents only) and no secrets, but treat
`rag.dump` as large and delete it when done. The comparison databases (`rag_chunk<N>`,
`rag_eval`) are not needed in production.

## The read-only role

The API only reads. Create a role that can only read, so a bug or injection that reached SQL
cannot change data (control C31). Run once per database, as an admin, after the restore:

```bash
psql "$PROD_ADMIN_URL" \
  -v ro_password="$(openssl rand -base64 24 | tr -d '/+=')" \
  -f docker/roles/readonly_role.sql
```

The password is generated at run time and never committed. Copy it straight into the host's
secret store (below); you cannot read it back from Postgres. The role is named
`rag_readonly` (override with `-v ro_role=...`). It can `SELECT` from `documents`, `chunks`,
`embeddings` and `figures` and nothing else; `tests/test_readonly_role.py` proves it.

**How the API uses it:** the API reads one setting, `DATABASE_URL`. In production set it to
the read-only login, not the admin one:

```
DATABASE_URL=postgresql://rag_readonly:<password>@<prod-host>:5432/rag
```

Keep the admin/owner URL out of the running service. Use it only for restores, migrations
and ingest, from your machine. The same read-only URL also works as the CI secret
`RELEASE_CHECK_DATABASE_URL`, since the release check only reads figure counts.

If a future migration adds a table the API must read, add it to the `GRANT SELECT` line in
the script and re-run it (it is idempotent).

## Security settings (ADR 0023)

- **The machine stays up.** `fly.toml` sets `auto_stop_machines = "off"` and
  `min_machines_running = 1`, because the spend cap and rate limits live in memory and a
  restart forgets them. Don't scale past one machine without moving them to a shared store.
- **API docs are off.** `/docs`, `/redoc` and `/openapi.json` return 404 unless `API_DOCS=true`.
  Turn it on only locally.
- **Body size and concurrency.** Bodies over `MAX_BODY_BYTES` (8 KB) get 413. Fly holds
  requests past 8 per machine at its edge, and a request that can't get a database connection
  within `DB_POOL_TIMEOUT_S` (5 s) gets 503.
- **Repository.** `main` only changes through a pull request with passing CI. Secret
  scanning with push protection, Dependabot alerts and private vulnerability reporting are on.
  Actions are pinned to commit SHAs. See `SECURITY.md`.

## Secrets

Set these in the host's **secret store** (or the platform's "environment variables"
screen marked secret), never in the repo, the image or a committed file:

| Variable | Value |
|---|---|
| `DATABASE_URL` | the read-only URL above |
| `OPENROUTER_API_KEY` | a **separate production key**, created only for the live API, with its own small credit limit set in the OpenRouter dashboard (C22, C43). The in-app daily cap is per process; this limit is the hard ceiling on what an abuser can spend, and keeping it separate means a drained or revoked production key never stops ingest or evals |

Other settings (model IDs, caps) have safe defaults in `config.py`; see `.env.example` for
the list. In GitHub, add `RELEASE_CHECK_DATABASE_URL` as a repository (or environment) secret
for the deploy workflow.

## CORS origin

Browsers only let the portfolio site call the API if the API allows that site's origin.
Allow exactly the site's origin, not `*`: set `CORS_ALLOW_ORIGINS=https://tcbryan17.github.io`
in the host's configuration (read by `config.py`; empty means no CORS). Confirm with a browser
request from the real site.

## The release check gate

`.github/workflows/deploy.yml` is started by hand (**Actions > Deploy gate > Run workflow**)
and asks for the evidence: the held-out final report, the direct and indirect injection
reports, and the calibration name. It runs lint, types and tests, then
`scripts/release_check.py`. A non-zero exit (a failed gate or missing evidence) fails the
job, and the deploy step after it never runs. The verdict file is attached to the run as an
artifact. The deploy steps (pinned flyctl, `flyctl deploy --remote-only`, `/health` smoke test) run
only after the release check, inside the `production` environment. The check can only pass after the held-out final
run (build plan step 18).

## Monitoring and incident response (C27)

### What to watch

Check these daily at first (a host dashboard or a small script over logs/provider data):

- **Spend per day.** OpenRouter's activity page for the production key is the source of
  truth. Compare against the expected cost per question (gate: mean at most $0.005). A jump
  means abuse or a retry loop.
- **Error rate.** Share of `/ask` responses that are 5xx. 503 means the key is missing or
  disabled, 502 means the model provider failed (the API never returns a bare 500 by design).
  Sustained 502s usually mean the provider is down or the key hit its limit.
- **"I don't know" rate.** A sudden rise suggests retrieval is broken (wrong or empty
  database, missing embeddings); a sudden fall to near zero could mean the model is
  answering things it should refuse. Compare against the held-out run's rate.
- Host health: the container's `/health` check and restart counts.
- `GET /stats` (bearer `STATS_TOKEN`; 404 when unset) returns the counters: requests, errors,
  "I don't know" answers, latency and today's spend. It never holds question text.

### Cutting spend fast (in this order, stop when spend stops)

1. **Disable or rotate the production OpenRouter key** in the OpenRouter dashboard. This
   stops spending within seconds, whatever state the app is in; `/ask` then answers 503.
   Create a new key and update the host's secret only after the cause is understood.
2. **Scale the service to zero** (or stop it) in the host's dashboard.
3. Lower the key's credit limit to the amount you are willing to lose.
4. Tighten `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY` and `DAILY_SPEND_CAP_USD` (C26)
   before turning things back on.

### Who to contact

The project owner (tcbryan17) is the only responder: GitHub issues on the repository, or the
contact on the owner's portfolio site. Record the host's and OpenRouter's support pages here
once they are chosen.

### After an incident

Write down what happened, how it was noticed, and what changed in a short note under
`docs/governance/` (and update the risk register if a risk was realised). Rotate any secret
that may have been exposed.

## Question logging (C20): decided, never logged

Visitors' question text is **never logged** (ADR 0021), and no setting turns it on
(`test_question_text_is_never_logged`). Logs and `/stats` carry counts, latency, spend, and
error and "I don't know" rates only. Check what the host's own request logs keep: `/ask` is a
POST, so the question is in the body, not the URL, and should not appear in them.
