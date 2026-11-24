'use strict';
/**
 * immune.js — the One Room immune system (detection / quarantine ONLY).
 *
 * The spine (spine.js) stays the ledger of record. This module never
 * writes ledger events, never repairs the chain, and never claims more
 * than detection + quarantine:
 *
 *   1. Fabric v4.1.1 self-test — the verified Python Fabric
 *      (~/workspace/bct/integrity-fabric-v4/…, Ed25519, 64/64 self-test)
 *      is run as-is through Python on server start. It CANNOT run under
 *      Node as-is (it is Python and needs the `cryptography` package);
 *      porting it would be a reimplementation, not the verified code,
 *      so it is executed, not ported. When Python, the `cryptography`
 *      package, or the fabric file is missing, the self-test is reported
 *      as NOT RUN with the reason — never claimed as passed.
 *      Env overrides: FABRIC_PATH (fabric .py file), FABRIC_PYTHON
 *      (python binary, e.g. a venv python with `cryptography` installed).
 *   2. Node-native detection — always runs, stdlib only: the spine
 *      chain verify over the local ledger on every status read. A broken
 *      chain sets the quarantine flag.
 *   3. Quarantine, fail-closed — while quarantined, the server refuses
 *      new ledger appends (the server maps this to HTTP 503). Quarantine
 *      clears only when a fresh spine verify passes (i.e. after the
 *      ledger file is restored outside the server) — there is no
 *      in-server "unquarantine" override.
 */

const { execFile } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { verifyLedgerChain } = require('./spine');

const FABRIC_FILENAME = 'jga_universal_integrity_fabric_v4_1_1__11_zj45.py';
const FABRIC_SELF_TEST_TIMEOUT_MS = 120000;

function resolveFabricPath() {
  const candidates = [
    process.env.FABRIC_PATH,
    path.join(__dirname, 'immune', FABRIC_FILENAME),
    '/home/hatch/workspace/bct/integrity-fabric-v4/' + FABRIC_FILENAME,
  ].filter(Boolean);
  for (const candidate of candidates) {
    try {
      if (candidate && fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
        return candidate;
      }
    } catch (_error) {
      // Try the next candidate.
    }
  }
  return null;
}

function parseSelfTestOutput(stdout) {
  const total = /TOTAL:\s+(\d+)/.exec(stdout);
  const passed = /PASSED:\s+(\d+)/.exec(stdout);
  const failed = /FAILED:\s+(\d+)/.exec(stdout);
  if (!total || !passed || !failed) return null;
  return {
    total: Number(total[1]),
    passed: Number(passed[1]),
    failed: Number(failed[1]),
  };
}

/**
 * Run the Fabric self-test once. Never throws: every failure mode is
 * reported as { ran: false, reason } so the server can say so honestly.
 */
function runFabricSelfTest(options = {}) {
  const fabricPath = options.fabricPath || resolveFabricPath();
  if (!fabricPath) {
    return Promise.resolve({
      ran: false,
      total: null,
      passed: null,
      failed: null,
      reason: 'fabric file not found (set FABRIC_PATH to the Fabric v4.1.1 .py file)',
    });
  }
  const python = options.python || process.env.FABRIC_PYTHON || 'python3';
  const startedAt = Date.now();
  return new Promise((resolve) => {
    execFile(
      python,
      [fabricPath, '--self-test'],
      { timeout: options.timeoutMs || FABRIC_SELF_TEST_TIMEOUT_MS, maxBuffer: 4 * 1024 * 1024 },
      (error, stdout, stderr) => {
        const durationMs = Date.now() - startedAt;
        const counts = parseSelfTestOutput(String(stdout || ''));
        if (error) {
          const tail = String(stderr || error.message || error).slice(-300);
          resolve({
            ran: false,
            total: counts ? counts.total : null,
            passed: counts ? counts.passed : null,
            failed: counts ? counts.failed : null,
            durationMs,
            reason: `fabric self-test did not complete: ${tail}`,
          });
          return;
        }
        if (!counts) {
          resolve({
            ran: false,
            total: null,
            passed: null,
            failed: null,
            durationMs,
            reason: 'fabric self-test output could not be parsed (no TOTAL/PASSED/FAILED lines)',
          });
          return;
        }
        resolve({ ran: true, ...counts, durationMs, reason: null });
      }
    );
  });
}

/**
 * Immune state for one server. The Fabric self-test is kicked off once
 * per process (module-level singleton promise) so creating several
 * servers (e.g. in tests) does not spawn several Python runs.
 */
let fabricSelfTestPromise = null;

function createImmune(options = {}) {
  const state = {
    fabricSelfTest: { state: 'starting', ran: false, total: null, passed: null, failed: null, reason: null, durationMs: null },
    quarantined: false,
    quarantineReason: null,
    quarantinedAt: null,
    lastDetection: null,
  };

  function startFabricSelfTest() {
    if (!fabricSelfTestPromise) {
      fabricSelfTestPromise = runFabricSelfTest(options).then((result) => {
        state.fabricSelfTest = {
          state: result.ran ? 'ran' : 'not-run',
          ran: result.ran,
          total: result.total,
          passed: result.passed,
          failed: result.failed,
          durationMs: result.durationMs ?? null,
          reason: result.reason,
        };
        return state.fabricSelfTest;
      });
    }
    return fabricSelfTestPromise;
  }

  /**
   * Detection: run the spine chain verify over the given ledger (an array
   * of events, or null when there is no local ledger). Sets or clears the
   * quarantine flag. Returns the detection snapshot.
   */
  function detect(ledger) {
    const now = new Date().toISOString();
    if (!Array.isArray(ledger) || ledger.length === 0) {
      state.lastDetection = { at: now, state: 'no-ledger', eventCount: 0, brokenCount: 0, quarantined: false };
      return state.lastDetection;
    }
    const chain = verifyLedgerChain(ledger);
    const detection = {
      at: now,
      state: chain.ok ? 'healthy' : 'tamper-detected',
      eventCount: chain.checked,
      brokenCount: chain.brokenIndices.length,
      brokenIndices: chain.brokenIndices,
      legacyCount: chain.legacyCount,
      quarantined: !chain.ok,
    };
    state.lastDetection = detection;
    if (!chain.ok) {
      if (!state.quarantined) {
        state.quarantined = true;
        state.quarantineReason = `spine verify failed: ${chain.brokenIndices.length} broken link(s) at index ${chain.brokenIndices.join(', ')}`;
        state.quarantinedAt = now;
      }
    } else if (state.quarantined) {
      state.quarantined = false;
      state.quarantineReason = null;
      state.quarantinedAt = null;
    }
    return detection;
  }

  function status() {
    return {
      scope: 'detection-and-quarantine-only',
      spineIsLedgerOfRecord: true,
      fabricSelfTest: { ...state.fabricSelfTest },
      detection: state.lastDetection,
      quarantined: state.quarantined,
      quarantineReason: state.quarantineReason,
      quarantinedAt: state.quarantinedAt,
    };
  }

  return { startFabricSelfTest, detect, status, runFabricSelfTest };
}

module.exports = { createImmune, runFabricSelfTest, resolveFabricPath, FABRIC_FILENAME };
