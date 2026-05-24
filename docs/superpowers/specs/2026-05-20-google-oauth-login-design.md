# Google OAuth Login Design

**Date:** 2026-05-20
**Project:** AI Time Tracker (`my-app/`)
**Status:** Approved (pending spec review)

## Goal

Wire up Google OAuth login on `/auth` so that authenticated users land on `/dashboard` and are mirrored into a `public.profiles` table in Supabase. Establish the SSR-based auth foundation that the rest of the app will build on.

This is the first concrete backend integration for the project. The `/dashboard` page in this work is a placeholder used only to verify the login flow end-to-end; the actual time tracker UI will be built in a separate cycle.

## Scope

**In scope:**
- Supabase client setup (`@supabase/ssr`) for browser, server, and middleware contexts
- Google OAuth flow via Supabase (PKCE), including callback route
- `public.profiles` table + trigger that mirrors `auth.users`
- Row Level Security policies on `profiles`
- Middleware-based route protection for `/dashboard` and `/auth`
- Placeholder `/dashboard` page (user info + logout)
- Browser-detected timezone sync into `profiles`

**Out of scope (recorded as follow-up work):**
- Navbar "Sign In" button wiring (must link to `/auth`)
- Navbar logged-in state display (avatar/name vs "Sign In")
- Polished error UI on `/auth` (toasts, error messaging)
- Logout redirect destination customization
- Actual time tracker functionality on `/dashboard`
- User-facing timezone settings UI

## Architecture

### Tech Choices

| Decision | Choice | Reason |
|---|---|---|
| Auth client | `@supabase/ssr` | Official package for Next.js App Router; stores session in cookies so server components, middleware, and route handlers can read it. PKCE flow by default. |
| User profile storage | `public.profiles` mirror table | `auth.users` is managed by Supabase and cannot be extended directly. Mirror table allows app-specific fields, RLS scoping, and clean FK targets for future time-tracking tables. |
| Mirror sync mechanism | Postgres trigger on `auth.users` INSERT | Standard Supabase pattern. Runs `security definer` so it can write to `public.profiles` even though `auth.users` is in a protected schema. |
| Route protection | Next.js middleware | Single place to refresh sessions and gate `/dashboard` and `/auth`. Avoids per-page guards. |
| Timezone handling | Stored in `profiles.timezone`, default `'Asia/Seoul'`; client component on `/dashboard` detects browser TZ on every mount and updates `profiles.timezone` if it differs | Time tracker session data stored as UTC timestamps (timezone-independent). Timezone needed only when computing user-facing aggregations like "today's usage". Checking on every dashboard load (rather than only first login) means a user who travels or changes locale stays in sync without manual action. |

### Route Behavior Matrix

| Path | Logged-out | Logged-in |
|---|---|---|
| `/` (hero) | Show hero | **Show hero** (no auto-redirect) |
| `/auth` | Show login form | **Redirect to `/dashboard`** |
| `/dashboard` | **Redirect to `/auth`** | Show dashboard |
| `/auth/callback` | Exchange code → set session cookie → redirect to `/dashboard` | (not a normal entry point) |

### End-to-end Flow

```
[/auth page]
     │ user clicks "Google로 계속하기"
     ▼
[browser: supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo: '${origin}/auth/callback' } })]
     │ Supabase redirects browser to Google consent screen
     ▼
[Google consent screen]
     │ user approves
     ▼
[Supabase redirects to /auth/callback?code=…]
     ▼
[/auth/callback Route Handler (server)]
     │ exchangeCodeForSession(code) → session cookie set
     │ (auth.users INSERT for new users → trigger inserts profiles row)
     ▼
[redirect to /dashboard]
     │ middleware verifies session → passes
     ▼
[/dashboard page]
     │ <TimezoneSync> client component mounts:
     │   detects Intl.DateTimeFormat().resolvedOptions().timeZone
     │   if different from profiles.timezone, runs UPDATE
     ▼
[done]
```

## Files

### New files

| Path | Purpose |
|---|---|
| `my-app/.env.local` | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` |
| `my-app/lib/supabase/client.ts` | Browser client via `createBrowserClient` |
| `my-app/lib/supabase/server.ts` | Server client via `createServerClient` bound to Next `cookies()` |
| `my-app/lib/supabase/middleware.ts` | Middleware helper that refreshes session and returns updated response |
| `my-app/middleware.ts` | Top-level Next middleware. Calls the helper, then guards `/dashboard` and `/auth`. |
| `my-app/app/auth/callback/route.ts` | Route Handler: exchange code → set cookie → redirect to `/dashboard` |
| `my-app/app/dashboard/page.tsx` | Protected page showing email/name/avatar + logout button |
| `my-app/app/dashboard/timezone-sync.tsx` | Client component that detects browser TZ and updates `profiles.timezone` if it differs |

### Modified files

| Path | Change |
|---|---|
| `my-app/package.json` | Add `@supabase/supabase-js` and `@supabase/ssr` |
| `my-app/app/auth/page.tsx` | Replace empty `onClick={() => {}}` with `signInWithOAuth` call; mark as client component (already is) |

## Supabase Schema

Applied via Supabase MCP `apply_migration` directly to the remote project (`lylipvxfjaxtjrgbnyoi`). No local Supabase CLI setup.

Migration name: `20260520_create_profiles`.

```sql
create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  full_name text,
  avatar_url text,
  timezone text not null default 'Asia/Seoul',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
  insert into public.profiles (id, email, full_name, avatar_url)
  values (
    new.id,
    new.email,
    new.raw_user_meta_data->>'full_name',
    new.raw_user_meta_data->>'avatar_url'
  );
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

