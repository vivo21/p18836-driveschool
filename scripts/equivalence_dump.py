"""Dump a deterministic waitlist/ledger scenario for the equivalence check.

Usage (from the answer repo main checkout, with DRIVESCHOOL_APP_PATH pointing
at a solution-ref or alt-ref worktree's driveschool/ directory):

    $env:DRIVESCHOOL_APP_PATH = "D:\\...\\worktree\\driveschool"
    python scripts/equivalence_dump.py > evidence/runs/equivalence_<branch>.json

The dump intentionally excludes database IDs so the two implementations can be
compared line by line on semantic fields (student, slot label, status, times,
delta, reason, balance).
"""
import json
import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

APP_PATH = os.environ.get(
    "DRIVESCHOOL_APP_PATH",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "driveschool"),
)
sys.path.insert(0, APP_PATH)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "driveschool.settings")

import django

django.setup()

from django.conf import settings
from django.core.management import call_command

from school.models import Booking, Coach, LessonLedger, Slot, Student, WaitlistEntry

try:
    from school import services as engine
except ImportError:
    from school import flow as engine

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
settings.DRIVESCHOOL_NOW = NOW


def at(days=0, hours=0, minutes=0, seconds=0):
    return NOW + timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)


call_command("flush", interactive=False, verbosity=0)


def make_student(name, balance=5):
    return Student.objects.create(
        name=name,
        email=name + "@example.test",
        lesson_balance=balance,
        created_at=NOW,
    )


a = make_student("学员甲")
b = make_student("学员乙")
c = make_student("学员丙")
coach = Coach.objects.create(name="教练甲", car_plate="EQ0001", created_at=NOW)
slots = {}
for index in range(1, 6):
    slots[index] = Slot.objects.create(
        coach=coach,
        starts_at=at(days=1, hours=index),
        ends_at=at(days=1, hours=index + 1),
        created_at=NOW,
    )

# Slot 1: A confirms, B/C wait; A cancels freely; B confirms before expiry.
engine.book_slot(a.id, slots[1].id, at(minutes=0))
engine.book_slot(b.id, slots[1].id, at(minutes=1))
engine.book_slot(c.id, slots[1].id, at(minutes=2))
engine.cancel_booking(a.id, Booking.objects.get(student=a, slot=slots[1]).id, at(minutes=3))
entry_b1 = WaitlistEntry.objects.get(student=b, slot=slots[1], status="offered")
engine.confirm_offer(b.id, entry_b1.id, at(minutes=4))

# Slot 2: A confirms, B waits; A cancels; B's offer expires and sweep expires it.
engine.book_slot(a.id, slots[2].id, at(minutes=5))
engine.book_slot(b.id, slots[2].id, at(minutes=6))
engine.cancel_booking(a.id, Booking.objects.get(student=a, slot=slots[2]).id, at(minutes=7))
engine.sweep_expired_offers(at(minutes=22))

# Slot 3: A confirms, C waits; A cancels; C confirms after the sweep.
engine.book_slot(a.id, slots[3].id, at(minutes=23))
engine.book_slot(c.id, slots[3].id, at(minutes=24))
engine.cancel_booking(a.id, Booking.objects.get(student=a, slot=slots[3]).id, at(minutes=25))
entry_c3 = WaitlistEntry.objects.get(student=c, slot=slots[3], status="offered")
engine.confirm_offer(c.id, entry_c3.id, at(minutes=26))

# Slot 4/5: B and A each confirm one more booking.
engine.book_slot(b.id, slots[4].id, at(minutes=27))
engine.book_slot(a.id, slots[5].id, at(minutes=28))

slot_label = {slot.id: f"S{index}" for index, slot in slots.items()}
student_label = {a.id: "A", b.id: "B", c.id: "C"}

waitlist_rows = []
for entry in WaitlistEntry.objects.select_related("student", "slot").order_by("slot__starts_at", "created_at", "id"):
    waitlist_rows.append(
        {
            "slot": slot_label[entry.slot_id],
            "student": student_label[entry.student_id],
            "status": entry.status,
            "created_at": entry.created_at.isoformat(),
            "offered_at": entry.offered_at.isoformat() if entry.offered_at else None,
            "offer_expires_at": entry.offer_expires_at.isoformat() if entry.offer_expires_at else None,
        }
    )

booking_rows = []
for booking in Booking.objects.select_related("student", "slot").order_by("slot__starts_at", "id"):
    booking_rows.append(
        {
            "slot": slot_label[booking.slot_id],
            "student": student_label[booking.student_id],
            "status": booking.status,
            "created_at": booking.created_at.isoformat(),
            "cancelled_at": booking.cancelled_at.isoformat() if booking.cancelled_at else None,
        }
    )

ledger_rows = []
for entry in LessonLedger.objects.select_related("student", "booking__slot").order_by("student__name", "created_at", "id"):
    ledger_rows.append(
        {
            "student": student_label[entry.student_id],
            "delta": entry.delta,
            "reason": entry.reason,
            "booking_slot": slot_label[entry.booking.slot_id] if entry.booking_id else None,
            "created_at": entry.created_at.isoformat(),
        }
    )

balances = []
for student in (a, b, c):
    student.refresh_from_db()
    balances.append(
        {
            "student": student_label[student.id],
            "cached_balance": student.lesson_balance,
            "ledger_sum": sum(int(e.delta) for e in LessonLedger.objects.filter(student=student)),
        }
    )

print(
    json.dumps(
        {
            "waitlist": waitlist_rows,
            "bookings": booking_rows,
            "ledger": ledger_rows,
            "balances": balances,
        },
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    )
)
