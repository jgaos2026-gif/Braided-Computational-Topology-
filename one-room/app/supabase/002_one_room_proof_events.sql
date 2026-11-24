-- ============================================================================
-- One Room Supabase mirror — 002_one_room_proof_events.sql
-- ============================================================================
-- Apply AFTER supabase/001_brick_one.sql, in the Supabase dashboard SQL
-- editor for project jga-apps (the Muse Supabase connector cannot run
-- raw SQL or apply migrations). Idempotent: every statement is guarded
-- (IF EXISTS / IF NOT EXISTS / ON CONFLICT-free), so re-running it is a
-- no-op.
--
-- What this is: the Supabase mirror of the One Room spine ledger. The
-- server writes each ledger event locally first (the local JSON ledger
-- is the record — the spine gate and the chain position are computed
-- locally), then mirrors the already-gated event into
-- public.proof_events as one row. The row stores the COMPLETE event
-- verbatim in the `event` jsonb column, so the hash chain verifies
-- identically whether it is read from Supabase or from the local file.
--
-- Why this table and NOT the live ava.memories chain: an ava.memories
-- entry is {thread_id, cycle_id, division, role, text} with entry_id /
-- entry_hash recomputed by ava.append_memory from those fields. A One
-- Room spine event {id, action, details, actor, admission, prevHash,
-- hash} cannot be expressed in that shape without losing its spine
-- hash, the source check on ava.memories forbids a One Room source, and
-- the live chain's owner's-room rule keeps room content out of it.
-- proof_events is a different table holding a different record; it does
-- not collide with the live ava chain, and nothing here touches the
-- tap, brick1, or ava schemas.
--
-- Access: the server uses the service-role key, which bypasses row
-- level security by design. That key is server-only — it is never sent
-- to the browser and never appears in any file. The RLS policies from
-- 001 stay as they are (authenticated users read/insert only their own
-- rows); the mirror rows carry user_id null for AVA/proof events and
-- the requesting user's id for owner POST /api/events calls.
--
-- No secrets in this file.
-- ============================================================================

-- 1. The server allows actions up to 200 chars (admission + API limit);
--    001 capped the column at 120. Relax it so a legal event can never
--    be refused by the mirror.
alter table public.proof_events drop constraint if exists proof_events_action_check;
alter table public.proof_events
  add constraint proof_events_action_check check (char_length(action) between 1 and 200);

-- 2. One mirror row per ledger event, ever. The event id lives inside
--    the jsonb; this unique index makes a retried or backfilled mirror
--    insert fail instead of duplicating the event. If this statement
--    fails with duplicate rows, the mirror already holds duplicates:
--    delete the extra rows (keep the earliest inserted_at per event id)
--    and re-run.
create unique index if not exists proof_events_event_id_idx
  on public.proof_events ((event ->> 'id'));

-- 3. The read order: created_at is the ledger order, inserted_at the
--    tiebreak (two events created in the same millisecond; a late
--    backfill still sorts by its earlier created_at).
create index if not exists proof_events_created_idx
  on public.proof_events (created_at, inserted_at);

-- 4. The contract, on the table itself, for the next reader.
comment on table public.proof_events is
  'One Room spine-ledger mirror. One row per ledger event; the full event is stored verbatim in the event jsonb column. Local JSON ledger is the record; this table is the mirror. Never write here by hand and never edit a row: the spine hash chain verifies from this table exactly as from the local file. Separate from the live ava.memories chain, which this table does not touch.';
