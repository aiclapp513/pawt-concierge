"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ErrorBanner, errorText } from "@/components/form";
import { apiFetch, type Trip, type TripStage } from "@/lib/api";
import { formatDate, formatDateTime, formatTimestampDate } from "@/lib/format";

const STAGES: { stage: TripStage; label: string; empty: string }[] = [
  {
    stage: "in_progress",
    label: "In progress",
    empty: "No trips under way right now. When we pick up your pet, you can follow along here.",
  },
  { stage: "upcoming", label: "Upcoming", empty: "No upcoming trips." },
  { stage: "past", label: "Past", empty: "No past trips yet." },
];

const STATUS_LABEL: Record<string, string> = {
  requested: "Requested",
  appointment_confirmed: "Appointment confirmed",
  scheduled: "Scheduled",
  picked_up: "Picked up",
  at_appointment: "At the appointment",
  returning: "On the way home",
  delivered: "Home safe",
  cancelled: "Cancelled",
};

/** When the trip happens, or the times the client asked for while PAWT books it. */
function whenText(trip: Trip): string {
  if (trip.appointment_at) return formatDateTime(trip.appointment_at);
  if (trip.preferred_windows.length) {
    const times = trip.preferred_windows
      .map((w) => `${formatDate(w.date)} ${w.time_of_day}`)
      .join(", or ");
    return `You asked for ${times}. We'll confirm the time.`;
  }
  return `Requested ${formatTimestampDate(trip.requested_at)}, time to be confirmed`;
}

/** The day a trip happens, or the client's first choice while PAWT books it, for sorting. */
function tripDay(trip: Trip): string {
  return trip.appointment_at ?? trip.preferred_windows[0]?.date ?? trip.requested_at;
}

export default function TripsTab({
  token,
  justRequested = false,
}: {
  token: string | null;
  justRequested?: boolean;
}) {
  const [trips, setTrips] = useState<Trip[] | null>(null);
  const [stage, setStage] = useState<TripStage>("upcoming");
  const [cancelling, setCancelling] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    apiFetch<Trip[]>("/trips", token)
      .then((list) => {
        setTrips(list);
        // Open on what matters most: a trip happening now, else what's coming up.
        if (!justRequested && list.some((t) => t.stage === "in_progress")) {
          setStage("in_progress");
        }
      })
      .catch((err) => setError(errorText(err, "Can't reach PAWT right now. Try again shortly.")));
  }, [token, justRequested]);

  async function cancel(trip: Trip) {
    if (!token) return;
    if (!window.confirm(`Cancel ${trip.pet_name}'s trip to ${trip.provider_name}?`)) return;
    setCancelling(trip.id);
    setError(null);
    try {
      const updated = await apiFetch<Trip>(`/trips/${trip.id}/cancel`, token, { method: "POST" });
      setTrips((list) => (list ?? []).map((t) => (t.id === updated.id ? updated : t)));
    } catch (err) {
      setError(errorText(err, "Couldn't cancel the trip. Try again."));
    } finally {
      setCancelling(null);
    }
  }

  const shown = (trips ?? []).filter((t) => t.stage === stage);
  // Upcoming trips read soonest first; the API lists newest first.
  if (stage === "upcoming") shown.sort((a, b) => tripDay(a).localeCompare(tripDay(b)));
  const current = STAGES.find((s) => s.stage === stage)!;

  return (
    <div className="flex flex-col gap-6">
      {justRequested && (
        <p role="status" className="rounded-2xl bg-teal-tint px-6 py-4 font-semibold text-teal">
          Request sent. We&apos;ll confirm the time with you.
        </p>
      )}
      <ErrorBanner message={error} />
      <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h2 className="font-display text-2xl font-bold">My trips</h2>
            <p className="text-ink-soft">Every pickup and drop-off for your pets.</p>
          </div>
          <Link
            href="/account/trips/new"
            className="rounded-full bg-accent px-5 py-2.5 font-bold text-ink hover:brightness-95"
          >
            Request a trip
          </Link>
        </div>

        <div role="tablist" aria-label="Trips" className="flex flex-wrap gap-2">
          {STAGES.map(({ stage: s, label }) => {
            const count = (trips ?? []).filter((t) => t.stage === s).length;
            const active = s === stage;
            return (
              <button
                key={s}
                type="button"
                role="tab"
                aria-selected={active}
                aria-label={count ? `${label} (${count})` : label}
                onClick={() => setStage(s)}
                className={`rounded-full px-4 py-2 text-sm font-semibold ring-1 ${
                  active
                    ? "bg-ink text-ground ring-ink"
                    : "bg-ground text-ink ring-line hover:ring-teal"
                }`}
              >
                {label}
                {count > 0 && <span className="ml-1.5 opacity-80">{count}</span>}
              </button>
            );
          })}
        </div>

        {trips === null ? null : shown.length === 0 ? (
          <p
            role="tabpanel"
            className="rounded-2xl border border-dashed border-line bg-ground px-6 py-8 text-center text-ink-soft"
          >
            {current.empty}
          </p>
        ) : (
          <ul role="tabpanel" className="flex flex-col gap-3">
            {shown.map((trip) => (
              <li
                key={trip.id}
                className="flex flex-col gap-3 rounded-2xl bg-ground p-5 ring-1 ring-line"
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div className="flex flex-col gap-0.5">
                    <span className="text-lg font-bold">
                      {trip.pet_name} · {trip.service_type}
                    </span>
                    <span className="text-ink-soft">{trip.provider_name}</span>
                    <span className="text-sm text-ink-soft">{whenText(trip)}</span>
                  </div>
                  <span
                    className={`w-fit shrink-0 rounded-full px-3 py-1 text-xs font-bold ${
                      trip.status === "cancelled"
                        ? "bg-line text-ink-soft"
                        : trip.stage === "in_progress"
                          ? "bg-accent/25 text-ink"
                          : "bg-teal-tint text-teal"
                    }`}
                  >
                    {STATUS_LABEL[trip.status] ?? trip.status}
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-ink-soft">
                  <span>
                    {trip.wait_mode === "wait"
                      ? "Handler waits with your pet"
                      : "Drop off and come back"}
                    {trip.route_miles !== null && ` · ${trip.route_miles} mile round trip`}
                  </span>
                  {trip.can_cancel && (
                    <button
                      type="button"
                      disabled={cancelling === trip.id}
                      onClick={() => cancel(trip)}
                      className="font-semibold text-ink-soft underline underline-offset-4 hover:text-ink disabled:opacity-60"
                    >
                      {cancelling === trip.id ? "Cancelling…" : "Cancel trip"}
                    </button>
                  )}
                </div>
                {trip.notes && <p className="text-sm text-ink-soft">Your note: {trip.notes}</p>}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
