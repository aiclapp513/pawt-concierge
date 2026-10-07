"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  BackLink,
  ErrorBanner,
  Field,
  errorText,
  inputClass,
  primaryButton,
  textareaClass,
} from "@/components/form";
import SiteHeader from "@/components/SiteHeader";
import {
  ApiError,
  apiFetch,
  type Pet,
  type Place,
  type PlaceKind,
  type TimeOfDay,
  type TimeWindow,
  type Trip,
  type TripEstimate,
} from "@/lib/api";
import { formatMoney, todayIso } from "@/lib/format";
import { PLACE_KINDS } from "@/lib/places";
import { useAccessToken } from "@/lib/useAccessToken";

const SERVICES: Record<PlaceKind, string[]> = {
  vet: ["Checkup", "Vaccinations", "Sick visit", "Dental cleaning", "Surgery"],
  groomer: ["Full groom", "Bath and brush", "Nail trim"],
  boarding: ["Boarding drop-off", "Boarding pick-up"],
};

const TIMES: { value: TimeOfDay; label: string }[] = [
  { value: "morning", label: "Morning (8–12)" },
  { value: "afternoon", label: "Afternoon (12–4)" },
  { value: "evening", label: "Evening (4–7)" },
];

type BookingMode = "client_booked" | "pawt_books";
type WaitMode = "wait" | "drop_and_return";

/** The earliest appointment a client can pick: now, in the browser's local time. */
function nowLocal(): string {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 16);
}

