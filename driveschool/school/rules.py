"""Round-1 and round-2 business constants and pure rule helpers."""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Sum

from .models import Booking, Freeze, LessonLedger, WaitlistEntry

WEEKLY_CAP = 3
CANCEL_FREE_HOURS = 12
OFFER_MINUTES = 15
FREEZE_DAYS = 7
NO_SHOW_THRESHOLD = 2


def week_bounds(dt):
    """Return the local Monday 00:00 and next Monday 00:00 for dt."""
    tz = ZoneInfo(settings.TIME_ZONE)
    local = dt.astimezone(tz)
    start = local.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=local.weekday())
    return start, start + timedelta(days=7)


def active_freeze(student_id, now):
    return Freeze.objects.filter(student_id=student_id, starts_at__lte=now, ends_at__gt=now).order_by("-ends_at").first()


def weekly_booking_count(student_id, slot_start):
    start, end = week_bounds(slot_start)
    return Booking.objects.filter(
        student_id=student_id,
        status__in=["confirmed", "no_show"],
        slot__starts_at__gte=start,
        slot__starts_at__lt=end,
    ).count()


def no_show_count(student_id):
    return Booking.objects.filter(student_id=student_id, status="no_show").count()


def ensure_freeze(student_id, now):
    """The second no-show creates a 7-day freeze starting at the no-show time."""
    if no_show_count(student_id) < NO_SHOW_THRESHOLD:
        return None
    if active_freeze(student_id, now):
        return None
    return Freeze.objects.create(
        student_id=student_id,
        starts_at=now,
        ends_at=now + timedelta(days=FREEZE_DAYS),
        reason="two_no_shows",
        created_at=now,
    )


def lesson_balance(student_id):
    return LessonLedger.objects.filter(student_id=student_id).aggregate(total=Sum("delta"))["total"] or 0


def can_cancel_free(slot_start, now):
    """At least 12 hours before the slot start is free; anything later is a no-show."""
    return now <= slot_start - timedelta(hours=CANCEL_FREE_HOURS)


def offer_expired(entry, now):
    return bool(entry.offer_expires_at and now >= entry.offer_expires_at)
