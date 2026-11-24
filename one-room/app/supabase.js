'use strict';
/**
 * supabase.js — Supabase repository for the One Room server.
 *
 * One table: public.proof_events (see supabase/001_brick_one.sql for the
 * original definition and supabase/002_one_room_proof_events.sql for the
 * One Room additions). Each row stores the COMPLETE spine event verbatim
 * in the `event` jsonb column, so the hash chain verifies identically
 * whether it is read from Supabase or from the local JSON ledger.
 *
 * Why a separate table, not the live ava.memories chain (project
 * jga-apps, schemas tap/brick1/ava): an ava.memories entry is
 * {thread_id, cycle_id, division, role, text} with entry_id/entry_hash
 * recomputed by ava.append_memory from those fields. A One Room spine
 * event {id, action, details, actor, admission, prevHash, hash} cannot
 * be expressed in that shape without losing its spine hash, the source
 * check forbids a One Room source, and the live chain's owner's-room
 * rule keeps room content out of it. proof_events collides with nothing
 * in the live apps: it is a different table holding a different record.
 *
 * Write discipline (deliberately different from the ava chain's
 * "Supabase first"): the LOCAL ledger is the record here — the spine
 * gate and the chain position (prevHash) are computed locally against
 * the local ledger, so the server writes locally first and then mirrors
 * the already-gated event to Supabase. A failed mirror never fails the
 * request and never loses the event: it is recorded in lastWrite,
 * mirrorBehind is set, and the next write backfills the missing events
 * in ledger order before mirroring the new one. Reads prefer Supabase
 * when it is serving and the mirror is current, and fall back to the
 * local ledger otherwise (the server owns that choice; see server.js
 * readServingLedger — this module only reports the facts).
 *
 * The service-role key is server-only: it is sent by the supabase-js
 * client as the `apikey` header (and Bearer, as the library does) to
 * the Supabase REST/auth endpoints only. It is never included in any
 * status object, response, log, or error string from this module.
 * No key, URL, or secret appears in this file.
 */

const { randomUUID } = require('node:crypto');

const TABLE = 'proof_events';

function readSupabaseConfig(env = process.env) {
  const url = env.SUPABASE_URL || '';
  const serviceRoleKey = env.SUPABASE_SERVICE_ROLE_KEY || '';
  const anonKey = env.SUPABASE_ANON_KEY || '';
  return {
    configured: Boolean(url && serviceRoleKey),
    url,
    serviceRoleKey,
    anonKey,
    missing: [!url && 'SUPABASE_URL', !serviceRoleKey && 'SUPABASE_SERVICE_ROLE_KEY'].filter(Boolean),
  };
}

// Error text that is safe to report: a short slice of the message only.
// Supabase/PostgREST errors never contain key material, but nothing
// longer than this is ever surfaced.
function safeError(error) {
  return String((error && error.message) || error || 'unknown error').slice(0, 200);
}

// Is this error a transport failure reaching Supabase (rather than an
// auth rejection)? gotrue-js reports a dead endpoint as
// AuthRetryableFetchError with status 0; PostgREST/undici report it as
// a TypeError 'fetch failed' (cause ECONNREFUSED and friends). An auth
// rejection is AuthApiError with an HTTP status (401 for a bad token)
// and is NOT unreachable. Used by the server to decide whether a
// Supabase-backed auth check can be bypassed for a local write.
function isSupabaseUnreachable(error) {
  if (!error) return false;
  if (error.name === 'AuthRetryableFetchError') return true;
  if (error.status === 0) return true;
  const message = String(error.message || '');
  if (/fetch failed|network request failed|socket hang up|ECONNREFUSED|ENOTFOUND|ETIMEDOUT|EAI_AGAIN/i.test(message)) return true;
  const code = error.code || (error.cause && error.cause.code);
  if (typeof code === 'string' && /^(ECONNREFUSED|ENOTFOUND|ETIMEDOUT|EAI_AGAIN|ECONNRESET|EPIPE)$/.test(code)) return true;
  if (error.cause) return isSupabaseUnreachable(error.cause);
  return false;
}

