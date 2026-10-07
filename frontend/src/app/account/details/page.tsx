"use client";

import { useEffect, useState } from "react";

import {
  BackLink,
  ErrorBanner,
  Field,
  SavedNote,
  errorText,
  inputClass,
  primaryButton,
} from "@/components/form";
import AddressSuggest from "@/components/AddressSuggest";
import MapCheck from "@/components/MapCheck";
import SiteHeader from "@/components/SiteHeader";
import { apiFetch, type Address, type Profile } from "@/lib/api";
import { formatPhone } from "@/lib/format";
import { useAccessToken } from "@/lib/useAccessToken";

const EMPTY = {
  full_name: "",
  phone: "",
  phone_alt: "",
  email_alt: "",
  line1: "",
  line2: "",
  city: "",
  state: "OH",
  zip: "",
};

export default function DetailsPage() {
  const token = useAccessToken();
  const [loginEmail, setLoginEmail] = useState("");
  const [form, setForm] = useState(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [address, setAddress] = useState<Address | null>(null);

  function fill(p: Profile) {
    setLoginEmail(p.email ?? "");
    setAddress(p.address);
    setForm({
      full_name: p.full_name,
      phone: formatPhone(p.phone),
      phone_alt: formatPhone(p.phone_alt),
      email_alt: p.email_alt ?? "",
      line1: p.address?.line1 ?? "",
      line2: p.address?.line2 ?? "",
      city: p.address?.city ?? "",
      state: p.address?.state ?? "OH",
      zip: p.address?.zip ?? "",
    });
  }

  useEffect(() => {
    if (!token) return;
    apiFetch<Profile>("/me", token)
      .then((p) => {
        fill(p);
        setLoaded(true);
      })
      .catch((err) =>
        setLoadError(errorText(err, "Can't reach PAWT right now. Try again shortly.")),
      );
  }, [token]);

  function set(field: keyof typeof EMPTY) {
    return (e: React.ChangeEvent<HTMLInputElement>) => {
      setForm({ ...form, [field]: e.target.value });
      setSaved(false);
    };
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSaving(true);
    setError(null);
    try {
      await apiFetch<Profile>("/me", token, {
        method: "PATCH",
        body: JSON.stringify({
          full_name: form.full_name.trim(),
          phone: form.phone,
          phone_alt: form.phone_alt,
          email_alt: form.email_alt,
        }),
      });
      const updated = await apiFetch<Profile>("/me/address", token, {
        method: "PUT",
        body: JSON.stringify({
          line1: form.line1.trim(),
          line2: form.line2.trim() || null,
          city: form.city.trim(),
          state: form.state.trim(),
          zip: form.zip.trim(),
        }),
      });
      fill(updated);
      setSaved(true);
    } catch (err) {
      setError(errorText(err, "Couldn't save your details. Try again."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-4 py-12 sm:px-8">
        <BackLink href="/account">My account</BackLink>
        <h1 className="font-display text-4xl font-extrabold">My details</h1>
        <ErrorBanner message={loadError} />

        <form onSubmit={save} className="flex flex-col gap-8">
          <section className="grid gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:grid-cols-2 sm:p-8">
            <h2 className="font-display text-xl font-bold sm:col-span-2">Contact</h2>
            <Field id="full-name" label="Name" className="sm:col-span-2">
              <input
                id="full-name"
                required
                maxLength={120}
                autoComplete="name"
                value={form.full_name}
                onChange={set("full_name")}
                className={inputClass}
              />
            </Field>
            <Field id="phone" label="Mobile 1" hint="We text trip updates to this number.">
              <input
                id="phone"
                type="tel"
                required
                autoComplete="tel"
                placeholder="(513) 555-0142"
                value={form.phone}
                onChange={set("phone")}
                className={inputClass}
              />
            </Field>
            <Field id="phone-alt" label="Mobile 2" optional>
              <input
                id="phone-alt"
                type="tel"
                value={form.phone_alt}
                onChange={set("phone_alt")}
                className={inputClass}
              />
            </Field>
            <Field id="email" label="Email 1" hint="This is your login email.">
              <input id="email" type="email" disabled value={loginEmail} className={inputClass} />
            </Field>
            <Field id="email-alt" label="Email 2" optional>
              <input
                id="email-alt"
                type="email"
                maxLength={255}
                value={form.email_alt}
                onChange={set("email_alt")}
                className={inputClass}
              />
            </Field>
          </section>

          <section className="grid gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:grid-cols-6 sm:p-8">
            <div className="flex flex-col gap-1 sm:col-span-6">
              <h2 className="font-display text-xl font-bold">Home address</h2>
              <p className="text-ink-soft">Where we pick up and drop off your pet.</p>
            </div>
            <Field id="line1" label="Street address" className="sm:col-span-4">
              <AddressSuggest
                id="line1"
                kind="home"
                token={token}
                required
                maxLength={255}
                autoComplete="off"
                placeholder="Start typing your address"
                value={form.line1}
                onChange={(line1) => {
                  setForm({ ...form, line1 });
                  setSaved(false);
                }}
                onPick={(s) => {
                  setForm({ ...form, line1: s.line1, city: s.city, state: s.state, zip: s.zip });
                  setSaved(false);
                }}
                className={inputClass}
              />
            </Field>
            <Field id="line2" label="Apt or unit" optional className="sm:col-span-2">
              <input
                id="line2"
                maxLength={255}
                autoComplete="address-line2"
                value={form.line2}
                onChange={set("line2")}
                className={inputClass}
              />
            </Field>
            <Field id="city" label="City" className="sm:col-span-3">
              <input
                id="city"
                required
                maxLength={80}
                autoComplete="address-level2"
                value={form.city}
                onChange={set("city")}
                className={inputClass}
              />
            </Field>
            <Field id="state" label="State" className="sm:col-span-1">
              <input
                id="state"
                required
                maxLength={2}
                pattern="[A-Za-z]{2}"
                title="Two-letter state, like OH"
                autoComplete="address-level1"
                value={form.state}
                onChange={set("state")}
                className={`${inputClass} uppercase`}
              />
            </Field>
            <Field id="zip" label="ZIP code" className="sm:col-span-2">
              <input
                id="zip"
                required
                inputMode="numeric"
                pattern="\d{5}(-\d{4})?"
                title="5-digit ZIP code"
                autoComplete="postal-code"
                value={form.zip}
                onChange={set("zip")}
                className={inputClass}
              />
            </Field>
            {address && (
              <div className="sm:col-span-6">
                <MapCheck
                  status={address.map_status}
                  found={address.found_address}
                  outsideArea={address.in_service_area === false}
                />
              </div>
            )}
          </section>

          <ErrorBanner message={error} />
          <div className="flex items-center gap-5">
            <button type="submit" disabled={saving || !loaded} className={primaryButton}>
              {saving ? "Saving…" : "Save details"}
            </button>
            <SavedNote show={saved} />
          </div>
        </form>
      </main>
    </div>
  );
}
