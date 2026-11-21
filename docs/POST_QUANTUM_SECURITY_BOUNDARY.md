# BCT post-quantum cryptography boundary

## Implemented reference primitives

The BCT Computer branch contains a versioned cryptography boundary using the maintained Python cryptography package:

- FIPS 204 ML-DSA-65 signatures paired with Ed25519 during transition. Both signatures are mandatory; verification rejects a missing signature, altered payload, unknown suite, or unsupported policy version. This is a dual-signature transition profile, not a claim that Ed25519 is quantum resistant.
- FIPS 203 ML-KEM-768 key encapsulation for recipient key establishment.
- HKDF-SHA-256 derives a 256-bit content-encryption key from the ML-KEM shared secret with a fresh salt and protocol-specific context.
- AES-256-GCM encrypts/authenticates envelope contents. Nonces and salts are generated with the operating-system cryptographic random source.
- The envelope carries explicit algorithm identifiers. Unknown or altered identifiers fail closed; there is no automatic fallback to a classical-only mode.
- Unit tests cover signature round trips, payload tampering, missing-signature rejection, downgrade rejection, KEM round trips, authenticated-encryption round trips, and associated-data mismatch.

Run the primitive self-test:

```powershell
python -m bct_computer.cli crypto-self-test
```

The test uses ephemeral keys and reports that it does not persist private keys. It is a primitive integration test, not a penetration test, external interoperability test, or FIPS 140 module validation.

## Braid integration boundary

Cryptographic operations are deliberately behind a versioned interface rather than hard-coded through the room UI or memory-tier code. The intended call path is:

1. A component creates a canonical, versioned object (checkpoint, manifest, memory record, or control command).
2. The object is signed through the mandatory dual-signature profile.
3. The receiving component checks the exact suite, policy version, both signatures, object identity, freshness, and authorization before admission.
4. For confidential transport/storage, the recipient public key is used for ML-KEM encapsulation; HKDF derives an AEAD key and AES-GCM protects the payload.
5. The receiving component verifies the envelope and signature before any data is admitted through the WARM verification pockets and certify/verify/validate gates.
6. Control, Proof, and Braid rooms should display the same event ID and verification outcome from the shared runtime event stream, not compute independent trust decisions.

This is an integration architecture. The current implementation adds primitive APIs and tests, but does not yet wire every ledger record, Supabase row, AVA memory object, Phoenix capsule, Offline Trio message, or room command through these APIs. Those integrations remain explicit work items.

## Key custody and operational controls still required

Private seeds are returned only to the caller and are never automatically written to disk by this module. Do not place them in Git, Supabase rows, logs, browser storage, or the dashboard. Production deployment must add:

- OS keystore, TPM, HSM, or managed KMS protection for private keys, with access control and audit.
- Key identifiers, creation/activation/retirement dates, rotation, revocation, recovery, and compromise procedures.
- Device and operator identity binding for public keys, certificate or trust-anchor distribution, and external witnessed key changes.
- Replay prevention using signed sequence numbers, checkpoint epochs, nonces, and rollback-resistant monotonic state.
- Secure protocol negotiation that authenticates algorithm policy and forbids downgrade.
- Interoperability tests against an independent FIPS-conformant implementation and relevant TLS / transport stacks.
- Security review of the selected cryptographic provider and its deployment build. The Python package API does not itself establish FIPS 140 validation.

## Threat limits

Post-quantum algorithms are designed to resist known quantum attacks on the underlying public-key problems. They do not prevent malware, stolen credentials, compromised endpoints, malicious administrators, supply-chain attacks, memory disclosure, denial of service, implementation bugs, or weak key custody. The Ed25519 half of the dual-signature profile is classical and is retained only for transition/interoperability; the ML-DSA signature is the post-quantum component. The encryption envelope's confidentiality depends on correct ML-KEM key protection, HKDF use, AES-GCM nonce uniqueness, and endpoint security.

BCT topology and braid mathematics provide modularity, provenance flow, and controlled admission. They are not cryptographic primitives and are not a substitute for algorithm security proofs or implementation audits.
