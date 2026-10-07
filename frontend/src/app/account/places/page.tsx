"use client";

import { useCallback, useEffect, useState } from "react";

import {
  BackLink,
  ErrorBanner,
  Field,
  errorText,
  inputClass,
  primaryButton,
  secondaryButton,
} from "@/components/form";
import AddressSuggest from "@/components/AddressSuggest";
import MapCheck from "@/components/MapCheck";
import SiteHeader from "@/components/SiteHeader";
import { apiFetch, type Place, type PlaceInput, type PlaceKind } from "@/lib/api";
import { formatPhone } from "@/lib/format";
import { PLACE_KINDS } from "@/lib/places";
import { useAccessToken } from "@/lib/useAccessToken";

// What the form is open for: adding a place of a kind, or editing one place.
type Editing = { kind: PlaceKind; id: string | null };

export default function PlacesPage() {
  const token = useAccessToken();
  const [places, setPlaces] = useState<Place[] | null>(null);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (t: string) => {
    try {
      setPlaces(await apiFetch<Place[]>("/places", t));
    } catch (err) {
      setLoadError(errorText(err, "Can't reach PAWT right now. Try again shortly."));
    }
  }, []);

  useEffect(() => {
    if (token) load(token);
  }, [token, load]);

  async function makePreferred(place: Place) {
    if (!token) return;
    setError(null);
    try {
      await apiFetch<Place>(`/places/${place.id}`, token, {
        method: "PATCH",
        body: JSON.stringify({ preferred: true }),
      });
      await load(token);
    } catch (err) {
      setError(errorText(err, "Couldn't update the place. Try again."));
    }
  }

  async function remove(place: Place) {
    if (!token) return;
    if (!window.confirm(`Remove ${place.name} from your places?`)) return;
    setError(null);
    try {
      await apiFetch<void>(`/places/${place.id}`, token, { method: "DELETE" });
      await load(token);
    } catch (err) {
      setError(errorText(err, "Couldn't remove the place. Try again."));
    }
  }

  async function saved() {
    setEditing(null);
    if (token) await load(token);
  }

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-4 py-12 sm:px-8">
        <BackLink href="/account">My account</BackLink>
        <div className="flex flex-col gap-2">
          <h1 className="font-display text-4xl font-extrabold">My places</h1>
          <p className="text-ink-soft">
            Your vet, groomer and boarding place. We use your preferred one when you request a trip,
            and you can pick another any time.
          </p>
        </div>
        <ErrorBanner message={loadError} />
        <ErrorBanner message={error} />

        {places &&
          PLACE_KINDS.map(({ kind, title, noun, placeholder }) => {
            const ofKind = places.filter((p) => p.kind === kind);
            const adding = editing?.kind === kind && editing.id === null;
            return (
              <section
                key={kind}
                aria-labelledby={`${kind}-heading`}
                className="flex flex-col gap-4 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 id={`${kind}-heading`} className="font-display text-2xl font-bold">
                    {title}
                  </h2>
                  {!adding && (
                    <button
                      type="button"
                      onClick={() => setEditing({ kind, id: null })}
                      className="font-semibold text-teal underline underline-offset-4"
                    >
                      Add {ofKind.length ? "another" : "a"} {noun}
                    </button>
                  )}
                </div>

                {ofKind.length === 0 && !adding && (
                  <p className="text-ink-soft">No {noun} saved yet.</p>
                )}

                <ul className="flex flex-col gap-3">
                  {ofKind.map((place) =>
                    editing?.id === place.id ? (
                      <li key={place.id}>
                        <PlaceForm
                          token={token}
                          kind={kind}
                          place={place}
                          placeholder={placeholder}
                          onSaved={saved}
                          onCancel={() => setEditing(null)}
                        />
                      </li>
                    ) : (
                      <li
                        key={place.id}
                        className="flex flex-col gap-3 rounded-2xl bg-ground p-5 ring-1 ring-line sm:flex-row sm:items-start sm:justify-between"
                      >
                        <div className="flex min-w-0 flex-col gap-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-lg font-bold">{place.name}</span>
                            {place.preferred && (
                              <span className="rounded-full bg-teal-tint px-2.5 py-0.5 text-xs font-bold text-teal">
                                Preferred
                              </span>
                            )}
                          </div>
                          {place.contact_name && (
                            <span className="text-ink-soft">
                              {kind === "groomer" ? "Groomer" : "Contact"}: {place.contact_name}
                            </span>
                          )}
                          <span className="break-words text-ink-soft">{place.address}</span>
                          <MapCheck status={place.map_status} found={place.found_address} place />
                          {place.phone && (
                            <a
                              href={`tel:${place.phone}`}
                              className="w-fit font-semibold text-teal underline-offset-4 hover:underline"
                            >
                              {formatPhone(place.phone)}
                            </a>
                          )}
                        </div>
                        <div className="flex shrink-0 flex-wrap gap-x-4 gap-y-2 text-sm font-semibold">
                          {!place.preferred && (
                            <button
                              type="button"
                              onClick={() => makePreferred(place)}
                              className="text-teal underline underline-offset-4"
                            >
                              Make preferred
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => setEditing({ kind, id: place.id })}
                            className="text-ink underline underline-offset-4"
                            aria-label={`Edit ${place.name}`}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => remove(place)}
                            className="text-ink-soft underline underline-offset-4"
                            aria-label={`Remove ${place.name}`}
                          >
                            Remove
                          </button>
                        </div>
                      </li>
                    ),
                  )}
                </ul>

                {adding && (
                  <PlaceForm
                    token={token}
                    kind={kind}
                    place={null}
                    placeholder={placeholder}
                    onSaved={saved}
                    onCancel={() => setEditing(null)}
                  />
                )}
              </section>
            );
          })}
      </main>
    </div>
  );
}