function createSupabaseRepository(options = {}) {
  const config = readSupabaseConfig(options.env);
  let client = options.client || null;

  if (!client && config.configured) {
    let createClient;
    try {
      ({ createClient } = require('@supabase/supabase-js'));
    } catch (_error) {
      throw new Error('Supabase is configured but @supabase/supabase-js is not installed');
    }
    client = createClient(config.url, config.serviceRoleKey, {
      auth: { autoRefreshToken: false, persistSession: false },
    });
  }

  const enabled = Boolean(client && config.configured) || Boolean(options.client);

  // Last-known backend facts. null before anything has been attempted.
  // reachable: true/false, or null when nothing has checked yet.
  // mirrorSynced: true once a backfill has confirmed the mirror holds
  // every local event up to the current head (false at start, so the
  // first mirror attempt backfills instead of assuming an empty table
  // means an empty ledger — without this, the first mirrored event
  // would point at a genesis the mirror never received, and a remote
  // chain verify would report the first link broken).
  let lastWrite = null;
  let lastRead = null;
  let reachable = null;
  let mirrorBehind = false;
  let mirrorSynced = false;

  function recordWrite(ok, error) {
    lastWrite = { ok, at: new Date().toISOString(), error: ok ? null : safeError(error) };
    reachable = ok ? true : false;
    mirrorBehind = !ok;
  }

  function recordRead(ok, error) {
    lastRead = { ok, at: new Date().toISOString(), error: ok ? null : safeError(error) };
    reachable = ok ? true : false;
  }

  const repository = {
    status() {
      // No URL, no key, no key-derived value in here — ever.
      return {
        provider: enabled ? 'supabase' : 'local-json',
        configured: enabled,
        missing: enabled ? [] : config.missing,
        serviceRoleKeyServerOnly: true,
        table: TABLE,
        reachable,
        lastWrite,
        lastRead,
        mirrorBehind,
        mirrorSynced,
      };
    },

    async probe() {
      // Cheap reachability check: one row, no data kept. Runs once in
      // the background at construction when configured; never blocks
      // startup. Returns true when Supabase answered, false otherwise.
      if (!enabled) return false;
      try {
        const result = await client.from(TABLE).select('event').limit(1);
        if (result.error) throw result.error;
        recordRead(true, null);
        return true;
      } catch (error) {
        recordRead(false, error);
        return false;
      }
    },

    async getUser(accessToken) {
      if (!enabled || !accessToken) return null;
      const result = await client.auth.getUser(accessToken);
      if (result.error) throw result.error;
      return result.data.user || null;
    },

    async listEvents() {
      if (!enabled) return null;
      try {
        // created_at is the ledger order (set at local append); the
        // inserted_at tiebreak covers two events created in the same
        // millisecond, and a late backfill (inserted later than a newer
        // event) still sorts by its earlier created_at.
        const result = await client
          .from(TABLE)
          .select('event')
          .order('created_at', { ascending: true })
          .order('inserted_at', { ascending: true });
        if (result.error) throw result.error;
        const events = (result.data || []).map((row) => row.event);
        recordRead(true, null);
        return events;
      } catch (error) {
        recordRead(false, error);
        throw error;
      }
    },

    async appendEvent(event, userId = null) {
      if (!enabled) return null;
      try {
        const result = await client.from(TABLE).insert({
          id: randomUUID(),
          user_id: userId,
          action: event.action,
          created_at: event.createdAt,
          event,
        });
        if (result.error) throw result.error;
        recordWrite(true, null);
        return event;
      } catch (error) {
        recordWrite(false, error);
        throw error;
      }
    },

    // Insert every local event the mirror is missing, in ledger order.
    // Called by the server before mirroring a new event when the mirror
    // is behind or has never been synced. The caller passes the ledger
    // WITHOUT the event currently being mirrored (that event is appended
    // right after, by appendEvent), so a backfill never duplicates it.
    // Returns { backfilled, remoteCount }.
    async backfill(localEvents) {
      if (!enabled) return null;
      const remote = await repository.listEvents();
      const remoteIds = new Set((remote || []).map((entry) => entry && entry.id));
      const missing = (localEvents || []).filter((entry) => entry && entry.id && !remoteIds.has(entry.id));
      for (const event of missing) {
        // appendEvent records the write; a failure throws and keeps
        // mirrorBehind set, so the next write retries the backfill.
        await repository.appendEvent(event, null);
      }
      mirrorBehind = false;
      mirrorSynced = true;
      return { backfilled: missing.length, remoteCount: (remote || []).length };
    },

    // The mirror may or may not hold the event from an attempt whose
    // outcome is unknown (e.g. it timed out): flag it behind so the
    // next write backfills and reconciles, instead of assuming sync.
    // A later success or failure of that attempt overwrites lastWrite.
    markMirrorBehind(reason) {
      mirrorBehind = true;
      lastWrite = { ok: false, at: new Date().toISOString(), error: String(reason || 'mirror behind').slice(0, 200) };
    },

    async createRentalRequest(request, userId = null) {
      if (!enabled) return null;
      const result = await client.from('rental_requests').insert({ ...request, user_id: userId });
      if (result.error) throw result.error;
      return result.data && result.data[0] ? result.data[0] : request;
    },
  };

  // Reachability probe, fire-and-forget: it updates reachable/lastRead
  // when it lands and never blocks construction or server startup.
  if (enabled) {
    repository.probe().catch(() => {});
  }

  return repository;
}

module.exports = { createSupabaseRepository, readSupabaseConfig, isSupabaseUnreachable };