export default function RequestTripPage() {
  const router = useRouter();
  const token = useAccessToken();
  const [pets, setPets] = useState<Pet[] | null>(null);
  const [places, setPlaces] = useState<Place[] | null>(null);
  const [petId, setPetId] = useState("");
  const [placeId, setPlaceId] = useState("");
  const [service, setService] = useState("");
  const [booking, setBooking] = useState<BookingMode>("client_booked");
  const [appointment, setAppointment] = useState("");
  const [windows, setWindows] = useState<TimeWindow[]>([{ date: "", time_of_day: "morning" }]);
  const [waitMode, setWaitMode] = useState<WaitMode>("wait");
  const [notes, setNotes] = useState("");
  const [estimate, setEstimate] = useState<TripEstimate | null>(null);
  const [blocker, setBlocker] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    if (!token) return;
    Promise.all([apiFetch<Pet[]>("/pets", token), apiFetch<Place[]>("/places", token)])
      .then(([myPets, myPlaces]) => {
        setPets(myPets);
        setPlaces(myPlaces);
        if (myPets.length) setPetId(myPets[0].id);
        // Start on the preferred vet, the most common trip.
        const first = myPlaces.find((p) => p.kind === "vet" && p.preferred) ?? myPlaces[0];
        if (first) setPlaceId(first.id);
      })
      .catch((err) => setError(errorText(err, "Can't reach PAWT right now. Try again shortly.")));
  }, [token]);

  // Re-price whenever the destination changes.
  useEffect(() => {
    if (!token || !placeId) return;
    let stale = false;
    setEstimate(null);
    apiFetch<TripEstimate>("/trips/estimate", token, {
      method: "POST",
      body: JSON.stringify({ place_id: placeId, wait_mode: waitMode }),
    })
      .then((est) => {
        if (stale) return;
        setEstimate(est);
        setBlocker(null);
      })
      .catch((err) => {
        if (stale) return;
        // A missing plan or home address blocks the request; say what to fix.
        if (err instanceof ApiError && err.status === 422) setBlocker(err.message);
        else setError(errorText(err, "Couldn't work out the price. Try again."));
      });
    return () => {
      stale = true;
    };
  }, [token, placeId, waitMode]);

  const place = places?.find((p) => p.id === placeId);

  function setWindow(i: number, change: Partial<TimeWindow>) {
    setWindows(windows.map((w, j) => (j === i ? { ...w, ...change } : w)));
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSending(true);
    setError(null);
    try {
      await apiFetch<Trip>("/trips", token, {
        method: "POST",
        body: JSON.stringify({
          pet_id: petId,
          place_id: placeId,
          service_type: service.trim(),
          booking_mode: booking,
          appointment_at:
            booking === "client_booked" && appointment ? new Date(appointment).toISOString() : null,
          preferred_windows: booking === "pawt_books" ? windows.filter((w) => w.date !== "") : [],
          wait_mode: waitMode,
          notes: notes.trim() || null,
        }),
      });
      router.push("/account?tab=trips&requested=1");
    } catch (err) {
      setError(errorText(err, "Couldn't send the request. Try again."));
      setSending(false);
    }
  }

  const missingSetup =
    pets !== null && places !== null && (pets.length === 0 || places.length === 0);

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-8 px-4 py-12 sm:px-8">
        <BackLink href="/account?tab=trips">My trips</BackLink>
        <div className="flex flex-col gap-2">
          <h1 className="font-display text-4xl font-extrabold">Request a trip</h1>
          <p className="text-ink-soft">
            We pick your pet up at home, take them to their appointment and bring them back.
          </p>
        </div>

        {missingSetup && (
          <div className="flex flex-col gap-2 rounded-2xl bg-accent/20 px-6 py-5">
            {pets!.length === 0 && (
              <p>
                <Link href="/account" className="font-semibold underline underline-offset-4">
                  Add a pet
                </Link>{" "}
                first.
              </p>
            )}
            {places!.length === 0 && (
              <p>
                <Link href="/account/places" className="font-semibold underline underline-offset-4">
                  Add your vet, groomer or boarding place
                </Link>{" "}
                first, so we know where to go.
              </p>
            )}
          </div>
        )}

        {blocker && (
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-accent/20 px-6 py-5">
            <p>{blocker}.</p>
            <Link
              href={blocker.includes("plan") ? "/account?tab=payment" : "/account/details"}
              className="rounded-full bg-ink px-5 py-2.5 font-semibold text-ground hover:bg-teal"
            >
              {blocker.includes("plan") ? "Choose a plan" : "Add address"}
            </Link>
          </div>
        )}

        {pets && places && !missingSetup && (
          <form onSubmit={send} className="grid items-start gap-8 lg:grid-cols-[1fr_320px]">
            <div className="flex flex-col gap-8">
              <section className="grid gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:grid-cols-2 sm:p-8">
                <h2 className="font-display text-xl font-bold sm:col-span-2">Who and where</h2>
                <Field id="trip-pet" label="Pet">
                  <select
                    id="trip-pet"
                    value={petId}
                    onChange={(e) => setPetId(e.target.value)}
                    className={inputClass}
                  >
                    {pets.map((pet) => (
                      <option key={pet.id} value={pet.id}>
                        {pet.name}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field id="trip-place" label="Going to">
                  <select
                    id="trip-place"
                    value={placeId}
                    onChange={(e) => {
                      setPlaceId(e.target.value);
                      setService("");
                    }}
                    className={inputClass}
                  >
                    {PLACE_KINDS.map(({ kind, title }) => {
                      const ofKind = places.filter((p) => p.kind === kind);
                      if (!ofKind.length) return null;
                      return (
                        <optgroup key={kind} label={title}>
                          {ofKind.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.name}
                            </option>
                          ))}
                        </optgroup>
                      );
                    })}
                  </select>
                </Field>
                {place && (
                  <p className="text-sm text-ink-soft sm:col-span-2">
                    {place.address} ·{" "}
                    <Link
                      href="/account/places"
                      className="font-semibold text-teal underline underline-offset-4"
                    >
                      Add another place
                    </Link>
                  </p>
                )}
                <Field id="trip-service" label="What's the visit for?" className="sm:col-span-2">
                  <input
                    id="trip-service"
                    required
                    maxLength={80}
                    list="trip-services"
                    placeholder={place ? SERVICES[place.kind][0] : ""}
                    value={service}
                    onChange={(e) => setService(e.target.value)}
                    className={inputClass}
                  />
                  <datalist id="trip-services">
                    {(place ? SERVICES[place.kind] : []).map((s) => (
                      <option key={s} value={s} />
                    ))}
                  </datalist>
                </Field>
              </section>

              <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
                <h2 className="font-display text-xl font-bold">Appointment</h2>
                <Choice
                  name="booking"
                  value={booking}
                  onChange={(v) => setBooking(v as BookingMode)}
                  options={[
                    {
                      value: "client_booked",
                      label: "I already booked it",
                      hint: "Tell us when, and we'll plan the pickup around it.",
                    },
                    {
                      value: "pawt_books",
                      label: "PAWT books it for me",
                      hint: "Give us up to 3 times that suit you. We'll call and confirm.",
                    },
                  ]}
                />
                {booking === "client_booked" ? (
                  <Field id="trip-when" label="Appointment date and time" className="sm:max-w-xs">
                    <input
                      id="trip-when"
                      type="datetime-local"
                      required
                      min={nowLocal()}
                      value={appointment}
                      onChange={(e) => setAppointment(e.target.value)}
                      className={inputClass}
                    />
                  </Field>
                ) : (
                  <div className="flex flex-col gap-3">
                    <span className="text-sm font-semibold">Times that suit you, best first</span>
                    {windows.map((w, i) => (
                      <div key={i} className="flex flex-wrap items-end gap-3">
                        <Field id={`trip-day-${i}`} label={`Choice ${i + 1}`} className="w-44">
                          <input
                            id={`trip-day-${i}`}
                            type="date"
                            required={i === 0}
                            min={todayIso()}
                            value={w.date}
                            onChange={(e) => setWindow(i, { date: e.target.value })}
                            className={inputClass}
                          />
                        </Field>
                        <Field id={`trip-time-${i}`} label="Time" className="w-48">
                          <select
                            id={`trip-time-${i}`}
                            value={w.time_of_day}
                            onChange={(e) =>
                              setWindow(i, { time_of_day: e.target.value as TimeOfDay })
                            }
                            className={inputClass}
                          >
                            {TIMES.map((t) => (
                              <option key={t.value} value={t.value}>
                                {t.label}
                              </option>
                            ))}
                          </select>
                        </Field>
                        {i > 0 && (
                          <button
                            type="button"
                            onClick={() => setWindows(windows.filter((_, j) => j !== i))}
                            className="pb-3 text-sm font-semibold text-ink-soft underline underline-offset-4"
                            aria-label={`Remove choice ${i + 1}`}
                          >
                            Remove
                          </button>
                        )}
                      </div>
                    ))}
                    {windows.length < 3 && (
                      <button
                        type="button"
                        onClick={() =>
                          setWindows([...windows, { date: "", time_of_day: "morning" }])
                        }
                        className="w-fit font-semibold text-teal underline underline-offset-4"
                      >
                        Add another time
                      </button>
                    )}
                  </div>
                )}
              </section>

              <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
                <h2 className="font-display text-xl font-bold">During the appointment</h2>
                <Choice
                  name="wait"
                  value={waitMode}
                  onChange={(v) => setWaitMode(v as WaitMode)}
                  options={[
                    {
                      value: "wait",
                      label: "Wait with my pet",
                      hint: "Your handler stays and brings them home right after.",
                    },
                    {
                      value: "drop_and_return",
                      label: "Drop off and come back",
                      hint: "Good for grooming or longer visits. We return when they're ready.",
                    },
                  ]}
                />
                <Field id="trip-notes" label="Anything we should know?" optional>
                  <textarea
                    id="trip-notes"
                    rows={3}
                    maxLength={1000}
                    placeholder="Nervous in cars, gate code, where the leash is…"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    className={textareaClass}
                  />
                </Field>
              </section>
            </div>

            <aside className="flex flex-col gap-5 rounded-[28px] bg-ink p-6 text-ground lg:sticky lg:top-6">
              <h2 className="font-display text-xl font-bold">Estimate</h2>
              {blocker ? (
                <p className="text-on-ink-soft">
                  We&apos;ll show the price once that&apos;s set up.
                </p>
              ) : (
                <EstimateSummary estimate={estimate} waitMode={waitMode} kind={place?.kind} />
              )}
              <ErrorBanner message={error} />
              <button
                type="submit"
                disabled={sending || !estimate || !!blocker}
                className={primaryButton}
              >
                {sending ? "Sending…" : "Send request"}
              </button>
              <p className="text-sm text-on-ink-soft">
                Nothing is charged now. It goes on your monthly invoice after the trip.
              </p>
            </aside>
          </form>
        )}
      </main>
    </div>
  );
}

