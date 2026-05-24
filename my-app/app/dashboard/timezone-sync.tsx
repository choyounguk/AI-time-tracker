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
