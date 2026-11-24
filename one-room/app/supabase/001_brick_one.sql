create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.proof_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete set null,
  action text not null check (char_length(action) between 1 and 120),
  created_at timestamptz not null,
  event jsonb not null,
  inserted_at timestamptz not null default timezone('utc', now())
);

create index if not exists proof_events_user_created_idx on public.proof_events (user_id, created_at);

create table if not exists public.rental_requests (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete set null,
  brick_id text not null,
  business_type text not null,
  requested_days integer not null check (requested_days between 1 and 365),
  contact_email text not null check (position('@' in contact_email) > 1),
  status text not null default 'requested' check (status in ('requested', 'approved', 'declined')),
  created_at timestamptz not null default timezone('utc', now())
);

create index if not exists rental_requests_user_created_idx on public.rental_requests (user_id, created_at);

alter table public.profiles enable row level security;
alter table public.proof_events enable row level security;
alter table public.rental_requests enable row level security;

drop policy if exists "users can read own profile" on public.profiles;
create policy "users can read own profile" on public.profiles for select to authenticated using (id = auth.uid());
drop policy if exists "users can update own profile" on public.profiles;
create policy "users can update own profile" on public.profiles for update to authenticated using (id = auth.uid()) with check (id = auth.uid());
drop policy if exists "users can read own proof events" on public.proof_events;
create policy "users can read own proof events" on public.proof_events for select to authenticated using (user_id = auth.uid());
drop policy if exists "users can insert own proof events" on public.proof_events;
create policy "users can insert own proof events" on public.proof_events for insert to authenticated with check (user_id = auth.uid());

drop policy if exists "users can read own rental requests" on public.rental_requests;
create policy "users can read own rental requests" on public.rental_requests for select to authenticated using (user_id = auth.uid());
drop policy if exists "users can insert own rental requests" on public.rental_requests;
create policy "users can insert own rental requests" on public.rental_requests for insert to authenticated with check (user_id = auth.uid());