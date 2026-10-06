"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import {
  ErrorBanner,
  Field,
  errorText,
  inputClass,
  primaryButton,
  secondaryButton,
} from "@/components/form";
import PetPhoto from "@/components/PetPhoto";
import SiteHeader from "@/components/SiteHeader";
import { apiFetch, type Pet, type Place, type Profile } from "@/lib/api";
import { formatPhone, petAge } from "@/lib/format";
import { PLACE_KINDS } from "@/lib/places";
import { supabase } from "@/lib/supabase";
import { useAccessToken } from "@/lib/useAccessToken";

export default function AccountPage() {
  const router = useRouter();
  const token = useAccessToken();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [pets, setPets] = useState<Pet[] | null>(null);
  const [places, setPlaces] = useState<Place[] | null>(null);
  const [addingPet, setAddingPet] = useState(false);
  const [newPet, setNewPet] = useState({ name: "", species: "Dog", breed: "" });
  const [addError, setAddError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async (t: string) => {
    try {
      const [me, myPets, myPlaces] = await Promise.all([
        apiFetch<Profile>("/me", t),
        apiFetch<Pet[]>("/pets", t),
        apiFetch<Place[]>("/places", t),
      ]);
      setProfile(me);
      setPets(myPets);
      setPlaces(myPlaces);
      setError(null);
    } catch (err) {
      setError(errorText(err, "Can't reach PAWT right now. Try again shortly."));
    }
  }, []);

  useEffect(() => {
    if (token) load(token);
  }, [token, load]);

  // Add a pet with just a name and type, then fill in the rest on its profile page.
  async function addPet(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSaving(true);
    setAddError(null);
    try {
      const pet = await apiFetch<Pet>("/pets", token, {
        method: "POST",
        body: JSON.stringify({
          name: newPet.name.trim(),
          species: newPet.species,
          breed: newPet.breed.trim() || null,
        }),
      });
      router.push(`/account/pets/${pet.id}`);
    } catch (err) {
      setAddError(errorText(err, "Couldn't add the pet. Try again."));
      setSaving(false);
    }
  }

  function cancelAddPet() {
    setAddingPet(false);
    setAddError(null);
    setNewPet({ name: "", species: "Dog", breed: "" });
  }

  const missing = profile
    ? [!profile.phone && "a mobile number", !profile.address && "your home address"].filter(Boolean)
    : [];

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-10 px-4 py-12 sm:px-8">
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

        <ErrorBanner message={error} />

        {missing.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-accent/20 px-6 py-5">
            <p className="text-ink">
              Add {missing.join(" and ")} so we can pick up your pet and text you updates.
            </p>
            <Link
              href="/account/details"
              className="rounded-full bg-ink px-5 py-2.5 font-semibold text-ground hover:bg-teal"
            >
              Add details
            </Link>
          </div>
        )}

        {profile && (
          <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
            <div className="flex items-center justify-between gap-4">
              <h2 className="font-display text-2xl font-bold">My details</h2>
              <Link
                href="/account/details"
                className="font-semibold text-teal underline underline-offset-4"
              >
                Edit
              </Link>
            </div>
            <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
              <Detail label="Mobile">
                {[formatPhone(profile.phone), formatPhone(profile.phone_alt)]
                  .filter(Boolean)
                  .join(" · ") || "Not added"}
              </Detail>
              <Detail label="Email">
                {[profile.email, profile.email_alt].filter(Boolean).join(" · ")}
              </Detail>
              <Detail label="Home address" className="sm:col-span-2">
                {profile.address
                  ? [
                      profile.address.line1,
                      profile.address.line2,
                      `${profile.address.city}, ${profile.address.state} ${profile.address.zip}`,
                    ]
                      .filter(Boolean)
                      .join(", ")
                  : "Not added"}
              </Detail>
            </dl>
          </section>
        )}

        <section className="flex flex-col gap-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-display text-2xl font-bold">My pets</h2>
            {!addingPet && (
              <button
                type="button"
                onClick={() => setAddingPet(true)}
                className="font-semibold text-teal underline underline-offset-4"
              >
                Add pet
              </button>
            )}
          </div>
          {pets === null ? null : pets.length === 0 ? (
            !addingPet && (
              <p className="rounded-2xl border border-dashed border-line bg-surface px-6 py-8 text-center text-ink-soft">
                No pets yet. Use Add pet to add your first one.
              </p>
            )
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2">
              {pets.map((pet) => (
                <li key={pet.id}>
                  <Link
                    href={`/account/pets/${pet.id}`}
                    className="flex items-center gap-4 rounded-2xl bg-surface p-5 ring-1 ring-line hover:ring-teal"
                  >
                    <PetPhoto
                      photoUrl={pet.photo_url}
                      token={token}
                      name={pet.name}
                      className="size-14 rounded-xl"
                    />
                    <span className="flex min-w-0 flex-1 flex-col gap-1">
                      <span className="text-lg font-bold">{pet.name}</span>
                      <span className="text-sm text-ink-soft">
                        {[pet.species, pet.breed, petAge(pet.birth_date)]
                          .filter(Boolean)
                          .join(" · ")}
                      </span>
                    </span>
                    <span aria-hidden="true" className="text-xl text-muted">
                      ›
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}

          {addingPet && (
            <form
              onSubmit={addPet}
              className="grid gap-4 rounded-2xl bg-surface p-5 ring-1 ring-teal sm:grid-cols-2 sm:p-6"
            >
              <h3 className="font-display text-xl font-bold sm:col-span-2">Add a pet</h3>
              <Field id="new-pet-name" label="Pet's name">
                <input
                  id="new-pet-name"
                  required
                  autoFocus
                  maxLength={80}
                  value={newPet.name}
                  onChange={(e) => setNewPet({ ...newPet, name: e.target.value })}
                  className={inputClass}
                />
              </Field>
              <Field id="new-pet-species" label="Type">
                <select
                  id="new-pet-species"
                  value={newPet.species}
                  onChange={(e) => setNewPet({ ...newPet, species: e.target.value })}
                  className={inputClass}
                >
                  <option>Dog</option>
                  <option>Cat</option>
                  <option>Other</option>
                </select>
              </Field>
              <Field id="new-pet-breed" label="Breed" optional className="sm:col-span-2">
                <input
                  id="new-pet-breed"
                  maxLength={80}
                  value={newPet.breed}
                  onChange={(e) => setNewPet({ ...newPet, breed: e.target.value })}
                  className={inputClass}
                />
              </Field>
              <p className="text-sm text-ink-soft sm:col-span-2">
                Next you can add a photo, birthday and vaccination records.
              </p>
              <div className="sm:col-span-2">
                <ErrorBanner message={addError} />
              </div>
              <div className="flex flex-wrap items-center gap-4 sm:col-span-2">
                <button type="submit" disabled={saving || !token} className={primaryButton}>
                  {saving ? "Adding…" : "Save pet"}
                </button>
                <button type="button" onClick={cancelAddPet} className={secondaryButton}>
                  Cancel
                </button>
              </div>
            </form>
          )}
        </section>

        {places && (
          <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
            <div className="flex items-center justify-between gap-4">
              <h2 className="font-display text-2xl font-bold">My places</h2>
              <Link
                href="/account/places"
                className="font-semibold text-teal underline underline-offset-4"
              >
                {places.length ? "Manage" : "Add places"}
              </Link>
            </div>
            <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-3">
              {PLACE_KINDS.map(({ kind, title }) => {
                const preferred = places.find((p) => p.kind === kind && p.preferred);
                return (
                  <Detail key={kind} label={`Preferred ${title.toLowerCase()}`}>
                    {preferred ? (
                      <>
                        <span className="font-semibold">{preferred.name}</span>
                        {preferred.contact_name && (
                          <span className="block text-sm text-ink-soft">
                            {preferred.contact_name}
                          </span>
                        )}
                        {preferred.phone && (
                          <span className="block text-sm text-ink-soft">
                            {formatPhone(preferred.phone)}
                          </span>
                        )}
                      </>
                    ) : (
                      <span className="text-ink-soft">Not added</span>
                    )}
                  </Detail>
                );
              })}
            </dl>
          </section>
        )}
      </main>
    </div>
  );
}

function Detail({
  label,
  className = "",
  children,
}: {
  label: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={`flex flex-col gap-1 ${className}`}>
      <dt className="text-sm font-semibold text-muted">{label}</dt>
      <dd className="break-words">{children}</dd>
    </div>
  );
}
