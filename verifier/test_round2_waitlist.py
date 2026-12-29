"""5 round-2 waitlist cases: FIFO, 15-minute offer, confirm, rollover, withdraw."""
import threading

import pytest
from django.db import close_old_connections
from django.test import Client

from conftest import NOW, at, book, cancel, get_json, make_coach, make_slot, make_student, post_json


def _three_students():
    return [make_student(balance=5) for _ in range(3)]


@pytest.mark.django_db
def test_round2_full_slot_waitlist_is_fifo(api):
    a, b, c = _three_students()
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    assert book(api, a, slot).status_code == 201
    rb = book(api, b, slot)
    rc = book(api, c, slot)
    assert rb.status_code == 202 and rc.status_code == 202
    assert rb.json()["waitlist"]["status"] == "waiting"
    assert rc.json()["waitlist"]["status"] == "waiting"
    assert rb.json()["waitlist"]["id"] < rc.json()["waitlist"]["id"]
    assert rb.json()["waitlist"]["created_at"] <= rc.json()["waitlist"]["created_at"]


@pytest.mark.django_db
def test_round2_cancel_offers_15min_window_to_earliest(api):
    a, b, c = _three_students()
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    booking = book(api, a, slot).json()["booking"]
    rb = book(api, b, slot)
    rc = book(api, c, slot)
    assert rb.status_code == 202 and rc.status_code == 202
    resp = cancel(api, a, booking["id"])
    assert resp.status_code == 200
    offers_b = get_json(api, "/api/waitlist/me/", "student", b.id).json()["entries"]
    offers_c = get_json(api, "/api/waitlist/me/", "student", c.id).json()["entries"]
    offered_b = [e for e in offers_b if e["status"] == "offered"]
    assert len(offered_b) == 1
    assert offered_b[0]["offer_expires_at"].startswith("2026-12-28T01:15:00")
    assert not any(e["status"] == "offered" for e in offers_c)


@pytest.mark.django_db(transaction=True)
def test_round2_offer_confirm_gets_slot_and_deducts_lesson(api, settings):
    a, b, c = _three_students()
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    booking = book(api, a, slot).json()["booking"]
    entry_b = book(api, b, slot).json()["waitlist"]
    assert cancel(api, a, booking["id"]).status_code == 200
    settings.DRIVESCHOOL_NOW = at(minutes=14, seconds=59)
    resp = post_json(api, f"/api/waitlist/{entry_b['id']}/confirm/", {}, "student", b.id)
    assert resp.status_code == 201
    assert resp.json()["booking"]["student_id"] == b.id
    assert resp.json()["booking"]["status"] == "confirmed"
    balance = get_json(api, "/api/me/balance/", "student", b.id).json()
    assert balance["balance"] == 4
    assert balance["ledger_sum"] == 4
    assert balance["balanced"] is True

    # Four different offered slots for the same student, confirmed
    # concurrently: the weekly cap must allow exactly one more confirmation.
    settings.DRIVESCHOOL_NOW = NOW
    concurrent_student = make_student(balance=10)
    coach2 = make_coach()
    for day in (2, 3):
        assert book(api, concurrent_student, make_slot(coach2, at(days=day, hours=5))).status_code == 201
    holder_students = [make_student(balance=5) for _ in range(4)]
    holder_slots = [make_slot(coach2, at(days=4, hours=5 + index)) for index in range(4)]
    holder_bookings = []
    for holder, holder_slot in zip(holder_students, holder_slots):
        response = book(api, holder, holder_slot)
        assert response.status_code == 201
        holder_bookings.append(response.json()["booking"])
    offered_entries = []
    for holder_slot in holder_slots:
        response = book(api, concurrent_student, holder_slot)
        assert response.status_code == 202
        offered_entries.append(response.json()["waitlist"])
    for holder, holder_booking in zip(holder_students, holder_bookings):
        assert cancel(api, holder, holder_booking["id"]).status_code == 200

    barrier = threading.Barrier(4)
    results = []
    lock = threading.Lock()

    def worker(entry_id):
        close_old_connections()
        client = Client()
        try:
            barrier.wait(timeout=15)
            response = post_json(
                client,
                f"/api/waitlist/{entry_id}/confirm/",
                {},
                "student",
                concurrent_student.id,
            )
            with lock:
                results.append((response.status_code, response.json().get("error")))
        finally:
            close_old_connections()

    threads = [threading.Thread(target=worker, args=(entry["id"],)) for entry in offered_entries]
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
    final_balance = get_json(api, "/api/me/balance/", "student", concurrent_student.id).json()
    assert final_balance["balance"] == 7
    assert final_balance["ledger_sum"] == 7
    assert final_balance["balanced"] is True


@pytest.mark.django_db
def test_round2_offer_timeout_rolls_to_next(api, settings):
    a, b, c = _three_students()
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    booking = book(api, a, slot).json()["booking"]
    entry_b = book(api, b, slot).json()["waitlist"]
    entry_c = book(api, c, slot).json()["waitlist"]
    assert cancel(api, a, booking["id"]).status_code == 200
    settings.DRIVESCHOOL_NOW = at(minutes=15)
    sweep = post_json(api, "/api/waitlist/sweep/", {})
    assert sweep.status_code == 200
    assert entry_b["id"] in sweep.json()["expired_ids"]
    entries_b = get_json(api, "/api/waitlist/me/", "student", b.id).json()["entries"]
    entries_c = get_json(api, "/api/waitlist/me/", "student", c.id).json()["entries"]
    assert any(e["id"] == entry_b["id"] and e["status"] == "expired" for e in entries_b)
    offered_c = [e for e in entries_c if e["status"] == "offered"]
    assert len(offered_c) == 1
    assert offered_c[0]["id"] == entry_c["id"]
    assert offered_c[0]["offer_expires_at"].startswith("2026-12-28T01:30:00")
    late = post_json(api, f"/api/waitlist/{entry_b['id']}/confirm/", {}, "student", b.id)
    assert late.status_code == 409
    assert late.json()["error"] in ("offer_expired", "offer_not_active")


@pytest.mark.django_db
def test_round2_waitlist_can_withdraw(api):
    a, b, c = _three_students()
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    booking = book(api, a, slot).json()["booking"]
    entry_b = book(api, b, slot).json()["waitlist"]
    entry_c = book(api, c, slot).json()["waitlist"]
    withdrawn = post_json(api, f"/api/waitlist/{entry_b['id']}/withdraw/", {}, "student", b.id)
    assert withdrawn.status_code == 200
    assert withdrawn.json()["waitlist"]["status"] == "withdrawn"
    # The remaining waiting student keeps FIFO position and still gets the slot.
    assert cancel(api, a, booking["id"]).status_code == 200
    entries_c = get_json(api, "/api/waitlist/me/", "student", c.id).json()["entries"]
    offered_c = [e for e in entries_c if e["status"] == "offered"]
    assert len(offered_c) == 1
    assert offered_c[0]["id"] == entry_c["id"]
