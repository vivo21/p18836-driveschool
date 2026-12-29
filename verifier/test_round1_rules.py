"""6 round-1 rule cases: weekly cap, 12-hour boundary, no-show freeze."""
import threading
from datetime import timedelta

import pytest
from django.db import close_old_connections
from django.test import Client

from conftest import at, book, cancel, get_json, make_coach, make_slot, make_student, post_json


@pytest.mark.django_db(transaction=True)
def test_round1_weekly_cap_three_bookings_then_rejected(api):
    student = make_student(balance=10)
    coach = make_coach()
    slots = [make_slot(coach, at(days=d, hours=2)) for d in range(4)]
    for slot in slots[:3]:
        assert book(api, student, slot).status_code == 201
    resp = book(api, student, slots[3])
    assert resp.status_code == 409
    assert resp.json()["error"] == "weekly_limit_reached"

    # Same student, two bookings already in the week, then four different
    # slots booked concurrently: the cap must still hold under concurrency.
    concurrent_student = make_student(balance=10)
    for day in (0, 1):
        assert book(api, concurrent_student, make_slot(coach, at(days=day, hours=3))).status_code == 201
    targets = [make_slot(coach, at(days=day, hours=3)) for day in (2, 3, 4, 5)]
    barrier = threading.Barrier(4)
    results = []
    lock = threading.Lock()

    def worker(slot_id):
        close_old_connections()
        client = Client()
        try:
            barrier.wait(timeout=15)
            response = post_json(client, "/api/bookings/", {"slot_id": slot_id}, "student", concurrent_student.id)
            with lock:
                results.append((response.status_code, response.json().get("error")))
        finally:
            close_old_connections()

    threads = [threading.Thread(target=worker, args=(slot.id,)) for slot in targets]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)
    assert len(results) == 4
    assert sorted(code for code, _ in results) == [201, 409, 409, 409], results
    assert sum(1 for code, err in results if code == 409 and err == "weekly_limit_reached") == 3
    confirmed = sum(
        1
        for item in get_json(api, "/api/me/bookings/", "student", concurrent_student.id).json()["bookings"]
        if item["status"] == "confirmed"
    )
    assert confirmed == 3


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
