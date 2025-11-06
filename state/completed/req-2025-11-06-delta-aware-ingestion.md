# Requirement: Delta-aware Ingestion for Updated Documents

## Goal
Enable idempotent, efficient ingestion that updates only changed content, avoids duplicates, and cleans up removed chunks when documents are re-imported.

## Scope
* Backend (Python/FastAPI) ingestion pipeline and vector store operations.
* Metadata schema extensions and helper utilities.
* Optional: CLI and API endpoints to trigger delta ingest and report summaries.

## Problem Statement
Current ingestion re-inserts content blindly, which can create duplicate chunks, stale embeddings, and orphaned points. We need deterministic IDs, content hashing, and a delta algorithm to upsert only changes and delete obsolete chunks.

## Requirements

1) Stable Identifiers
* Derive doc_id deterministically from file path (project-relative) and/or file hash.
* Derive chunk_id as a sequential index per document after chunking.
* Point ID format: `${doc_id}:${chunk_id}`.

2) Content Hashing
* Compute file_hash on normalized file text (SHA-256).
* Compute chunk_hash on each chunk (SHA-256 of chunk text).
* Store both hashes in payload for audit and delta decisions.

3) Metadata Schema (payload)
* Required fields:
    * doc_id: string
    * chunk_id: int
    * file_path: string (relative to repo root)
    * file_name: string
    * file_mtime: ISO 8601 string
    * ingest_time: ISO 8601 string
    * file_hash: string
    * chunk_hash: string
* Optional:
    * tags: list[string]
    * version: string (free-form, e.g., git SHA)

4) Delta Algorithm
* For each document to ingest:
    1. Load file, normalize text, compute file_hash and file_mtime.
    2. Chunk text → produce chunks with chunk_id and chunk_hash.
    3. Fetch existing points by filter `doc_id == <doc_id>` (retrieve id, chunk_id, chunk_hash).
    4. Compute sets:
        * new_ids = set of `${doc_id}:${chunk_id}` from current chunking
        * existing_ids = set from Qdrant
        * to_add = new_ids − existing_ids
        * to_delete = existing_ids − new_ids
        * to_update = ids in intersection where `chunk_hash` differs
    5. Execute operations in order:
        * Delete: remove `to_delete` via filter or IDs
        * Upsert: add `to_add` + `to_update` with vectors and payload
    6. Summarize counts: {deleted, added, updated, unchanged}

5) Deterministic Ordering & Overlap
* Ensure chunking parameters (size/overlap) are stable across runs; store them in payload (chunk_size, chunk_overlap) and warn if they differ from existing payload for same doc_id.

6) Vector Store Operations (Qdrant)
* Add helper methods:
    * get_points_by_doc(doc_id, select=[id, payload(chunk_id, chunk_hash, file_hash, file_mtime)])
    * delete_points_by_ids(ids: list[str])
    * delete_points_by_doc(doc_id)
* Create payload index on `doc_id` for faster filtering (if not already).

7) API & CLI
* FastAPI /ingest: return per-file delta summary:
```
{
  "files": [
    {"filename":"a.md","doc_id":"<hash>","added":10,"updated":2,"deleted":4,"unchanged":18,"error":null}
  ],
  "vectorDim": 1536,
  "collection": "docs",
  "durationMs": 1240
}
```
* CLI (scripts/ingest_local_docs.py): print delta summary per file; add --force flag to re-embed all chunks regardless of hash.

8) Skipping & Short-circuiting
* If file_hash equals existing payload file_hash (for the latest chunk_id=0 record), short-circuit: mark file as unchanged without loading vectors.
* If only file_mtime changed but file_hash unchanged, treat as unchanged (update ingest_time optional).

9) Concurrency & Batching
* Batch upserts and deletes (e.g., 512 points per batch).
* Ensure operations are retried on transient errors (exponential backoff).

10) Auditing & Logging
* Log at INFO: per-file summary {doc_id, added, updated, deleted, unchanged, durationMs}.
* Log at DEBUG: example IDs for each set (first 10), and reason for updates (hash diff).

11) Testing
* Unit tests:
    * Delta set computation (add/update/delete) with synthetic inputs.
    * Short-circuit when file_hash unchanged.
    * Chunking param drift detection.
* Integration test (env-gated RUN_QDRANT_IT=1):
    * Ingest v1 of file → modify middle section → ingest v2 → assert counts and final set.

12) Backward Compatibility
* If legacy points exist without hashes, first re-import will treat all chunks as updated; thereafter deltas will stabilize.
* Preserve current API shape; only extend with per-file delta details.

## Acceptance Criteria
* Re-ingesting an unchanged file produces {added:0, updated:0, deleted:0, unchanged:N} without re-embedding.
* Modifying text in a subset of chunks updates only those chunks and deletes removed ones.
* Re-chunking due to parameter changes is detected and reflected in add/delete counts.
* API and CLI show accurate per-file delta summaries.

## Rollout Plan
* Implement hashing utilities and payload schema changes.
* Extend vector store helpers and pipeline delta logic.
* Update /ingest response and CLI output.
* Add tests and run against local Qdrant.
* Document in README: "Delta-aware ingestion" with examples.
