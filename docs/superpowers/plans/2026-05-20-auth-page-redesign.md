# Auth Page Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current minimal `/auth` page with a polished two-column sign-in design (from the user's provided template), preserving Google OAuth as the only working auth path.

**Architecture:** A new pure presentational component `components/ui/sign-in.tsx` owns the layout; `app/auth/page.tsx` becomes a thin wiring layer that injects state and Supabase behavior via props. Animations and a custom checkbox live in `app/globals.css`.

**Tech Stack:** Next.js 16 (App Router), React 19, Tailwind 4, `@supabase/ssr`, `lucide-react` (already installed).

**Spec:** [docs/superpowers/specs/2026-05-20-auth-page-redesign-design.md](../specs/2026-05-20-auth-page-redesign-design.md)

**Working directory note:** All paths are relative to repo root (`Time-tracker-with-ai/`). Commands assume `cd my-app` unless stated otherwise.

**Git note:** Project is on OneDrive and NOT a git repository. Commit steps are omitted.

**Testing note:** No unit test framework in the project — verification is manual E2E at the end (Task 4) using the 8 scenarios from the spec.

**Spec corrections applied in this plan:**
1. Geist font IS already installed in [layout.tsx](my-app/app/layout.tsx) (lines 5-8) and cascades via `body { font-family: var(--font-sans) }`. The spec's "remove `font-geist` className" decision remains correct because no `font-geist` utility class is defined anyway; the page will look Geist via inheritance.
2. The spec wrote `hsl(var(--border))` but `--border` in [globals.css](my-app/app/globals.css) (line 17) is a hex value (`#e5e5e5`), not HSL components. Use `var(--border)` directly.

---

## Task 1: Add CSS animations + custom checkbox to globals.css

**Files:**
- Modify: `my-app/app/globals.css` (append at end of file)

- [ ] **Step 1: Append the CSS block**

Append to the end of `my-app/app/globals.css` (after line 70, the closing `}` of the `body` selector):

```css

/* Auth page entrance animations */
.animate-element {
  opacity: 0;
  filter: blur(8px);
  transform: translateY(8px);
  animation: fadeSlideIn 0.7s ease-out forwards;
}

.animate-slide-right {
  opacity: 0;
  filter: blur(8px);
  transform: translateX(30px);
  animation: slideRightIn 0.9s ease-out forwards;
}

@keyframes fadeSlideIn {
  to { opacity: 1; filter: blur(0); transform: translateY(0); }
}

@keyframes slideRightIn {
  to { opacity: 1; filter: blur(0); transform: translateX(0); }
}

.animate-delay-100 { animation-delay: 0.10s; }
.animate-delay-200 { animation-delay: 0.20s; }
.animate-delay-300 { animation-delay: 0.30s; }
.animate-delay-400 { animation-delay: 0.40s; }
.animate-delay-500 { animation-delay: 0.50s; }
.animate-delay-600 { animation-delay: 0.60s; }
.animate-delay-700 { animation-delay: 0.70s; }
.animate-delay-800 { animation-delay: 0.80s; }
.animate-delay-900 { animation-delay: 0.90s; }

/* Custom checkbox for "로그인 상태 유지" */
.custom-checkbox {
  appearance: none;
  width: 1rem;
  height: 1rem;
  border: 1.5px solid var(--border);
  border-radius: 4px;
  background: transparent;
  cursor: pointer;
  position: relative;
  transition: background-color 0.15s, border-color 0.15s;
}
.custom-checkbox:checked {
  background-color: rgb(167 139 250); /* violet-400 */
  border-color: rgb(167 139 250);
}
.custom-checkbox:checked::after {
  content: "";
  position: absolute;
  inset: 0;
  background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='white'%3E%3Cpath d='M13.78 4.22a.75.75 0 010 1.06l-7.25 7.25a.75.75 0 01-1.06 0L2.22 9.28a.75.75 0 011.06-1.06L6 10.94l6.72-6.72a.75.75 0 011.06 0z'/%3E%3C/svg%3E") center/contain no-repeat;
}
```

- [ ] **Step 2: Verify no syntax errors**

Run from `my-app/`:
```powershell
npm run build 2>&1 | Select-String -Pattern "Error","error" -SimpleMatch
```

