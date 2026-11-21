# BCT Silence Mesh and Liquid Nodes

**Status:** hardened single-process reference engine. It is not a network transport,
kernel firewall, distributed quorum, or independently certified security boundary.

## Role in BCT

Silence Mesh is the message membrane and edge-containment reference layer. It provides
directed default-deny edges, authenticated envelopes, freshness checks, replay checks,
silent sender-facing rejection, edge-scoped quarantine, route avoidance, and a
hash-chained evidence ledger.

Liquid Nodes are bounded load holders. The mesh moves load only across an admitted
directed membrane. Isolation evacuates load to available live peers; any amount that
cannot be evacuated is retained on the isolated node and explicitly logged as
STRANDED. Brigade operations are flow_step, isolate, rejoin, route, and
assert_invariants.

## Security behavior

- Each direction has a distinct HMAC key derived from the mesh master secret.
- HMAC-SHA256 authenticates the canonical envelope body.
- Timestamps must be finite numeric values (booleans are rejected) and within the
  configured freshness window.
- Nonces are retained for the acceptance window. Expired entries are removed; if the
  cache is full, new messages fail closed rather than evicting live replay evidence.
- Invalid messages return no payload to the sender-facing caller. Internal evidence
  records a rejection reason.
- Repeated rejects quarantine only the directed edge, not the claimed source node.
  Flood traffic during quarantine is counted without one ledger row per packet.
- Routing avoids quarantined directed edges.
- Liquid transfers are blocked if the evidence chain is already invalid or the
  receiving membrane key has been corrupted.
- Accepted payloads and ledger data are detached from caller-owned mutable objects.
- Per-node inboxes and message payload sizes are bounded; overflow and oversized payloads are rejected and recorded rather than accumulating without limit.
- Payload complexity, nesting depth, cycles, and conservative encoded-size bounds are checked before canonical JSON/HMAC serialization, limiting avoidable serialization spikes.
- Optional JSONL ledger persistence flushes and fsyncs each append; reload verifies
  the chain before accepting the ledger.

## Example

```python
from bct_computer.silence_mesh import SilenceMesh

mesh = SilenceMesh.grid(3, 3, reject_threshold=5)
mesh.send("n0_0", "n0_1", {"kind": "health", "load": 0.42})

mesh.nodes["n0_0"].level = 75.0
moved = mesh.flow_step()
mesh.isolate("n1_1", reason="operator-approved test")
mesh.rejoin("n1_1")

assert mesh.assert_invariants()
print("moved:", moved)
print("evidence head:", mesh.ledger.head())
```

For a durable local evidence file:

```python
mesh = SilenceMesh.grid(3, 3, ledger_path="state/silence-mesh.jsonl")
```

The master key is generated in memory unless supplied by the caller. Production key
provisioning, rotation, protected persistence, independent node identities, and
external witness attestation are not implemented by this reference engine. Do not
hard-code a master secret in source control.

## Known boundaries and next engineering gates

1. **Single process only.** The mesh serializes local mutations with locks. It does not
   implement distributed atomic commit, consensus, or network transport.
2. **No external trust anchor.** A local administrator able to rewrite the entire
   ledger and its head can defeat a local hash chain. Production evidence needs
   signatures and independent witness storage.
3. **Key lifecycle incomplete.** Directional keys are derived from one in-memory
   master secret. No hardware-backed key storage, rotation, revocation, or enrollment
   protocol exists.
4. **Time policy incomplete.** Freshness currently uses wall-clock time. A distributed
   deployment needs authenticated clock policy, monotonic sequence numbers, and
   explicit disconnected-mode semantics.
5. **No resource isolation guarantee.** Liquid Node is a bounded simulation of load
   movement, not OS RAM migration, process scheduling, or cgroup/Job Object control.
6. **No independent security certification.** Passing tests validates only the
   represented behaviors in the test environment.

## Verification

Run from the repository root:

```powershell
py -3 -m compileall -q bct_computer tests
py -3 -m unittest discover -s tests -p "test_silence_mesh.py" -v
```

The GitHub Actions workflow runs the suite three consecutive times on Windows and
Ubuntu with Python 3.11 and 3.12. Those are CI results, not a test of the owner's
Pavilion or a Navy mission environment.

The adversarial suite covers randomized 6x6 churn, conservation and bounds, damaged
membrane rejection, key immutability under Brigade operations, forged-source flooding,
edge quarantine and cooldown, route avoidance, 10x10 convergence, mid-flow isolation,
stranded load, malformed and stale messages, replay-cache saturation, payload mutation,
concurrent sends, and durable-ledger tamper detection.
