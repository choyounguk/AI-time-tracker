# Google OAuth Login Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire up Google OAuth login on `/auth` via Supabase (`@supabase/ssr`), mirror authenticated users into a `public.profiles` table, and land them on a placeholder `/dashboard`.

**Architecture:** SSR-based auth using cookies. Browser triggers OAuth; Supabase callbacks our `/auth/callback` route handler which exchanges the code for a session cookie. A Postgres trigger mirrors `auth.users` rows into `public.profiles`. Next.js middleware refreshes the session on every request and gates `/dashboard` (requires auth) and `/auth` (redirects to dashboard if already authed).

**Tech Stack:** Next.js 16 (App Router), React 19, `@supabase/supabase-js`, `@supabase/ssr`, Supabase Postgres + Auth.

**Spec:** [docs/superpowers/specs/2026-05-20-google-oauth-login-design.md](../specs/2026-05-20-google-oauth-login-design.md)

**Working directory note:** All file paths are relative to the repo root (`Time-tracker-with-ai/`). Commands assume `cd my-app` unless stated otherwise.

**Git note:** This project is on OneDrive and is **not** a git repository. Commit steps are omitted. If the user wants version control, they should `git init` before starting; otherwise plan tasks complete without commits.

**Testing note:** This integration relies on browser OAuth and live Supabase calls — there is no existing test framework in the project and unit tests for SDK glue add little value. Verification is done via manual E2E scenarios at the end (Task 10), matching the spec's "Definition of Done".

---

## Task 1: Install dependencies and configure environment

**Files:**
- Modify: `my-app/package.json` (via `npm install`)
- Create: `my-app/.env.local`

- [ ] **Step 1: Install Supabase packages**

Run from `my-app/`:
```powershell
cd my-app
npm install @supabase/supabase-js @supabase/ssr
```

Expected: Both packages added to `dependencies` in `my-app/package.json`. No errors.

- [ ] **Step 2: Verify install**

Check `my-app/package.json` contains both new entries:
```json
"@supabase/ssr": "^0.x.x",
"@supabase/supabase-js": "^2.x.x"
```

- [ ] **Step 3: Create `my-app/.env.local`**

Create new file with exactly:
```
NEXT_PUBLIC_SUPABASE_URL=https://lylipvxfjaxtjrgbnyoi.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_kM4wCCjqBDmxOWfJBD8LkQ_2nRXbCch
```

- [ ] **Step 4: Verify dev server picks up env vars**

Run from `my-app/`:
```powershell
npm run dev
```

Expected: server starts on http://localhost:3000 with no env-related errors. Stop server (Ctrl+C) once verified.

---

## Task 2: Apply Supabase migration (profiles table + trigger + RLS)

**Files:** None local. Applied directly to remote Supabase project `lylipvxfjaxtjrgbnyoi` via MCP.

- [ ] **Step 1: Apply the migration**

Use the `mcp__supabase__apply_migration` tool with:
- `name`: `create_profiles`
- `query`:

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
  using (auth.uid() = id);
```

- [ ] **Step 2: Verify table exists**

Use `mcp__supabase__list_tables` with `schemas: ["public"]`.
Expected: `profiles` table listed with the 7 columns above.

- [ ] **Step 3: Verify trigger exists**

Use `mcp__supabase__execute_sql` with:
```sql
select tgname from pg_trigger where tgname = 'on_auth_user_created';
```
Expected: one row with `tgname = on_auth_user_created`.

- [ ] **Step 4: Verify RLS policies**

Use `mcp__supabase__execute_sql` with:
```sql
select policyname from pg_policies where tablename = 'profiles';
```
Expected: two rows — `Users can view own profile`, `Users can update own profile`.

- [ ] **Step 5: Apply hardening migration to revoke RPC access on the trigger function**

Use `mcp__supabase__apply_migration` with:
- `name`: `harden_handle_new_user`
- `query`:
```sql
revoke execute on function public.handle_new_user() from anon, authenticated, public;
```

This closes the REST API surface area on the SECURITY DEFINER function. The trigger continues to fire on `auth.users` INSERT (triggers bypass role-based EXECUTE checks).

- [ ] **Step 6: Confirm no security advisor warnings**

Use `mcp__supabase__get_advisors` with `type: "security"`. Expected: `lints: []` (zero warnings).

---

## Task 3: Create browser Supabase client

**Files:**
- Create: `my-app/lib/supabase/client.ts`

- [ ] **Step 1: Write the client**

Create `my-app/lib/supabase/client.ts`:
```ts
import { createBrowserClient } from '@supabase/ssr'

