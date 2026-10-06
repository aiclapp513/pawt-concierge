"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ErrorBanner, SavedNote, errorText } from "@/components/form";
import { apiFetch, type Payment, type Plan } from "@/lib/api";
import { formatMoney, formatTimestampDate } from "@/lib/format";

/** What each plan includes, in the client's words. */
function planPoints(plan: Plan): string[] {
  const perMile = `${formatMoney(plan.per_mile_cents)} per mile`;
  const waiting = plan.waiting_included
    ? "Waiting at the appointment included"
    : `Waiting: ${formatMoney(plan.wait_first_block_cents)} for the first ${plan.wait_first_block_minutes} min, then ${formatMoney(plan.wait_extra_block_cents)} per ${plan.wait_extra_block_minutes} min`;
  const trips =
    plan.included_trips_per_month === null
      ? "Unlimited round trips"
      : plan.included_trips_per_month === 0
        ? `Each round trip charged at ${perMile}`
        : `${plan.included_trips_per_month} round trips a month included, then ${perMile}`;
  return [trips, waiting, "Vet and groomer bills passed on at cost, no markup"];
}

export default function PaymentTab({ token }: { token: string | null }) {
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [payment, setPayment] = useState<Payment | null>(null);
  const [choosing, setChoosing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (t: string) => {
    try {
      const [allPlans, mine] = await Promise.all([
        apiFetch<Plan[]>("/plans", t),
        apiFetch<Payment>("/me/payment", t),
      ]);
      setPlans(allPlans);
      setPayment(mine);
    } catch (err) {
      setError(errorText(err, "Can't reach PAWT right now. Try again shortly."));
    }
  }, []);

  useEffect(() => {
    if (token) load(token);
  }, [token, load]);

  async function update(body: { plan_code?: Plan["code"]; autopay?: boolean }) {
    if (!token) return;
    setBusy(true);
    setSaved(false);
    setError(null);
    try {
      setPayment(
        await apiFetch<Payment>("/me/subscription", token, {
          method: "PUT",
          body: JSON.stringify(body),
        }),
      );
      setChoosing(false);
      setSaved(true);
    } catch (err) {
      setError(errorText(err, "Couldn't save that. Try again."));
    } finally {
      setBusy(false);
    }
  }

  if (!plans || !payment) return <ErrorBanner message={error} />;
  const sub = payment.subscription;
  const showPlans = !sub || choosing;
  const included = sub?.plan.included_trips_per_month;

  return (
    <div className="flex flex-col gap-10">
      <ErrorBanner message={error} />

      <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-2xl font-bold">My plan</h2>
          {sub && (
            <button
              type="button"
              onClick={() => setChoosing(!choosing)}
              className="font-semibold text-teal underline underline-offset-4"
            >
              {choosing ? "Keep my plan" : "Change plan"}
            </button>
          )}
        </div>

        {sub && (
          <div className="flex flex-col gap-4 rounded-2xl bg-ground p-5 ring-1 ring-line">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <span className="text-xl font-bold">{sub.plan.name}</span>
              <span className="text-lg font-bold">
                {formatMoney(sub.plan.monthly_fee_cents)}
                <span className="text-sm font-semibold text-ink-soft"> / month</span>
              </span>
            </div>
            {sub.current_period_end && (
              <p className="text-ink-soft">
                Current month runs {formatTimestampDate(sub.current_period_start!)} to{" "}
                {formatTimestampDate(sub.current_period_end)}.
              </p>
            )}
            {included !== undefined && included !== null && included > 0 ? (
              <div className="flex flex-col gap-2">
                <p className="font-semibold">
                  {Math.min(sub.trips_used_this_period, included)} of {included} included round
                  trips used this month
                </p>
                <div
                  className="h-2.5 overflow-hidden rounded-full bg-line"
                  role="progressbar"
                  aria-label="Included trips used"
                  aria-valuemin={0}
                  aria-valuemax={included}
                  aria-valuenow={Math.min(sub.trips_used_this_period, included)}
                >
                  <div
                    className="h-full rounded-full bg-teal"
                    style={{
                      width: `${(Math.min(sub.trips_used_this_period, included) / included) * 100}%`,
                    }}
                  />
                </div>
                {sub.trips_used_this_period > included && (
                  <p className="text-sm text-ink-soft">
                    {sub.trips_used_this_period - included} extra{" "}
                    {sub.trips_used_this_period - included === 1 ? "trip" : "trips"} this month,
                    charged by distance.
                  </p>
                )}
              </div>
            ) : (
              <p className="font-semibold">
                {sub.trips_used_this_period} {sub.trips_used_this_period === 1 ? "trip" : "trips"}{" "}
                this month
              </p>
            )}
          </div>
        )}

        {!sub && (
          <p className="text-ink-soft">
            Pick a plan to start booking trips. You can change it any time.
          </p>
        )}

        {showPlans && (
          <ul className="grid gap-4 md:grid-cols-3">
            {plans.map((plan) => {
              const current = sub?.plan.code === plan.code;
              return (
                <li
                  key={plan.code}
                  className={`flex flex-col gap-4 rounded-2xl p-5 ring-1 ${
                    current ? "bg-teal-tint ring-teal" : "bg-ground ring-line"
                  }`}
                >
                  <div className="flex flex-col gap-1">
                    <span className="text-lg font-bold">{plan.name}</span>
                    <span className="text-2xl font-extrabold">
                      {formatMoney(plan.monthly_fee_cents)}
                      <span className="text-sm font-semibold text-ink-soft"> / month</span>
                    </span>
                  </div>
                  <ul className="flex flex-1 flex-col gap-2 text-sm">
                    {planPoints(plan).map((point) => (
                      <li key={point} className="flex gap-2">
                        <span aria-hidden="true" className="font-bold text-teal">
                          ✓
                        </span>
                        {point}
                      </li>
                    ))}
                  </ul>
                  {current ? (
                    <span className="text-center font-semibold text-teal">Your plan</span>
                  ) : (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => update({ plan_code: plan.code })}
                      className="rounded-full bg-accent px-5 py-2.5 font-bold text-ink hover:brightness-95 disabled:opacity-60"
                    >
                      {sub ? `Switch to ${plan.name}` : `Choose ${plan.name}`}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        <SavedNote show={saved} />
      </section>

      <section className="flex flex-col gap-4 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <h2 className="font-display text-2xl font-bold">Balance</h2>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-col">
            <span className="text-3xl font-extrabold">{formatMoney(payment.amount_due_cents)}</span>
            <span className="text-ink-soft">
              {payment.open_invoices === 0
                ? "Nothing due right now."
                : `Due on ${payment.open_invoices} ${payment.open_invoices === 1 ? "invoice" : "invoices"}.`}
            </span>
          </div>
          <Link
            href="/account?tab=documents"
            className="font-semibold text-teal underline underline-offset-4"
          >
            See invoices
          </Link>
        </div>
      </section>

      <section className="flex flex-col gap-4 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <div className="flex flex-col gap-1">
          <h2 className="font-display text-2xl font-bold">How you pay</h2>
          <p className="text-ink-soft">Each month&apos;s invoice covers your plan and trips.</p>
        </div>
        <fieldset disabled={!sub || busy} className="flex flex-col gap-3 disabled:opacity-60">
          <legend className="sr-only">Payment method</legend>
          {[
            {
              value: true,
              label: "Charge my card automatically",
              hint: "We charge your card on file when each invoice is ready.",
            },
            {
              value: false,
              label: "I'll pay each invoice myself",
              hint: "We send you each invoice to pay yourself.",
            },
          ].map((option) => (
            <label
              key={String(option.value)}
              className="flex cursor-pointer gap-3 rounded-2xl bg-ground p-4 ring-1 ring-line has-[:checked]:ring-teal"
            >
              <input
                type="radio"
                name="autopay"
                className="mt-1 size-4 accent-[var(--teal)]"
                checked={sub?.autopay === option.value}
                onChange={() => update({ autopay: option.value })}
              />
              <span className="flex flex-col">
                <span className="font-semibold">{option.label}</span>
                <span className="text-sm text-ink-soft">{option.hint}</span>
              </span>
            </label>
          ))}
        </fieldset>
        {!sub && <p className="text-sm text-ink-soft">Choose a plan first.</p>}
        <div className="flex flex-col gap-1 rounded-2xl border border-dashed border-line px-5 py-4">
          <span className="font-semibold">Card on file</span>
          <span className="text-sm text-ink-soft">
            No card yet. Adding a card comes with secure online payments, which aren&apos;t switched
            on in this demo.
          </span>
        </div>
      </section>
    </div>
  );
}
