"use client";

import { useEffect, useState } from "react";

import { getQuote, type Quote } from "@/lib/api";
import { formatCents, PLANS, type PlanCode } from "@/lib/plans";

type Status = "loading" | "ready" | "error";

export default function PriceEstimator() {
  const [plan, setPlan] = useState<PlanCode>("A");
  const [miles, setMiles] = useState(15);
  const [waits, setWaits] = useState(true);
  const [waitMinutes, setWaitMinutes] = useState(45);
  const [tripsUsed, setTripsUsed] = useState(0);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [status, setStatus] = useState<Status>("loading");

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setStatus("loading");
      getQuote(
        {
          plan,
          route_miles: Math.max(0, miles || 0),
          wait_minutes: waits ? Math.max(0, waitMinutes || 0) : 0,
          trips_used_this_period: plan === "B" ? tripsUsed : 0,
        },
        controller.signal,
      )
        .then((q) => {
          setQuote(q);
          setStatus("ready");
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setStatus("error");
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [plan, miles, waits, waitMinutes, tripsUsed]);

  return (
    <div className="grid gap-8 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-10 lg:grid-cols-2">
      <form className="flex flex-col gap-6" onSubmit={(e) => e.preventDefault()}>
        <fieldset className="flex flex-col gap-3">
          <legend className="mb-3 text-sm font-semibold">Plan</legend>
          <div className="grid grid-cols-3 gap-2">
            {PLANS.map((p) => (
              <label
                key={p.code}
                className={`flex min-h-11 cursor-pointer items-center justify-center rounded-xl border px-3 py-2 text-center font-semibold transition-colors ${
                  plan === p.code
                    ? "border-ink bg-ink text-ground"
                    : "border-line bg-ground hover:border-teal"
                }`}
              >
                <input
                  type="radio"
                  name="plan"
                  value={p.code}
                  checked={plan === p.code}
                  onChange={() => setPlan(p.code)}
                  className="sr-only"
                />
                {p.name}
              </label>
            ))}
          </div>
        </fieldset>

        <div className="flex flex-col gap-2">
          <label htmlFor="miles" className="text-sm font-semibold">
            Round-trip miles
          </label>
          <input
            id="miles"
            type="number"
            min={0}
            step={0.1}
            value={miles}
            onChange={(e) => setMiles(e.target.valueAsNumber)}
            className="h-12 rounded-xl border border-line bg-ground px-4 text-lg focus:border-teal focus:outline-none"
          />
          <p className="text-sm text-muted">
            Our base to your home, to the vet or groomer, and back home.
          </p>
        </div>

        {plan === "B" && (
          <div className="flex flex-col gap-2">
            <label htmlFor="trips-used" className="text-sm font-semibold">
              Trips already used this month
            </label>
            <input
              id="trips-used"
              type="number"
              min={0}
              step={1}
              value={tripsUsed}
              onChange={(e) => setTripsUsed(Math.max(0, Math.floor(e.target.valueAsNumber || 0)))}
              className="h-12 rounded-xl border border-line bg-ground px-4 text-lg focus:border-teal focus:outline-none"
            />
          </div>
        )}

        <div className="flex flex-col gap-3">
          <label className="flex items-center gap-3 text-sm font-semibold">
            <input
              type="checkbox"
              checked={waits}
              onChange={(e) => setWaits(e.target.checked)}
              className="size-5 accent-teal"
            />
            Handler waits at the appointment
          </label>
          {waits && (
            <div className="flex flex-col gap-2">
              <label htmlFor="wait-minutes" className="text-sm font-semibold">
                Waiting time (minutes)
              </label>
              <input
                id="wait-minutes"
                type="number"
                min={0}
                step={5}
                value={waitMinutes}
                onChange={(e) => setWaitMinutes(e.target.valueAsNumber)}
                className="h-12 rounded-xl border border-line bg-ground px-4 text-lg focus:border-teal focus:outline-none"
              />
            </div>
          )}
        </div>
      </form>

      <div
        className="flex flex-col justify-between gap-6 rounded-3xl bg-ink p-6 text-ground sm:p-8"
        aria-live="polite"
      >
        <div className="flex flex-col gap-4">
          <span className="text-xs font-semibold uppercase tracking-[0.12em] text-on-ink-soft">
            This trip
          </span>
          {status === "error" ? (
            <p className="text-lg leading-relaxed">
              The price calculator isn&apos;t reachable right now. Plan prices above still apply.
            </p>
          ) : (
            <dl className="flex flex-col gap-3 text-lg tabular-nums">
              <div className="flex justify-between gap-4">
                <dt>Round trip</dt>
                <dd>
                  {quote ? (quote.trip_included ? "Included" : formatCents(quote.trip_cents)) : "…"}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt>Waiting</dt>
                <dd>{quote ? formatCents(quote.waiting_cents) : "…"}</dd>
              </div>
            </dl>
          )}
        </div>
        <div className="flex items-baseline justify-between gap-4 border-t border-on-ink-line pt-5">
          <span className="text-lg">Total</span>
          <span
            className={`font-display text-5xl font-extrabold tabular-nums transition-opacity ${
              status === "loading" ? "opacity-60" : ""
            }`}
          >
            {status === "error" ? "—" : quote ? formatCents(quote.total_cents) : "…"}
          </span>
        </div>
        <p className="text-sm text-on-ink-soft">
          Plus your monthly plan fee. Vet and groomer bills are passed on at cost.
        </p>
      </div>
    </div>
  );
}