export function createClient() {
  return createBrowserClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!
  )
}
```

- [ ] **Step 2: Verify it compiles**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```
Expected: no errors related to `lib/supabase/client.ts`.

---

## Task 4: Create server Supabase client

**Files:**
- Create: `my-app/lib/supabase/server.ts`

- [ ] **Step 1: Write the client**

Create `my-app/lib/supabase/server.ts`:
```ts
import { createServerClient } from '@supabase/ssr'
import { cookies } from 'next/headers'

export async function createClient() {
  const cookieStore = await cookies()

  return createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    {
      cookies: {
        getAll() {
          return cookieStore.getAll()
        },
        setAll(cookiesToSet) {
          try {
            cookiesToSet.forEach(({ name, value, options }) =>
              cookieStore.set(name, value, options)
            )
          } catch {
            // Called from a Server Component — cookies can't be set here.
            // The middleware refreshes the session, so this is safe to ignore.
          }
        },
      },
    }
  )
}
```

- [ ] **Step 2: Verify it compiles**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```
Expected: no errors related to `lib/supabase/server.ts`.

---

## Task 5: Create Next.js middleware (session refresh + route guards)

**Files:**
- Create: `my-app/lib/supabase/middleware.ts`
- Create: `my-app/middleware.ts`

- [ ] **Step 1: Write the session helper**

Create `my-app/lib/supabase/middleware.ts`:
```ts
import { createServerClient } from '@supabase/ssr'
import { NextResponse, type NextRequest } from 'next/server'

export async function updateSession(request: NextRequest) {
  let supabaseResponse = NextResponse.next({ request })

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    {
      cookies: {
        getAll() {
          return request.cookies.getAll()
        },
        setAll(cookiesToSet) {
          cookiesToSet.forEach(({ name, value }) =>
            request.cookies.set(name, value)
          )
          supabaseResponse = NextResponse.next({ request })
          cookiesToSet.forEach(({ name, value, options }) =>
            supabaseResponse.cookies.set(name, value, options)
          )
        },
      },
    }
  )

  // Must call getUser() — triggers refresh-token rotation.
  const {
    data: { user },
  } = await supabase.auth.getUser()

  const { pathname } = request.nextUrl

  if (!user && pathname.startsWith('/dashboard')) {
    const url = request.nextUrl.clone()
    url.pathname = '/auth'
    return NextResponse.redirect(url)
  }

  if (
    user &&
    pathname.startsWith('/auth') &&
    !pathname.startsWith('/auth/callback')
  ) {
    const url = request.nextUrl.clone()
    url.pathname = '/dashboard'
    return NextResponse.redirect(url)
  }

  return supabaseResponse
}
```

- [ ] **Step 2: Write the top-level middleware**

Create `my-app/middleware.ts`:
```ts
import { type NextRequest } from 'next/server'
import { updateSession } from '@/lib/supabase/middleware'

export async function middleware(request: NextRequest) {
  return await updateSession(request)
}

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)',
  ],
}
```

- [ ] **Step 3: Verify compile**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```
Expected: no type errors.

- [ ] **Step 4: Sanity-check middleware loads**

Run `npm run dev` from `my-app/`. Visit `http://localhost:3000/` in browser.
Expected: hero page renders (no auth state yet, so no redirect). Terminal shows no middleware error stack traces. Stop the dev server.

