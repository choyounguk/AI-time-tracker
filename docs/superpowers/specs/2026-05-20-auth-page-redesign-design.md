# Auth Page Redesign Design

**Date:** 2026-05-20
**Project:** AI Time Tracker (`my-app/`)
**Status:** Approved (pending user review of written spec)

## Goal

Replace the current minimal `/auth` page with a polished two-column sign-in design (sourced from a third-party design template the user provided), while keeping the existing Google OAuth functionality intact and adding a visual-only email/password form for future use.

This is **UI-only work**. No new Supabase providers are enabled, no new auth flows are wired. The only working auth path remains Google OAuth.

## Scope

**In scope:**
- New presentational component `components/ui/sign-in.tsx` adapted from the user's design template
- Rewire `/auth/page.tsx` to render the new component while preserving:
  - Google `signInWithOAuth` call (unchanged behavior)
  - `?error=auth_callback_failed` query-string error display
  - Google button loading state ("이동 중…")
  - `<Suspense>` boundary for `useSearchParams`
- CSS additions in `globals.css` for entrance animations + custom checkbox style
- Email/password form rendered but non-functional (preventDefault on submit)
- "Reset password" and "Create Account" links rendered but click does nothing

**Out of scope (recorded as follow-up):**
- Implementing real email/password sign-in (requires enabling Supabase Email Provider + sign-up + email confirmation flow)
- "Reset password" actual behavior (forgot-password email send)
- "Create Account" actual page or flow
- Adopting Geist font (component drops `font-geist` class; uses project default)
- Brand color decision (component keeps violet-400 accent from source)
- Testimonial cards (deliberately stripped from the source component)

## Why "Welcome" stays in English + Korean description

The user chose a hybrid copy approach: the title `"Welcome"` stays in English to preserve the design template's typographic feel, while supporting text is in Korean to match the rest of the app's voice ("AI와 함께 시간을 기록하세요", etc.).

## Architecture

### File responsibilities

| File | Responsibility |
|---|---|
| `my-app/components/ui/sign-in.tsx` (NEW) | Pure presentational component. Renders the layout. Knows nothing about Supabase, Next.js routing, or our app state. Receives all behavior via props. |
| `my-app/app/auth/page.tsx` (MODIFIED) | Client component. Manages auth-related state (Google loading, error message, reading `?error=`). Owns the Supabase call. Renders `SignInPage` with the right props. |
| `my-app/app/globals.css` (MODIFIED) | Adds entrance animation utility classes + custom checkbox style consumed by the new component. |

This split keeps `sign-in.tsx` reusable (e.g., for a future sign-up page) and keeps `page.tsx` short and focused on wiring.

### Component contract — `SignInPage`

Adapted from the source template with these deltas:

