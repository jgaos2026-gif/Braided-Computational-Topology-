#!/usr/bin/env python3
"""Hash-chained record ledger + safe reconnection sync (stdlib only).

This is the synchronisation layer used by the Navy offline test. It models
the ship/shore problem: two local copies of a record set diverge while
disconnected, then reconnect and must be merged WITHOUT silently overwriting
either side.

A record ledger is an append-only list of records. Each record carries:
    id        - unique record id (string)
    payload   - the record content (a JSON-able dict)
    prev_hash - hash of the previous record ("GENESIS" for the first)
    hash      - sha256 of the canonical JSON of {id, payload, prev_hash}

Sync rules (never silently overwrite):
  - identical ledgers            -> merged, no conflicts
  - one side is a strict prefix  -> fast-forward, no conflict
  - both sides appended different records after a common base -> CONFLICT:
    both sides' records are preserved (ordered by record hash, so the
    merge is deterministic) and a conflict record is appended describing
    the divergence (which records each side added, and the base they
    diverged from).
  - a record whose stored hash does not match its content -> TAMPERED:
    it is quarantined (excluded from the merged ledger) and reported in
    the quarantined list. Records after a tampered record on the same
    side are also untrusted, because the chain is broken there.
  - if either side's chain is broken, sync refuses to merge that side's
    records past the break and reports it. Refusal to overwrite is a
    PASS, not a failure.
"""

import hashlib
import json

GENESIS = "GENESIS"


def canonical_json(value):
    """The braid canonical form: sorted keys, no ASCII escaping, default separators."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def record_hash(record_id, payload, prev_hash):
    """sha256 of the canonical JSON of {id, payload, prev_hash}."""
    return hashlib.sha256(
        canonical_json({"id": record_id, "payload": payload, "prev_hash": prev_hash}).encode("utf-8")
    ).hexdigest()


class Ledger:
    """An append-only, hash-chained record ledger."""

    def __init__(self, records=None):
        self.records = list(records) if records else []

    def head_hash(self):
        return self.records[-1]["hash"] if self.records else GENESIS

    def append(self, record_id, payload):
        prev = self.head_hash()
        rec = {
            "id": record_id,
            "payload": payload,
            "prev_hash": prev,
            "hash": record_hash(record_id, payload, prev),
        }
        self.records.append(rec)
        return rec

    def verify(self):
        """Recompute every record's hash and prev_hash linkage.

        Returns (ok, reason, bad_index). bad_index is the index of the
        first record that fails, or None if the chain is intact.
        """
        prev = GENESIS
        for i, rec in enumerate(self.records):
            if rec.get("prev_hash") != prev:
                return False, "prev_hash mismatch at index %d" % i, i
            expected = record_hash(rec["id"], rec["payload"], rec["prev_hash"])
            if rec.get("hash") != expected:
                return False, "hash mismatch at index %d (record %r)" % (i, rec.get("id")), i
            prev = rec["hash"]
        return True, "chain intact (%d records)" % len(self.records), None

    def trusted_prefix(self):
        """The longest prefix of records whose hashes all verify.

        Everything from the first bad record onward is untrusted and must
        not be merged. Returns (trusted_records, quarantined_records).
        """
        ok, _reason, bad = self.verify()
        if ok:
            return list(self.records), []
        return list(self.records[:bad]), list(self.records[bad:])

    def to_dict(self):
        return {"genesis": GENESIS, "records": [dict(r) for r in self.records]}

    @classmethod
    def from_dict(cls, data):
        return cls(data.get("records", []))

    def __len__(self):
        return len(self.records)


def _common_prefix_len(a, b):
    """Length of the longest shared prefix, compared by record hash."""
    n = 0
    for ra, rb in zip(a, b):
        if ra["hash"] != rb["hash"]:
            break
        n += 1
    return n


def sync_merge(local, remote):
    """Merge two ledgers after reconnection. Never silently overwrites.

    Returns a dict:
        merged       - the merged Ledger
        conflicts    - list of conflict descriptions (empty when clean)
        quarantined  - list of records excluded as tampered/untrusted
        outcome      - "clean" | "fast_forward" | "conflict" | "tamper"
        detail       - human-readable summary
    """
    local_trusted, local_bad = local.trusted_prefix()
    remote_trusted, remote_bad = remote.trusted_prefix()
    quarantined = list(local_bad) + list(remote_bad)

    # The trusted parts must share a common base. Find it.
    base_len = _common_prefix_len(local_trusted, remote_trusted)
    base = local_trusted[:base_len]
    local_extra = local_trusted[base_len:]
    remote_extra = remote_trusted[base_len:]

    merged = Ledger(list(base))
    conflicts = []

    if not local_extra and not remote_extra:
        outcome = "clean"
        detail = "ledgers identical; %d records, no conflicts" % len(merged)
    elif not local_extra or not remote_extra:
        # One side only appended to the shared base: fast-forward.
        extra = local_extra or remote_extra
        for rec in extra:
            merged.records.append(dict(rec))
        outcome = "fast_forward"
        detail = "one side appended %d record(s) to the shared base; merged cleanly" % len(extra)
    else:
        # Both sides appended different records after the same base: DIVERGENCE.
        # Preserve both sides' records (deterministic order by hash) and
        # append a conflict record describing what diverged.
        #
        # The extra records' prev_hash values point at the shared base on
        # their own side, so they cannot simply be concatenated into one
        # valid chain. Re-link them into a single chain: each merged record
        # keeps its id and payload VERBATIM, records its original hash as
        # origin_hash (so anyone can audit that the content is unchanged),
        # and gets a fresh prev_hash/hash for the merged chain.
        combined = sorted(local_extra + remote_extra, key=lambda r: r["hash"])
        for rec in combined:
            merged.append(rec["id"], rec["payload"])
            merged.records[-1]["origin_hash"] = rec["hash"]
            merged.records[-1]["origin_side"] = (
                "local" if rec in local_extra else "remote"
            )
        conflict_payload = {
            "type": "CONFLICT",
            "diverged_at_index": base_len,
            "base_head": base[-1]["hash"] if base else GENESIS,
            "local_added": [r["id"] for r in local_extra],
            "remote_added": [r["id"] for r in remote_extra],
            "resolution": "both sides preserved; no record overwritten",
        }
        merged.append("conflict-%d" % base_len, conflict_payload)
        conflicts.append(conflict_payload)
        outcome = "conflict"
        detail = (
            "divergence after record %d: local added %s, remote added %s; "
            "both preserved, conflict recorded, nothing overwritten"
            % (base_len, conflict_payload["local_added"], conflict_payload["remote_added"])
        )

    if quarantined:
        # Tamper on either side: report it. The merged ledger is still
        # valid (it contains only verified records), but the outcome is
        # flagged so the caller knows records were excluded.
        tampered_ids = [r.get("id") for r in quarantined]
        if outcome == "clean":
            outcome = "tamper"
            detail = "tamper detected; quarantined %s; merged ledger holds only verified records" % tampered_ids
        else:
            detail += "; tamper also detected, quarantined %s" % tampered_ids

    return {
        "merged": merged,
        "conflicts": conflicts,
        "quarantined": quarantined,
        "outcome": outcome,
        "detail": detail,
    }
