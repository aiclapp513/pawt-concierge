"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  ErrorBanner,
  Field,
  errorText,
  inputClass,
  primaryButton,
  secondaryButton,
} from "@/components/form";
import {
  apiBlobUrl,
  apiFetch,
  apiForm,
  type DocumentKind,
  type Invoice,
  type InvoiceStatus,
  type Pet,
  type PetDocument,
} from "@/lib/api";
import { formatDate, formatMoney, formatSize, formatTimestampDate, todayIso } from "@/lib/format";

const KIND_LABEL: Record<DocumentKind, string> = {
  vaccination: "Vaccine certificate",
  vet_record: "Vet record",
  other: "Other",
};

const INVOICE_STATUS: Record<InvoiceStatus, { label: string; className: string }> = {
  open: { label: "Due", className: "bg-accent/25 text-ink" },
  paid: { label: "Paid", className: "bg-teal-tint text-teal" },
  void: { label: "Cancelled", className: "bg-line text-ink-soft" },
};

export default function DocumentsTab({ token }: { token: string | null }) {
  const [documents, setDocuments] = useState<PetDocument[] | null>(null);
  const [pets, setPets] = useState<Pet[]>([]);
  const [invoices, setInvoices] = useState<Invoice[] | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (t: string) => {
    try {
      const [docs, myPets, myInvoices] = await Promise.all([
        apiFetch<PetDocument[]>("/documents", t),
        apiFetch<Pet[]>("/pets", t),
        apiFetch<Invoice[]>("/invoices", t),
      ]);
      setDocuments(docs);
      setPets(myPets);
      setInvoices(myInvoices);
      setError(null);
    } catch (err) {
      setError(errorText(err, "Can't reach PAWT right now. Try again shortly."));
    }
  }, []);

  useEffect(() => {
    if (token) load(token);
  }, [token, load]);

  async function view(doc: PetDocument) {
    if (!token) return;
    // Open the tab right away so the browser doesn't treat it as an unwanted pop-up.
    const tab = window.open("", "_blank");
    try {
      const url = await apiBlobUrl(doc.file_url, token);
      if (tab) tab.location.href = url;
      else window.location.href = url;
    } catch (err) {
      tab?.close();
      setError(errorText(err, "Couldn't open the document. Try again."));
    }
  }

  async function remove(doc: PetDocument) {
    if (!token) return;
    if (!window.confirm(`Remove "${doc.title}"?`)) return;
    try {
      await apiFetch<void>(`/pets/${doc.pet_id}/documents/${doc.id}`, token, { method: "DELETE" });
      await load(token);
    } catch (err) {
      setError(errorText(err, "Couldn't remove the document. Try again."));
    }
  }

  // Group documents under each pet, in the order the pets are listed.
  const byPet = pets
    .map((pet) => ({ pet, docs: (documents ?? []).filter((d) => d.pet_id === pet.id) }))
    .filter((group) => group.docs.length > 0);

  return (
    <div className="flex flex-col gap-10">
      <ErrorBanner message={error} />

      <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-col gap-1">
            <h2 className="font-display text-2xl font-bold">Pet documents</h2>
            <p className="text-ink-soft">
              Vaccine certificates and vet records, ready for every appointment.
            </p>
          </div>
          {!uploading && pets.length > 0 && (
            <button
              type="button"
              onClick={() => setUploading(true)}
              className="font-semibold text-teal underline underline-offset-4"
            >
              Upload document
            </button>
          )}
        </div>

        {uploading && (
          <UploadForm
            token={token}
            pets={pets}
            onSaved={async () => {
              setUploading(false);
              if (token) await load(token);
            }}
            onCancel={() => setUploading(false)}
          />
        )}

        {documents === null ? null : pets.length === 0 ? (
          <p className="text-ink-soft">
            <Link href="/account" className="font-semibold text-teal underline underline-offset-4">
              Add a pet
            </Link>{" "}
            first, then upload their documents here.
          </p>
        ) : byPet.length === 0 ? (
          !uploading && <p className="text-ink-soft">No documents uploaded yet.</p>
        ) : (
          byPet.map(({ pet, docs }) => (
            <div key={pet.id} className="flex flex-col gap-3">
              <h3 className="text-lg font-bold">{pet.name}</h3>
              <ul className="flex flex-col gap-3">
                {docs.map((doc) => {
                  const expired = doc.expires_on !== null && doc.expires_on < todayIso();
                  return (
                    <li
                      key={doc.id}
                      className="flex flex-col gap-3 rounded-2xl bg-ground p-4 ring-1 ring-line sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="flex min-w-0 items-center gap-4">
                        <span
                          aria-hidden="true"
                          className="grid size-11 shrink-0 place-items-center rounded-xl bg-teal-tint text-xs font-bold text-teal"
                        >
                          {doc.content_type === "application/pdf" ? "PDF" : "IMG"}
                        </span>
                        <div className="flex min-w-0 flex-col gap-0.5">
                          <span className="font-bold break-words">{doc.title}</span>
                          <span className="text-sm text-ink-soft">
                            {KIND_LABEL[doc.kind]} · Uploaded {formatTimestampDate(doc.uploaded_at)}{" "}
                            · {formatSize(doc.size_bytes)}
                          </span>
                          {doc.expires_on && (
                            <span
                              className={`w-fit rounded-full px-2.5 py-0.5 text-xs font-bold ${
                                expired ? "bg-red-100 text-red-800" : "bg-teal-tint text-teal"
                              }`}
                            >
                              {expired ? "Expired" : "Expires"} {formatDate(doc.expires_on)}
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="flex shrink-0 gap-4 text-sm font-semibold">
                        <button
                          type="button"
                          onClick={() => view(doc)}
                          className="text-teal underline underline-offset-4"
                          aria-label={`View ${doc.title}`}
                        >
                          View
                        </button>
                        <button
                          type="button"
                          onClick={() => remove(doc)}
                          className="text-ink-soft underline underline-offset-4"
                          aria-label={`Remove ${doc.title}`}
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))
        )}
        {pets.length > 0 && (
          <p className="text-sm text-ink-soft">
            Vaccination dates live on each pet&apos;s profile under My profile.
          </p>
        )}
      </section>

      <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <div className="flex flex-col gap-1">
          <h2 className="font-display text-2xl font-bold">Invoices</h2>
          <p className="text-ink-soft">
            Your monthly invoice: plan fee, trips, waiting time and what we paid the vet or groomer
            for you.
          </p>
        </div>
        {invoices === null ? null : invoices.length === 0 ? (
          <p className="text-ink-soft">No invoices yet. They show up here after your first trip.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {invoices.map((invoice) => {
              const badge = INVOICE_STATUS[invoice.status];
              return (
                <li key={invoice.id} className="rounded-2xl bg-ground ring-1 ring-line">
                  <details className="group">
                    <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-3 p-4">
                      <span className="flex flex-col gap-0.5">
                        <span className="font-bold">
                          {formatDate(invoice.period_start)} – {formatDate(invoice.period_end)}
                        </span>
                        <span className="text-sm text-ink-soft group-open:hidden">
                          Show details
                        </span>
                        <span className="hidden text-sm text-ink-soft group-open:inline">
                          Hide details
                        </span>
                      </span>
                      <span className="flex items-center gap-3">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${badge.className}`}
                        >
                          {badge.label}
                        </span>
                        <span className="text-lg font-bold">
                          {formatMoney(invoice.total_cents)}
                        </span>
                      </span>
                    </summary>
                    <table className="w-full border-t border-line text-sm">
                      <tbody>
                        {invoice.lines.map((line, i) => (
                          <tr key={i} className="border-b border-line last:border-0">
                            <td className="px-4 py-2">{line.description}</td>
                            <td className="px-4 py-2 text-right whitespace-nowrap">
                              {formatMoney(line.amount_cents)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </details>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}

function UploadForm({
  token,
  pets,
  onSaved,
  onCancel,
}: {
  token: string | null;
  pets: Pet[];
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState({
    pet_id: pets[0]?.id ?? "",
    kind: "vaccination" as DocumentKind,
    title: "",
    expires_on: "",
  });
  const fileInput = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (!token || !file) return;
    setSaving(true);
    setError(null);
    const body = new FormData();
    body.append("file", file);
    body.append("kind", form.kind);
    body.append("title", form.title.trim());
    body.append("expires_on", form.expires_on);
    try {
      await apiForm<PetDocument>(`/pets/${form.pet_id}/documents`, token, body);
      onSaved();
    } catch (err) {
      setError(errorText(err, "Couldn't upload the document. Try again."));
      setSaving(false);
    }
  }

  return (
    <form
      onSubmit={save}
      className="grid gap-4 rounded-2xl bg-ground p-5 ring-1 ring-teal sm:grid-cols-2"
    >
      <Field id="doc-pet" label="Pet">
        <select
          id="doc-pet"
          value={form.pet_id}
          onChange={(e) => setForm({ ...form, pet_id: e.target.value })}
          className={inputClass}
        >
          {pets.map((pet) => (
            <option key={pet.id} value={pet.id}>
              {pet.name}
            </option>
          ))}
        </select>
      </Field>
      <Field id="doc-kind" label="Type">
        <select
          id="doc-kind"
          value={form.kind}
          onChange={(e) => setForm({ ...form, kind: e.target.value as DocumentKind })}
          className={inputClass}
        >
          {(Object.keys(KIND_LABEL) as DocumentKind[]).map((kind) => (
            <option key={kind} value={kind}>
              {KIND_LABEL[kind]}
            </option>
          ))}
        </select>
      </Field>
      <Field id="doc-title" label="Name" optional>
        <input
          id="doc-title"
          maxLength={160}
          placeholder="Rabies certificate 2026"
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          className={inputClass}
        />
      </Field>
      <Field id="doc-expires" label="Expires on" optional>
        <input
          id="doc-expires"
          type="date"
          value={form.expires_on}
          onChange={(e) => setForm({ ...form, expires_on: e.target.value })}
          className={inputClass}
        />
      </Field>
      <Field id="doc-file" label="File" hint="PDF or photo, up to 10 MB." className="sm:col-span-2">
        <input
          id="doc-file"
          ref={fileInput}
          type="file"
          required
          accept="application/pdf,image/jpeg,image/png,image/webp"
          className={`${inputClass} file:mr-4 file:rounded-full file:border-0 file:bg-teal-tint file:px-4 file:py-1.5 file:font-semibold file:text-teal`}
        />
      </Field>
      <div className="sm:col-span-2">
        <ErrorBanner message={error} />
      </div>
      <div className="flex flex-wrap items-center gap-4 sm:col-span-2">
        <button type="submit" disabled={saving || !token} className={primaryButton}>
          {saving ? "Uploading…" : "Upload"}
        </button>
        <button type="button" onClick={onCancel} className={secondaryButton}>
          Cancel
        </button>
      </div>
    </form>
  );
}
