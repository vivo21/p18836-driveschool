"""4 round-2 lesson-package cases: deduction, return, no-show, insufficient balance."""
import pytest

from conftest import at, book, cancel, get_json, make_coach, make_slot, make_student


def _ledger(api, student):
    return get_json(api, "/api/me/ledger/", "student", student.id)


@pytest.mark.django_db
def test_round2_booking_deducts_one_lesson_and_ledger_matches_balance(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    assert book(api, student, slot).status_code == 201
    balance = get_json(api, "/api/me/balance/", "student", student.id)
    assert balance.status_code == 200
    body = balance.json()
    assert body["balance"] == 4
    assert body["ledger_sum"] == 4
    assert body["cached_balance"] == 4
    assert body["balanced"] is True
    ledger = _ledger(api, student)
    assert ledger.status_code == 200
    entries = ledger.json()["entries"]
    assert sum(e["delta"] for e in entries) == 4
    assert any(e["reason"] == "booking" and e["delta"] == -1 for e in entries)


@pytest.mark.django_db
def test_round2_free_cancel_returns_one_lesson_and_ledger_matches(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    booking = book(api, student, slot).json()["booking"]
    resp = cancel(api, student, booking["id"])
    assert resp.status_code == 200
    assert resp.json()["refunded"] is True
    assert resp.json()["balance"] == 5
    ledger = _ledger(api, student)
    entries = ledger.json()["entries"]
    assert sum(e["delta"] for e in entries) == 5
    assert any(e["reason"] == "cancel_return" and e["delta"] == 1 for e in entries)


@pytest.mark.django_db
def test_round2_no_show_consumes_lesson_and_no_return(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(hours=1))
    booking = book(api, student, slot).json()["booking"]
    resp = cancel(api, student, booking["id"])
    assert resp.status_code == 200
    assert resp.json()["booking"]["status"] == "no_show"
    assert resp.json()["refunded"] is False
    assert resp.json()["balance"] == 4
    ledger = _ledger(api, student)
    entries = ledger.json()["entries"]
    assert sum(e["delta"] for e in entries) == 4
    assert not any(e["reason"] == "cancel_return" for e in entries)


@pytest.mark.django_db
def test_round2_insufficient_lessons_rejected(api):
    student = make_student(balance=0)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    resp = book(api, student, slot)
    assert resp.status_code == 409
    assert resp.json()["error"] == "insufficient_lessons"
    assert not any(item["status"] == "confirmed" for item in get_json(api, "/api/me/bookings/", "student", student.id).json()["bookings"])
