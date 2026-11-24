'use strict';
/**
 * mock-supabase.js — a small local stand-in for Supabase, for testing the
 * One Room server's Supabase path WITHOUT the live project.
 *
 * Why it exists: the live Supabase connector placement is stuck
 * (bearer_header), so the server cannot be verified against the real
 * project from the build VM. This mock mimics exactly the endpoints the
 * server's supabase-js client uses — PostgREST insert/select on a table
 * and GoTrue getUser — and nothing else. A pass against this mock proves
 * the server's code path (writes land, reads come back, fallback works);
 * the LIVE Supabase check happens on the HP after John enters his keys.
 *
 * Endpoints:
 *   GET  /auth/v1/user            — 200 {user} when the apikey header is
 *                                    present and Authorization is
 *                                    `Bearer <MOCK_AUTH_TOKEN>`; else 401.
 *   GET  /rest/v1/<table>         — rows as JSON. Query params honoured:
 *                                    select=event | select=* (default *),
 *                                    order=<col>.asc|.desc (repeatable),
 *                                    limit=<n>.
 *   POST /rest/v1/<table>         — stores one row (object body) or many
 *                                    (array body). Assigns inserted_at,
 *                                    strictly increasing per table so the
 *                                    server's created_at/inserted_at
 *                                    ordering is testable. Returns 201
 *                                    with an empty body when
 *                                    Prefer: return=minimal (what
 *                                    supabase-js sends for a plain
 *                                    insert), else the stored rows.
 *   GET  /__mock/state            — {tables: {name: {rows: n, ids: [...]}}}
 *                                    for test inspection. No header values.
 *   POST /__mock/reset            — clears all tables.
 *
 * No real credentials: the auth token is a random UUID generated at
 * startup (override with MOCK_AUTH_TOKEN for a repeatable run) and is
 * printed once to stdout so the test driver can use it — it never
 * appears in this file. The `apikey` header is checked for presence
 * only, never compared to a value, so the server can use any placeholder
 * service-role key. Nothing secret is logged: the log lines carry
 * method, path, status, and row counts only — never headers or bodies.
 *
 * Env: MOCK_SUPABASE_PORT (default 54321), MOCK_AUTH_TOKEN,
 * MOCK_DELAY_MS (default 0; delays /rest/v1/* responses only, so a
 * slow-mirror test does not slow the auth call).
 *
 * Run: node mock-supabase.js
 */

const http = require('node:http');
const { randomUUID } = require('node:crypto');

const PORT = Number(process.env.MOCK_SUPABASE_PORT || 54321);
const AUTH_TOKEN = process.env.MOCK_AUTH_TOKEN || randomUUID();
const DELAY_MS = Number(process.env.MOCK_DELAY_MS || 0);

const tables = new Map(); // name -> { rows: [], lastInsertedAtMs: number }
const MOCK_USER = { id: 'mock-user-1', email: 'owner@example.test', role: 'authenticated' };

function tableState(name) {
  if (!tables.has(name)) tables.set(name, { rows: [], lastInsertedAtMs: 0 });
  return tables.get(name);
}

function nextInsertedAt(state) {
  // Strictly increasing, even within one millisecond, so ordering by
  // inserted_at is deterministic in tests.
  const now = Date.now();
  const ms = Math.max(now, state.lastInsertedAtMs + 1);
  state.lastInsertedAtMs = ms;
  return new Date(ms).toISOString();
}

function log(method, path, status, extra) {
  console.log(`[mock-supabase] ${method} ${path} -> ${status}${extra ? ` ${extra}` : ''}`);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', (chunk) => { body += chunk; });
    req.on('end', () => {
      if (!body) return resolve(null);
      try {
        resolve(JSON.parse(body));
      } catch (error) {
        reject(error);
      }
    });
    req.on('error', reject);
  });
}

function compareValues(a, b) {
  if (a === b) return 0;
  if (a === undefined || a === null) return -1;
  if (b === undefined || b === null) return 1;
  return String(a) < String(b) ? -1 : 1;
}

