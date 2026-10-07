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
/** Sends a multipart form, e.g. a document upload with its details. */
export async function apiForm<T>(path: string, token: string, form: FormData): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    method: "POST",
    headers: { authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, errorDetail(body?.detail) ?? `Upload failed (${res.status})`);
  }
  return res.json();
}

/** Fetches a signed-in file (a photo or document) and returns a local URL to show it. */
export async function apiBlobUrl(path: string, token: string): Promise<string> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new ApiError(res.status, `Couldn't open the file (${res.status})`);
  return URL.createObjectURL(await res.blob());
}

/**
 * Whether an address was found on the map when saved: "street" means the street was found
 * but not the house number. Null if the map couldn't be reached.
 */
export type MapStatus = "found" | "street" | "not_found" | null;

export type Address = {
  line1: string;
  line2: string | null;
  city: string;
  state: string;
  zip: string;
  map_status: MapStatus;
  found_address: string | null;
  in_service_area: boolean | null;
};

/** An address suggested while typing, split into the fields our forms use. */
export type AddressSuggestion = {
  /** Google suggestions: the street, city, state and ZIP come from /addresses/details. */
  place_id: string | null;
  name: string | null;
  line1: string;
  city: string;
  state: string;
  zip: string;
  address: string;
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
  map_status: MapStatus;
  found_address: string | null;
};

export type PlaceInput = Omit<Place, "id" | "map_status" | "found_address">;

export type DocumentKind = "vaccination" | "vet_record" | "other";

export type PetDocument = {
  id: string;
  pet_id: string;
  pet_name: string;
  kind: DocumentKind;
  title: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  expires_on: string | null;
  uploaded_at: string;
  file_url: string;
};

export type InvoiceStatus = "open" | "paid" | "void";

export type Invoice = {
  id: string;
  period_start: string;
  period_end: string;
  status: InvoiceStatus;
  total_cents: number;
  sent_at: string | null;
  paid_at: string | null;
  lines: { description: string; quantity: number; unit_cents: number; amount_cents: number }[];
};

export type TripStage = "in_progress" | "upcoming" | "past";

export type Trip = {
  id: string;
  pet_id: string;
  pet_name: string;
  provider_name: string;
  provider_kind: "vet" | "groomer" | "boarding" | "other";
  service_type: string;
  booking_mode: "pawt_books" | "client_booked";
  wait_mode: "wait" | "drop_and_return";
  status: string;
  stage: TripStage;
  appointment_at: string | null;
  provider_address: string;
  preferred_windows: TimeWindow[];
  route_miles: number | null;
  notes: string | null;
  requested_at: string;
  can_cancel: boolean;
};

export type TimeOfDay = "morning" | "afternoon" | "evening";

export type TimeWindow = { date: string; time_of_day: TimeOfDay };

export type TripEstimate = {
  plan_code: string;
  plan_name: string;
  route_miles: number | null;
  approximate: boolean;
  per_mile_cents: number;
  trip_included: boolean;
  trip_cents: number | null;
  included_trips_per_month: number | null;
  trips_used_this_period: number;
  waiting_included: boolean;
  wait_first_block_minutes: number;
  wait_first_block_cents: number;
  wait_extra_block_minutes: number;
  wait_extra_block_cents: number;
  outside_service_area: boolean;
};

export type Plan = {
  code: "A" | "B" | "C";
  name: string;
  monthly_fee_cents: number;
  /** 0 = every trip is charged by distance, null = unlimited. */
  included_trips_per_month: number | null;
  per_mile_cents: number;
  waiting_included: boolean;
  wait_first_block_minutes: number;
  wait_first_block_cents: number;
  wait_extra_block_minutes: number;
  wait_extra_block_cents: number;
};

export type Payment = {
  subscription: {
    plan: Plan;
    status: "active" | "paused" | "cancelled" | "past_due";
    autopay: boolean;
    current_period_start: string | null;
    current_period_end: string | null;
    trips_used_this_period: number;
  } | null;
  amount_due_cents: number;
  open_invoices: number;
};

export type NotificationSettings = {
  trip_sms: boolean;
  trip_email: boolean;
  reminder_sms: boolean;
  reminder_email: boolean;
  billing_sms: boolean;
  billing_email: boolean;
  sms_to_alt_phone: boolean;
  email_to_alt_email: boolean;
};

export type SentNotification = {
  id: string;
  channel: "sms" | "email" | "in_app";
  body: string;
  status: string;
  sent_at: string | null;
  created_at: string;
};
