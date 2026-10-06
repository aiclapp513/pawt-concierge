import type { PlanCode } from "./plans";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type QuoteRequest = {
  plan: PlanCode;
  route_miles: number;
  wait_minutes: number;
  trips_used_this_period: number;
};

export type Quote = {
  trip_cents: number;
  waiting_cents: number;
  total_cents: number;
  trip_included: boolean;
};

export async function getQuote(req: QuoteRequest, signal?: AbortSignal): Promise<Quote> {
  const res = await fetch(`${API_URL}/pricing/quote`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(req),
    signal,
  });
  if (!res.ok) {
    throw new Error(`Quote failed with status ${res.status}`);
  }
  return res.json();
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** FastAPI sends a string, or for invalid input a list of problems. Use the first one. */
function errorDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && typeof detail[0]?.msg === "string") {
    return detail[0].msg.replace(/^Value error, /, "");
  }
  return null;
}

/** Calls the API as the signed-in user. */
export async function apiFetch<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "content-type": "application/json",
      authorization: `Bearer ${token}`,
      ...init.headers,
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, errorDetail(body?.detail) ?? `Request failed (${res.status})`);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

/** Sends a file to the API as the signed-in user. */
export async function apiUpload<T>(path: string, token: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_URL}${path}`, {
    method: "PUT",
    headers: { authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, errorDetail(body?.detail) ?? `Upload failed (${res.status})`);
  }
  return res.json();
}

/** Loads an image that needs sign-in, as a URL an <img> can show. */
export async function apiImage(path: string, token: string): Promise<string> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new ApiError(res.status, `Image failed (${res.status})`);
  return URL.createObjectURL(await res.blob());
}

export type Address = {
  line1: string;
  line2: string | null;
  city: string;
  state: string;
  zip: string;
};

export type Profile = {
  id: string;
  full_name: string;
  email: string | null;
  email_alt: string | null;
  phone: string | null;
  phone_alt: string | null;
  address: Address | null;
  role: "platform_owner" | "location_admin" | "handler" | "client";
  location_id: string;
};

export type PetSex = "male" | "female";

export type Pet = {
  id: string;
  name: string;
  species: string;
  breed: string | null;
  sex: PetSex | null;
  spayed_neutered: boolean | null;
  birth_date: string | null;
  weight_lbs: number | null;
  temperament: string | null;
  medical_notes: string | null;
  photo_url: string | null;
};

export type PetInput = Omit<Pet, "id" | "photo_url">;

export type VaccineStatus = "current" | "expiring_soon" | "expired" | "no_expiry";

export type Vaccination = {
  id: string;
  vaccine: string;
  given_on: string | null;
  expires_on: string | null;
  clinic: string | null;
  status: VaccineStatus;
};

export type VaccinationInput = Omit<Vaccination, "id" | "status">;

export type PlaceKind = "vet" | "groomer" | "boarding";

export type Place = {
  id: string;
  kind: PlaceKind;
  name: string;
  contact_name: string | null;
  address: string;
  phone: string | null;
  preferred: boolean;
};

export type PlaceInput = Omit<Place, "id">;
