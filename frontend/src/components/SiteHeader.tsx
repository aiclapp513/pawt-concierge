"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";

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
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-8">
        <Link href="/" className="flex shrink-0 items-center">
          <Image
            src="/pawt-logo.png"
            alt="PAWT Concierge"
            width={640}
            height={299}
            priority
            className="h-14 w-auto sm:h-20"
          />
        </Link>
        <nav className="flex items-center gap-6 text-base font-medium">
          {showSections && (
            <>
              <a href="#how" className="hidden hover:text-teal md:inline">
                How it works
              </a>
              <a href="#plans" className="hidden hover:text-teal md:inline">
                Plans
              </a>
              <a href="#estimate" className="hidden hover:text-teal lg:inline">
                Price a trip
              </a>
            </>
          )}
          {signedIn ? (
            <Link
              href="/account"
              className="rounded-full bg-ink px-5 py-3 font-semibold text-ground hover:bg-teal"
            >
              My account
            </Link>
          ) : (
            <>
              <Link href="/login" className="hover:text-teal">
                Log in
              </Link>
              <Link
                href="/login?mode=signup"
                className="rounded-full bg-ink px-5 py-3 font-semibold text-ground hover:bg-teal"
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
