#!/usr/bin/env bash
# Copy the local `rag` database (documents, chunks, embeddings, figures) to Neon.
#
# Why: the corpus is already ingested and embedded locally. Copying the rows costs no model
# credit and avoids re-ingesting. See docs/deployment.md ("Copy the database").
#
# Usage:
#   export TARGET_DATABASE_URL='postgresql://...'   # Neon ADMIN/owner URL, from the Neon console
#   scripts/copy_db_to_neon.sh --dry-run             # print the plan only; touches nothing
#   scripts/copy_db_to_neon.sh                       # do it
#
# The target URL is read from the environment only. It is never an argument, never echoed,
# and never written to disk. Needs the local compose database running (`docker compose up -d
# --wait`): pg_dump / pg_restore / psql run INSIDE that container, so their version matches
# the server (Postgres 18) whatever is installed on this machine.
#
# Optional: RO_PASSWORD (reuse a password; otherwise a random one is generated),
#           RO_PASSWORD_FILE (where the password is saved, default ./rag_readonly.password),
#           SOURCE_SERVICE (compose service, default db), SOURCE_USER/SOURCE_DB (default rag/rag).

set -euo pipefail

dry_run=0
case "${1:-}" in
  "") ;;
  --dry-run) dry_run=1 ;;
  -h | --help)
    sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *)
    echo "unknown argument: $1 (only --dry-run is accepted)" >&2
    exit 2
    ;;
esac

service="${SOURCE_SERVICE:-db}"
src_user="${SOURCE_USER:-rag}"
src_db="${SOURCE_DB:-rag}"
pw_file="${RO_PASSWORD_FILE:-./rag_readonly.password}"
tables=(documents chunks embeddings figures)
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
role_sql="$repo_root/docker/roles/readonly_role.sql"

compose() { docker compose --project-directory "$repo_root" "$@"; }

if [ "$dry_run" -eq 1 ]; then
  cat <<PLAN
DRY RUN. Nothing will be read or changed. The real run would:
  1. Check TARGET_DATABASE_URL is set (it is not printed).
  2. pg_dump ${src_db} from compose service '${service}' (custom format) to a temp file.
  3. pg_restore it into the target with --no-owner --no-privileges --exit-on-error.
  4. Create or refresh the read-only role by running docker/roles/readonly_role.sql on the
     target (password from RO_PASSWORD, or random; saved to ${pw_file}, mode 600).
  5. Verify the pgvector extension exists on the target.
  6. Compare row counts of: ${tables[*]} between source and target; fail on any difference.
  7. Delete the temp dump.
PLAN
  if [ -n "${TARGET_DATABASE_URL:-}" ]; then
    echo "TARGET_DATABASE_URL: set"
  else
    echo "TARGET_DATABASE_URL: NOT set (the real run would stop here)"
  fi
  exit 0
fi

if [ -z "${TARGET_DATABASE_URL:-}" ]; then
  echo "TARGET_DATABASE_URL is not set (the Neon admin connection string)." >&2
  exit 1
fi
export TARGET_DATABASE_URL

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT
dump="$workdir/rag.dump"

# Run psql in the container against the target. `-e TARGET_DATABASE_URL` (no value) forwards
# the variable from this shell, so the URL never appears in a command line.
target_psql() {
  compose exec -T -e TARGET_DATABASE_URL "$service" \
    sh -c 'psql "$TARGET_DATABASE_URL" -v ON_ERROR_STOP=1 -X "$@"' sh "$@"
}

echo "1/5 dumping local ${src_db} ..."
compose exec -T "$service" pg_dump -U "$src_user" -d "$src_db" \
  --format=custom --no-owner --no-acl >"$dump"

echo "2/5 restoring into the target (enabling pgvector first) ..."
target_psql -c 'CREATE EXTENSION IF NOT EXISTS vector;' >/dev/null
compose exec -T -e TARGET_DATABASE_URL "$service" \
  sh -c 'pg_restore --no-owner --no-privileges --exit-on-error --dbname "$TARGET_DATABASE_URL"' \
  <"$dump"

echo "3/5 creating or refreshing the read-only role ..."
if [ -n "${RO_PASSWORD:-}" ]; then
  ro_password="$RO_PASSWORD"
else
  ro_password="$(openssl rand -base64 24 | tr -d '/+=')"
fi
# readonly_role.sql wants -v ro_password=...; piping a \set line first keeps the password
# off the command line. It must be letters and digits only so it is safe unquoted in \set.
if ! [[ "$ro_password" =~ ^[A-Za-z0-9]+$ ]]; then
  echo "RO_PASSWORD must be letters and digits only." >&2
  exit 1
fi
{
  printf '\\set ro_password %s\n' "$ro_password"
  cat "$role_sql"
} | compose exec -T -e TARGET_DATABASE_URL "$service" \
  sh -c 'psql "$TARGET_DATABASE_URL" -X -q' >/dev/null
(
  umask 077
  printf '%s\n' "$ro_password" >"$pw_file"
)
echo "    read-only role password saved to ${pw_file} (mode 600)."
echo "    Put it in the secret store, then delete that file."

echo "4/5 checking the pgvector extension ..."
ext="$(target_psql -At -c "SELECT extname FROM pg_extension WHERE extname = 'vector';")"
if [ "$ext" != "vector" ]; then
  echo "pgvector is missing on the target." >&2
  exit 1
fi

echo "5/5 comparing row counts ..."
query=""
for t in "${tables[@]}"; do
  query+="${query:+ UNION ALL }SELECT '${t}', count(*) FROM ${t}"
done
query+=" ORDER BY 1;"
src_counts="$(compose exec -T "$service" psql -U "$src_user" -d "$src_db" -At -X -c "$query")"
dst_counts="$(target_psql -At -c "$query")"
echo "${src_counts}" | sed 's/^/    source  /'
echo "${dst_counts}" | sed 's/^/    target  /'
if [ "$src_counts" != "$dst_counts" ]; then
  echo "Row counts differ between source and target." >&2
  exit 1
fi

echo "Done: counts match and pgvector is present."
