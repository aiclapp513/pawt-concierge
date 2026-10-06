import Link from "next/link";

import { ApiError } from "@/lib/api";

export const inputClass =
  "h-12 w-full rounded-xl border border-line bg-ground px-4 text-base focus:border-teal focus:outline-none disabled:text-muted";

export const textareaClass =
  "w-full rounded-xl border border-line bg-ground px-4 py-3 text-base focus:border-teal focus:outline-none";

export const primaryButton =
  "rounded-full bg-accent px-7 py-3.5 text-lg font-bold text-ink hover:brightness-95 disabled:opacity-60";

export const secondaryButton =
  "rounded-full border-[1.5px] border-ink px-5 py-2.5 font-semibold hover:bg-surface disabled:opacity-60";

export function Field({
  id,
  label,
  optional = false,
  hint,
  className = "",
  children,
}: {
  id: string;
  label: string;
  optional?: boolean;
  hint?: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      <label htmlFor={id} className="text-sm font-semibold">
        {label} {optional && <span className="font-normal text-muted">(optional)</span>}
      </label>
      {children}
      {hint && <p className="text-sm text-muted">{hint}</p>}
    </div>
  );
}

export function ErrorBanner({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-xl bg-[#fbe9e4] px-4 py-3 text-[#8a2d17]">
      {message}
    </p>
  );
}

export function SavedNote({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <p role="status" className="font-semibold text-teal">
      Saved
    </p>
  );
}

export function BackLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="self-start text-sm font-semibold text-teal underline-offset-4 hover:underline"
    >
      ← {children}
    </Link>
  );
}

/** Turns an API error into a sentence for the person. */
export function errorText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}
