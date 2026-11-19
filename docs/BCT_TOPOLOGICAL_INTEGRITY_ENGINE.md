# BCT Topological Integrity Engine (TIE-1)

**Status:** Experimental reference implementation and integration proposal  
**Target:** BCT Computer V0.3/V0.4 research branch  
**Boundary:** User-mode software above Windows; no kernel or physical-memory authority

## 1. Decision

TIE-1 is an additive analysis layer. It does not replace the BCT integrity store, hash-chain ledger, SB688 containment, SB689 admission, SB690 transaction broker, SB712 witness, Phoenix recovery, or Windows security boundaries.

It separates three questions: (1) braid algebra, (2) higher-order structural relationships, and (3) state/policy/event evidence. A successful mathematical check is not authorization, authentication, signature verification, quorum, or permission to promote state.

## 2. Braid representation

For n strands, TIE-1 accepts Artin generators sigma_i and inverses sigma_i^-1, 1 <= i < n. It evaluates the word using the Artin action on the free group F_n:

- sigma_i(x_i) = x_i x_(i+1) x_i^-1
- sigma_i(x_(i+1)) = x_i
- all other generators remain unchanged.

The inverse map is implemented explicitly. Free-group words are reduced by cancelling adjacent inverse pairs. The action is serialized in deterministic generator order. The Artin representation is faithful as a mathematical representation of braid groups; this implementation still requires independent code review and broader conformance testing before production claims. Its relation checker tests inverse cancellation, adjacent braid relations, and distant commutation over a bounded strand count.

### 2.1 TES and ETH

- **TES (Topological Equivalence Signature):** SHA-256 over a versioned canonical record containing strand count, evaluated Artin action, state digest, and policy digest. Equivalent braid words produce the same algebraic component when state and policy digests also match.
- **ETH (Exact Trace Hash):** SHA-256 over a versioned canonical record containing the literal crossing word and ordered event list. It intentionally distinguishes different exact histories, including histories that share a TES.

TES and ETH are content fingerprints, not signatures. They do not authenticate who created a record. Authenticity requires a separate signature and key-management layer. A trusted digest or signed checkpoint must be retained outside the mutable record store to detect wholesale rewriting.

Canonicalization uses a deliberately restricted portable JSON subset: object keys must be strings; integers must remain within the exact interoperable range of +/- 9,007,199,254,740,991; floating-point values are rejected and must be encoded as decimal strings with an explicitly defined unit/scale. This avoids ambiguous key coercion and cross-runtime floating-point serialization differences. The encoding is versioned BCT canonical JSON, not a claim of full RFC 8785/JCS compliance.

## 3. Higher-order sheets

TIE-1 models a sheet as a finite abstract simplicial complex. Vertices identify persistent BCT entities or states. Edges represent pairwise relationships, triangles three-way relationships, tetrahedra four-way relationships, and higher simplices larger jointly constrained sets.

Every non-empty face of each simplex must also exist. Canonical encoding sorts vertex identifiers and simplices before hashing. This models n-way relationships without requiring a geometric embedding or asserting that software occupies physical extra dimensions.

The initial implementation does not calculate knot polynomials, Jones invariants, persistent homology, or physical brane dynamics. Those are separate research modules. A simplicial-complex digest is not a knot invariant.

## 4. Computer integration

| BCT Computer area | TIE-1 role | Authority rule |
|---|---|---|
| Braid Room | Display strands, crossings, sheet complexes, TES/ETH and resource use | Read-only presentation |
| Proof Room | Run Artin relation checks and sheet-closure validation; export deterministic evidence | Reports results; cannot certify itself |
| Control Room | Show pass/fail, limits, stale state, and operator action required | AVA cannot bypass policy |
| SB689 | Decide whether requested topology analysis is in scope and authorized | Admission remains external to TIE-1 |
| SB690 | Stage analysis inputs and record output as a transaction | Commit only after policy checks |
| SB688 | Quarantine failed or malformed analysis artifacts when policy requires | Existing containment authority only |
| SB712 | Compare independent attestations of selected outputs/checkpoints | TIE-1 does not simulate witness independence |
| Phoenix | Rebuild analysis cache from a certified source and re-run validation | No unverified source promotion |

### 4.1 HOT/WARM/COLD placement

- **HOT/RAM:** bounded active braid words, small sheet complexes, short-lived computed actions.
- **WARM/SSD:** staged inputs, canonical encodings, intermediate analysis results, dependency indexes.
- **COLD/SSD or independent media:** versioned reports, signed checkpoint references, retained exact traces.

Initial hard limits: 64 strands, 4,096 crossings per word, 100,000 expanded free-group tokens, simplex dimension 0–8, and 100,000 simplices. These are reference safety defaults, not performance guarantees. They must be bounded by hard ceilings.

### 4.2 Transaction flow

1. AVA requests analysis with operation ID, scope, state digest, policy digest, and resource budget.
2. SB689 validates identity, scope, policy, and authorization.
3. SB690 stages immutable inputs and records the operation.
4. TIE-1 validates the braid word and/or sheet complex and emits canonical outputs.
5. A separate verifier checks output schema, digests, and expected postconditions.
6. Results and exact trace are appended to the existing evidence path.
7. SB712 may attest a checkpoint only through configured independent witness identities.
8. Failed checks remain unpromoted and follow existing quarantine/escalation policy.

No topology result directly modifies protected files or changes a certified state.

## 5. Adversarial test plan

- Invalid generator indices, signs, malformed crossings, excessive strands, and crossing counts.
- Positive/negative generator cancellation.
- Adjacent braid relation and distant commutation.
- A pure braid that preserves strand permutation but is not the identity.
- Equivalent words produce matching Artin action/TES.
- Different state or policy digest changes TES.
- Reordered events change ETH.
- Non-canonical JSON values, including NaN, are rejected.
- Missing simplex faces, repeated vertices, duplicate simplices, excessive dimension, and simplex-budget exhaustion.
- Deterministic output under reordered input vertices.
- Artin-action expansion budget exhaustion and invalid CLI requests.
- Surrounding policy must prevent malformed or stale output promotion.

The local combined suite passed 44 tests, including the existing BCT Computer integrity tests and 27 TIE-1/CLI tests. During regression testing, an existing unclosed evidence-ledger file handle was found and fixed with a dedicated ResourceWarning regression test. The TIE-1-specific suite passed 27 tests, including algebraic relations for 2–8 strands, TES/ETH separation, sheet closure, deterministic encoding, resource caps, and valid/invalid CLI behavior. These tests are not yet a Windows integration, penetration, property-based fuzzing, model-checking, or comparative performance campaign.

## 6. Limitations and non-claims

- No quantum protection, quantum computation, physical extra dimensions, or string-theory validation.
- No claim that a simplicial complex is a physical sheet or a knot invariant.
- No claim that topology detects attacks missed by a canonical event graph or signed hash ledger.
- No cryptographic signatures, independent witness, or key custody in this module.
- No persistent homology or large-scale point-cloud computation.
- Artin action can expand substantially; work exceeding the hard token budget is rejected.
- Correct algebra does not imply that transaction, storage, Windows, or recovery layers are secure.

## 7. Retention gate

Keep TIE-1 only if controlled comparison shows measurable benefit over a simpler canonical event-graph/state-machine baseline: more precise equivalence detection, stronger reconstruction, clearer multi-party relationship validation, or useful anomaly detection without unacceptable CPU, RAM, latency, evidence-growth, or operator-complexity cost.

If it adds no measurable value, retain braid/sheet analysis as an optional explanation and visualization layer rather than a mandatory runtime gate.