function EstimateSummary({
  estimate,
  waitMode,
  kind,
}: {
  estimate: TripEstimate | null;
  waitMode: WaitMode;
  kind: PlaceKind | undefined;
}) {
  if (!estimate) return <p className="text-on-ink-soft">Working out the price…</p>;
  const e = estimate;
  const provider = kind === "groomer" ? "Groomer" : kind === "boarding" ? "Boarding" : "Vet";
  return (
    <div className="flex flex-col gap-4">
      <dl className="flex flex-col gap-3">
        <Row label="Trip">
          {e.trip_included
            ? "Included"
            : e.trip_cents === null
              ? "We'll confirm"
              : formatMoney(e.trip_cents)}
        </Row>
        <p className="-mt-2 text-sm text-on-ink-soft">
          {e.trip_included && e.included_trips_per_month !== null
            ? `${e.plan_name}: trip ${e.trips_used_this_period + 1} of ${e.included_trips_per_month} this month.`
            : e.trip_included
              ? `${e.plan_name} includes every trip.`
              : e.route_miles !== null
                ? `${e.approximate ? "About " : ""}${e.route_miles} miles at ${formatMoney(e.per_mile_cents)} a mile, from our base to your home, the ${provider.toLowerCase()} and home again.`
                : "We couldn't find this place on the map near our area, so we'll confirm the price with you. Adding its full street address in My places helps."}
        </p>
        <Row label="Waiting">
          {waitMode === "drop_and_return"
            ? "None"
            : e.waiting_included
              ? "Included"
              : "By the time"}
        </Row>
        {waitMode === "wait" && !e.waiting_included && (
          <p className="-mt-2 text-sm text-on-ink-soft">
            {formatMoney(e.wait_first_block_cents)} for the first {e.wait_first_block_minutes} min,
            then {formatMoney(e.wait_extra_block_cents)} per {e.wait_extra_block_minutes} min.
          </p>
        )}
        <Row label={`${provider} bill`}>At cost</Row>
        <p className="-mt-2 text-sm text-on-ink-soft">We pay them and pass it on, no markup.</p>
      </dl>
      {e.outside_service_area && (
        <p className="rounded-xl bg-accent/20 px-4 py-3 text-sm text-ground">
          Your home looks outside our 25-mile area. Send the request and we&apos;ll let you know if
          we can make it.
        </p>
      )}
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <dt className="text-on-ink">{label}</dt>
      <dd className="text-lg font-bold">{children}</dd>
    </div>
  );
}

function Choice({
  name,
  value,
  onChange,
  options,
}: {
  name: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string; hint: string }[];
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {options.map((option) => (
        <label
          key={option.value}
          className="flex cursor-pointer gap-3 rounded-2xl bg-ground p-4 ring-1 ring-line has-[:checked]:ring-2 has-[:checked]:ring-teal"
        >
          <input
            type="radio"
            name={name}
            className="mt-1 size-4 accent-[var(--teal)]"
            checked={value === option.value}
            onChange={() => onChange(option.value)}
          />
          <span className="flex flex-col">
            <span className="font-semibold">{option.label}</span>
            <span className="text-sm text-ink-soft">{option.hint}</span>
          </span>
        </label>
      ))}
    </div>
  );
}
