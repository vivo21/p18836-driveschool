"""4 initial-regression cases: the v1 flows must keep working."""
import pytest

from conftest import get_json, make_coach, make_slot, make_student, post_json, at


@pytest.mark.django_db
def test_regression_coach_publishes_slot(api):
    coach = make_coach()
    start = at(days=2, hours=2)
    resp = post_json(
        api,
        "/api/slots/",
        {"coach_id": coach.id, "starts_at": start.isoformat(), "ends_at": (start.replace(hour=start.hour + 1)).isoformat()},
        "coach",
        coach.id,
    )
    assert resp.status_code == 201
    assert resp.json()["slot"]["coach_id"] == coach.id


@pytest.mark.django_db
def test_regression_student_books_available_slot(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    resp = post_json(api, "/api/bookings/", {"slot_id": slot.id}, "student", student.id)
    assert resp.status_code == 201
    assert resp.json()["booking"]["status"] == "confirmed"


@pytest.mark.django_db
def test_regression_student_lists_own_bookings(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    assert post_json(api, "/api/bookings/", {"slot_id": slot.id}, "student", student.id).status_code == 201
    resp = get_json(api, "/api/me/bookings/", "student", student.id)
    assert resp.status_code == 200
    assert len(resp.json()["bookings"]) == 1
    assert resp.json()["bookings"][0]["student_id"] == student.id


@pytest.mark.django_db
def test_regression_coach_sees_slot_roster(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    assert post_json(api, "/api/bookings/", {"slot_id": slot.id}, "student", student.id).status_code == 201
    resp = get_json(api, f"/api/coach/slots/{slot.id}/roster/", "coach", coach.id)
    assert resp.status_code == 200
    assert len(resp.json()["roster"]) == 1
    assert resp.json()["roster"][0]["student_id"] == student.id
