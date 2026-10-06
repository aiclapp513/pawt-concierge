"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  BackLink,
  ErrorBanner,
  Field,
  SavedNote,
  errorText,
  inputClass,
  primaryButton,
  secondaryButton,
  textareaClass,
} from "@/components/form";
import PetPhoto from "@/components/PetPhoto";
import SiteHeader from "@/components/SiteHeader";
import {
  apiFetch,
  apiUpload,
  type Pet,
  type PetSex,
  type Vaccination,
  type VaccineStatus,
} from "@/lib/api";
import { formatDate, petAge, todayIso } from "@/lib/format";
import { useAccessToken } from "@/lib/useAccessToken";

const VACCINES: Record<string, string[]> = {
  Dog: [
    "Rabies",
    "DHPP (Distemper/Parvo)",
    "Bordetella",
    "Leptospirosis",
    "Canine Influenza",
    "Lyme",
  ],
  Cat: ["Rabies", "FVRCP", "FeLV (Feline Leukemia)"],
};

const STATUS: Record<VaccineStatus, { label: string; className: string }> = {
  current: { label: "Current", className: "bg-teal-tint text-teal" },
  expiring_soon: { label: "Expires soon", className: "bg-accent/25 text-ink" },
  expired: { label: "Expired", className: "bg-[#fbe9e4] text-[#8a2d17]" },
  no_expiry: {
    label: "No expiry date",
    className: "bg-ground text-muted ring-1 ring-line",
  },
};

type ProfileForm = {
  name: string;
  species: string;
  sex: "" | PetSex;
  breed: string;
  spayed_neutered: "" | "yes" | "no";
  birth_date: string;
  weight_lbs: string;
  medical_notes: string;
};

const EMPTY_VACCINE = { vaccine: "", given_on: "", expires_on: "", clinic: "" };

function toForm(p: Pet): ProfileForm {
  return {
    name: p.name,
    species: p.species,
    sex: p.sex ?? "",
    breed: p.breed ?? "",
    spayed_neutered: p.spayed_neutered === null ? "" : p.spayed_neutered ? "yes" : "no",
    birth_date: p.birth_date ?? "",
    weight_lbs: p.weight_lbs ? String(p.weight_lbs) : "",
    medical_notes: p.medical_notes ?? "",
  };
}

