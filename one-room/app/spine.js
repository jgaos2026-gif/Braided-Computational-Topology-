'use strict';
/**
 * spine.js — the One Room integrity spine (Node stdlib only).
 *
 * Port of the verified Python canonical hash + chain verify:
 *   - ~/workspace/bct-phoenix-castle/ava_bct/core.py :: canonical_hash
 *     (json.dumps, sort_keys=True, ensure_ascii=False, DEFAULT separators
 *     ", " and ": ") — 24/24 Castle tests.
 *   - ~/workspace/bct-reference/bct_reference/hashing.py :: canonical_json
 *     (same formula) and gate.py :: six-layer gate (layers 1-6, same order;
 *     adapted below to the One Room ledger-event shape, which has different
 *     fields from a braid entry — see gateLedgerEvent).
 *
 * The spine is the ledger of record under the rooms. Every new ledger event
 * is hashed with canonicalHash (Python form). Events created before the
 * spine wiring used the server's old compact form (no spaces after "," and
 * ":"); verifyLedgerChain accepts that legacy form for pre-existing events
 * only, and flags them with legacy:true so the rooms show it honestly.
 * No QSM original code is used anywhere here (the 1211 bypass lives in
 * the old QSM file, which this module never imports or copies).
 *
 * JSON parity notes (Python json.dumps vs this port):
 *   - Keys sorted by code point (JS .sort() on ASCII keys is identical;
 *     astral-plane keys could order differently — our keys are ASCII).
 *   - ensure_ascii=False: non-ASCII is emitted raw UTF-8 in both.
 *   - Control characters, quotes and backslashes are escaped the same way
 *     by JSON.stringify and Python's encoder.
 *   - undefined object values are dropped (as JSON.stringify does);
 *     undefined array items become null. Python would raise on
 *     non-serializable values; our events never carry them.
 *   - Non-finite numbers throw here; Python would emit NaN/Infinity.
 *     Our events never carry them.
 */

const { createHash } = require('node:crypto');

const SPINE_VERSION = 'spine-canonical-v1';
const GENESIS_PREV_HASH = 'GENESIS';

// ---------------------------------------------------------------------------
// Canonical JSON — mirrors Python json.dumps(sort_keys=True,
// ensure_ascii=False) with the DEFAULT separators (", " and ": ").
// ---------------------------------------------------------------------------

function canonicalJson(value) {
  if (value === null) return 'null';
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) {
      throw new TypeError('spine: non-finite numbers have no canonical JSON form');
    }
    return JSON.stringify(value);
  }
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (typeof value === 'string') return JSON.stringify(value);
  if (Array.isArray(value)) {
    const parts = value.map((item) => (item === undefined ? 'null' : canonicalJson(item)));
    return `[${parts.join(', ')}]`;
  }
  if (typeof value === 'object') {
    const keys = Object.keys(value)
      .filter((key) => value[key] !== undefined)
      .sort();
    const parts = keys.map((key) => `${JSON.stringify(key)}: ${canonicalJson(value[key])}`);
    return `{${parts.join(', ')}}`;
  }
  throw new TypeError(`spine: value of type ${typeof value} has no canonical JSON form`);
}

/** SHA-256 hex of the canonical JSON — mirrors Castle canonical_hash. */
function canonicalHash(value) {
  return createHash('sha256').update(canonicalJson(value), 'utf8').digest('hex');
}

// ---------------------------------------------------------------------------
// Legacy compact form — the server's pre-spine hash. Kept ONLY so
// pre-existing events (e.g. the shipped genesis event) still verify.
// New events never use it.
// ---------------------------------------------------------------------------