Expected: no CSS-related errors. (Build may show unrelated warnings/errors; just confirm the new CSS isn't broken.)

Alternative quick check — start dev server and open `/`; if globals.css fails to parse, Next.js will error in the console. Stop server after confirming no CSS errors.

- [ ] **Step 3: Sanity check the appended block**

Read `my-app/app/globals.css` and confirm:
- Original 70 lines unchanged
- New CSS appended below
- No duplicate `@keyframes fadeSlideIn` / `slideRightIn` definitions (these are new names; should not conflict)
- No duplicate `.animate-element` / `.custom-checkbox` rules

---

## Task 2: Create the `SignInPage` presentational component

**Files:**
- Create: `my-app/components/ui/sign-in.tsx`

- [ ] **Step 1: Write the component**

Create `my-app/components/ui/sign-in.tsx` with exactly:

```tsx
"use client";

import React, { useState } from "react";
import { Eye, EyeOff } from "lucide-react";

// --- HELPER COMPONENT: Google "G" icon ---

const GoogleIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    className="h-5 w-5"
    viewBox="0 0 48 48"
    aria-hidden="true"
  >
    <path
      fill="#FFC107"
      d="M43.611 20.083H42V20H24v8h11.303c-1.649 4.657-6.08 8-11.303 8-6.627 0-12-5.373-12-12s12-5.373 12-12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 12.955 4 4 12.955 4 24s8.955 20 20 20 20-8.955 20-20c0-2.641-.21-5.236-.611-7.743z"
    />
    <path
      fill="#FF3D00"
      d="M6.306 14.691l6.571 4.819C14.655 15.108 18.961 12 24 12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 16.318 4 9.656 8.337 6.306 14.691z"
    />
    <path
      fill="#4CAF50"
      d="M24 44c5.166 0 9.86-1.977 13.409-5.192l-6.19-5.238C29.211 35.091 26.715 36 24 36c-5.202 0-9.619-3.317-11.283-7.946l-6.522 5.025C9.505 39.556 16.227 44 24 44z"
    />
    <path
      fill="#1976D2"
      d="M43.611 20.083H42V20H24v8h11.303c-.792 2.237-2.231 4.166-4.087 5.571l6.19 5.238C42.022 35.026 44 30.038 44 24c0-2.641-.21-5.236-.611-7.743z"
    />
  </svg>
);

// --- TYPES ---

interface SignInPageProps {
  title?: React.ReactNode;
  description?: React.ReactNode;
  heroImageSrc?: string;
  onSignIn?: (event: React.FormEvent<HTMLFormElement>) => void;
  onGoogleSignIn?: () => void;
  onResetPassword?: () => void;
  onCreateAccount?: () => void;
  isGoogleLoading?: boolean;
  errorMessage?: string | null;
}

// --- SUB-COMPONENT: glass-style input wrapper ---

const GlassInputWrapper = ({ children }: { children: React.ReactNode }) => (
  <div className="rounded-2xl border border-border bg-foreground/5 backdrop-blur-sm transition-colors focus-within:border-violet-400/70 focus-within:bg-violet-500/10">
    {children}
  </div>
);

// --- MAIN COMPONENT ---

export const SignInPage: React.FC<SignInPageProps> = ({
  title = <span className="font-light text-foreground tracking-tighter">Welcome</span>,
  description = "Access your account and continue your journey with us",
  heroImageSrc,
  onSignIn,
  onGoogleSignIn,
  onResetPassword,
  onCreateAccount,
  isGoogleLoading = false,
  errorMessage = null,
}) => {
  const [showPassword, setShowPassword] = useState(false);

  return (
    <div className="h-[100dvh] flex flex-col md:flex-row w-[100dvw]">
      {/* Left column: sign-in form */}
      <section className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-md">
          <div className="flex flex-col gap-6">
            <h1 className="animate-element animate-delay-100 text-4xl md:text-5xl font-semibold leading-tight">
              {title}
            </h1>
            <p className="animate-element animate-delay-200 text-muted-foreground">
              {description}
            </p>

            <form className="space-y-5" onSubmit={onSignIn}>
              <div className="animate-element animate-delay-300">
                <label className="text-sm font-medium text-muted-foreground">Email Address</label>
                <GlassInputWrapper>
                  <input
                    name="email"
                    type="email"
                    placeholder="Enter your email address"
                    className="w-full bg-transparent text-sm p-4 rounded-2xl focus:outline-none"
                  />
                </GlassInputWrapper>
              </div>

              <div className="animate-element animate-delay-400">
                <label className="text-sm font-medium text-muted-foreground">Password</label>
                <GlassInputWrapper>
                  <div className="relative">
                    <input
                      name="password"
                      type={showPassword ? "text" : "password"}
                      placeholder="Enter your password"
                      className="w-full bg-transparent text-sm p-4 pr-12 rounded-2xl focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute inset-y-0 right-3 flex items-center"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? (
                        <EyeOff className="w-5 h-5 text-muted-foreground hover:text-foreground transition-colors" />
                      ) : (
                        <Eye className="w-5 h-5 text-muted-foreground hover:text-foreground transition-colors" />
                      )}
                    </button>
                  </div>
                </GlassInputWrapper>
              </div>

              <div className="animate-element animate-delay-500 flex items-center justify-between text-sm">
                <label className="flex items-center gap-3 cursor-pointer">
                  <input type="checkbox" name="rememberMe" className="custom-checkbox" />
                  <span className="text-foreground/90">로그인 상태 유지</span>
                </label>
                <a
                  href="#"
                  onClick={(e) => {
                    e.preventDefault();
                    onResetPassword?.();
                  }}
                  className="hover:underline text-violet-400 transition-colors"
                >
                  Reset password
                </a>
              </div>

              <button
                type="submit"
                className="animate-element animate-delay-600 w-full rounded-2xl bg-primary py-4 font-medium text-primary-foreground hover:bg-primary/90 transition-colors"
              >
                Sign In
              </button>
            </form>

            <div className="animate-element animate-delay-700 relative flex items-center justify-center">
              <span className="w-full border-t border-border"></span>
              <span className="px-4 text-sm text-muted-foreground bg-background absolute">
                Or continue with
              </span>
            </div>

            <button
              type="button"
              onClick={onGoogleSignIn}
              disabled={isGoogleLoading}
              className="animate-element animate-delay-800 w-full flex items-center justify-center gap-3 border border-border rounded-2xl py-4 hover:bg-secondary transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
            >
              <GoogleIcon />
              {isGoogleLoading ? "이동 중…" : "Continue with Google"}
            </button>

            {errorMessage && (
              <p className="animate-element animate-delay-800 text-sm text-red-600 text-center">
                {errorMessage}
              </p>
            )}

            <p className="animate-element animate-delay-900 text-center text-sm text-muted-foreground">
              New to our platform?{" "}
              <a
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  onCreateAccount?.();
                }}
                className="text-violet-400 hover:underline transition-colors"
              >
                Create Account
              </a>
            </p>
          </div>
        </div>
      </section>

      {/* Right column: hero image only (no testimonials) */}
      {heroImageSrc && (
        <section className="hidden md:block flex-1 relative p-4">
          <div
            className="animate-slide-right animate-delay-300 absolute inset-4 rounded-3xl bg-cover bg-center"
            style={{ backgroundImage: `url(${heroImageSrc})` }}
          ></div>
        </section>
      )}
    </div>
  );
};
```

Key points:
- `font-geist` className from source template REMOVED (project's body cascades Geist already)
- `Testimonial` type, `TestimonialCard` sub-component, `testimonials` prop, right-column testimonial block ALL REMOVED
- Two new props added: `isGoogleLoading`, `errorMessage`
- "Keep me signed in" → "로그인 상태 유지"
- Google button is now a real `type="button"` (was implicit in source — making explicit for clarity)
- `disabled` + label swap applied to Google button when `isGoogleLoading`
- `errorMessage` renders as red text between Google button and "New to our platform"
- Added `aria-label` to password toggle (a11y improvement; minor)

- [ ] **Step 2: Verify TypeScript**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```

Expected: no output (clean exit). If errors appear for `sign-in.tsx`, re-check the file contents.

- [ ] **Step 3: Sanity check**

Confirm by reading `my-app/components/ui/sign-in.tsx`:
- File starts with `"use client";`
- No `Testimonial` references anywhere
- No `font-geist` className
- The two new props (`isGoogleLoading`, `errorMessage`) appear in both the `interface SignInPageProps` definition AND in the destructured parameters at the top of `SignInPage`
- Google button uses `disabled={isGoogleLoading}` and label `{isGoogleLoading ? "이동 중…" : "Continue with Google"}`
- "로그인 상태 유지" appears (Korean), "Keep me signed in" does NOT appear

---

## Task 3: Rewire `/auth/page.tsx` to use the new component

**Files:**
- Modify: `my-app/app/auth/page.tsx` (full replacement)

- [ ] **Step 1: Replace the entire file**

Replace the entire contents of `my-app/app/auth/page.tsx` with exactly:

```tsx
"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { SignInPage } from "@/components/ui/sign-in";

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

  function handleSignIn(event: React.FormEvent<HTMLFormElement>) {
    // Visual-only form. Real email/password is future work.
    event.preventDefault();
  }

  return (
    <SignInPage
      title={
        <span className="font-light text-foreground tracking-tighter">Welcome</span>
      }
      description="AI와 함께 시간을 기록하세요"
      heroImageSrc="https://images.unsplash.com/photo-1642615835477-d303d7dc9ee9?w=2160&q=80"
      onSignIn={handleSignIn}
      onGoogleSignIn={handleGoogleSignIn}
      onResetPassword={() => {}}
      onCreateAccount={() => {}}
      isGoogleLoading={isLoading}
      errorMessage={errorMessage}
    />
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

What's preserved verbatim from the old page:
- `"use client"` directive
- `<Suspense fallback={null}>` wrapper (App Router requirement for `useSearchParams`)
- `useSearchParams` reading `?error=` and seeding `errorMessage` state
- `handleGoogleSignIn` logic (full Supabase OAuth call with `redirectTo: ${window.location.origin}/auth/callback`)
- The two Korean error messages
- The "이동 중…" loading label (now lives in `SignInPage` based on `isGoogleLoading` prop)

What changed:
- All inline JSX (Titan_One title, big div with form, manual SVG Google button) replaced with single `<SignInPage>` call
- `Titan_One` import removed (no longer used)
- `import { SignInPage } from "@/components/ui/sign-in"` added
- `handleSignIn` function added (calls `e.preventDefault()` only)

- [ ] **Step 2: Verify TypeScript**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```

Expected: no output (clean exit).

---

## Task 4: End-to-end verification (Definition of Done)

This task is the **Definition of Done**. All 8 spec scenarios must pass.

**Files:** None.

- [ ] **Step 1: Kill any stale dev server**

Run from any directory:
```powershell
Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force; "Killed PID $($_.OwningProcess)" }
```

Expected: either "Killed PID …" message or no output (port was already free).

- [ ] **Step 2: Start dev server in background**

Run with `run_in_background: true` from `my-app/`:
```powershell
Set-Location 'c:\Users\cho\OneDrive\바탕화~1-DESKTOP-KP88IQ9-20602540\Time-tracker-with-ai\my-app'; npm run dev
```

Then probe:
```powershell
Start-Sleep -Seconds 5; (Invoke-WebRequest -Uri 'http://localhost:3000/' -UseBasicParsing -ErrorAction SilentlyContinue).StatusCode
```

Expected: `200`.

- [ ] **Step 3: Scenario 1 — Visual render (browser, user)**

Ask the user to:
- Visit `http://localhost:3000/auth` in a browser
- Confirm: new two-column layout renders; entrance animations play (fade-in + slide-in-from-right on image); on mobile viewport (or narrow window), right column hidden and form centered

- [ ] **Step 4: Scenario 2 — Google OAuth regression (browser, user)**

Ask the user to:
- Open an incognito/private window
- Visit `http://localhost:3000/auth`
- Click "Continue with Google" → approve consent
- Confirm: redirects to `/dashboard` with name/email/avatar/timezone shown

- [ ] **Step 5: Scenario 3 — Return visit (browser, user)**

While still logged in from Step 4:
- Visit `http://localhost:3000/auth`
- Confirm: immediate redirect to `/dashboard` (middleware behavior unchanged)

- [ ] **Step 6: Scenario 4 — Error message display (browser, user)**

In a fresh incognito window:
- Visit `http://localhost:3000/auth?error=auth_callback_failed`
- Confirm: red Korean message "로그인 처리 중 문제가 발생했어요. 다시 시도해주세요." shown below form

- [ ] **Step 7: Scenario 5 — Email/password visual-only (browser, user)**

In any window:
- Visit `http://localhost:3000/auth`
- Type into email + password fields
- Click "Sign In"
- Confirm: nothing happens (no navigation, no console error in DevTools)

- [ ] **Step 8: Scenario 6 — Sub-link placeholders (browser, user)**

- Click "Reset password" → nothing happens, no console error
- Click "Create Account" → nothing happens, no console error

- [ ] **Step 9: Scenario 7 — Checkbox visual (browser, user)**

- Confirm "로그인 상태 유지" label shown (Korean)
- Click the checkbox → violet check mark appears
- Click again → unchecks

- [ ] **Step 10: Scenario 8 — TypeScript final check**

Run from `my-app/`:
```powershell
npx tsc --noEmit
```

Expected: exit code 0, no output.

- [ ] **Step 11: Stop dev server**

Stop the background dev server task. Use the TaskStop tool with the task_id from Step 2.

---

## Out of Scope (deliberately deferred per spec)

These are NOT in this plan:

- Implementing real email/password sign-in (requires enabling Supabase Email Provider + form wiring + email confirmation flow)
- Wiring "Reset password" to Supabase password-reset email
- Building a "Create Account" page
- Adopting Geist font globally and re-applying `font-geist` className (Geist is already applied via body cascade — no work needed)
- Defining brand colors and replacing violet-400 accent
- A11y pass: form labels currently associate by visual proximity, not `htmlFor`/`id` (add when wiring real form behavior)
