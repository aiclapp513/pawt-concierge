"""The client's Payment tab: their plan, how they pay, and what they owe.

This is the free demo, so choosing a plan charges nothing yet. Cards and automatic
charges arrive with Stripe test mode.
"""

import calendar
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.accounts import DB, Me
from app.auth import CurrentUser
from app.models import (
    Invoice,
    InvoiceStatus,
    Plan,
    Subscription,
    SubscriptionStatus,
    Trip,
    TripStatus,
)

router = APIRouter(tags=["payment"])


class PlanOut(BaseModel):
    code: str
    name: str
    monthly_fee_cents: int
    # 0 = every trip is charged by distance, None = unlimited.
    included_trips_per_month: int | None
    per_mile_cents: int
    waiting_included: bool
    wait_first_block_minutes: int
    wait_first_block_cents: int
    wait_extra_block_minutes: int
    wait_extra_block_cents: int

    model_config = {"from_attributes": True}


class SubscriptionOut(BaseModel):
    plan: PlanOut
    status: SubscriptionStatus
    autopay: bool
    current_period_start: datetime | None
    current_period_end: datetime | None
    trips_used_this_period: int


class PaymentOut(BaseModel):
    subscription: SubscriptionOut | None
    amount_due_cents: int
    open_invoices: int


class SubscriptionUpdate(BaseModel):
    plan_code: Literal["A", "B", "C"] | None = None
    autopay: bool | None = None


def add_month(moment: datetime) -> datetime:
    """The same day next month, or the month's last day when it's shorter (Jan 31 -> Feb 28)."""
    year, month = (moment.year + 1, 1) if moment.month == 12 else (moment.year, moment.month + 1)
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def location_plans(me: CurrentUser, session: Session) -> list[Plan]:
    return list(
        session.scalars(select(Plan).where(Plan.location_id == me.location_id).order_by(Plan.code))
    )


def current_subscription(me: CurrentUser, session: Session) -> Subscription | None:
    return session.scalar(
        select(Subscription)
        .where(
            Subscription.user_id == me.user.id,
            Subscription.location_id == me.location_id,
            Subscription.status != SubscriptionStatus.CANCELLED,
        )
        .order_by(Subscription.created_at.desc())
    )


def roll_period(sub: Subscription, now: datetime) -> None:
    """Move the billing period forward to the one containing now (Plan B trips reset)."""
    if sub.current_period_start is None or sub.current_period_end is None:
        sub.current_period_start, sub.current_period_end = now, add_month(now)
        return
    start, end = sub.current_period_start, sub.current_period_end
    if start.tzinfo is None:  # SQLite hands back naive datetimes.
        start, end = start.replace(tzinfo=UTC), end.replace(tzinfo=UTC)
    while end <= now:
        start, end = end, add_month(end)
    sub.current_period_start, sub.current_period_end = start, end


def trips_in_period(sub: Subscription, me: CurrentUser, session: Session) -> int:
    start, end = sub.current_period_start, sub.current_period_end
    if start is None or end is None:
        return 0
    when = func.coalesce(Trip.appointment_at, Trip.created_at)
    return (
        session.scalar(
            select(func.count())
            .select_from(Trip)
            .where(
                Trip.client_user_id == me.user.id,
                Trip.location_id == me.location_id,
                Trip.status != TripStatus.CANCELLED,
                when >= start,
                when < end,
            )
        )
        or 0
    )


def payment_of(me: CurrentUser, session: Session) -> PaymentOut:
    sub = current_subscription(me, session)
    sub_out = None
    if sub is not None:
        roll_period(sub, datetime.now(UTC))
        session.commit()
        plan = session.get(Plan, sub.plan_id)
        sub_out = SubscriptionOut(
            plan=PlanOut.model_validate(plan),
            status=sub.status,
            autopay=sub.autopay,
            current_period_start=sub.current_period_start,
            current_period_end=sub.current_period_end,
            trips_used_this_period=trips_in_period(sub, me, session),
        )
    due = session.execute(
        select(func.coalesce(func.sum(Invoice.total_cents), 0), func.count()).where(
            Invoice.client_user_id == me.user.id,
            Invoice.location_id == me.location_id,
            Invoice.status == InvoiceStatus.OPEN,
        )
    ).one()
    return PaymentOut(subscription=sub_out, amount_due_cents=due[0], open_invoices=due[1])


@router.get("/plans", response_model=list[PlanOut])
def list_plans(me: Me, session: DB) -> list[Plan]:
    return location_plans(me, session)


@router.get("/me/payment", response_model=PaymentOut)
def get_payment(me: Me, session: DB) -> PaymentOut:
    return payment_of(me, session)


@router.put("/me/subscription", response_model=PaymentOut)
def update_subscription(body: SubscriptionUpdate, me: Me, session: DB) -> PaymentOut:
    sub = current_subscription(me, session)
    plan_id: uuid.UUID | None = None
    if body.plan_code is not None:
        plan = next((p for p in location_plans(me, session) if p.code == body.plan_code), None)
        if plan is None:
            raise HTTPException(422, "That plan isn't offered here")
        plan_id = plan.id
    if sub is None:
        if plan_id is None:
            raise HTTPException(422, "Choose a plan first")
        now = datetime.now(UTC)
        sub = Subscription(
            location_id=me.location_id,
            user_id=me.user.id,
            plan_id=plan_id,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=now,
            current_period_end=add_month(now),
            autopay=True if body.autopay is None else body.autopay,
        )
        session.add(sub)
    else:
        # A plan change applies from now on; the billing date stays the same.
        if plan_id is not None:
            sub.plan_id = plan_id
        if body.autopay is not None:
            sub.autopay = body.autopay
    session.commit()
    return payment_of(me, session)
