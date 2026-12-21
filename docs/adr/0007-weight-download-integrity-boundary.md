# ADR 0007: Verify queued weights before publication

- **Status:** Accepted
- **Implementation:** Implemented; expanded sidecar suite has an unavailable optional dependency
- **Verified by:** `uv run python -m pytest scripts/hub_tests/test_moss_queue_integrity.py scripts/hub_tests/test_weights_fetch.py -q`; `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

The MOSS queue checks SHA-256 after the shared fetcher publishes a file and
invokes metadata generation. A mismatched file can therefore remain at the
destination, and a subsequent size-based skip cannot repair it. The shared
dynamic module loader also fails to register sibling modules before execution,
breaking dataclass introspection in the sidecar module.

## Decision

For targets with an expected digest, verify downloaded bytes before publication
and metadata generation. Verify existing files before treating them as usable;
preserve an existing file if a replacement fails verification. Report missing
credentials and integrity failures as unsuccessful queue outcomes. Register
dynamically loaded modules during execution, cleaning up failed imports.

Decision options considered: checking after publication is simpler but admits
invalid files and metadata; checking before publication preserves the integrity
boundary at the cost of hashing before a download is declared complete. The
latter is the recommended reversible choice and is auto-accepted for this task.

## Consequences

Digest verification adds disk I/O. Existing files with invalid digests require
an explicit safe replacement path; no live model files are deleted by this
decision. Provider authorization failures remain visible to the operator. MOSS
sidecars do not use the Krea mirror. Existing valid files are skipped, so their
previously missing sidecars are not backfilled automatically.

## Validation

Use isolated fixtures in `scripts/hub_tests/test_weights_fetch.py` and queue
tests to exercise invalid downloads, existing files, missing credentials, and
the real sidecar module import. Run `python scripts/audit_adrs.py --strict`.
