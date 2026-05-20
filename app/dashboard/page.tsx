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
