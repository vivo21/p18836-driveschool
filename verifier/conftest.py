"""Shared fixtures/helpers for the 24-case driveschool verifier."""
import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client

from school.models import Booking, Coach, Slot, Student

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=ZoneInfo("Asia/Shanghai"))  # Monday


@pytest.fixture(autouse=True)
def _frozen_clock(settings):
    settings.DRIVESCHOOL_NOW = NOW
    yield


def at(days=0, hours=0, minutes=0, seconds=0):
    return NOW + timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)


def make_student(balance=5, name=None):
    return Student.objects.create(
        name=name or "学员" + uuid.uuid4().hex[:6],
        email=uuid.uuid4().hex[:12] + "@example.test",
        lesson_balance=balance,
    )


def make_coach(name=None):
    return Coach.objects.create(
        name=name or "教练" + uuid.uuid4().hex[:6],
        car_plate="SYN" + uuid.uuid4().hex[:8].upper(),
    )


def make_slot(coach, start=None, hours=1):
    start = start or at(days=1, hours=1)
    return Slot.objects.create(coach=coach, starts_at=start, ends_at=start + timedelta(hours=hours))


def headers(role=None, actor_id=None, extra=None):
    h = {}
    if role is not None:
        h["HTTP_X_ACTOR_ROLE"] = role
        h["HTTP_X_ACTOR_ID"] = str(actor_id)
    if extra:
        h.update(extra)
    return h


def post_json(client, url, payload, role=None, actor_id=None, extra=None):
    return client.post(
        url,
        data=json.dumps(payload),
        content_type="application/json",
        **headers(role, actor_id, extra),
    )


def get_json(client, url, role=None, actor_id=None):
    return client.get(url, **headers(role, actor_id))


def book(client, student, slot, extra=None):
    return post_json(client, "/api/bookings/", {"slot_id": slot.id}, "student", student.id, extra)


def cancel(client, student, booking_id, extra=None):
    return post_json(client, f"/api/bookings/{booking_id}/cancel/", {}, "student", student.id, extra)


@pytest.fixture
def api():
    return Client()
