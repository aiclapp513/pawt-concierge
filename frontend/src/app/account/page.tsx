"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import DocumentsTab from "@/components/account/DocumentsTab";
import NotificationsTab from "@/components/account/NotificationsTab";
import PaymentTab from "@/components/account/PaymentTab";
import ProfileTab from "@/components/account/ProfileTab";
import TripsTab from "@/components/account/TripsTab";
import { ErrorBanner, errorText, secondaryButton } from "@/components/form";
import SiteHeader from "@/components/SiteHeader";
import { apiFetch, type Profile } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import { useAccessToken } from "@/lib/useAccessToken";

const TABS = [
  { id: "profile", label: "My profile" },
  { id: "documents", label: "Documents" },
  { id: "trips", label: "Trips" },
  { id: "payment", label: "Payment" },
  { id: "notifications", label: "Notifications" },
] as const;

type TabId = (typeof TABS)[number]["id"];

export default function AccountPage() {
  // Reading the ?tab= in the address bar needs a Suspense boundary in Next.js.
  return (
    <Suspense>
      <Account />
    </Suspense>
  );
}

function Account() {
  const token = useAccessToken();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const tab: TabId = TABS.find((t) => t.id === params.get("tab"))?.id ?? "profile";
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    apiFetch<Profile>("/me", token)
      .then(setProfile)
      .catch((err) => setError(errorText(err, "Can't reach PAWT right now. Try again shortly.")));
  }, [token]);

  // The tab lives in the address (/account?tab=documents) so links and the back button work.
  function show(id: TabId) {
    router.replace(id === "profile" ? pathname : `${pathname}?tab=${id}`, { scroll: false });
  }

  function onTabKey(e: React.KeyboardEvent, index: number) {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    const next = TABS[(index + step + TABS.length) % TABS.length];
    show(next.id);
    document.getElementById(`tab-${next.id}`)?.focus();
  }

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-8 px-4 py-12 sm:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-col gap-1">
            <span className="text-sm font-semibold tracking-[0.1em] text-teal uppercase">
              My account
            </span>
            <h1 className="font-display text-4xl font-extrabold">
              {profile ? `Hi, ${profile.full_name}` : "Loading…"}
            </h1>
          </div>
          <button type="button" onClick={() => supabase.auth.signOut()} className={secondaryButton}>
            Log out
          </button>
        </div>

        <div
          role="tablist"
          aria-label="My account"
          className="-mx-4 flex gap-1 overflow-x-auto border-b border-line px-4 sm:mx-0 sm:px-0"
        >
          {TABS.map(({ id, label }, index) => {
            const active = id === tab;
            return (
              <button
                key={id}
                id={`tab-${id}`}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls={`panel-${id}`}
                tabIndex={active ? 0 : -1}
                onClick={() => show(id)}
                onKeyDown={(e) => onTabKey(e, index)}
                className={`-mb-px shrink-0 border-b-[3px] px-4 py-3 font-semibold whitespace-nowrap ${
                  active
                    ? "border-accent text-ink"
                    : "border-transparent text-ink-soft hover:text-teal"
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>

        <ErrorBanner message={error} />

        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          {tab === "profile" && <ProfileTab token={token} profile={profile} />}
          {tab === "documents" && <DocumentsTab token={token} />}
          {tab === "trips" && <TripsTab token={token} justRequested={params.has("requested")} />}
          {tab === "payment" && <PaymentTab token={token} />}
          {tab === "notifications" && <NotificationsTab token={token} profile={profile} />}
        </div>
      </main>
    </div>
  );
}
