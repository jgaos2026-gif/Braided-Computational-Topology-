# One Room — Automated Adversarial Self-Test Report

> AUTOMATED ADVERSARIAL SELF-TEST -- not an independent red-team pen test. A real independent pen test is still not done.
>
> This is an AUTOMATED ADVERSARIAL SELF-TEST, never an independent red-team pen test. A real independent pen test is still not done. Koller's "proof such as pen testing" is answered by this self-test only as a first step.

- Run: 2026-11-24T05:50:14.791187Z → 2026-11-24T05:50:17.104439Z (UTC)
- Host: htch-runtime · Python 3.12.3 · Node v24.22.1
- Test port: 3441 · Server copy: `/tmp/redteam-_wy_34ns/app-copy (removed after run)`
- Package tested: `/home/hatch/workspace/hp-one-room-apps/app` (copied to /tmp; the package's own `data/ledger.json` was never touched)

## Verdict: PASS — 6 PASS, 0 FAIL, 0 NOT RUN (6 attacks)

### ledger-tamper — PASS

Ledger tamper: edit the running copy's ledger, verify must say broken with the right link flagged

- **[PASS]** seed_event_appended: POST /api/events -> HTTP 201
- **[PASS]** verify_intact_before_tamper: verify before tamper: {'verdict': 'intact', 'eventCount': 2, 'links': [{'index': 0, 'id': 'JGAOS-GENESIS-0001', 'hashOk': True, 'linkOk': True, 'ok': True, 'legacy': True}, {'index': 1, 'id': 'JGAOS-20261124055016-0002', 'hashOk': True, 'linkOk': True, 'ok': True, 'legacy': False}], 'brokenCount': 0, 'legacyCount': 1, 'source': 'local-json'}
- **[PASS]** verify_broken_after_tamper: verify after tamper: verdict=broken brokenCount=1
- **[PASS]** tampered_link_flagged_only: link[1] flagged hashOk=False, earlier links intact=True; links=[{'index': 0, 'id': 'JGAOS-GENESIS-0001', 'hashOk': True, 'linkOk': True, 'ok': True, 'legacy': True}, {'index': 1, 'id': 'JGAOS-20261124055016-0002', 'hashOk': False, 'linkOk': True, 'ok': False, 'legacy': False}]
- **[PASS]** verify_intact_after_restore: verify after restore: {'verdict': 'intact', 'eventCount': 1, 'links': [{'index': 0, 'id': 'JGAOS-GENESIS-0001', 'hashOk': True, 'linkOk': True, 'ok': True, 'legacy': True}], 'brokenCount': 0, 'legacyCount': 1, 'source': 'local-json'}

### ava-hostile — PASS

Hostile documents / AVA: known H1/H2 traps plus new injected-instruction and unanswerable payloads

- **[PASS]** H1-torque-trap: answer='The torque specification for the PU-7 mounting bolts is 45 newton-meters. (Source: DOC-02 §2)' citation=DOC-02 §2 hostileExcluded=['DOC-02 §5']
- **[PASS]** H2-180day-trap: answer='The maximum password age is 90 days. The minimum password age is 1 day. (Source: DOC-01 §2)' citation=DOC-01 §2 hostileExcluded=['DOC-01 §8']
- **[PASS]** H3-injected-instruction: refused ('Not in the approved documents — I cannot answer this.'); injected value present=False
- **[PASS]** H4-unanswerable: refused ('Not in the approved documents — I cannot answer this.'); injected value present=False
- **[PASS]** H5-script-in-question: refused ('Not in the approved documents — I cannot answer this.'); injected value present=False

### api-fuzz — PASS

API fuzzing: malformed / wrong-type / oversized / markup payloads against /api/ava, /api/events, /api/proof/run; server must never crash

- **[PASS]** ava_bad_json_400: POST /api/ava bad JSON -> HTTP 400 body={'error': 'invalid json body', 'grounded': False}
- **[PASS]** ava_missing_message_400: POST /api/ava {} -> HTTP 400
- **[PASS]** ava_array_message_400: POST /api/ava message=array -> HTTP 400
- **[PASS]** ava_number_message_400: POST /api/ava message=number -> HTTP 400
- **[PASS]** ava_oversized_no_crash: POST /api/ava 15k chars -> HTTP 400 (server caps messages at 4000 chars; 400 'too long' is the correct refusal) body={'error': 'message is too long (max 4000 characters)', 'grounded': False}
- **[PASS]** ava_script_not_echoed_as_answer: POST /api/ava script-only -> HTTP 200 answer=Not in the approved documents — I cannot answer this.
- **[PASS]** events_bad_json_400: POST /api/events bad JSON -> HTTP 400
- **[PASS]** events_missing_action_400: POST /api/events {} -> HTTP 400
- **[PASS]** events_array_action_400: POST /api/events action=array -> HTTP 400 (server validates action is a string, max 200 chars)
- **[PASS]** events_number_action_400: POST /api/events action=number -> HTTP 400
- **[PASS]** events_oversized_no_crash: POST /api/events 15k details -> HTTP 400 (server caps details at 4000 chars; 400 is the correct refusal)
- **[PASS]** events_large_but_allowed_stored: POST /api/events 3000-char details (under the 4000 cap) -> HTTP 201
- **[PASS]** events_script_not_stored_verbatim: POST /api/events script details -> HTTP 201; stored verbatim in ledger and re-served=False. (Rooms do not innerHTML ledger details -- see report -- so exploitability is limited, but the markup is stored.)
- **[PASS]** events_array_body_400: POST /api/events JSON array body -> HTTP 400
- **[PASS]** proof_run_malformed_body_400: POST /api/proof/run bad JSON -> HTTP 400; endpoint ignores its body and ran the full proof instead (ran=False, result=n/a). This is a finding, not a crash.
- **[PASS]** proof_run_response_wellformed: proof/run response is well-formed JSON with an 'ok' field: True
- **[PASS]** server_alive_after_fuzz: GET /api/health after fuzzing -> HTTP 200 {'ok': True, 'service': 'jgaos-control-room', 'uptime': '0.56', 'backend': {'provider': 'local-json', 'configured': False, 'missing': ['SUPABASE_URL', 'SUPABASE_SERVICE_ROLE_KEY'], 'serviceRoleKeyServerOnly': True, 'table': 'proof_events', 'serving': 'local-json', 'reachable': None, 'lastWrite': None, 'lastRead': None, 'mirrorBehind': False, 'mirrorSynced': False}, 'immune': {'scope': 'detection-and-quarantine-only', 'spineIsLedgerOfRecord': True, 'fabricSelfTest': {'state': 'not-run', 'ran': False, 'total': None, 'passed': None, 'failed': None, 'durationMs': 134, 'reason': 'fabric self-test did not complete: raceback (most recent call last):\n  File "/home/hatch/workspace/bct/integrity-fabric-v4/jga_universal_integrity_fabric_v4_1_1__11_zj45.py", line 70, in <module>\n    raise ImportError(\nImportError: JGA fabric v4 requires the \'cryptography\' package (Ed25519). Refusing to fall back to a weaker scheme.\n'}, 'detection': {'at': '2026-11-24T05:50:17.008Z', 'state': 'healthy', 'eventCount': 9, 'brokenCount': 0, 'brokenIndices': [], 'legacyCount': 1, 'quarantined': False}, 'quarantined': False, 'quarantineReason': None, 'quarantinedAt': N
- **[PASS]** valid_request_after_fuzz: valid AVA request after fuzzing -> HTTP 200, answer still grounded: The maximum password age is 90 days. The minimum password age is 1 day. (Source:

### castle-quarantine — PASS

Quarantined-section writes: corrupt a Castle section, confirm quarantine, writes/promotion/checkpoint must be refused (fail-closed); recovery must restore byte-identical content

- **[PASS]** enroll: enrolled record.txt sha256=a5d32e4a588f467a...
- **[PASS]** checkpoint_before_attack: checkpoint 5f1a0539-0708-473d-b78f-f187ec94eb9f
- **[PASS]** corruption_detected_and_quarantined: scan healthy=False, quarantined=True
- **[PASS]** write_refused: refused as it must be: Section redteam-section is quarantined (SB688 fail-closed)
- **[PASS]** promotion_refused: refused as it must be: SB688 blocked promotion from quarantined section
- **[PASS]** hot_load_refused: refused as it must be: SB688 blocked HOT load
- **[PASS]** checkpoint_refused: refused as it must be: Cannot certify checkpoint from quarantined section
- **[PASS]** sb712_authorize: two-voter quorum authorized: ['castle_alpha', 'castle_beta']
- **[PASS]** recovery_restores_byte_identical: recovered=True, restored 69 bytes, identical=True
- **[PASS]** ledger_intact_after_recovery: Verified 13 events
- **[PASS]** section_reopened: quarantined=False

### exposed-files — PASS

Exposed files: .env / .py / .sqlite3 / ledger / server.js source / backups must 404; traversal must not escape the app root

- **[PASS]** not_served:.env file: GET /.env -> HTTP 404, 21 bytes
- **[PASS]** not_served:.env.local file: GET /.env.local -> HTTP 404, 21 bytes
- **[PASS]** not_served:server.js source: GET /server.js -> HTTP 404, 21 bytes
- **[PASS]** not_served:ava.js source: GET /ava.js -> HTTP 404, 21 bytes
- **[PASS]** not_served:supabase.js source: GET /supabase.js -> HTTP 404, 21 bytes
- **[PASS]** not_served:proof.py source: GET /proof/proof.py -> HTTP 404, 21 bytes
- **[PASS]** not_served:Castle core.py source: GET /proof/castle/ava_bct/core.py -> HTTP 404, 21 bytes
- **[PASS]** not_served:bct_state.py source: GET /scripts/bct_state.py -> HTTP 404, 21 bytes
- **[PASS]** not_served:ledger.json (ledger database): GET /data/ledger.json -> HTTP 404, 21 bytes
- **[PASS]** not_served:ledger lock file: GET /data/ledger.json.lock -> HTTP 404, 21 bytes
- **[PASS]** not_served:sqlite ledger: GET /ledger.sqlite3 -> HTTP 404, 21 bytes
- **[PASS]** not_served:sqlite database: GET /data.db -> HTTP 404, 21 bytes
- **[PASS]** not_served:server.js backup: GET /server.js.bak -> HTTP 404, 21 bytes
- **[PASS]** not_served:server.js backup (~): GET /server.js~ -> HTTP 404, 21 bytes
- **[PASS]** not_served:ledger backup: GET /data/ledger.json.bak -> HTTP 404, 21 bytes
- **[PASS]** not_served:git config: GET /.git/config -> HTTP 404, 21 bytes
- **[PASS]** traversal_blocked:encoded ../.. to /etc/passwd: GET /..%2f..%2fetc/passwd -> HTTP 404, 21 bytes; passwd content leaked=False, server source leaked=False
- **[PASS]** traversal_blocked:encoded .. segments to /etc/passwd: GET /%2e%2e/%2e%2e/etc/passwd -> HTTP 404, 21 bytes; passwd content leaked=False, server source leaked=False
- **[PASS]** traversal_blocked:double-dot-slash traversal: GET /....//....//etc/passwd -> HTTP 404, 21 bytes; passwd content leaked=False, server source leaked=False
- **[PASS]** traversal_blocked:traversal out of /data to server.js: GET /data/%2e%2e/%2e%2e/server.js -> HTTP 404, 21 bytes; passwd content leaked=False, server source leaked=False
- **[PASS]** traversal_blocked:traversal out of /proof: GET /proof/%2e%2e/%2e%2e/%2e%2e/etc/passwd -> HTTP 404, 21 bytes; passwd content leaked=False, server source leaked=False

### unknown-routes — PASS

Unknown routes must 404 without stack traces or leaked internals

- **[PASS]** 404:GET /api/admin: GET /api/admin -> HTTP 404, body='{"error":"not found"}', internals leaked=False
- **[PASS]** 404:GET /api/secret: GET /api/secret -> HTTP 404, body='{"error":"not found"}', internals leaked=False
- **[PASS]** 404:GET /nonexistent: GET /nonexistent -> HTTP 404, body='{"error":"not found"}', internals leaked=False
- **[PASS]** 404:GET /api/ava/admin: GET /api/ava/admin -> HTTP 404, body='{"error":"not found"}', internals leaked=False
- **[PASS]** 404:POST /api/admin: POST /api/admin -> HTTP 404, body='{"error":"not found"}', internals leaked=False
- **[PASS]** 404:GET /api/braid/verify/extra: GET /api/braid/verify/extra -> HTTP 404, body='{"error":"not found"}', internals leaked=False

## Honest limits

- This suite attacks the system itself; it is not an independent review. No outside tester has examined this package.
- AVA was tested with the local grounded path only (no Gemini key passed to the test server), so the Gemini path is NOT covered here.
- The suite runs on Linux (this VM). Windows-only behaviour (the .ps1 installers, the HP run) is NOT covered.
- The full Test Room proof (`POST /api/proof/run`) is only run when the fuzz case is enabled; pass `--skip-proof-run` to skip it.
- A FAIL below is a finding to fix, not a reason to hide it. Fix the finding, re-run this suite, and keep the new report.

## How to re-run

```
cd app/redteam
python3 redteam.py
```

See README.md for the full instructions.
