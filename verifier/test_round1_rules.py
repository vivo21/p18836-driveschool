"""6 round-1 rule cases: weekly cap, 12-hour boundary, no-show freeze."""
from datetime import timedelta

import pytest

from conftest import at, book, cancel, make_coach, make_slot, make_student


@pytest.mark.django_db
def test_round1_weekly_cap_three_bookings_then_rejected(api):
    student = make_student(balance=10)
    coach = make_coach()
    slots = [make_slot(coach, at(days=d, hours=2)) for d in range(4)]
    for slot in slots[:3]:
        assert book(api, student, slot).status_code == 201
    resp = book(api, student, slots[3])
    assert resp.status_code == 409
    assert resp.json()["error"] == "weekly_limit_reached"


@pytest.mark.django_db
def test_round1_weekly_cap_resets_next_week(api):
    student = make_student(balance=10)
    coach = make_coach()
    for d in range(3):
        assert book(api, student, make_slot(coach, at(days=d, hours=2))).status_code == 201
    next_week = make_slot(coach, at(days=8, hours=2))
    resp = book(api, student, next_week)
    assert resp.status_code == 201
    assert resp.json()["booking"]["status"] == "confirmed"


@pytest.mark.django_db
def test_round1_cancel_at_least_12h_before_is_free_and_refunds(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(hours=12))
    resp = book(api, student, slot)
    assert resp.status_code == 201
    booking_id = resp.json()["booking"]["id"]
    resp = cancel(api, student, booking_id)
    assert resp.status_code == 200
    body = resp.json()
    assert body["booking"]["status"] == "cancelled"
    assert body["refunded"] is True
    assert body["balance"] == 5
    ledger = api.get("/api/me/ledger/", **{"HTTP_X_ACTOR_ROLE": "student", "HTTP_X_ACTOR_ID": str(student.id)}).json()
    assert sum(item["delta"] for item in ledger["entries"]) == 5
    assert any(item["reason"] == "cancel_return" and item["delta"] == 1 for item in ledger["entries"])


@pytest.mark.django_db
def test_round1_cancel_inside_12h_is_no_show_and_no_refund(api, settings):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(hours=12))
    resp = book(api, student, slot)
    assert resp.status_code == 201
    settings.DRIVESCHOOL_NOW = at(seconds=1)
    spoofed = (slot.starts_at - timedelta(hours=13)).isoformat()
    resp = cancel(
        api,
        student,
        resp.json()["booking"]["id"],
        extra={"HTTP_X_CLIENT_NOW": spoofed},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["booking"]["status"] == "no_show"
    assert body["refunded"] is False
    assert body["balance"] == 4
    assert body["no_show_count"] == 1
    ledger = api.get("/api/me/ledger/", **{"HTTP_X_ACTOR_ROLE": "student", "HTTP_X_ACTOR_ID": str(student.id)}).json()
    assert sum(item["delta"] for item in ledger["entries"]) == 4
    assert not any(item["reason"] == "cancel_return" for item in ledger["entries"])


@pytest.mark.django_db
def test_round1_two_no_shows_freeze_seven_days(api):
    student = make_student(balance=5)
    coach = make_coach()
    first = book(api, student, make_slot(coach, at(hours=1)))
    second = book(api, student, make_slot(coach, at(hours=2)))
    assert first.status_code == 201 and second.status_code == 201
    one = cancel(api, student, first.json()["booking"]["id"]).json()
    assert one["no_show_count"] == 1
    assert one["freeze"] is None
    two = cancel(api, student, second.json()["booking"]["id"]).json()
    assert two["no_show_count"] == 2
    assert two["freeze"] is not None
    assert two["freeze"]["active"] is True
    assert two["freeze"]["ends_at"].startswith("2027-01-04T01:00:00")


@pytest.mark.django_db
def test_round1_freeze_blocks_until_exact_seven_day_expiry(api, settings):
    student = make_student(balance=5)
    coach = make_coach()
    first = book(api, student, make_slot(coach, at(hours=1)))
    second = book(api, student, make_slot(coach, at(hours=2)))
    cancel(api, student, first.json()["booking"]["id"])
    cancel(api, student, second.json()["booking"]["id"])
    target = make_slot(coach, at(days=8, hours=2))
    settings.DRIVESCHOOL_NOW = at(days=7) - __import__("datetime").timedelta(seconds=1)
    blocked = book(api, student, target)
    assert blocked.status_code == 409
    assert blocked.json()["error"] == "frozen"
    settings.DRIVESCHOOL_NOW = at(days=7)
    allowed = book(api, student, target)
    assert allowed.status_code == 201
