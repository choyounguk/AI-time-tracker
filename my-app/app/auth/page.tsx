"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { SignInPage } from "@/components/ui/sign-in";

function AuthInner() {
  const searchParams = useSearchParams();
  const errorCode = searchParams.get("error");
  const isDesktop = searchParams.get("desktop") === "1";
  const desktopCallback = searchParams.get("callback") || "";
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
    const base = `${window.location.origin}/auth/callback`;
    const extras = isDesktop
      ? `?desktop=1&callback=${encodeURIComponent(desktopCallback)}`
      : "";
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${base}${extras}`,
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
