-- Create this table in the Supabase SQL editor.
-- Browser/anon/authenticated roles receive no access. The server-side service role
-- key is required for sync and must never be embedded in rooms/index.html.
create table if not exists public.bct_events (
  record_hash text primary key,
  previous_hash text,
  timestamp_utc timestamptz,
  event text,
  details jsonb not null default '{}'::jsonb,
  record jsonb not null
);
alter table public.bct_events enable row level security;
revoke all on table public.bct_events from anon, authenticated;
grant all on table public.bct_events to service_role;
create index if not exists bct_events_timestamp_idx on public.bct_events(timestamp_utc);
