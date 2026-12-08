"""Integrity checks shared by the FAA snapshot build and Cloud loader."""

import hashlib
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from multimodal_doc_rag.fetch import ManifestEntry, load_manifest
from multimodal_doc_rag.search import Conn, has_vector_index
from multimodal_doc_rag.types import Corpus

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class SnapshotFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sha256: Sha256
    size_bytes: int = Field(gt=0)

    @classmethod
    def from_path(cls, path: Path) -> "SnapshotFile":
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return cls(sha256=digest, size_bytes=path.stat().st_size)

    def verify(self, path: Path) -> None:
        if self != self.from_path(path):
            raise ValueError(f"size or SHA-256 mismatch for {path.name}")


class Inventory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    documents: int = Field(gt=0)
    chunks: int = Field(gt=0)
    embeddings: int = Field(gt=0)
    figures: int = Field(gt=0)
    figure_bytes: int = Field(gt=0)
    figure_sha256: Sha256


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    format_version: Literal[1]
    postgres_major: Literal[18]
    pgvector_version: str
    migrations: tuple[str, ...]
    embedding_model: str
    embedding_dim: int = Field(gt=0)
    dump: SnapshotFile
    manifest: SnapshotFile
    inventory: Inventory

    @property
    def embedding_key(self) -> str:
        return f"{self.embedding_model}@{self.embedding_dim}"

    @property
    def database(self) -> str:
        return f"rag_cloud_faa_{self.dump.sha256[:20]}"


def manifest_rows(directory: Path) -> list[ManifestEntry]:
    entries = load_manifest(directory)
    keys = {entry.doc_key for entry in entries}
    if not entries or len(entries) != len(keys):
        raise ValueError("FAA manifest is empty or contains duplicate document keys")
    for entry in entries:
        path = PurePosixPath(entry.path)
        url = urlsplit(entry.source_url)
        if (
            entry.corpus != Corpus.FAA
            or entry.split not in {"dev", "heldout"}
            or url.scheme != "https"
            or url.netloc != "www.faa.gov"
            or url.query
            or url.fragment
            or path.is_absolute()
            or ".." in path.parts
        ):
            raise ValueError(f"unexpected FAA manifest entry: {entry.doc_key}")
    return entries


def schema_versions(conn: Conn) -> tuple[str, ...]:
    return tuple(row[0] for row in conn.execute("SELECT version FROM schema_migrations ORDER BY 1"))


def vector_version(conn: Conn) -> str:
    row = conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    if row is None:
        raise ValueError("pgvector is missing")
    return str(row[0])


def index_inventory(
    conn: Conn, entries: list[ManifestEntry], model_key: str, dimension: int
) -> Inventory:
    documents = conn.execute(
        "SELECT doc_key, corpus, title, source_url, company, fiscal_year, sha256 FROM documents"
    ).fetchall()
    expected = {
        (e.doc_key, e.corpus.value, e.title, e.source_url, e.company, e.fiscal_year, e.sha256)
        for e in entries
    }
    if set(documents) != expected:
        raise ValueError("database documents differ from the FAA manifest")
    row = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE kind='figure') FROM chunks"
    ).fetchone()
    assert row is not None
    chunks, figure_chunks = row
    counts = conn.execute(
        "SELECT model, vector_dims(embedding), count(*) FROM embeddings GROUP BY 1, 2"
    ).fetchall()
    if counts != [(model_key, dimension, chunks)] or not has_vector_index(conn, model_key):
        raise ValueError("FAA embedding coverage, model, dimension or vector index is incorrect")
    row = conn.execute(
        """
        SELECT count(*), coalesce(sum(octet_length(f.png)), 0),
               count(*) FILTER (
                   WHERE c.kind <> 'figure'
                      OR substring(f.png FROM 1 FOR 8) <> decode('89504e470d0a1a0a', 'hex')
               ),
               encode(sha256(convert_to(coalesce(string_agg(
                   f.chunk_id || ':' || coalesce(f.width::text, '') || ':' ||
                   coalesce(f.height::text, '') || ':' || encode(sha256(f.png), 'hex'),
                   ',' ORDER BY f.chunk_id
               ), ''), 'UTF8')), 'hex')
        FROM figures f JOIN chunks c ON c.id = f.chunk_id
        """
    ).fetchone()
    assert row is not None
    figures, figure_bytes, invalid_figures, figure_sha256 = row
    if figures != figure_chunks or invalid_figures:
        raise ValueError("FAA figure coverage or PNG format is incorrect")
    if conn.execute("SELECT 1 FROM ingest_failures LIMIT 1").fetchone() is not None:
        raise ValueError("the FAA snapshot must not include ingest logs")
    return Inventory(
        documents=len(documents),
        chunks=chunks,
        embeddings=chunks,
        figures=figures,
        figure_bytes=figure_bytes,
        figure_sha256=figure_sha256,
    )
