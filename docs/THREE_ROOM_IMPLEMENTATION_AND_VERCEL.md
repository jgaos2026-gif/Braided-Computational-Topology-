# BCT Computer Three-Room Implementation and Vercel

**Status:** Initial working slice. Verify CI and target-machine behavior before claiming operational readiness.

- One loopback Python API is the source for all three rooms.
- Control reads host telemetry from the existing Resource Governor.
- Proof reads a local hash-chain ledger and can run a controlled isolated corruption test.
- Braid renders 54 predictor strands, 9 anchor knots, and 3 group anchors. It does not claim live per-strand activity without event-linked strand IDs.
- UI failure state is disconnected/no live data, never invented metrics.

## Local API
Run `python -m bct_computer.rooms_api`. API binds to loopback port 8765. Run the isolated test directly with `python -m bct_computer.rooms_api --fault-demo`.

For the interactive Proof Room action configure `BCT_ENABLE_DEMO_INJECTION=1`, a long random `BCT_CONTROL_TOKEN`, exact browser origins in `BCT_ALLOWED_ORIGINS`, and protected `BCT_ROOMS_STATE`. Keep the API on loopback. Do not expose it remotely without reviewed authentication, TLS, firewall, and authorization controls.

## Memory braid
`MemoryBraid` persists COLD memory, stages it in SSD verification pockets, and requires distinct certify (HMAC/provenance), verify (digest/byte count), and validate (schema/policy) gates before HOT admission. Failed candidates are quarantined and logged. Set `BCT_MEMORY_VERIFY_KEY` only when a protected verifier key is available. The store verifies an externally prepared HMAC certificate and does not sign its own candidate. HMAC is symmetric, so separate signer/verifier custody or asymmetric signatures are still required for a genuine independent trust boundary. No distributed witness or complete AVA model integration is included.

## Navy Linux hardening
`linux_hardening.py` provides read-only package/service/socket inventory, explicit-policy compliance scoring, and a dependency-review plan. It does not remove packages or disable services. Execution requires mission dependency analysis, package-manager simulation review, signed policy, authorization, rollback, and target-image functional regression tests.

## Vercel
The repository includes `vercel.json` and static frontend in `web/`. Connect the GitHub repository to Vercel and deploy the repository root; Vercel serves the `web/` output directory. No deployment is claimed until the build result and URL are verified. The browser defaults to `http://127.0.0.1:8765`; add the exact deployed origin to `BCT_ALLOWED_ORIGINS` on the local API host. A public static UI is not a replacement for an authenticated local agent.

## Navy boundary
This addition supports Linux inventory and policy assessment, not autonomous removal or a penetration test. No classified use, Navy approval, ATO, or operational certification is implied.
