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
