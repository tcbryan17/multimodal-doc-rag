# 0034. Pinned FAA index for Cloud evals

- **Status:** Accepted
- **Date:** 2026-12-08
- **Builds on:** 0009, 0010, 0011, 0017

## Context

Fresh Cloud workspaces need the same FAA embeddings and image bytes for an on-demand dev
latency check. The local database also holds SEC data. Several FAA handbook images have
third-party credits.

## Decision

Use a checksummed data-only snapshot from a dedicated copy of the local FAA index and publish
the assets to a private HTTPS release. Keep code and the checksum lock in the application
repository. Restore into a dedicated database whose name includes the checksum prefix.
Apply the locked application migrations before the atomic import, then match the database
against the pinned manifest, model, dimension, row counts and PNG digest on each invocation.
Keep principal OpenRouter spend limited by a Cloud-only key and the eval's run budget.

Re-ingesting on each fresh workspace would re-download the PDFs and incur paid embedding and
vision calls. Using a long-lived hosted database would avoid the cold restore but make
routine evals depend on a shared service and its network credentials. A private snapshot
trades that dependency for a roughly 100 MB first download, explicit refreshes when the
index changes, and a narrow read-only artifact credential.

## Consequences

Setup can run without OpenRouter or access to the Mac. The FAA-only index defines a separate
latency baseline. A new schema or embedding model requires reviewing and pinning a new
snapshot. The [Cloud runbook](../cloud-faa-eval.md) describes how to install and verify the pin.