export default function PetProfilePage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const token = useAccessToken();
  const [pet, setPet] = useState<Pet | null>(null);
  const [form, setForm] = useState<ProfileForm | null>(null);
  const [vaccinations, setVaccinations] = useState<Vaccination[]>([]);
  const [vaccine, setVaccine] = useState(EMPTY_VACCINE);
  const [error, setError] = useState<string | null>(null);
  const [vaccineError, setVaccineError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [addingVaccine, setAddingVaccine] = useState(false);
  const [photoBusy, setPhotoBusy] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const load = useCallback(
    async (t: string) => {
      try {
        const [p, v] = await Promise.all([
          apiFetch<Pet>(`/pets/${id}`, t),
          apiFetch<Vaccination[]>(`/pets/${id}/vaccinations`, t),
        ]);
        setPet(p);
        setForm(toForm(p));
        setVaccinations(v);
      } catch (err) {
        setError(errorText(err, "Can't reach PAWT right now. Try again shortly."));
      }
    },
    [id],
  );

  useEffect(() => {
    if (token) load(token);
  }, [token, load]);

  function set<K extends keyof ProfileForm>(field: K) {
    return (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
      setForm((f) => (f ? { ...f, [field]: e.target.value } : f));
      setSaved(false);
    };
  }

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !form) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await apiFetch<Pet>(`/pets/${id}`, token, {
        method: "PATCH",
        body: JSON.stringify({
          name: form.name.trim(),
          species: form.species,
          sex: form.sex || null,
          breed: form.breed.trim() || null,
          spayed_neutered: form.spayed_neutered === "" ? null : form.spayed_neutered === "yes",
          birth_date: form.birth_date || null,
          weight_lbs: form.weight_lbs ? Number(form.weight_lbs) : null,
          medical_notes: form.medical_notes.trim() || null,
        }),
      });
      setPet(updated);
      setForm(toForm(updated));
      setSaved(true);
    } catch (err) {
      setError(errorText(err, "Couldn't save the profile. Try again."));
    } finally {
      setSaving(false);
    }
  }

  async function uploadPhoto(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; // Let the same file be picked again later.
    if (!token || !file) return;
    setPhotoBusy(true);
    setError(null);
    try {
      const updated = await apiUpload<Pet>(`/pets/${id}/photo`, token, file);
      setPet(updated);
    } catch (err) {
      setError(errorText(err, "Couldn't upload the photo. Try again."));
    } finally {
      setPhotoBusy(false);
    }
  }

  async function removePhoto() {
    if (!token) return;
    setPhotoBusy(true);
    try {
      setPet(await apiFetch<Pet>(`/pets/${id}/photo`, token, { method: "DELETE" }));
    } catch (err) {
      setError(errorText(err, "Couldn't remove the photo. Try again."));
    } finally {
      setPhotoBusy(false);
    }
  }

  async function removePet() {
    if (!token || !pet) return;
    if (!window.confirm(`Remove ${pet.name} and all of ${pet.name}'s records?`)) return;
    try {
      await apiFetch<void>(`/pets/${id}`, token, { method: "DELETE" });
      router.push("/account");
    } catch (err) {
      setError(errorText(err, "Couldn't remove the pet. Try again."));
    }
  }

  async function addVaccine(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setAddingVaccine(true);
    setVaccineError(null);
    try {
      const record = await apiFetch<Vaccination>(`/pets/${id}/vaccinations`, token, {
        method: "POST",
        body: JSON.stringify({
          vaccine: vaccine.vaccine.trim(),
          given_on: vaccine.given_on || null,
          expires_on: vaccine.expires_on || null,
          clinic: vaccine.clinic.trim() || null,
        }),
      });
      setVaccinations((v) => [...v, record]);
      setVaccine(EMPTY_VACCINE);
    } catch (err) {
      setVaccineError(errorText(err, "Couldn't add the vaccination. Try again."));
    } finally {
      setAddingVaccine(false);
    }
  }

  async function removeVaccine(record: Vaccination) {
    if (!token) return;
    try {
      await apiFetch<void>(`/pets/${id}/vaccinations/${record.id}`, token, {
        method: "DELETE",
      });
      setVaccinations((v) => v.filter((x) => x.id !== record.id));
    } catch (err) {
      setVaccineError(errorText(err, "Couldn't remove the vaccination. Try again."));
    }
  }

  const age = form ? petAge(form.birth_date || null) : null;
  const today = todayIso();

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-4 py-12 sm:px-8">
        <BackLink href="/account">My account</BackLink>
        <div className="flex flex-wrap items-center gap-6">
          <PetPhoto
            photoUrl={pet?.photo_url ?? null}
            token={token}
            name={pet?.name ?? "Pet"}
            className="size-28 rounded-3xl sm:size-32"
          />
          <div className="flex flex-col gap-3">
            <div className="flex flex-col gap-1">
              <span className="text-sm font-semibold tracking-[0.1em] text-teal uppercase">
                Pet profile
              </span>
              <h1 className="font-display text-4xl font-extrabold">{pet?.name ?? "Loading…"}</h1>
            </div>
            {pet && (
              <div className="flex flex-wrap items-center gap-4">
                <input
                  ref={fileInput}
                  type="file"
                  accept="image/*"
                  onChange={uploadPhoto}
                  className="hidden"
                  aria-label="Choose a photo"
                />
                <button
                  type="button"
                  disabled={photoBusy}
                  onClick={() => fileInput.current?.click()}
                  className="rounded-full bg-ink px-5 py-2.5 font-semibold text-ground hover:bg-teal disabled:opacity-60"
                >
                  {photoBusy ? "Uploading…" : pet.photo_url ? "Change photo" : "Add photo"}
                </button>
                {pet.photo_url && (
                  <button
                    type="button"
                    disabled={photoBusy}
                    onClick={removePhoto}
                    className="text-sm font-semibold text-muted underline underline-offset-4 hover:text-ink"
                  >
                    Remove photo
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
        <ErrorBanner message={error} />

        {form && (
          <form
            onSubmit={saveProfile}
            className="grid gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:grid-cols-2 sm:p-8"
          >
            <Field id="pet-name" label="Name">
              <input
                id="pet-name"
                required
                maxLength={80}
                value={form.name}
                onChange={set("name")}
                className={inputClass}
              />
            </Field>
            <Field id="pet-species" label="Type">
              <select
                id="pet-species"
                value={form.species}
                onChange={set("species")}
                className={inputClass}
              >
                {["Dog", "Cat", "Other"].includes(form.species) ? null : (
                  <option>{form.species}</option>
                )}
                <option>Dog</option>
                <option>Cat</option>
                <option>Other</option>
              </select>
            </Field>
            <Field id="pet-sex" label="Gender">
              <select id="pet-sex" value={form.sex} onChange={set("sex")} className={inputClass}>
                <option value="">Not set</option>
                <option value="male">Male</option>
                <option value="female">Female</option>
              </select>
            </Field>
            <Field id="pet-breed" label="Breed" optional>
              <input
                id="pet-breed"
                maxLength={80}
                value={form.breed}
                onChange={set("breed")}
                className={inputClass}
              />
            </Field>
            <Field id="pet-fixed" label="Spayed or neutered">
              <select
                id="pet-fixed"
                value={form.spayed_neutered}
                onChange={set("spayed_neutered")}
                className={inputClass}
              >
                <option value="">Not sure</option>
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </Field>
            <Field id="pet-dob" label="Date of birth" hint={age ? `Age: ${age}` : undefined}>
              <input
                id="pet-dob"
                type="date"
                max={today}
                value={form.birth_date}
                onChange={set("birth_date")}
                className={inputClass}
              />
            </Field>
            <Field id="pet-weight" label="Weight in lb" optional>
              <input
                id="pet-weight"
                type="number"
                min={0.1}
                max={399}
                step={0.1}
                value={form.weight_lbs}
                onChange={set("weight_lbs")}
                className={inputClass}
              />
            </Field>
            <Field
              id="pet-notes"
              label="Medical or handling notes"
              optional
              className="sm:col-span-2"
            >
              <textarea
                id="pet-notes"
                rows={3}
                maxLength={2000}
                value={form.medical_notes}
                onChange={set("medical_notes")}
                className={textareaClass}
              />
            </Field>
            <div className="flex flex-wrap items-center justify-between gap-4 sm:col-span-2">
              <div className="flex items-center gap-5">
                <button type="submit" disabled={saving} className={primaryButton}>
                  {saving ? "Saving…" : "Save profile"}
                </button>
                <SavedNote show={saved} />
              </div>
              <button type="button" onClick={removePet} className={secondaryButton}>
                Remove pet
              </button>
            </div>
          </form>
        )}

        {pet && (
          <section className="flex flex-col gap-5">
            <h2 className="font-display text-2xl font-bold">Vaccination records</h2>
            {vaccinations.length === 0 ? (
              <p className="rounded-2xl border border-dashed border-line bg-surface px-6 py-8 text-center text-ink-soft">
                No vaccinations added yet. Groomers and vets usually ask for proof of rabies.
              </p>
            ) : (
              <ul className="flex flex-col gap-3">
                {vaccinations.map((v) => (
                  <li
                    key={v.id}
                    className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-2xl bg-surface px-5 py-4 ring-1 ring-line"
                  >
                    <div className="flex min-w-0 flex-1 flex-col gap-1">
                      <span className="font-bold">{v.vaccine}</span>
                      <span className="text-sm text-ink-soft">
                        {[
                          v.given_on && `Given ${formatDate(v.given_on)}`,
                          v.expires_on && `Expires ${formatDate(v.expires_on)}`,
                          v.clinic,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </span>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-sm font-semibold ${STATUS[v.status].className}`}
                    >
                      {STATUS[v.status].label}
                    </span>
                    <button
                      type="button"
                      onClick={() => removeVaccine(v)}
                      aria-label={`Remove ${v.vaccine}`}
                      className="text-sm font-semibold text-muted underline underline-offset-4 hover:text-ink"
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            )}

            <form
              onSubmit={addVaccine}
              className="grid gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:grid-cols-2 sm:p-8"
            >
              <h3 className="font-display text-xl font-bold sm:col-span-2">Add a vaccination</h3>
              <Field id="vaccine-name" label="Vaccine" hint="Pick from the list or type your own.">
                <input
                  id="vaccine-name"
                  required
                  maxLength={80}
                  list="vaccine-options"
                  value={vaccine.vaccine}
                  onChange={(e) => setVaccine({ ...vaccine, vaccine: e.target.value })}
                  className={inputClass}
                />
                <datalist id="vaccine-options">
                  {(VACCINES[pet.species] ?? [...VACCINES.Dog, ...VACCINES.Cat.slice(1)]).map(
                    (name) => (
                      <option key={name} value={name} />
                    ),
                  )}
                </datalist>
              </Field>
              <Field id="vaccine-clinic" label="Clinic" optional>
                <input
                  id="vaccine-clinic"
                  maxLength={160}
                  value={vaccine.clinic}
                  onChange={(e) => setVaccine({ ...vaccine, clinic: e.target.value })}
                  className={inputClass}
                />
              </Field>
              <Field id="vaccine-given" label="Date given" optional>
                <input
                  id="vaccine-given"
                  type="date"
                  max={today}
                  value={vaccine.given_on}
                  onChange={(e) => setVaccine({ ...vaccine, given_on: e.target.value })}
                  className={inputClass}
                />
              </Field>
              <Field id="vaccine-expires" label="Expiry date" optional>
                <input
                  id="vaccine-expires"
                  type="date"
                  min={vaccine.given_on || undefined}
                  value={vaccine.expires_on}
                  onChange={(e) => setVaccine({ ...vaccine, expires_on: e.target.value })}
                  className={inputClass}
                />
              </Field>
              <div className="flex flex-col gap-4 sm:col-span-2">
                <ErrorBanner message={vaccineError} />
                <button
                  type="submit"
                  disabled={addingVaccine}
                  className="self-start rounded-full bg-ink px-6 py-3 font-bold text-ground hover:bg-teal disabled:opacity-60"
                >
                  {addingVaccine ? "Adding…" : "Add vaccination"}
                </button>
              </div>
            </form>
          </section>
        )}
      </main>
    </div>
  );
}
