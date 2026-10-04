"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { PawIcon } from "@/components/icons";
import { supabase } from "@/lib/supabase";

export default function SiteHeader({ showSections = false }: { showSections?: boolean }) {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSignedIn(Boolean(data.session)));
    const { data } = supabase.auth.onAuthStateChange((_event, session) =>
      setSignedIn(Boolean(session)),
    );
    return () => data.subscription.unsubscribe();
  }, []);

  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-4 sm:px-8">
        <Link href="/" className="flex items-center gap-3">
          <span className="flex size-11 items-center justify-center rounded-2xl bg-ink text-accent">
            <PawIcon className="size-6" />
          </span>
          <span className="flex flex-col">
            <span className="font-display text-2xl leading-none font-extrabold tracking-wide">
              PAWT
            </span>
            <span className="text-xs tracking-wide text-muted">Concierge</span>
          </span>
        </Link>
        <nav className="flex items-center gap-6 text-base font-medium">
          {showSections && (
            <>
              <a href="#how" className="hidden hover:text-sage md:inline">
                How it works
              </a>
              <a href="#plans" className="hidden hover:text-sage md:inline">
                Plans
              </a>
              <a href="#estimate" className="hidden hover:text-sage lg:inline">
                Price a trip
              </a>
            </>
          )}
          {signedIn ? (
            <Link
              href="/account"
              className="rounded-full bg-ink px-5 py-3 font-semibold text-ground hover:bg-sage"
            >
              My account
            </Link>
          ) : (
            <>
              <Link href="/login" className="hover:text-sage">
                Log in
              </Link>
              <Link
                href="/login?mode=signup"
                className="rounded-full bg-ink px-5 py-3 font-semibold text-ground hover:bg-sage"
              >
                Sign up
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
