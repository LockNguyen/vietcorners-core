-- auth: run once in each app's Supabase project (SQL Editor). Safe to run again.
-- demo/supabase/migrations/20260101000000_auth.sql is a copy of this file and must stay identical (a test checks).
--
-- Only emails in `allowed_emails` can create an account. Supabase's "Before User Created" hook calls
-- `allow_only_invited` before the account exists, so a stranger is refused and their email is never stored.

-- 1. The allowlist ----------------------------------------------------------
-- Lower case on both sides: Google may return "Name@Gmail.com".
create table if not exists public.allowed_emails (
  email text primary key check (email = lower(email))
);

-- RLS on, and one policy for the hook alone: the public key reads and writes nothing. The server (service role)
-- skips RLS. supabase_auth_admin does not, so without its policy the hook would see an empty table and refuse everyone.
alter table public.allowed_emails enable row level security;
revoke all on public.allowed_emails from authenticated, anon;
grant select on public.allowed_emails to supabase_auth_admin;

drop policy if exists "The sign-up hook reads the allowlist" on public.allowed_emails;
create policy "The sign-up hook reads the allowlist" on public.allowed_emails
  for select to supabase_auth_admin using (true);

-- 2. The hook -----------------------------------------------------------------
-- Not `security definer`: it runs as supabase_auth_admin with the grants below (Supabase's advice).
-- Returns '{}' to allow, or an error that Supabase passes on to the callback as `error_description`.
create or replace function public.allow_only_invited(event jsonb) returns jsonb
language plpgsql stable set search_path = '' as $$
begin
  if exists (
    select 1 from public.allowed_emails where email = lower(event -> 'user' ->> 'email')
  ) then
    return '{}'::jsonb;
  end if;

  return jsonb_build_object(
    'error', jsonb_build_object('message', 'not-invited', 'http_code', 403)
  );
end;
$$;

grant usage on schema public to supabase_auth_admin;
grant execute on function public.allow_only_invited(jsonb) to supabase_auth_admin;
revoke execute on function public.allow_only_invited(jsonb) from authenticated, anon, public;
