import pytest

from app.pricing import (
    PLAN_A,
    PLAN_B,
    PLAN_C,
    is_trip_included,
    mileage_cents,
    trip_charge_cents,
    waiting_cents,
)


def test_mileage_is_175_cents_per_mile():
    # 5 mi to client + 5 mi to groomer + 5 mi back = 15 mi
    assert mileage_cents(PLAN_A, 15) == 2625


def test_mileage_rounds_half_cents_up():
    assert mileage_cents(PLAN_A, 10.3) == 1803  # 1802.5 -> 1803


def test_negative_miles_rejected():
    with pytest.raises(ValueError):
        mileage_cents(PLAN_A, -1)


def test_plan_a_charges_every_trip():
    assert not is_trip_included(PLAN_A, 0)
    assert trip_charge_cents(PLAN_A, 15, 0) == 2625


def test_plan_b_includes_two_trips_then_charges():
    assert trip_charge_cents(PLAN_B, 15, 0) == 0
    assert trip_charge_cents(PLAN_B, 15, 1) == 0
    assert trip_charge_cents(PLAN_B, 15, 2) == 2625


def test_plan_c_unlimited_trips():
    assert trip_charge_cents(PLAN_C, 15, 50) == 0


@pytest.mark.parametrize(
    ("minutes", "cents"),
    [
        (0, 0),
        (10, 1500),
        (30, 1500),
        (31, 3000),
        (45, 3000),
        (50, 4500),
        (60, 4500),
        (61, 6000),
    ],
)
def test_waiting_first_30_then_15_minute_blocks(minutes, cents):
    assert waiting_cents(PLAN_A, minutes) == cents
    assert waiting_cents(PLAN_B, minutes) == cents


def test_plan_c_waiting_included():
    assert waiting_cents(PLAN_C, 120) == 0
