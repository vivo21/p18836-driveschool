"""2 permission cases: students only see their bookings; coaches only publish own slots."""
import pytest

from conftest import at, book, get_json, make_coach, make_slot, make_student, post_json


@pytest.mark.django_db
def test_permissions_student_cannot_view_another_students_bookings(api):
    first = make_student(balance=5)
    second = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    assert book(api, second, slot).status_code == 201
    own = get_json(api, "/api/me/bookings/", "student", first.id)
    assert own.status_code == 200
    assert own.json()["bookings"] == []
    other = get_json(api, f"/api/students/{second.id}/bookings/", "student", first.id)
    assert other.status_code == 403
    assert other.json()["error"] == "forbidden"


@pytest.mark.django_db
def test_permissions_coach_can_only_publish_own_slots(api):
    first = make_coach()
    second = make_coach()
    start = at(days=2, hours=2)
    payload = {
        "coach_id": second.id,
        "starts_at": start.isoformat(),
        "ends_at": (start.replace(hour=start.hour + 1)).isoformat(),
    }
    denied = post_json(api, "/api/slots/", payload, "coach", first.id)
    assert denied.status_code == 403
    assert denied.json()["error"] == "forbidden"
    payload["coach_id"] = first.id
    allowed = post_json(api, "/api/slots/", payload, "coach", first.id)
    assert allowed.status_code == 201
    assert allowed.json()["slot"]["coach_id"] == first.id
