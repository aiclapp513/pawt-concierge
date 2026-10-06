# PAWT Concierge: Data Model (draft v1)

Step 1 of the build. These are the Postgres tables the FastAPI back end will use, written as SQLAlchemy models later. Every business table carries `location_id` for multi-tenancy, enforced by Postgres row-level security (RLS).

.NET mapping: each table becomes a SQLAlchemy model (like an EF Core entity), each API input/output a Pydantic model (like a DTO), and schema changes go through Alembic migrations (like EF migrations).

---

## Tenancy and people

| Table | Key columns | Notes |
|---|---|---|
| `locations` | id, name ("PAWT Mason"), base_address, base_lat, base_lng, service_radius_miles (25), timezone, sms_number, stripe_account_id, is_active | One row per tenant |
| `users` | id, auth_id (Supabase), full_name, phone, phone_alt, email, email_alt, created_at | One person, may hold several roles. phone gets SMS; email is the login email |
| `memberships` | id, user_id, location_id, role (`platform_owner` / `location_admin` / `handler` / `client`) | Role per location. A platform owner sees all locations |

## Clients and pets

| Table | Key columns | Notes |
|---|---|---|
| `addresses` | id, location_id, user_id, label (Home/Work), line1, line2, city, state, zip, lat, lng, in_service_area | Checked against the location's radius when saved |
| `pets` | id, location_id, owner_user_id, name, species, breed, sex (male / female), spayed_neutered, birth_date, weight_lbs, temperament, medical_notes, photo_url | Age is worked out from birth_date |
| `pet_photos` | id, location_id, pet_id (unique), content_type, data | The pet's photo, shrunk to an 800px JPEG and stored in the database so the demo needs no file storage |
| `pet_vaccinations` | id, location_id, pet_id, vaccine, given_on, expires_on, clinic | Shown as current, expiring soon (30 days), expired, or no expiry |
| `pet_documents` | id, location_id, pet_id, kind (vaccination / vet_record / other), title, filename, content_type, size_bytes, data, expires_on | Uploaded PDFs and photos such as vaccine certificates, stored in the database. Shown on the Documents tab |
| `providers` | id, location_id, kind (vet / groomer / boarding / other), name, address, lat, lng, phone, created_by_user_id | Clinics, salons and boarding places, no logins. created_by_user_id is set when a client typed it in |
| `client_providers` | user_id, provider_id, label, contact_name, is_preferred | A client's saved places ("My places"). contact_name is e.g. their groomer's name; one preferred place per kind |

## Plans and subscriptions

| Table | Key columns | Notes |
|---|---|---|
| `plans` | id, location_id, code (A/B/C), name, monthly_fee_cents, included_trips_per_month (0 / 2 / null = unlimited), per_mile_cents (175), waiting_included (bool), wait_first_block_minutes (30), wait_first_block_cents (1500), wait_extra_block_minutes (15), wait_extra_block_cents (1500), stripe_price_id | All pricing lives here, editable in admin settings |
| `subscriptions` | id, location_id, user_id, plan_id, status (active / paused / cancelled / past_due), current_period_start, current_period_end, autopay (bool), stripe_subscription_id | One active per client |

## Trips

| Table | Key columns | Notes |
|---|---|---|
| `trips` | id, location_id, client_user_id, pet_id, provider_id, service_type, booking_mode (`pawt_books` / `client_booked`), wait_mode (`wait` / `drop_and_return`), preferred_windows (json), appointment_at, pickup_address_id, dropoff_address_id, handler_user_id, status, route_miles, notes, created_at | One pickup-appointment-dropoff job |
| `trip_events` | id, location_id, trip_id, status, actor_user_id, note, photo_url, created_at | Every status change. Doubles as the audit log and triggers SMS/email |
| `wait_sessions` | id, location_id, trip_id, started_at, ended_at | The handler's waiting timer |
| `provider_charges` | id, location_id, trip_id, amount_cents, description, bill_photo_url, paid_by_pawt_at, extracted_by_ai (bool) | What PAWT paid the vet or groomer |

**Trip statuses:** `requested` → `appointment_confirmed` → `scheduled` → `picked_up` → `at_appointment` → `returning` → `delivered`, plus `cancelled`.

## Billing

| Table | Key columns | Notes |
|---|---|---|
| `invoices` | id, location_id, client_user_id, period_start, period_end, status (draft / open / paid / void), total_cents, stripe_invoice_id, sent_at, paid_at | |
| `invoice_lines` | id, location_id, invoice_id, trip_id, kind (subscription / trip_mileage / waiting / provider_charge), description, quantity, unit_cents, amount_cents | Itemized |

## Messaging

| Table | Key columns | Notes |
|---|---|---|
| `notifications` | id, location_id, user_id, trip_id, channel (sms / email / in_app), body, status, provider_message_id, sent_at | Every message sent |
| `notification_settings` | id, location_id, user_id (unique), trip_sms, trip_email, reminder_sms, reminder_email, billing_sms, billing_email, sms_to_alt_phone, email_to_alt_email | A client's text and email choices. No row means the defaults |

---

## Pricing rules (computed in the back end)

**Trip mileage** (Plan A, and Plan B beyond its 2 included trips):
`route_miles` = base → client home → provider → client home (Google Maps driving distance). Charge = `route_miles × per_mile_cents`.

**Waiting** (Plans A and B, only when `wait_mode = wait`):
minutes = total of `wait_sessions`. First 30 min = $15. Each started additional 15 min = $15 **(default: partial blocks round up)**.
Example: 50 minutes = $15 + 2 × $15 = $45.

**Provider charges:** passed through at cost, no markup.

## Row-level security (sketch)

- Client: rows where `client_user_id` / `owner_user_id` / `user_id` = me.
- Handler: rows in my location for trips where `handler_user_id` = me.
- Location admin: all rows where `location_id` is one of my admin memberships.
- Platform owner: all rows.

## Open points

1. Waiting: should a partial 15-minute block round up (default) or be prorated?
2. Plan B's 2 included trips: count from the billing date (default) or the calendar month?
