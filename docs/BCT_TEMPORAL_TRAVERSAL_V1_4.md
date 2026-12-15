# BCT Temporal Traversal v1.4

**Status:** Implemented read-only local ledger-prefix and reducer-based replay primitives; authenticated service exposure, independently anchored replay, durable snapshots, and forks remain unimplemented.
**Version:** 1.4 design increment
**Scope:** BCT Computer hash-chain evidence ledger, with AVA as a policy-governed client.
**Date:** 2026-12-13

## 1. Purpose

Temporal traversal lets an authorized operator inspect a historical ledger height without rewriting the append-only history. It is deterministic software replay, not physical time travel and not reversible execution.

> Revisit and reconstruct the past; never erase the fact that later committed history existed.

The ledger remains append-only. A historical view is a read projection over verified records. It must not change the current head, record count, anchor, or evidence files.

## 2. Terminology and mathematical note

The period/frequency relation is a separate mathematical primitive: frequency is the reciprocal of period. It may be useful for periodic signal analysis, but it does not define ledger direction, history semantics, or rollback authority. Temporal traversal is defined by ledger height, predecessor hashes, deterministic replay, and authorization.

- **Forward replay:** verify and process records in increasing height.
- **Historical read:** reconstruct a prefix ending at height H without changing the live ledger.
- **Fork:** create a new chain with an explicit reference to an existing chain and height. Not implemented in this increment.
- **Compensation:** append a new business event that counteracts an earlier effect. It does not delete or reverse ledger history.
- **Rollback:** moving the canonical head backward or deleting later evidence. Prohibited.

## 3. Implemented local API

HashChainLedger.records_at(height) returns a detached, read-only view containing the verified prefix through height H, its prefix head, the current ledger height/head, and explicit replay/anchor status.

- Height is a non-negative integer. Height zero means the empty genesis prefix.
- The entire local chain is verified before the prefix is returned. A query for an earlier height must still fail if a later suffix is tampered with.
- The current ledger file is not rewritten and its head is not moved.
- The current implementation replays from genesis. It does not claim nearest-anchor acceleration.
- anchor_status is NOT_CONFIGURED; a local hash chain alone is not an independently authenticated anchor.

HashChainLedger.state_at(height, reducer, initial_state) applies a caller-supplied reducer to the verified prefix. The reducer must be deterministic and side-effect-free. The ledger does not infer application state from arbitrary event names. The returned metadata identifies reconstruction as CALLER_REDUCER.

## 4. Required trust labels

Every future API/UI response must distinguish:

1. LOCAL_CHAIN_VERIFIED: local hash/predecessor checks passed.
2. EXTERNAL_ANCHOR_VERIFIED: an independently held anchor matches the selected height/head and passes freshness/rollback checks.
3. WITNESS_UNAVAILABLE, WITNESS_STALE, or WITNESS_CONFLICT: independent assurance is absent or contradictory.
4. RECONSTRUCTION_UNVERIFIED: replay could not be completed or its reducer/schema is not trusted.

A valid local hash chain is evidence of internal consistency, not proof of authorship, truth, or resistance to a privileged attacker who can rewrite the entire chain.

## 5. Authority and safety rules

- Historical reads are read-only and require no write capability.
- Historical reads never update the live head or external anchor.
- No rollback endpoint or method may truncate, rewrite, or reset the canonical ledger.
- A divergence or frozen state remains frozen; historical reads do not unfreeze it.
- A fork is a new trust lineage, not a continuation that replaces the source.
- Fork creation requires explicit owner authorization, a new trust-root decision, a verifiable source prefix, and a first FORK_GENESIS record naming source ledger identity, source height, and source head.
- Forking below a known externally committed anchor is rejected unless a separate owner-authorized archival/research policy explicitly permits a noncanonical branch. Such a branch must never be represented as canonical.
- Compensating transactions append new records and preserve the original event.
- No AVA model or agent can authorize its own fork, rollback, anchor change, or trust promotion.

## 6. Integration placement

The temporal traversal primitive belongs in the BCT evidence-ledger layer adjacent to HashChainLedger, not inside AVA's language model, chat transcript, or frequency engine.

AVA may request historical inspection through a narrow service interface. The service must enforce owner identity, read-only scope, bounded height/range, rate limits, and audit logging. No network/HTTP route is enabled by this increment: the existing rooms dashboard is a read-only loopback presentation surface and does not yet provide the required authenticated service boundary.

SB688 governs validation and authority. SB689 admission checks request scope. SB690 coordinates any state-changing transaction. SB712 supplies independent witness and recovery assurance. A successful local replay does not imply SB712 quorum or Phoenix recovery is operational.

## 7. Acceptance tests

Implemented tests must establish:

- historical prefix equals the corresponding prefix of a full verified replay;
- reducer replay yields the expected state at H;
- height zero returns the empty genesis prefix;
- negative, non-integral, boolean, and future heights are rejected;
- historical reads leave ledger bytes, current head, and record count unchanged;
- tampering in a later suffix prevents an earlier historical view from being returned;
- no method mutates or rewinds the live head.

Additional gates before service exposure:

- signed and independently held anchor verification;
- durable anchor index and restart recovery;
- authenticated owner-scoped API with bounded requests;
- audit events for every historical query where policy requires;
- crash/fault-injection and concurrency tests;
- reducer versioning, schema migration, determinism tests, and replay compatibility tests.

## 8. Deferred capability: fork

Forking is intentionally not implemented in v1.4. Before enabling it, specify and test:

- owner-key custody and rotation;
- new trust-root creation and signer separation;
- source chain identity, source height, source head, and anchor status;
- canonical versus experimental/noncanonical fork labels;
- fork genesis schema and signature;
- rejection of unauthorized forks and prohibited heights;
- proof that source chain bytes and head remain unchanged;
- independent anchoring of the new chain.

## 9. Non-claims

This increment does not provide physical time travel, backward execution, canonical rollback, independently anchored replay, authenticated HTTP endpoints, fork creation, or full SB712/Phoenix recovery. It provides a local read-only verified-prefix/reducer replay primitive and tests.