function handleRestGet(url, res) {
  const tableName = url.pathname.split('/')[3] || '';
  const state = tableState(tableName);
  let rows = [...state.rows];
  const orders = url.searchParams
    .getAll('order')
    // supabase-js joins chained .order() calls into ONE comma-joined
    // param (order=created_at.asc,inserted_at.asc); PostgREST also
    // accepts repeated params. Split both forms into single clauses.
    .flatMap((value) => value.split(','))
    .map((clause) => clause.trim())
    .filter(Boolean);
  if (orders.length > 0) {
    rows.sort((a, b) => {
      for (const order of orders) {
        const [column, direction] = order.split('.');
        const cmp = compareValues(a[column], b[column]);
        if (cmp !== 0) return direction === 'desc' ? -cmp : cmp;
      }
      return 0;
    });
  }
  const limit = Number(url.searchParams.get('limit') || 0);
  if (Number.isFinite(limit) && limit > 0) rows = rows.slice(0, limit);
  const select = url.searchParams.get('select') || '*';
  const out = select === 'event' ? rows.map((row) => ({ event: row.event })) : rows;
  res.writeHead(200, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify(out));
  log('GET', url.pathname + url.search, 200, `rows=${out.length}`);
}

async function handleRestPost(req, url, res) {
  const tableName = url.pathname.split('/')[3] || '';
  let payload;
  try {
    payload = await readBody(req);
  } catch (_error) {
    res.writeHead(400, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ message: 'invalid json body' }));
    log('POST', url.pathname, 400);
    return;
  }
  const incoming = Array.isArray(payload) ? payload : [payload];
  const state = tableState(tableName);
  const stored = [];
  for (const row of incoming) {
    if (!row || typeof row !== 'object') continue;
    // Idempotency guard, mirroring the unique index in
    // 002_one_room_proof_events.sql: a row whose event id is already
    // stored is a duplicate mirror, not a new row.
    const eventId = row.event && row.event.id;
    if (eventId && state.rows.some((existing) => existing.event && existing.event.id === eventId)) {
      res.writeHead(409, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ message: 'duplicate key value violates unique constraint "proof_events_event_id_idx"', code: '23505' }));
      log('POST', url.pathname, 409, 'duplicate event id');
      return;
    }
    const storedRow = { ...row, inserted_at: nextInsertedAt(state) };
    state.rows.push(storedRow);
    stored.push(storedRow);
  }
  const prefer = String(req.headers.prefer || '');
  if (prefer.includes('return=representation')) {
    res.writeHead(201, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(stored));
  } else {
    res.writeHead(201);
    res.end();
  }
  log('POST', url.pathname, 201, `stored=${stored.length} total=${state.rows.length}`);
}

function createMockSupabase(options = {}) {
  const port = options.port || PORT;
  const server = http.createServer(async (req, res) => {
    let url;
    try {
      url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
    } catch (_error) {
      res.writeHead(400, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ message: 'invalid request url' }));
      return;
    }

    if (DELAY_MS > 0 && url.pathname.startsWith('/rest/v1/')) {
      await new Promise((resolve) => setTimeout(resolve, DELAY_MS));
    }

    if (req.method === 'GET' && url.pathname === '/auth/v1/user') {
      const authorization = req.headers.authorization || '';
      const hasApiKey = Boolean(req.headers.apikey);
      if (!hasApiKey || authorization !== `Bearer ${AUTH_TOKEN}`) {
        res.writeHead(401, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ message: 'invalid access token' }));
        log('GET', url.pathname, 401);
        return;
      }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(MOCK_USER));
      log('GET', url.pathname, 200);
      return;
    }

    if (req.method === 'GET' && url.pathname.startsWith('/rest/v1/')) {
      handleRestGet(url, res);
      return;
    }

    if (req.method === 'POST' && url.pathname.startsWith('/rest/v1/')) {
      await handleRestPost(req, url, res);
      return;
    }

    if (req.method === 'GET' && url.pathname === '/__mock/state') {
      const out = { tables: {} };
      for (const [name, state] of tables) {
        out.tables[name] = {
          rows: state.rows.length,
          eventIds: state.rows.map((row) => (row.event && row.event.id) || row.id || null),
        };
      }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(out));
      log('GET', url.pathname, 200);
      return;
    }

    if (req.method === 'POST' && url.pathname === '/__mock/reset') {
      tables.clear();
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ ok: true }));
      log('POST', url.pathname, 200);
      return;
    }

    res.writeHead(404, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ message: 'not found' }));
    log(req.method, url.pathname, 404);
  });

  server.listen(port, '127.0.0.1', () => {
    console.log(`[mock-supabase] listening on http://127.0.0.1:${port}`);
    console.log(`MOCK_AUTH_TOKEN=${AUTH_TOKEN}`);
  });
  return server;
}

if (require.main === module) {
  createMockSupabase();
}

module.exports = { createMockSupabase };
