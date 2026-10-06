"use client";

import { useEffect, useState } from "react";

import { ErrorBanner, errorText } from "@/components/form";
import { apiFetch, type Trip, type TripStage } from "@/lib/api";
import { formatDateTime, formatTimestampDate } from "@/lib/format";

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

export default function TripsTab({ token }: { token: string | null }) {
  const [trips, setTrips] = useState<Trip[] | null>(null);
  const [stage, setStage] = useState<TripStage>("upcoming");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    apiFetch<Trip[]>("/trips", token)
      .then((list) => {
        setTrips(list);
        // Open on what matters most: a trip happening now, else what's coming up.
        if (list.some((t) => t.stage === "in_progress")) setStage("in_progress");
      })
      .catch((err) => setError(errorText(err, "Can't reach PAWT right now. Try again shortly.")));
  }, [token]);

  const shown = (trips ?? []).filter((t) => t.stage === stage);
  // Upcoming trips read soonest first; the API lists newest first.
  if (stage === "upcoming") shown.reverse();
  const current = STAGES.find((s) => s.stage === stage)!;

  return (
    <div className="flex flex-col gap-6">
      <ErrorBanner message={error} />
      <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <div className="flex flex-col gap-1">
          <h2 className="font-display text-2xl font-bold">My trips</h2>
          <p className="text-ink-soft">
            Every pickup and drop-off for your pets. Requesting a trip online is coming next.
          </p>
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
                className="flex flex-col gap-2 rounded-2xl bg-ground p-5 ring-1 ring-line sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex flex-col gap-0.5">
                  <span className="text-lg font-bold">
                    {trip.pet_name} · {trip.service_type}
                  </span>
                  <span className="text-ink-soft">{trip.provider_name}</span>
                  <span className="text-sm text-ink-soft">
                    {trip.appointment_at
                      ? formatDateTime(trip.appointment_at)
                      : `Requested ${formatTimestampDate(trip.requested_at)}, time to be confirmed`}
                  </span>
                </div>
                <span
                  className={`w-fit rounded-full px-3 py-1 text-xs font-bold ${
                    trip.status === "cancelled"
                      ? "bg-line text-ink-soft"
                      : trip.stage === "in_progress"
                        ? "bg-accent/25 text-ink"
                        : "bg-teal-tint text-teal"
                  }`}
                >
                  {STATUS_LABEL[trip.status] ?? trip.status}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