---

## Task 6: Create `/auth/callback` route handler

**Files:**
- Create: `my-app/app/auth/callback/route.ts`

- [ ] **Step 1: Write the handler**

Create `my-app/app/auth/callback/route.ts`:
```ts
import { NextResponse } from 'next/server'
import { createClient } from '@/lib/supabase/server'

export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url)
  const code = searchParams.get('code')

  if (code) {
    const supabase = await createClient()
    const { error } = await supabase.auth.exchangeCodeForSession(code)
    if (!error) {
      return NextResponse.redirect(`${origin}/dashboard`)
    }
  }

  return NextResponse.redirect(`${origin}/auth?error=auth_callback_failed`)
}
```

- [ ] **Step 2: Verify compile**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```
Expected: no errors.

---

## Task 7: Wire up `/auth` page Google button + error display

**Files:**
- Modify: `my-app/app/auth/page.tsx`

- [ ] **Step 1: Rewrite the page with wired button and error reading**

Replace the entire contents of `my-app/app/auth/page.tsx` with:
```tsx
"use client";

import { Titan_One } from "next/font/google";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { createClient } from "@/lib/supabase/client";

const titanOne = Titan_One({
  subsets: ["latin"],
  weight: "400",
});

function AuthInner() {
  const searchParams = useSearchParams();
  const errorCode = searchParams.get("error");
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(
    errorCode === "auth_callback_failed"
      ? "로그인 처리 중 문제가 발생했어요. 다시 시도해주세요."
      : null
  );

  async function handleGoogleSignIn() {
    setIsLoading(true);
    setErrorMessage(null);
    const supabase = createClient();
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${window.location.origin}/auth/callback`,
      },
    });
    if (error) {
      setErrorMessage("로그인 실패. 다시 시도해주세요.");
      setIsLoading(false);
    }
    // On success, browser navigates away; no need to clear loading state.
  }

  return (
    <main className="min-h-screen bg-white flex items-center justify-center px-6">
      <div className="w-full max-w-[400px] flex flex-col items-center rounded-2xl border border-gray-200 bg-white px-8 py-12">
        <h1 className={`${titanOne.className} text-3xl text-gray-900 tracking-tight`}>
          AI Time Tracker
        </h1>
        <p className="mt-2 text-sm text-gray-500">
          AI와 함께 시간을 기록하세요
        </p>

        <p className="mt-12 text-sm text-gray-500">
          계속하려면 로그인하세요
        </p>

        <button
          type="button"
          onClick={handleGoogleSignIn}
          disabled={isLoading}
          className="mt-4 w-full h-12 flex items-center justify-center gap-3 rounded-lg border border-gray-200 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
        >
          <svg
            aria-hidden="true"
            width="18"
            height="18"
            viewBox="0 0 18 18"
            xmlns="http://www.w3.org/2000/svg"
          >
            <path
              fill="#4285F4"
              d="M17.64 9.2045c0-.6381-.0573-1.2518-.1636-1.8409H9v3.4814h4.8436c-.2086 1.125-.8427 2.0782-1.7959 2.7164v2.2581h2.9087c1.7018-1.5668 2.6836-3.874 2.6836-6.615z"
            />
            <path
              fill="#34A853"
              d="M9 18c2.43 0 4.4673-.806 5.9564-2.1805l-2.9087-2.2581c-.806.54-1.8368.8595-3.0477.8595-2.344 0-4.3282-1.5831-5.0364-3.7104H.9573v2.3318C2.4382 15.9831 5.4818 18 9 18z"
            />
            <path
              fill="#FBBC05"
              d="M3.9636 10.71c-.18-.54-.2823-1.1168-.2823-1.71s.1023-1.17.2823-1.71V4.9582H.9573C.3477 6.1732 0 7.5468 0 9c0 1.4532.3477 2.8268.9573 4.0418L3.9636 10.71z"
            />
            <path
              fill="#EA4335"
              d="M9 3.5795c1.3214 0 2.5077.4541 3.4405 1.346l2.5813-2.5814C13.4632.8918 11.426 0 9 0 5.4818 0 2.4382 2.0168.9573 4.9582L3.9636 7.29C4.6718 5.1627 6.656 3.5795 9 3.5795z"
            />
          </svg>
          {isLoading ? "이동 중…" : "Google로 계속하기"}
        </button>

        {errorMessage && (
          <p className="mt-4 text-sm text-red-600 text-center">{errorMessage}</p>
        )}

        <p className="mt-8 text-xs text-gray-400">
          이용약관 · 개인정보처리방침
        </p>
      </div>
    </main>
  );
}

export default function AuthPage() {
  return (
    <Suspense fallback={null}>
      <AuthInner />
    </Suspense>
  );
}
```

Note: `useSearchParams` requires a `Suspense` boundary in App Router; that's why the page is split into `AuthInner` + a `Suspense` wrapper.

- [ ] **Step 2: Verify compile**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```
Expected: no errors.

---

## Task 8: Create `TimezoneSync` client component

**Files:**
- Create: `my-app/app/dashboard/timezone-sync.tsx`

- [ ] **Step 1: Write the component**

Create `my-app/app/dashboard/timezone-sync.tsx`:
```tsx
"use client";

import { useEffect } from "react";
import { createClient } from "@/lib/supabase/client";

type Props = {
  userId: string;
  currentTimezone: string;
};

export function TimezoneSync({ userId, currentTimezone }: Props) {
  useEffect(() => {
    const browserTz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (!browserTz || browserTz === currentTimezone) {
      return;
    }
    const supabase = createClient();
    supabase
      .from("profiles")
      .update({
        timezone: browserTz,
        updated_at: new Date().toISOString(),
      })
      .eq("id", userId)
      .then(({ error }) => {
        if (error) {
          console.error("Failed to sync timezone:", error);
        }
      });
  }, [userId, currentTimezone]);

  return null;
}
```

- [ ] **Step 2: Verify compile**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```
Expected: no errors.

---

## Task 9: Create `/dashboard` page with logout

**Files:**
- Create: `my-app/app/dashboard/logout-button.tsx`
- Create: `my-app/app/dashboard/page.tsx`

- [ ] **Step 1: Write the logout button**

Create `my-app/app/dashboard/logout-button.tsx`:
```tsx
"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { createClient } from "@/lib/supabase/client";

export function LogoutButton() {
  const router = useRouter();
  const [isLoading, setIsLoading] = useState(false);

  async function handleLogout() {
    setIsLoading(true);
    const supabase = createClient();
    await supabase.auth.signOut();
    router.push("/");
    router.refresh();
  }

  return (
    <button
      type="button"
      onClick={handleLogout}
      disabled={isLoading}
      className="px-4 py-2 rounded-lg border border-gray-200 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors disabled:opacity-60"
    >
      {isLoading ? "로그아웃 중…" : "로그아웃"}
    </button>
  );
}
```

- [ ] **Step 2: Write the dashboard page**

Create `my-app/app/dashboard/page.tsx`:
```tsx
import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { LogoutButton } from "./logout-button";
import { TimezoneSync } from "./timezone-sync";

export default async function DashboardPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    // Middleware should normally catch this; this is a defensive fallback.
    redirect("/auth");
  }

  const { data: profile } = await supabase
    .from("profiles")
    .select("email, full_name, avatar_url, timezone")
    .eq("id", user.id)
    .single();

  return (
    <main className="min-h-screen bg-white px-6 py-12 flex justify-center">
      <div className="w-full max-w-[600px]">
        <header className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <LogoutButton />
        </header>

        <section className="mt-12 flex items-center gap-4">
          {profile?.avatar_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={profile.avatar_url}
              alt=""
              className="w-16 h-16 rounded-full"
            />
          )}
          <div>
            <p className="text-lg font-medium text-gray-900">
              {profile?.full_name ?? "(이름 없음)"}
            </p>
            <p className="text-sm text-gray-500">{profile?.email}</p>
          </div>
        </section>

        <section className="mt-8 rounded-lg border border-gray-200 p-4 text-sm text-gray-600">
          <p>
            <span className="font-medium text-gray-700">Timezone:</span>{" "}
            {profile?.timezone}
          </p>
          <p className="mt-2 text-xs text-gray-400">
            (브라우저 시간대와 다르면 자동으로 동기화됩니다.)
          </p>
        </section>

        <TimezoneSync
          userId={user.id}
          currentTimezone={profile?.timezone ?? "Asia/Seoul"}
        />
      </div>
    </main>
  );
}
```

- [ ] **Step 3: Verify compile**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```
Expected: no errors.

---

## Task 10: Configure Supabase dashboard URLs + end-to-end verification

This task is the **Definition of Done**. All four scenarios must pass.

**Files:** None.

- [ ] **Step 1: Add localhost callback to Supabase Redirect URLs allowlist**

In Supabase dashboard (project `lylipvxfjaxtjrgbnyoi`) → **Authentication → URL Configuration → Redirect URLs**, add:
```
http://localhost:3000/auth/callback
```

If the user wants me to do this via MCP, no MCP endpoint exists for URL Configuration — they must do this manually in the browser dashboard.

- [ ] **Step 2: Verify Google OAuth redirect URI (only if Step 7 below fails)**

Skip unless login fails with a Google-side redirect error. If it fails:
- Google Cloud Console → APIs & Services → Credentials → OAuth 2.0 Client → Authorized redirect URIs
- Must include `https://lylipvxfjaxtjrgbnyoi.supabase.co/auth/v1/callback`

- [ ] **Step 3: Start dev server**

Run from `my-app/`:
```powershell
npm run dev
```
Expected: server up on http://localhost:3000.

- [ ] **Step 4: Scenario 1 — New signup flow**

1. Open incognito browser → `http://localhost:3000/auth`
2. Click "Google로 계속하기"
3. Approve Google consent
4. Expect redirect to `/dashboard`
5. Expect to see: name, email, avatar from Google, plus a `Timezone:` row

Verify backend state:
- `mcp__supabase__execute_sql` with `select id, email from auth.users order by created_at desc limit 1;` — confirm new row exists
- `mcp__supabase__execute_sql` with `select id, email, full_name, timezone from public.profiles order by created_at desc limit 1;` — confirm matching `id`, populated email, timezone set (either `Asia/Seoul` default or browser-detected value)

- [ ] **Step 5: Scenario 2 — Return visit flow**

1. Still logged in from Step 4. Close browser tab, reopen `http://localhost:3000/auth`
2. Expect immediate redirect to `/dashboard`
3. Navigate directly to `http://localhost:3000/dashboard` — expect normal render

- [ ] **Step 6: Scenario 3 — Protection flow**

1. Open a fresh incognito window (no session)
2. Navigate directly to `http://localhost:3000/dashboard`
3. Expect redirect to `http://localhost:3000/auth`

- [ ] **Step 7: Scenario 4 — Landing unchanged**

1. Logged in: visit `http://localhost:3000/` — expect hero renders, no redirect
2. Logged out (incognito): visit `http://localhost:3000/` — expect hero renders, no redirect

- [ ] **Step 8: Logout sanity check**

1. From `/dashboard`, click "로그아웃"
2. Expect redirect to `/` (hero)
3. Navigate to `/dashboard` — expect redirect to `/auth` (session cleared)

- [ ] **Step 9: Mark plan complete**

All four scenarios pass. The OAuth login flow works end-to-end.

If any scenario fails, debug using:
- Browser DevTools console for client errors
- Terminal running `npm run dev` for server / middleware errors
- `mcp__supabase__get_logs` with `service: "auth"` for auth-side errors
