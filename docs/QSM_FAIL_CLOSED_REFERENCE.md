# QSM fail-closed reference replacement

**Status:** newly authored reference implementation, not a recovered copy of the missing adapted workspace file.

The repository inventory documents an adapted QSM spine in the prior HP workspace, but that source and its 25-test file are not present in this GitHub repository. The original pre-adaptation implementation is explicitly prohibited because it contained an emergency-cutoff bypass. This replacement does not copy or reproduce that implementation or any bypass mechanism.

## Implementation

- Module: bct_computer/qsm_spine.py
- Tests: tests/test_qsm_spine.py
- Admission order: **VERIFY -> VALIDATE -> CERTIFY -> COMMIT**.
- Verification recomputes SHA-256 and enforces a configurable byte limit.
- Validation requires source provenance and a finite, positive Unix timestamp.
- Certification requires an explicit non-empty approval record. The approval identity is not authenticated by this module.
- Failed candidates are written to exclusive, private quarantine files; the ledger records the rejection. Existing evidence is not deleted or overwritten.
- The append-only JSONL ledger is hash-chained and re-verified before each append. A detected alteration blocks further admission. The implementation does not silently repair or reset a damaged ledger.
- Writes loop until the full record or quarantine payload is written; the in-process lock serializes concurrent threads. Multiple processes must be serialized by the host application.

## Limits (important)

This is a local reference implementation. A SHA-256 hash chain is tamper-evident only relative to a previously trusted head. It is not a digital signature, trusted timestamp, external witness, independent SB712 quorum, certified cryptography, production recovery system, or protection against an administrator rewriting the entire ledger and its head. The approval string is a required field, not an authenticated identity. The code does not grant OS privileges, control a host kernel, or autonomously recover or delete files.

## Tests

Run from the repository root:

    python -m unittest discover -s tests -p 'test_qsm_spine.py' -v

The tests exercise valid admission, missing provenance/approval, finite timestamp validation, byte limits, quarantine preservation, ledger tampering, predecessor reordering, threaded appends, and fail-closed behavior after ledger corruption. Passing these tests is not a security certification.
