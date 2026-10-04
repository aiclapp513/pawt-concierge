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