function PlaceForm({
  token,
  kind,
  place,
  placeholder,
  onSaved,
  onCancel,
}: {
  token: string | null;
  kind: PlaceKind;
  place: Place | null;
  placeholder: string;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState({
    name: place?.name ?? "",
    contact_name: place?.contact_name ?? "",
    address: place?.address ?? "",
    phone: formatPhone(place?.phone ?? null),
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const prefix = `${kind}-${place?.id ?? "new"}`;

  function set(field: keyof typeof form) {
    return (e: React.ChangeEvent<HTMLInputElement>) =>
      setForm({ ...form, [field]: e.target.value });
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSaving(true);
    setError(null);
    const body: Partial<PlaceInput> = {
      kind,
      name: form.name.trim(),
      contact_name: form.contact_name.trim() || null,
      address: form.address.trim(),
      phone: form.phone,
    };
    try {
      await apiFetch<Place>(place ? `/places/${place.id}` : "/places", token, {
        method: place ? "PATCH" : "POST",
        body: JSON.stringify(body),
      });
      onSaved();
    } catch (err) {
      setError(errorText(err, "Couldn't save the place. Try again."));
      setSaving(false);
    }
  }

  return (
    <form
      onSubmit={save}
      className="grid gap-4 rounded-2xl bg-ground p-5 ring-1 ring-teal sm:grid-cols-2"
    >
      <Field
        id={`${prefix}-name`}
        label={kind === "groomer" ? "Salon or store name" : "Name"}
        className={kind === "groomer" ? "" : "sm:col-span-2"}
      >
        <input
          id={`${prefix}-name`}
          required
          maxLength={160}
          placeholder={placeholder}
          value={form.name}
          onChange={set("name")}
          className={inputClass}
        />
      </Field>
      {kind === "groomer" && (
        <Field id={`${prefix}-contact`} label="Groomer's name" optional>
          <input
            id={`${prefix}-contact`}
            maxLength={120}
            value={form.contact_name}
            onChange={set("contact_name")}
            className={inputClass}
          />
        </Field>
      )}
      <Field id={`${prefix}-address`} label="Address" className="sm:col-span-2">
        <AddressSuggest
          id={`${prefix}-address`}
          kind="place"
          token={token}
          required
          maxLength={255}
          autoComplete="off"
          placeholder="Type the name or street address"
          value={form.address}
          onChange={(address) => setForm({ ...form, address })}
          onPick={(s) =>
            setForm({
              ...form,
              address: s.address,
              name: form.name.trim() ? form.name : (s.name ?? ""),
            })
          }
          className={inputClass}
        />
      </Field>
      <Field id={`${prefix}-phone`} label="Phone" optional>
        <input
          id={`${prefix}-phone`}
          type="tel"
          placeholder="(513) 555-0100"
          value={form.phone}
          onChange={set("phone")}
          className={inputClass}
        />
      </Field>
      <div className="sm:col-span-2">
        <ErrorBanner message={error} />
      </div>
      <div className="flex flex-wrap items-center gap-4 sm:col-span-2">
        <button type="submit" disabled={saving || !token} className={primaryButton}>
          {saving ? "Saving…" : place ? "Save changes" : "Save place"}
        </button>
        <button type="button" onClick={onCancel} className={secondaryButton}>
          Cancel
        </button>
      </div>
    </form>
  );
}
