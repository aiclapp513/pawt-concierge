"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import SiteHeader from "@/components/SiteHeader";
import { supabase } from "@/lib/supabase";

type Mode = "signin" | "signup";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [mode, setMode] = useState<Mode>(params.get("mode") === "signup" ? "signup" : "signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [checkEmail, setCheckEmail] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const result =
      mode === "signup"
        ? await supabase.auth.signUp({
            email,
            password,
            options: { emailRedirectTo: `${window.location.origin}/account` },
          })
        : await supabase.auth.signInWithPassword({ email, password });
    setBusy(false);

    if (result.error) {
      setError(result.error.message);
      return;
    }
    if (!result.data.session) {
      // Supabase sends a confirmation email when email confirmation is turned on.
      setCheckEmail(true);
      return;
    }
    router.push("/account");
  }

  if (checkEmail) {
    return (
      <div className="flex flex-col gap-4 text-center">
        <h1 className="font-display text-3xl font-extrabold">Check your email</h1>
        <p className="leading-relaxed text-ink-soft">
          We sent a confirmation link to <strong>{email}</strong>. Open it to finish creating your
          account.
        </p>
      </div>
    );
  }

  const isSignup = mode === "signup";
  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <h1 className="font-display text-4xl font-extrabold">
          {isSignup ? "Create your account" : "Welcome back"}
        </h1>
        <p className="text-ink-soft">
          {isSignup
            ? "Add your pets and request your first trip."
            : "Log in to see your pets and trips."}
        </p>
      </div>

      <div className="flex flex-col gap-2">
        <label htmlFor="email" className="text-sm font-semibold">
          Email
        </label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="h-12 rounded-xl border border-line bg-ground px-4 text-lg focus:border-teal focus:outline-none"
        />
      </div>

      <div className="flex flex-col gap-2">
        <label htmlFor="password" className="text-sm font-semibold">
          Password
        </label>
        <input
          id="password"
          type="password"
          autoComplete={isSignup ? "new-password" : "current-password"}
          required
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="h-12 rounded-xl border border-line bg-ground px-4 text-lg focus:border-teal focus:outline-none"
        />
        {isSignup && <p className="text-sm text-muted">At least 8 characters.</p>}
      </div>

      {error && (
        <p role="alert" className="rounded-xl bg-[#fbe9e4] px-4 py-3 text-sm text-[#8a2d17]">
          {error}
        </p>
      )}

      <button
        type="submit"
        disabled={busy}
        className="h-13 rounded-full bg-ink text-lg font-bold text-ground hover:bg-teal disabled:opacity-60"
      >
        {busy ? "One moment…" : isSignup ? "Create account" : "Log in"}
      </button>

      <p className="text-center text-sm text-ink-soft">
        {isSignup ? "Already have an account?" : "New to PAWT?"}{" "}
        <button
          type="button"
          onClick={() => {
            setMode(isSignup ? "signin" : "signup");
            setError(null);
          }}
          className="font-semibold text-teal underline underline-offset-4"
        >
          {isSignup ? "Log in" : "Create an account"}
        </button>
      </p>
    </form>
  );
}

export default function LoginPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="flex flex-1 items-start justify-center px-4 py-16">
        <div className="w-full max-w-md rounded-[28px] bg-surface p-8 ring-1 ring-line sm:p-10">
          <Suspense>
            <LoginForm />
          </Suspense>
        </div>
      </main>
      <p className="pb-8 text-center text-sm text-muted">
        <Link href="/" className="underline underline-offset-4">
          Back to home
        </Link>
      </p>
    </div>
  );
}
