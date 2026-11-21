# BCT Computer: Three-Room Implementation and Evidence Status

**Updated:** 2026-11-21  
**Repository:** Braided-Computational-Topology-  
**Status:** Incremental reference implementation. Not a Navy-ready or security-certified product.

## Three-room application

The local dashboard is served by \`python -m bct_computer.rooms_server --port 8765\` and is deliberately loopback-only.

- **Control Room:** samples the host through the existing read-only resource adapter and displays platform, Python runtime, available memory, and Supabase configuration presence.
- **Proof Room:** verifies the local hash-chain ledger and displays the actual Watchdog event log. A valid local hash chain is not an external signature, trusted timestamp, independent witness, or penetration-test result.
- **Braid Room:** displays HOT/WARM/COLD/quarantine counts from the local AVA memory-pipeline directories and a static 66-strand topology reference. The static drawing is not a measurement of live strand-level data movement.

The rooms consume one JSON state schema from one local service. This is a read-only first increment. There are no privileged control actions in the dashboard, no browser-to-Supabase secret, and no fabricated test metrics.

## AVA memory admission increment

\`bct_computer.memory_pipeline.MemoryBraidPipeline\` implements:
1. AVA/application supplies candidate identity, payload, provenance, and dependencies.
2. Candidate is atomically staged in WARM verification pockets.
3. Certify gate checks required provenance metadata completeness.
4. Verify gate recomputes SHA-256 and checks optional expected digest.
5. Validate gate checks JSON object shape, timezone-aware freshness, and duplicate dependencies.
6. Any failed gate moves the candidate to quarantine and prevents HOT admission.
7. All gates passing permits an in-process HOT entry and a durable content-addressed COLD copy.
8. Cold retrieval re-enters all three gates; demotion removes only HOT residency.

**Important limitation:** the current certify gate does not verify a digital signature, and the three gates do not yet constitute independent trust authorities. The implementation is a local reference pipeline, not the full cryptographic Möbius/witness system. The HOT dictionary is process-local RAM, not a managed OS memory region. The caller currently provides AVA selection decisions; autonomous AVA intelligence is not implemented by this module.

## Navy Linux hardening increment

\`bct_computer.linux_inventory\` collects package/service inventory using dpkg or rpm and systemd when available. Profile assessment returns unexpected and missing items for human review. It does not remove packages, disable services, alter kernel settings, or claim a vulnerability score.

The returned score is explicitly \`profile_alignment_not_security_score\`. A real Navy workflow still needs a signed mission profile, dependency graph, authorized change execution, functional/regression tests, security baseline scoring, and penetration testing.

## Supabase

- SQL schema: \`supabase/migrations/20261121_bct_events.sql\`.
- Server-side mirror: \`python -m bct_computer.supabase_sync --ledger PATH\`.
- Required environment variables: \`SUPABASE_URL\` and \`SUPABASE_SERVICE_ROLE_KEY\`.
- The service-role key must remain on the trusted machine/server and must never be placed in the browser, GitHub source, or a committed .env file.
- Apply the SQL migration in the Supabase SQL editor before first sync.
- Supabase is an evidence mirror. It is not an independent witness unless access, signing, retention, and administrative failure domains are separately designed and tested.

## Local commands

\`\`\`powershell
python -m unittest discover -s tests -v
python -m bct_computer.rooms_server --port 8765
\`\`\`

Open \`http://127.0.0.1:8765\`.

Linux inventory is callable from Python:
\`\`\`python
from bct_computer.linux_inventory import collect_inventory, inventory_json, assess_profile
inventory = collect_inventory()
print(inventory_json(inventory))
print(assess_profile(inventory, {"allowed_packages": [], "allowed_services": []}))
\`\`\`

## Still not implemented

- Complete Offline Trio shared-awareness and independent node identity/failure domains.
- Phoenix quarantine enforcement, capsule restore, verified checkpoint selection, and independent post-restore validation.
- Five-minute sectional checkpoint scheduler and 15-minute rotating Trio scan scheduler.
- SB689 authorization service and SB690 transactional operation broker as complete end-to-end services.
- Cryptographic certification/signature verification and external SB712 witness quorum.
- Complete live event correlation across all 66 strands; the dashboard currently shows a static topology.
- Full Navy Linux hardening execution, dependency analysis, functional preservation tests, defensible security scoring, and penetration test.
- Browser authentication, user roles, remote dashboard exposure, deployment hardening, and live Supabase sync verification.
- End-to-end Windows and Linux hardware tests, resource-pressure benchmarks, endurance runs, and independent security review.

A passing unit suite cannot close these gaps. All claims must remain tied to a commit, environment, exact test, and raw evidence.


## Continuous integration validation

This commit is used to trigger the Windows/Linux Python CI matrix. Record the resulting workflow run and any failures before promoting the implementation increment.
