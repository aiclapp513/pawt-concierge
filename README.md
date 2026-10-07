# PAWT Concierge

Pet appointment concierge for **Paws n Wagging Tales LLC** in Mason, Ohio. PAWT books a pet's vet or grooming appointment, picks the pet up at home, waits or comes back, and drops them home again. Clients get a text and photo at every step and one itemized invoice.

> Status: early build, free non-commercial demo. See [docs/data-model.md](docs/data-model.md).

## Stack

| Part | Tech |
|---|---|
| Front end | Next.js 15 (React + TypeScript), Tailwind CSS |
| Back end | Python, FastAPI, Pydantic, SQLAlchemy 2, Alembic |
| Database | Postgres (Supabase), multi-tenant by `location_id` |
| Payments, SMS, maps, AI | Stripe (test mode), Twilio, Google Maps, Claude API *(planned)* |
| CI | GitHub Actions: lint, tests, migrations on real Postgres, website type check and build |

## Pricing rules

| Plan | Monthly | Round trips | Waiting |
|---|---|---|---|
| A | $25 | $1.75 per mile | $15 first 30 min, then $15 per 15 min |
| B | $40 | 2 included, then $1.75 per mile | $15 first 30 min, then $15 per 15 min |
| C | $50 | Unlimited | Included |

Route miles = PAWT base → client home → provider → client home. Vet and groomer bills are passed through at cost. Logic lives in [`backend/app/pricing.py`](backend/app/pricing.py) with tests.

## Run the back end locally

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest                        # run tests
alembic upgrade head          # create tables (SQLite by default, or set DATABASE_URL)
uvicorn app.main:app --reload # API at http://localhost:8000/docs
```

Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` to use Postgres.

Try a price quote:

```bash
curl -X POST localhost:8000/pricing/quote -H 'content-type: application/json' \
  -d '{"plan": "A", "route_miles": 15, "wait_minutes": 50}'
# {"trip_cents":2625,"waiting_cents":4500,"total_cents":7125,"trip_included":false}
```

## Run the website locally

With the back end running on port 8000:

```bash
cd frontend
npm install
cp .env.example .env.local   # points the site at http://localhost:8000
npm run dev                  # http://localhost:3000
```

The landing page's "Price a trip" calculator calls the API's `/pricing/quote`, so the prices shown always match the back end's pricing rules.

## Addresses and maps

- **Suggestions while typing** come from Google Places (API New) when `GOOGLE_MAPS_API_KEY` is set in `backend/.env`, and from OpenStreetMap's Photon otherwise. Each address typed is one Google session: the suggestions are free and only the final details lookup counts (10,000 a month free).
- **Checking an address when it's saved** uses the free US Census address finder first, then OpenStreetMap. No key needed.
- **Driving distance** comes from the public OSRM server.

To turn on Google suggestions: in Google Cloud, create a project, enable **Places API (New)**, create an API key restricted to that API, and put it in `backend/.env` as `GOOGLE_MAPS_API_KEY=...`. The key stays on the server; the browser never sees it.

## Sign-in

Clients sign up and log in with [Supabase Auth](https://supabase.com/docs/guides/auth) (email and password). The website gets an access token from Supabase and sends it to the API, which checks it against the project's public keys. The API never needs a Supabase secret.

- `SUPABASE_URL` (back end) and `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (website) point at the Supabase project. The `.env.example` files have the demo project's public values.
- In the Supabase dashboard, under Authentication → URL Configuration, set the Site URL to `http://localhost:3000` for local work.
- A person's first sign-in creates them as a client of the PAWT Mason location.

| Endpoint | What it does |
|---|---|
| `GET /me`, `PATCH /me` | Read or update your name, two mobiles and second email |
| `PUT /me/address` | Set your home address (where pickups happen); it is checked on the map and the address found is returned |
| `GET /pets`, `POST /pets` | List or add your pets |
| `GET /pets/{id}`, `PATCH /pets/{id}`, `DELETE /pets/{id}` | Read, edit or remove one of your pets |
| `GET /pets/{id}/vaccinations`, `POST …` | List or add a pet's vaccination records |
| `PATCH /pets/{id}/vaccinations/{vid}`, `DELETE …` | Edit or remove a vaccination record |
| `PUT /pets/{id}/photo`, `GET …`, `DELETE …` | Upload (shrunk to a small JPEG), view or remove a pet's photo |
| `GET /places`, `POST /places` | List or add your vet, groomer and boarding places; each is checked on the map near PAWT |
| `PATCH /places/{id}`, `DELETE /places/{id}` | Edit, make preferred, or remove a saved place |
| `GET /documents`, `POST /pets/{id}/documents` | List all your pets' documents, or upload one (PDF or photo, up to 10 MB) |
| `GET /pets/{id}/documents/{doc}/file`, `DELETE …` | View or remove an uploaded document |
| `GET /invoices` | Your sent invoices with their lines, newest first |
| `GET /addresses/suggest?q=…&kind=home\|place` | Address suggestions while typing, from OpenStreetMap (Photon); places only near PAWT |
| `GET /trips` | Your trips, each tagged in progress, upcoming or past |
| `POST /trips/estimate` | Price a trip before asking: driving miles base → home → place → home, and whether your plan includes it |
| `POST /trips` | Request a trip: the pet, the place, your booked time or up to 3 times for PAWT to book, wait or drop off |
| `POST /trips/{id}/cancel` | Cancel a trip before pickup |
| `GET /plans`, `GET /me/payment` | Plans offered here; your plan, trips used this month and amount due |
| `PUT /me/subscription` | Choose or switch plan, and pick automatic charging or paying invoices yourself |
| `GET /me/notification-settings`, `PATCH …` | Text and email choices for trip updates, reminders and billing |
| `GET /notifications` | The last 50 texts and emails sent to you |
