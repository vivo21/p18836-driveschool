"""5 round-2 waitlist cases: FIFO, 15-minute offer, confirm, rollover, withdraw."""
import pytest

from conftest import at, book, cancel, get_json, make_coach, make_slot, make_student, post_json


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


@pytest.mark.django_db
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
