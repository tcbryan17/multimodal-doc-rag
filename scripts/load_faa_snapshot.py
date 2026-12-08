"""Load a pinned FAA index into its own local database. See docs/cloud-faa-eval.md."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx2
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from multimodal_doc_rag.config import settings
from multimodal_doc_rag.db.migrate import MIGRATIONS_DIR, migrate
from multimodal_doc_rag.evals.faa_snapshot import (
    Snapshot,
    SnapshotFile,
    index_inventory,
    manifest_rows,
    schema_versions,
    vector_version,
)
from multimodal_doc_rag.evals.gold import check_splits, load_gold
from multimodal_doc_rag.evals.index import with_db

ROOT = Path(__file__).resolve().parent.parent
DUMP_NAME = "faa-index.dump"
MANIFEST_NAME = "manifest.json"
COMPOSE = ("docker", "compose", "-f", "docker-compose.yml", "-f", "docker-compose.cloud.yml")


def require_https(request: httpx2.Request) -> None:
    if request.url.scheme != "https" or request.url.userinfo:
        raise ValueError(
            "FAA snapshot requests and redirects must use HTTPS without URL credentials"
        )


def copy_file(target: Path, pin: SnapshotFile, source_dir: Path | None, url_var: str) -> None:
    if target.exists():
        try:
            pin.verify(target)
        except ValueError:
            pass  # Replace the cache entry only after a fresh copy passes verification.
        else:
            return
    with TemporaryDirectory(dir=target.parent) as directory:
        temp = Path(directory) / target.name
        if source_dir is not None:
            shutil.copyfile(source_dir / target.name, temp)
        elif url := os.environ.get(url_var):
            try:
                asset = httpx2.URL(url)
                if asset.query or asset.fragment:
                    raise ValueError(f"{url_var} must be a stable asset URL")
                headers = {"Accept": "application/octet-stream"}
                if asset.host == "api.github.com" and (
                    token := os.environ.get("FAA_ARTIFACT_TOKEN")
                ):
                    headers["Authorization"] = f"Bearer {token}"
                with (
                    httpx2.Client(
                        follow_redirects=True,
                        timeout=60,
                        headers=headers,
                        event_hooks={"request": [require_https]},
                    ) as client,
                    client.stream("GET", asset) as response,
                ):
                    response.raise_for_status()
                    size = 0
                    with temp.open("wb") as stream:
                        for block in response.iter_bytes():
                            size += len(block)
                            if size > pin.size_bytes:
                                raise ValueError(f"{target.name} exceeds its pinned size")
                            stream.write(block)
            except httpx2.HTTPError:
                raise ValueError(
                    f"download failed for {target.name}; check artifact access"
                ) from None
        else:
            raise ValueError(f"set {url_var} or use --from-dir")
        pin.verify(temp)
        temp.replace(target)


def load_database(snapshot: Snapshot, cache: Path, source_dir: Path | None) -> tuple[str, bool]:
    base_dsn = settings.database_url.get_secret_value()
    host = conninfo_to_dict(base_dsn).get("host")
    if host not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("the FAA loader requires a local PostgreSQL server")
    entries = manifest_rows(cache)
    target_dsn = with_db(base_dsn, snapshot.database)
    with psycopg.connect(with_db(base_dsn, "postgres"), autocommit=True) as admin:
        admin.execute("SELECT pg_advisory_lock(hashtextextended(%s, 0))", (snapshot.database,))
        if admin.info.server_version // 10000 != snapshot.postgres_major:
            raise ValueError("PostgreSQL major version differs from the FAA snapshot")
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (snapshot.database,)
        ).fetchone()
        if not exists:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(snapshot.database)))
        with psycopg.connect(target_dsn) as target:
            migrate(target)
            if (
                schema_versions(target) != snapshot.migrations
                or vector_version(target) != snapshot.pgvector_version
            ):
                raise ValueError("database schema or pgvector version differs from the snapshot")
            has_data = target.execute(
                "SELECT EXISTS (SELECT 1 FROM documents UNION ALL SELECT 1 FROM chunks "
                "UNION ALL SELECT 1 FROM embeddings UNION ALL SELECT 1 FROM figures "
                "UNION ALL SELECT 1 FROM ingest_failures)"
            ).fetchone()
        assert has_data is not None
        reused = bool(has_data[0])
        if not reused:
            dump = cache / DUMP_NAME
            copy_file(dump, snapshot.dump, source_dir, "FAA_SNAPSHOT_DUMP_URL")
            with dump.open("rb") as stream:
                subprocess.run(
                    [
                        *COMPOSE,
                        "exec",
                        "-T",
                        "db",
                        "pg_restore",
                        "--data-only",
                        "--no-owner",
                        "--no-privileges",
                        "--single-transaction",
                        "--exit-on-error",
                        "-U",
                        admin.info.user,
                        "-d",
                        snapshot.database,
                    ],
                    cwd=ROOT,
                    stdin=stream,
                    check=True,
                )
        with psycopg.connect(target_dsn) as target:
            inventory = index_inventory(
                target, entries, snapshot.embedding_key, snapshot.embedding_dim
            )
        if inventory != snapshot.inventory:
            raise ValueError("restored counts or figure bytes differ from the pinned snapshot")
    return target_dsn, reused


def check_openrouter_limit() -> None:
    api_key = settings.openrouter_api_key
    if api_key is None:
        raise ValueError("set the dedicated OPENROUTER_API_KEY in Cloud settings")
    if settings.openrouter_base_url.rstrip("/") != "https://openrouter.ai/api/v1":
        raise ValueError("the Cloud eval requires the OpenRouter API endpoint")
    try:
        response = httpx2.get(
            "https://openrouter.ai/api/v1/key",
            headers={"Authorization": f"Bearer {api_key.get_secret_value()}"},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()["data"]
        limit, remaining = data.get("limit"), data.get("limit_remaining")
    except (httpx2.HTTPError, ValueError, KeyError, AttributeError, TypeError):
        raise ValueError("could not check the Cloud OpenRouter key and spending limit") from None
    if (
        not isinstance(limit, int | float)
        or not isinstance(remaining, int | float)
        or remaining <= 0
    ):
        raise ValueError("the Cloud OpenRouter key needs a spending limit and remaining credit")
    print(f"OpenRouter key limit ${limit:g}, remaining ${remaining:g}.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=ROOT / "evals" / "faa-snapshot.json")
    parser.add_argument("--from-dir", type=Path, help="read the pinned assets from local files")
    parser.add_argument(
        "--existing-db", action="store_true", help="use an already running Compose db"
    )
    parser.add_argument("--run-eval", action="store_true", help="run the 59-question FAA dev eval")
    args = parser.parse_args()
    try:
        snapshot = Snapshot.model_validate_json(args.lock.read_text())
        repo_migrations = tuple(
            p.stem for p in sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        )
        if (
            snapshot.migrations != repo_migrations
            or snapshot.embedding_key != settings.embedding_key
        ):
            raise ValueError("snapshot schema or embedding key differs from this checkout")
        cache = ROOT / "data" / "cloud-faa" / snapshot.database
        cache.mkdir(parents=True, exist_ok=True)
        copy_file(
            cache / MANIFEST_NAME,
            snapshot.manifest,
            args.from_dir,
            "FAA_SNAPSHOT_MANIFEST_URL",
        )
        entries = manifest_rows(cache)
        items = [
            item
            for item in load_gold(ROOT / "evals" / "gold" / "faa.jsonl")
            if item.split == "dev" and item.status == "verified"
        ]
        check_splits(items, {entry.doc_key: entry.split for entry in entries})
        if not args.existing_db:
            subprocess.run([*COMPOSE, "up", "-d", "--wait", "db"], cwd=ROOT, check=True)
        dsn, reused = load_database(snapshot, cache, args.from_dir)
    except (OSError, ValueError, psycopg.Error, subprocess.CalledProcessError) as exc:
        print(f"FAA snapshot setup failed: {exc}", file=sys.stderr)
        return 1
    stats = snapshot.inventory
    action = "Reused" if reused else "Restored"
    print(
        f"{action} {snapshot.database}: {stats.documents} documents, "
        f"{stats.embeddings} embeddings, "
        f"{stats.figures} figures verified. FAA dev questions: {len(items)}.",
        flush=True,
    )
    if not args.run_eval:
        return 0
    try:
        if len(items) != 59:
            raise ValueError("expected 59 verified FAA dev questions")
        check_openrouter_limit()
    except ValueError as exc:
        print(f"FAA eval preflight failed: {exc}", file=sys.stderr)
        return 1
    return subprocess.run(
        [
            sys.executable,
            "-u",
            "scripts/run_eval.py",
            "--corpus",
            "faa",
            "--split",
            "dev",
            "--no-judge",
            "--budget",
            "0.25",
            "--label",
            "cloud-faa-latency",
        ],
        cwd=ROOT,
        env={**os.environ, "DATABASE_URL": dsn, "DATA_DIR": str(cache)},
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
