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