**Removed:**
- `Testimonial` type export
- `TestimonialCard` sub-component
- `testimonials` prop
- The right-column block rendering testimonials
- `font-geist` className (project doesn't ship Geist)
- Imports/code that only existed to support the above

**Added:**
- `isGoogleLoading?: boolean` — when true, Google button disabled + label becomes "이동 중…"
- `errorMessage?: string | null` — when set, renders red text below the form

**Translated:**
- "Keep me signed in" → "로그인 상태 유지"

**Preserved unchanged:**
- All other props (`title`, `description`, `heroImageSrc`, `onSignIn`, `onGoogleSignIn`, `onResetPassword`, `onCreateAccount`)
- Two-column layout (mobile: left column only via `hidden md:block`)
- Violet-400 accent (input focus border, "Create Account" link, custom checkbox)
- Entrance animation classes (`animate-element`, `animate-delay-*`, `animate-slide-right`)
- Show/hide password toggle (lucide `Eye` / `EyeOff` — already in deps)

### Page composition — `app/auth/page.tsx`

Stays a `"use client"` page wrapped in `<Suspense fallback={null}>` (App Router requires this when using `useSearchParams`). State and behavior:

```
AuthInner:
  - useSearchParams() → read ?error= → seed errorMessage state if "auth_callback_failed"
  - useState: isGoogleLoading, errorMessage
  - handleGoogleSignIn: existing signInWithOAuth call, manages loading/error
  - handleSignIn: e.preventDefault() (visual-only form)
  - onResetPassword, onCreateAccount: no-op () => {}
  - Renders <SignInPage> with all props
```

The Google logic is byte-for-byte the same as today — only its surrounding UI changes.

### Hero image

Uses the same Unsplash URL from the source template:
```
https://images.unsplash.com/photo-1642615835477-d303d7dc9ee9?w=2160&q=80
```

Abstract watercolor graphic. No project-specific imagery needed.

## CSS Additions (globals.css)

Appended to the existing globals.css (no removals, no replacements):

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
  border: 1.5px solid hsl(var(--border));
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

**Note on `testimonialIn` keyframe:** The source template suggested adding it. We omit it because the testimonial section is removed.

## Dependencies

No new packages required:
- `lucide-react` — already in `package.json` (used by hero/navbar for icons)
- All other styling — Tailwind 4 already configured

## Configuration

No new env vars. No Supabase dashboard changes. No Google Cloud changes.

## Error Handling

Behavior is identical to the current `/auth` page:

| Trigger | Display |
|---|---|
| `signInWithOAuth` returns error | "로그인 실패. 다시 시도해주세요." in red below form |
| Visit with `?error=auth_callback_failed` | "로그인 처리 중 문제가 발생했어요. 다시 시도해주세요." in red |
| Submit email/password form | `preventDefault()` — nothing visible happens. (Acceptable for visual-only state per user decision.) |
| Click "Reset password" or "Create Account" | `preventDefault()` — nothing happens. (Acceptable per user decision.) |

## Verification (Definition of Done)

All eight checks must pass:

1. **Visual render** — Visit `/auth` → new two-column layout renders. Entrance animations play (fade + slide). Mobile viewport: right column hidden, form centered.

2. **Google OAuth regression** — Incognito window → `/auth` → click "Continue with Google" → Google consent → redirected to `/dashboard` with user info. (No regression from earlier verified login flow.)

3. **Return visit** — While logged in, visit `/auth` → middleware redirects to `/dashboard` (existing behavior, just verify it still works after redesign).

4. **Error message display** — Manually visit `http://localhost:3000/auth?error=auth_callback_failed` → red Korean message shown below form.

5. **Email/password placeholder** — Type into both fields → click "Sign In" → nothing happens (no navigation, no console error). Page stays put.

6. **Sub-link placeholders** — Click "Reset password" → nothing. Click "Create Account" → nothing. No console errors.

7. **Checkbox** — "로그인 상태 유지" label renders. Click checkbox → violet check mark appears. (Functional behavior not required; visual only.)

8. **TypeScript** — `npx tsc --noEmit` exits with 0 errors.

## Assumptions and Open Questions

- Assumed: The user's preference is to keep the testimonial code completely removed from `sign-in.tsx` rather than leaving it as dead code paths. Confirmed during brainstorming.
- Assumed: `globals.css` is loaded by Next.js root layout (project default; verify path during implementation if `app/layout.tsx` doesn't already import it).
- Open: After email/password is built in a future iteration, the `errorMessage` prop needs to be expanded to support more error types beyond Google OAuth failures. Out of scope today.

## Follow-up Work (deliberately deferred)

- Implement real email/password sign-in (Supabase Email Provider activation + form wiring + email confirmation)
- Wire "Reset password" to Supabase password-reset email flow
- Build "Create Account" page
- Adopt Geist font globally and re-apply `font-geist` to the auth page
- Define brand colors and replace violet-400 accent
- Consider an `<a11y>` pass: form labels currently associate by visual proximity, not `htmlFor`/`id`. Add when wiring real form behavior.
- Add `aria-hidden="true"` to the decorative hero-image `<section>` (right column has no content, just background image)
- Migrate `href="#" + preventDefault` anchors ("Reset password", "Create Account") to `<button type="button">` once real handlers exist (current pattern allows middle-click to open `/auth#` in new tab)
- Localization decision: page mixes Korean ("로그인 상태 유지", "이동 중…") and English ("Welcome", "Sign In", "Reset password", etc.). Pick a single direction or do full i18n.

---

## Implementation Guide (for next session)

This section is a checklist to let the next session implement quickly. It restates the plan in actionable form so an implementer can read this spec alone and execute.

### Files to touch

1. **CREATE** `my-app/components/ui/sign-in.tsx`
   - Copy the source-template `SignInPage` component
   - Remove: `TestimonialCard`, `Testimonial` export, `testimonials` prop, right-column testimonials block, `font-geist` className
   - Add props: `isGoogleLoading?: boolean`, `errorMessage?: string | null`
   - Translate: "Keep me signed in" → "로그인 상태 유지"
   - Apply `isGoogleLoading` to the Google button (disabled + label "이동 중…" when true)
   - Render `errorMessage` (when set) as `<p className="text-sm text-red-600 text-center">{errorMessage}</p>` below the Google button block

2. **MODIFY** `my-app/app/auth/page.tsx`
   - Keep `"use client"`, `<Suspense fallback={null}>`, `useSearchParams`
   - Replace the rendered markup with `<SignInPage ... />`
   - Pass:
     - `title={<span className="font-light text-foreground tracking-tighter">Welcome</span>}`
     - `description="AI와 함께 시간을 기록하세요"`
     - `heroImageSrc="https://images.unsplash.com/photo-1642615835477-d303d7dc9ee9?w=2160&q=80"`
     - `onSignIn={(e) => e.preventDefault()}`
     - `onGoogleSignIn={handleGoogleSignIn}` (existing function — keep as-is)
     - `onResetPassword={() => {}}`
     - `onCreateAccount={() => {}}`
     - `isGoogleLoading={isLoading}` (existing state)
     - `errorMessage={errorMessage}` (existing state)
   - Remove the old inline JSX (Titan_One title, manual button, manual SVG, etc.) — `SignInPage` owns layout now

3. **MODIFY** `my-app/app/globals.css`
   - Append the CSS block from the "CSS Additions" section above to the end of the file
   - Verify keyframes don't collide with any existing names (none expected — these are new)

### Verification commands

```powershell
# From my-app/
npx tsc --noEmit                              # Step 8 of verification
npm run dev                                   # Then test scenarios 1-7 in browser
```

### Watch-outs

- `<Suspense>` boundary MUST remain — removing it breaks build (`useSearchParams` requirement)
- The Google `signInWithOAuth` redirect URI logic (`${window.location.origin}/auth/callback`) MUST be preserved exactly — Supabase URL allowlist already trusts this
- Do NOT enable Supabase Email Provider as a side effect — that's the follow-up work, not this task
- `globals.css` is imported by `app/layout.tsx` in Next.js App Router — confirm during implementation
