"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { PawIcon } from "@/components/icons";
import SiteHeader from "@/components/SiteHeader";
import { ApiError, apiFetch, type Pet, type PetInput, type Profile } from "@/lib/api";
import { supabase } from "@/lib/supabase";

const EMPTY_PET = { name: "", species: "Dog", breed: "", weight_lbs: "", medical_notes: "" };
const inputClass =
  "h-12 rounded-xl border border-line bg-ground px-4 text-base focus:border-teal focus:outline-none";

export default function AccountPage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [pets, setPets] = useState<Pet[]>([]);
  const [form, setForm] = useState(EMPTY_PET);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Keep the access token fresh; send anyone signed out to the login page.
  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      if (!data.session) router.replace("/login");
      else setToken(data.session.access_token);
    });
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!session) router.replace("/login");
      else setToken(session.access_token);
    });
    return () => data.subscription.unsubscribe();
  }, [router]);

  const load = useCallback(async (t: string) => {
    try {
      const [me, myPets] = await Promise.all([
        apiFetch<Profile>("/me", t),
        apiFetch<Pet[]>("/pets", t),
      ]);
      setProfile(me);
      setPets(myPets);
      setError(null);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Can't reach PAWT right now. Try again shortly.",
      );
    }
  }, []);

  useEffect(() => {
    if (token) load(token);
  }, [token, load]);

  async function addPet(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSaving(true);
    const body: Partial<PetInput> = {
      name: form.name.trim(),
      species: form.species,
      breed: form.breed.trim() || null,
      weight_lbs: form.weight_lbs ? Number(form.weight_lbs) : null,
      medical_notes: form.medical_notes.trim() || null,
    };
    try {
      const pet = await apiFetch<Pet>("/pets", token, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setPets((p) => [...p, pet]);
      setForm(EMPTY_PET);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save the pet. Try again.");
    } finally {
      setSaving(false);
    }
  }

  async function removePet(pet: Pet) {
    if (!token) return;
    try {
      await apiFetch<void>(`/pets/${pet.id}`, token, { method: "DELETE" });
      setPets((p) => p.filter((x) => x.id !== pet.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't remove the pet. Try again.");
    }
  }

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
            {profile?.email && <p className="text-ink-soft">{profile.email}</p>}
          </div>
          <button
            type="button"
            onClick={() => supabase.auth.signOut()}
            className="rounded-full border-[1.5px] border-ink px-5 py-2.5 font-semibold hover:bg-surface"
          >
            Log out
          </button>
        </div>

        {error && (
          <p role="alert" className="rounded-xl bg-[#fbe9e4] px-4 py-3 text-[#8a2d17]">
            {error}
          </p>
        )}

        <section className="flex flex-col gap-5">
          <h2 className="font-display text-2xl font-bold">My pets</h2>
          {pets.length === 0 ? (
            <p className="rounded-2xl border border-dashed border-line bg-surface px-6 py-8 text-center text-ink-soft">
              No pets yet. Add your first one below.
            </p>
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2">
              {pets.map((pet) => (
                <li
                  key={pet.id}
                  className="flex items-start gap-4 rounded-2xl bg-surface p-5 ring-1 ring-line"
                >
                  <span className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-teal-tint text-teal">
                    <PawIcon className="size-6" />
                  </span>
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <span className="text-lg font-bold">{pet.name}</span>
                    <span className="text-sm text-ink-soft">
                      {[pet.species, pet.breed, pet.weight_lbs ? `${pet.weight_lbs} lb` : null]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                    {pet.medical_notes && (
                      <span className="text-sm break-words text-muted">{pet.medical_notes}</span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => removePet(pet)}
                    className="text-sm font-semibold text-muted underline underline-offset-4 hover:text-ink"
                    aria-label={`Remove ${pet.name}`}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
          <h2 className="font-display text-2xl font-bold">Add a pet</h2>
          <form onSubmit={addPet} className="grid gap-5 sm:grid-cols-2">
            <div className="flex flex-col gap-2">
              <label htmlFor="pet-name" className="text-sm font-semibold">
                Name
              </label>
              <input
                id="pet-name"
                required
                maxLength={80}
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className={inputClass}
              />
            </div>
            <div className="flex flex-col gap-2">
              <label htmlFor="pet-species" className="text-sm font-semibold">
                Type
              </label>
              <select
                id="pet-species"
                value={form.species}
                onChange={(e) => setForm({ ...form, species: e.target.value })}
                className={inputClass}
              >
                <option>Dog</option>
                <option>Cat</option>
                <option>Other</option>
              </select>
            </div>
            <div className="flex flex-col gap-2">
              <label htmlFor="pet-breed" className="text-sm font-semibold">
                Breed <span className="font-normal text-muted">(optional)</span>
              </label>
              <input
                id="pet-breed"
                maxLength={80}
                value={form.breed}
                onChange={(e) => setForm({ ...form, breed: e.target.value })}
                className={inputClass}
              />
            </div>
            <div className="flex flex-col gap-2">
              <label htmlFor="pet-weight" className="text-sm font-semibold">
                Weight in lb <span className="font-normal text-muted">(optional)</span>
              </label>
              <input
                id="pet-weight"
                type="number"
                min={0.1}
                max={399}
                step={0.1}
                value={form.weight_lbs}
                onChange={(e) => setForm({ ...form, weight_lbs: e.target.value })}
                className={inputClass}
              />
            </div>
            <div className="flex flex-col gap-2 sm:col-span-2">
              <label htmlFor="pet-notes" className="text-sm font-semibold">
                Medical or handling notes <span className="font-normal text-muted">(optional)</span>
              </label>
              <textarea
                id="pet-notes"
                rows={3}
                maxLength={2000}
                value={form.medical_notes}
                onChange={(e) => setForm({ ...form, medical_notes: e.target.value })}
                className="rounded-xl border border-line bg-ground px-4 py-3 text-base focus:border-teal focus:outline-none"
              />
            </div>
            <div className="sm:col-span-2">
              <button
                type="submit"
                disabled={saving || !token}
                className="rounded-full bg-accent px-7 py-3.5 text-lg font-bold text-ink hover:brightness-95 disabled:opacity-60"
              >
                {saving ? "Saving…" : "Add pet"}
              </button>
            </div>
          </form>
        </section>
      </main>
    </div>
  );
}
