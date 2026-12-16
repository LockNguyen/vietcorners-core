-- push: run once per app's Supabase project (SQL Editor), after web/auth/schema.sql. Safe to run again.
--
-- One row per device that agreed to notifications. A device belongs to whoever saved it last: on a shared phone the
-- notifications follow the person signed in now.

create table if not exists public.push_subscriptions (
  endpoint text primary key check (endpoint like 'https://%'),
  user_id uuid not null references auth.users on delete cascade,
  p256dh text not null,
  auth text not null,
  created_at timestamptz not null default now()
);

-- No policies on purpose: browsers save through save_push_subscription below, and only the server reads, with the
-- secret key (sendPush), because sending to someone means reading a device that is not yours.
alter table public.push_subscriptions enable row level security;
revoke all on public.push_subscriptions from anon, authenticated;

-- Saves this device for the signed-in person, taking it over from whoever saved it before (a plain insert would fail
-- for the second person on a shared phone, since they cannot see the first one's row).
create or replace function public.save_push_subscription(device_endpoint text, key_p256dh text, key_auth text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'Sign in first' using errcode = '42501';
  end if;

  insert into public.push_subscriptions (endpoint, user_id, p256dh, auth)
  values (device_endpoint, auth.uid(), key_p256dh, key_auth)
  on conflict (endpoint) do update
    set user_id = excluded.user_id, p256dh = excluded.p256dh, auth = excluded.auth;
end;
$$;

revoke execute on function public.save_push_subscription(text, text, text) from public, anon;
grant execute on function public.save_push_subscription(text, text, text) to authenticated;
