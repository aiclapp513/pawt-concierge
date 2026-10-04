"""Pricing rules. Pure functions: no database, easy to test.

All money is in integer cents to avoid floating point rounding errors.
"""

import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class PlanPricing:
    per_mile_cents: int = 175
    # 0 = every trip is charged, None = unlimited trips included.
    included_trips_per_month: int | None = 0
    waiting_included: bool = False
    wait_first_block_minutes: int = 30
    wait_first_block_cents: int = 1500
    wait_extra_block_minutes: int = 15
    wait_extra_block_cents: int = 1500


PLAN_A = PlanPricing(included_trips_per_month=0)
PLAN_B = PlanPricing(included_trips_per_month=2)
PLAN_C = PlanPricing(included_trips_per_month=None, waiting_included=True)


def is_trip_included(plan: PlanPricing, trips_used_this_period: int) -> bool:
    """Whether the next trip is covered by the plan.

    ``trips_used_this_period`` counts trips already taken before this one.
    """
    if plan.included_trips_per_month is None:
        return True
    return trips_used_this_period < plan.included_trips_per_month


def mileage_cents(plan: PlanPricing, route_miles: float) -> int:
    """Charge for a round trip: base -> client home -> provider -> client home."""
    if route_miles < 0:
        raise ValueError("route_miles cannot be negative")
    # Decimal with half-up rounding so 10.3 mi x 175 = 1802.5 -> 1803, as a person would expect.
    cents = Decimal(str(route_miles)) * plan.per_mile_cents
    return int(cents.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def trip_charge_cents(plan: PlanPricing, route_miles: float, trips_used_this_period: int) -> int:
    if is_trip_included(plan, trips_used_this_period):
        return 0
    return mileage_cents(plan, route_miles)


def waiting_cents(plan: PlanPricing, wait_minutes: float) -> int:
    """Charge for waiting at an appointment.

    First block (30 min) is a flat fee. Each started extra block (15 min) adds
    another fee, so partial blocks round up.
    """
    if wait_minutes < 0:
        raise ValueError("wait_minutes cannot be negative")
    if plan.waiting_included or wait_minutes == 0:
        return 0
    extra_minutes = max(0.0, wait_minutes - plan.wait_first_block_minutes)
    extra_blocks = math.ceil(extra_minutes / plan.wait_extra_block_minutes)
    return plan.wait_first_block_cents + extra_blocks * plan.wait_extra_block_cents
