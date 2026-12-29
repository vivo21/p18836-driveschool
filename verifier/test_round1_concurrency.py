"""3 round-1 concurrency cases using real PostgreSQL connections."""
import threading

import pytest
from django.db import close_old_connections
from django.test import Client

from conftest import at, book, make_coach, make_slot, make_student, post_json, NOW
from school.models import Booking


@pytest.mark.django_db(transaction=True)
def test_round1_two_concurrent_bookings_same_slot_only_one_succeeds(settings):
    settings.DRIVESCHOOL_NOW = NOW
    first = make_student(balance=5)
    second = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    barrier = threading.Barrier(2)
    results = []
    lock = threading.Lock()

    def worker(student_id):
        close_old_connections()
        client = Client()
        try:
            barrier.wait(timeout=15)
            resp = post_json(client, "/api/bookings/", {"slot_id": slot.id}, "student", student_id)
            with lock:
                results.append((student_id, resp.status_code, resp.json()))
        finally:
            close_old_connections()

    threads = [threading.Thread(target=worker, args=(s.id,)) for s in (first, second)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)

    assert len(results) == 2
    codes = sorted(code for _, code, _ in results)
    assert codes == [201, 202], results
    assert Booking.objects.filter(slot=slot, status="confirmed").count() == 1


@pytest.mark.django_db
def test_round1_full_slot_direct_booking_is_rejected(api):
    first = make_student(balance=5)
    second = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    assert book(api, first, slot).status_code == 201
    resp = book(api, second, slot)
    # Round 1 rejects the direct confirmation. Round 2 replaces the 409 with
    # an automatic waitlist entry (202), but still never creates a second
    # confirmed booking.
    assert resp.status_code in (202, 409), resp.content
    if resp.status_code == 202:
        assert resp.json()["detail"] == "slot_full_waitlisted"
        assert resp.json()["waitlist"]["status"] == "waiting"
    assert Booking.objects.filter(slot=slot, status="confirmed").count() == 1


@pytest.mark.django_db
def test_round1_duplicate_slot_same_student_is_rejected(api):
    student = make_student(balance=5)
    coach = make_coach()
    slot = make_slot(coach, at(days=1, hours=2))
    assert book(api, student, slot).status_code == 201
    resp = book(api, student, slot)
    assert resp.status_code == 409
    assert resp.json()["error"] == "duplicate_booking"
    assert Booking.objects.filter(slot=slot, status="confirmed").count() == 1
