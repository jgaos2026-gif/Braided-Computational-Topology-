-- Cursor-paged AVA memory recall for BCT Computer / AVA.
-- Apply AFTER existing ava 001, 002, and 003 migrations in project jga-apps.
-- Every page verifies the complete remote chain before returning rows.
create or replace function ava.recall_memory_after(
  p_after_seq bigint default 0,
  p_limit integer default 100
) returns jsonb
language plpgsql
security definer
set search_path = ava, public, extensions
as $$
declare
  chain jsonb;
begin
  -- Serialize against append_memory so chain metadata and returned rows share one stable head.
  lock table ava.memories in share mode;
  chain := ava.verify_memory_chain();
  if coalesce((chain ->> 'ok')::boolean, false) is not true then
    raise exception 'AVA_GATE_REFUSED layer=crypto reason=memory chain verification failed';
  end if;
  return jsonb_build_object(
    'chain', chain,
    'rows', coalesce((
      select jsonb_agg(to_jsonb(m) order by m.seq)
      from (
        select entry_id, timestamp_text, thread_id, cycle_id, division, role,
               text, evidence_hash, previous_hash, entry_hash, source, seq, created_at
        from ava.memories
        where seq > greatest(0, coalesce(p_after_seq, 0))
        order by seq
        limit greatest(1, least(coalesce(p_limit, 100), 100))
      ) m
    ), '[]'::jsonb)
  );
end;
$$;

revoke all on function ava.recall_memory_after(bigint, integer) from public, anon, authenticated;

create or replace function public.ava_recall_memory_after(
  p_after_seq bigint default 0,
  p_limit integer default 100
) returns jsonb
language sql
security definer
set search_path = ava, public, extensions
as $$
  select ava.recall_memory_after(p_after_seq, p_limit);
$$;

revoke all on function public.ava_recall_memory_after(bigint, integer) from public, anon, authenticated;
grant execute on function public.ava_recall_memory_after(bigint, integer) to service_role;
