from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app import pricing
from app.accounts import router as accounts_router
from app.billing import router as billing_router
from app.config import settings
from app.documents import router as documents_router
from app.notifications import router as notifications_router
from app.pet_photos import router as pet_photos_router
from app.places import router as places_router
from app.suggest import router as suggest_router
from app.trips import router as trips_router

app = FastAPI(title="PAWT Concierge API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["authorization", "content-type"],
)
app.include_router(accounts_router)
app.include_router(pet_photos_router)
app.include_router(places_router)
app.include_router(documents_router)
app.include_router(trips_router)
app.include_router(billing_router)
app.include_router(notifications_router)
app.include_router(suggest_router)

PLANS = {"A": pricing.PLAN_A, "B": pricing.PLAN_B, "C": pricing.PLAN_C}


class QuoteRequest(BaseModel):
    plan: Literal["A", "B", "C"]
    route_miles: float = Field(ge=0, description="Base -> home -> provider -> home")
    wait_minutes: float = Field(default=0, ge=0)
    trips_used_this_period: int = Field(default=0, ge=0)


class QuoteResponse(BaseModel):
    trip_cents: int
    waiting_cents: int
    total_cents: int
    trip_included: bool


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/pricing/quote", response_model=QuoteResponse)
def quote(req: QuoteRequest) -> QuoteResponse:
    plan = PLANS[req.plan]
    trip = pricing.trip_charge_cents(plan, req.route_miles, req.trips_used_this_period)
    waiting = pricing.waiting_cents(plan, req.wait_minutes)
    return QuoteResponse(
        trip_cents=trip,
        waiting_cents=waiting,
        total_cents=trip + waiting,
        trip_included=pricing.is_trip_included(plan, req.trips_used_this_period),
    )