alter table public.profiles enable row level security;

create policy "Users can view own profile"
  on public.profiles for select
  using (auth.uid() = id);

create policy "Users can update own profile"
  on public.profiles for update
  using (auth.uid() = id)
  with check (auth.uid() = id);

-- Hardening: SECURITY DEFINER functions in the public schema are exposed via
-- PostgREST as RPC endpoints by default. The trigger does not need the function
-- to be callable by anon/authenticated roles, so revoke EXECUTE.
revoke execute on function public.handle_new_user() from anon, authenticated, public;
```

Notes:
- No INSERT policy — only the `security definer` trigger inserts rows.
- No DELETE policy — `on delete cascade` from `auth.users` handles removal.
- `timezone` defaults to `'Asia/Seoul'`; the `/dashboard` client component overwrites it on every mount if the browser-detected IANA TZ differs from the stored value.
- The `revoke execute` statement closes the REST API surface area on the SECURITY DEFINER function. The trigger itself still fires normally on `auth.users` INSERT because triggers bypass role-based EXECUTE checks.

## Configuration

### Environment variables (`my-app/.env.local`)

```
NEXT_PUBLIC_SUPABASE_URL=https://lylipvxfjaxtjrgbnyoi.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_kM4wCCjqBDmxOWfJBD8LkQ_2nRXbCch
```

The publishable key is safe to expose to the browser — RLS protects data.

### Supabase dashboard configuration (manual, outside code)

- Authentication → Providers → Google: already enabled by user.
- Authentication → URL Configuration → Redirect URLs: must include `http://localhost:3000/auth/callback` for local development. Production URL added later.
- Google Cloud Console → OAuth client → Authorized redirect URIs: must include `https://lylipvxfjaxtjrgbnyoi.supabase.co/auth/v1/callback`. Typically set during Provider enablement; verify if login fails.

## Error Handling

| Location | Possible error | Handling |
|---|---|---|
| `/auth` `signInWithOAuth` call | Network failure, popup blocked | Check `error` return; show simple "로그인 실패. 다시 시도해주세요" message inline |
| `/auth/callback` Route Handler | Missing/expired `code`, Supabase error | Redirect to `/auth?error=auth_callback_failed`; `/auth` reads query and shows message |
| Middleware session refresh | Expired refresh token | Cookies cleared automatically; if on a protected path, redirect to `/auth` |
| `/dashboard` timezone update | Network or RLS error | `console.error` only; do not block user flow. Retry on next login. |
| `profiles` trigger | DB constraint violation (rare) | `auth.users` INSERT fails → login fails. Inspect via Supabase `get_logs`. |

Polished error UI (toasts, etc.) is explicitly out of scope.

## Verification (Definition of Done)

All four scenarios must pass:

1. **New signup flow**
   - Visit `/auth` → click "Google로 계속하기" → Google consent → land on `/dashboard`.
   - `/dashboard` displays email, name, avatar from the OAuth-provided metadata.
   - Supabase dashboard: one new row in `auth.users`.
   - Supabase dashboard: one new row in `public.profiles` with matching `id` (trigger verified).
   - `profiles.timezone` is `'Asia/Seoul'` or whatever the browser detected.

2. **Return visit flow**
   - Already logged in, close browser, reopen.
   - Visit `/auth` → immediate redirect to `/dashboard`.
   - Visit `/dashboard` directly → renders normally.

3. **Protection flow**
   - Logged out (or incognito) → visit `/dashboard` → redirected to `/auth`.

4. **Landing flow (unchanged)**
   - Logged in or out → visit `/` → hero renders, no redirect.

## Assumptions and Open Questions

- Assumed: Google OAuth client's "Authorized redirect URIs" already includes the Supabase callback URL because the user enabled the provider following Supabase's standard guide. Verify if login fails during implementation.
- Assumed: This project is not under git version control (the working directory is on OneDrive, not a git repo). Spec is saved as a file; no commit step.

## Follow-up Work (deliberately deferred)

- Wire Navbar "Sign In" button to `/auth`.
- Show logged-in state in Navbar (avatar/name) with logout option.
- Replace placeholder `/dashboard` with the actual time tracker UI.
- Add timezone settings page so users can manually override the detected value.
- Polish `/auth` error messaging UI.
- Decide logout destination (currently planned to send to `/`).
- **Migrate `middleware.ts` → `proxy.ts`** — Next.js 16 deprecates the `middleware` file convention in favor of `proxy.ts`. Current implementation still works (Next 16 supports both) but emits a deprecation warning in dev. Rename the file and verify the exported function name convention before doing so.