function legacyCanonicalJson(value) {
  if (Array.isArray(value)) {
    return `[${value.map(legacyCanonicalJson).join(',')}]`;
  }
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${legacyCanonicalJson(value[key])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

function legacyEventHash(event) {
  const hex = createHash('sha256').update(legacyCanonicalJson(event), 'utf8').digest('hex');
  return `sha256:${hex}`;
}

/** Event hash: "sha256:<hex>" of the canonical JSON (spine form). */
function createEventHash(event) {
  return `sha256:${canonicalHash(event)}`;
}

/**
 * Re-hash every event and re-check every prevHash link.
 * An event's hash matches if it equals the spine form OR the legacy form
 * (legacy:true on that link). Links are checked the same either way.
 * Returns { ok, checked, brokenIndices, legacyCount, links }.
 */
function verifyLedgerChain(ledger) {
  const links = [];
  const brokenIndices = [];
  let legacyCount = 0;
  for (let index = 0; index < ledger.length; index++) {
    const event = ledger[index] || {};
    const { hash, ...rest } = event;
    const spineHash = createEventHash(rest);
    const isLegacy = typeof hash === 'string' && hash !== spineHash && hash === legacyEventHash(rest);
    const hashOk = typeof hash === 'string' && (hash === spineHash || isLegacy);
    if (isLegacy) legacyCount += 1;
    const linkOk = index === 0
      ? (event.prevHash === GENESIS_PREV_HASH || event.prevHash == null)
      : event.prevHash === ledger[index - 1].hash;
    const ok = hashOk && linkOk;
    if (!ok) brokenIndices.push(index);
    links.push({ index, id: event.id || null, hashOk, linkOk, ok, legacy: isLegacy });
  }
  return {
    ok: brokenIndices.length === 0,
    checked: ledger.length,
    brokenIndices,
    legacyCount,
    links,
  };
}

// ---------------------------------------------------------------------------
// Six-layer gate, adapted from bct-reference gate.py to the One Room
// ledger-event shape. Same layers, same order, same fail-closed rule: a
// refusal names the failed layer. Differences from gate.py (recorded, not
// hidden): braid entries carry thread_id/cycle_id/division/role/text; One
// Room events carry id/action/details/actor/admission/prevHash, so
//   identity   — actor known; AVA events must carry AVA attribution.
//   schema     — action/details bounds, no NUL byte, id + createdAt present.
//   crypto     — event hash recomputes (spine or legacy form) and
//                prevHash equals the chain head.
//   braid      — prevHash linkage present (GENESIS for the first event).
//   transaction— event id unique in the ledger.
//   audit      — X3 admission present, rule VERIFY_VALIDATE_CERTIFY_X3,
//                all three passes passed.
// Returns { ok, layer, reason } — layer is null when ok.
// ---------------------------------------------------------------------------

const KNOWN_ACTORS = ['AVA', 'System', 'Owner'];

function gateLedgerEvent(event, context = {}) {
  const e = event || {};
  const head = context.headHash !== undefined ? context.headHash : GENESIS_PREV_HASH;
  const knownIds = context.knownIds || new Set();

  // 1. identity
  if (!KNOWN_ACTORS.includes(e.actor)) {
    return { ok: false, layer: 'identity', reason: `unknown actor ${JSON.stringify(e.actor)}` };
  }
  if (e.actor === 'AVA') {
    const attribution = e.attribution || {};
    if (attribution.identity !== 'AVA' || typeof attribution.identityKeyLoaded !== 'boolean') {
      return { ok: false, layer: 'identity', reason: 'AVA event without AVA attribution (identity + identityKeyLoaded)' };
    }
  }

  // 2. schema
  if (typeof e.action !== 'string' || !e.action.trim() || e.action.length > 200) {
    return { ok: false, layer: 'schema', reason: 'action must be a non-empty string (max 200 chars)' };
  }
  if (typeof e.details !== 'string' || e.details.length > 4000) {
    return { ok: false, layer: 'schema', reason: 'details must be a string (max 4000 chars)' };
  }
  if (typeof e.details === 'string' && e.details.includes('\0')) {
    return { ok: false, layer: 'schema', reason: 'details contains a NUL byte' };
  }
  if (!e.id || !e.createdAt) {
    return { ok: false, layer: 'schema', reason: 'event id and createdAt are required' };
  }

  // 3. crypto — hash recomputes and prevHash equals the chain head.
  if (typeof e.hash === 'string') {
    const { hash, ...rest } = e;
    if (hash !== createEventHash(rest) && hash !== legacyEventHash(rest)) {
      return { ok: false, layer: 'crypto', reason: 'event hash does not recompute' };
    }
  }
  if (e.prevHash !== head) {
    return { ok: false, layer: 'crypto', reason: 'prevHash does not match chain head' };
  }

  // 4. braid — prevHash linkage present.
  if (e.prevHash !== GENESIS_PREV_HASH && typeof e.prevHash !== 'string') {
    return { ok: false, layer: 'braid', reason: 'prevHash linkage missing' };
  }

  // 5. transaction — event id unique.
  if (knownIds.has(e.id)) {
    return { ok: false, layer: 'transaction', reason: `event id ${e.id} already present` };
  }

  // 6. audit — X3 admission present and fully passed.
  const admission = e.admission || {};
  if (
    admission.rule !== 'VERIFY_VALIDATE_CERTIFY_X3' ||
    admission.requiredPasses !== 3 ||
    !Array.isArray(admission.passes) ||
    admission.passes.length !== 3 ||
    !admission.passes.every((pass) => pass && pass.pass === true) ||
    admission.allPassed !== true
  ) {
    return { ok: false, layer: 'audit', reason: 'X3 admission missing or not fully passed' };
  }

  return { ok: true, layer: null, reason: '' };
}

// ---------------------------------------------------------------------------
// AVA identity fingerprint — SHA-256 of the key, first 8 hex chars.
// This is a fingerprint, not the key: it attributes an answer to the AVA
// identity without ever writing, logging, or returning the key itself.
// Returns null when no key is loaded.
// ---------------------------------------------------------------------------

function fingerprintIdentityKey(key) {
  if (typeof key !== 'string' || !key) return null;
  return createHash('sha256').update(key, 'utf8').digest('hex').slice(0, 8);
}

module.exports = {
  SPINE_VERSION,
  GENESIS_PREV_HASH,
  canonicalJson,
  canonicalHash,
  legacyCanonicalJson,
  legacyEventHash,
  createEventHash,
  verifyLedgerChain,
  gateLedgerEvent,
  fingerprintIdentityKey,
  KNOWN_ACTORS,
};
