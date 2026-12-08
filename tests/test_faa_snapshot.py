"""Checks that the FAA pin rejects altered bytes and non-FAA manifest data."""

from pathlib import Path

import pytest

from multimodal_doc_rag.evals.faa_snapshot import SnapshotFile, manifest_rows
from multimodal_doc_rag.fetch import ManifestEntry, save_manifest
from multimodal_doc_rag.types import Corpus


def test_pin_rejects_same_size_replacement(tmp_path: Path) -> None:
    asset = tmp_path / "faa-index.dump"
    asset.write_bytes(b"expected")
    pin = SnapshotFile.from_path(asset)
    pin.verify(asset)

    asset.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        pin.verify(asset)


@pytest.mark.parametrize(
    ("corpus", "path", "url"),
    [
        (Corpus.TEN_K, "documents/test.pdf", "https://www.faa.gov/test.pdf"),
        (Corpus.FAA, "../test.pdf", "https://www.faa.gov/test.pdf"),
        (Corpus.FAA, "documents/test.pdf", "https://www.faa.gov.evil.test/test.pdf"),
    ],
)
def test_manifest_rejects_out_of_scope_entries(
    tmp_path: Path, corpus: Corpus, path: str, url: str
) -> None:
    save_manifest(
        tmp_path,
        [ManifestEntry("test", corpus, "Test", url, None, None, path, "0" * 64, "dev")],
    )
    with pytest.raises(ValueError, match="unexpected FAA manifest entry"):
        manifest_rows(tmp_path)
