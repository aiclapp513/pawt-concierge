"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { supabase } from "@/lib/supabase";

/** The signed-in user's access token, kept fresh. Sends anyone signed out to the login page. */
export function useAccessToken(): string | null {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      if (!data.session) router.replace("/login");
      else setToken(data.session.access_token);
    });
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!session) router.replace("/login");
      else setToken(session.access_token);
    });
    return () => data.subscription.unsubscribe();
  }, [router]);

  return token;
}
