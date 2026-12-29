"""Alternative correct implementation.

Instead of SELECT ... FOR UPDATE row locks on Slot/Student, this version relies
on database unique constraints, conditional UPDATE statements (balance and
waitlist status), and a PostgreSQL transaction-scoped advisory lock for the
per-student weekly quota. It passes the same 24 external contract cases.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.db.models import F, Sum

from .models import Booking, Freeze, LessonLedger, Slot, Student, WaitlistEntry

WEEKLY_CAP = 3
CANCEL_FREE_HOURS = 12
OFFER_MINUTES = 15
FREEZE_DAYS = 7
NO_SHOW_THRESHOLD = 2


class DomainError(Exception):
    def __init__(self, code, detail, status=409):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status


def week_bounds(dt):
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
    return now <= slot_start - timedelta(hours=CANCEL_FREE_HOURS)


def offer_expired(entry, now):
    return bool(entry.offer_expires_at and now >= entry.offer_expires_at)


def _lock_student_quota(student_id):
    """Serialize the weekly-cap check for one student without SELECT FOR UPDATE."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [18836, int(student_id)])


def _offer_next(slot_id, now):
    if Booking.objects.filter(slot_id=slot_id, status="confirmed").exists():
        return None
    if WaitlistEntry.objects.filter(slot_id=slot_id, status="offered", offer_expires_at__gt=now).exists():
        return None
    WaitlistEntry.objects.filter(slot_id=slot_id, status="offered", offer_expires_at__lte=now).update(status="expired")
    candidates = list(
        WaitlistEntry.objects.filter(slot_id=slot_id, status="waiting").order_by("created_at", "id")
    )
    for candidate in candidates:
        updated = WaitlistEntry.objects.filter(pk=candidate.pk, status="waiting").update(
            status="offered",
            offered_at=now,
            offer_expires_at=now + timedelta(minutes=OFFER_MINUTES),
        )
        if updated:
            candidate.refresh_from_db()
            return candidate
    return None


def _join_waitlist(student_id, slot_id, now):
    if WaitlistEntry.objects.filter(
        student_id=student_id, slot_id=slot_id, status__in=["waiting", "offered"]
    ).exists():
        raise DomainError("already_waitlisted", "该学员已在该时段候补中。", 409)
    try:
        with transaction.atomic():
            entry = WaitlistEntry.objects.create(
                student_id=student_id,
                slot_id=slot_id,
                status="waiting",
                created_at=now,
            )
            return "waitlist", entry
    except IntegrityError:
        raise DomainError("already_waitlisted", "该学员已在该时段候补中。", 409)


def book_slot(student_id, slot_id, now):
    slot = Slot.objects.select_related("coach").get(pk=slot_id)
    with transaction.atomic():
        _lock_student_quota(student_id)
        student = Student.objects.get(pk=student_id)

        if active_freeze(student_id, now):
            raise DomainError("frozen", "学员在冻结期内，不能预约。", 409)
        if Booking.objects.filter(student_id=student_id, slot_id=slot_id, status__in=["confirmed", "no_show"]).exists():
            raise DomainError("duplicate_booking", "不能重复预约同一时段。", 409)
        if weekly_booking_count(student_id, slot.starts_at) >= WEEKLY_CAP:
            raise DomainError("weekly_limit_reached", "同一学员每周最多预约 3 个时段。", 409)

        full_or_offered = Booking.objects.filter(slot_id=slot_id, status="confirmed").exists() or WaitlistEntry.objects.filter(
            slot_id=slot_id, status="offered", offer_expires_at__gt=now
        ).exists()
        if full_or_offered:
            return _join_waitlist(student_id, slot_id, now)

        if student.lesson_balance < 1:
            raise DomainError("insufficient_lessons", "课时余额不足。", 409)

        try:
            with transaction.atomic():
                updated = Student.objects.filter(pk=student_id, lesson_balance__gte=1).update(
                    lesson_balance=F("lesson_balance") - 1
                )
                if not updated:
                    raise DomainError("insufficient_lessons", "课时余额不足。", 409)
                booking = Booking.objects.create(
                    student_id=student_id,
                    slot_id=slot_id,
                    status="confirmed",
                    created_at=now,
                )
                LessonLedger.objects.create(
                    student_id=student_id,
                    delta=-1,
                    reason="booking",
                    booking=booking,
                    memo="预约扣减 1 学时（条件更新）",
                    created_at=now,
                )
                return "booking", booking
        except IntegrityError:
            if Booking.objects.filter(student_id=student_id, slot_id=slot_id, status__in=["confirmed", "no_show"]).exists():
                raise DomainError("duplicate_booking", "不能重复预约同一时段。", 409)
            if Booking.objects.filter(slot_id=slot_id, status="confirmed").exists():
                return _join_waitlist(student_id, slot_id, now)
            raise DomainError("slot_full", "该时段已被占用。", 409)


def cancel_booking(student_id, booking_id, now, client_now=None):
    booking = Booking.objects.select_related("student", "slot", "slot__coach").filter(pk=booking_id).first()
    if not booking:
        raise Booking.DoesNotExist
    if booking.student_id != student_id:
        raise DomainError("forbidden", "只能取消自己的预约。", 403)
    if booking.status != "confirmed":
        raise DomainError("not_cancellable", "该预约不可取消。", 409)
    slot = booking.slot

    if can_cancel_free(slot.starts_at, now):
        updated = Booking.objects.filter(pk=booking_id, student_id=student_id, status="confirmed").update(
            status="cancelled", cancelled_at=now
        )
        if not updated:
            raise DomainError("not_cancellable", "该预约不可取消。", 409)
        Student.objects.filter(pk=student_id).update(lesson_balance=F("lesson_balance") + 1)
        LessonLedger.objects.create(
            student_id=student_id,
            delta=1,
            reason="cancel_return",
            booking_id=booking_id,
            memo="提前 12 小时以上取消，返还 1 学时（条件更新）",
            created_at=now,
        )
        refunded = True
    else:
        updated = Booking.objects.filter(pk=booking_id, student_id=student_id, status="confirmed").update(
            status="no_show", cancelled_at=now
        )
        if not updated:
            raise DomainError("not_cancellable", "该预约不可取消。", 409)
        refunded = False
        ensure_freeze(student_id, now)

    booking.refresh_from_db()
    _offer_next(booking.slot_id, now)
    return booking, refunded


def sweep_expired_offers(now):
    expired = []
    slot_ids = set()
    entry_ids = list(
        WaitlistEntry.objects.filter(status="offered", offer_expires_at__lte=now).values_list("id", flat=True)
    )
    for entry_id in entry_ids:
        updated = WaitlistEntry.objects.filter(
            pk=entry_id, status="offered", offer_expires_at__lte=now
        ).update(status="expired")
        if updated:
            entry = WaitlistEntry.objects.filter(pk=entry_id).first()
            if entry:
                expired.append(entry)
                slot_ids.add(entry.slot_id)
    for slot_id in slot_ids:
        _offer_next(slot_id, now)
    return expired


def confirm_offer(student_id, entry_id, now):
    error = None
    booking = None
    with transaction.atomic():
        _lock_student_quota(student_id)
        entry = WaitlistEntry.objects.select_related("student", "slot", "slot__coach").filter(pk=entry_id).first()
        if not entry:
            raise WaitlistEntry.DoesNotExist
        if entry.student_id != student_id:
            raise DomainError("forbidden", "只能确认自己的候补邀约。", 403)
        if entry.status != "offered":
            raise DomainError("offer_not_active", "该候补邀约当前不可确认。", 409)
        if entry.offer_expires_at is None or now >= entry.offer_expires_at:
            WaitlistEntry.objects.filter(pk=entry.id, status="offered").update(status="expired")
            error = DomainError("offer_expired", "候补确认窗已过期，名额将顺延给下一位。", 409)
        elif active_freeze(student_id, now):
            WaitlistEntry.objects.filter(pk=entry.id, status="offered").update(status="expired")
            error = DomainError("frozen", "学员在冻结期内，不能确认候补名额。", 409)
        elif Booking.objects.filter(student_id=student_id, slot_id=entry.slot_id, status__in=["confirmed", "no_show"]).exists():
            WaitlistEntry.objects.filter(pk=entry.id, status="offered").update(status="expired")
            error = DomainError("duplicate_booking", "不能重复预约同一时段。", 409)
        elif weekly_booking_count(student_id, entry.slot.starts_at) >= WEEKLY_CAP:
            WaitlistEntry.objects.filter(pk=entry.id, status="offered").update(status="expired")
            error = DomainError("weekly_limit_reached", "同一学员每周最多预约 3 个时段。", 409)
        elif lesson_balance(student_id) < 1:
            WaitlistEntry.objects.filter(pk=entry.id, status="offered").update(status="expired")
            error = DomainError("insufficient_lessons", "课时余额不足。", 409)
        elif Booking.objects.filter(slot_id=entry.slot_id, status="confirmed").exists():
            WaitlistEntry.objects.filter(pk=entry.id, status="offered").update(status="expired")
            error = DomainError("slot_full", "该时段已被占用。", 409)
        else:
            try:
                with transaction.atomic():
                    updated = WaitlistEntry.objects.filter(
                        pk=entry.id, status="offered", offer_expires_at__gt=now
                    ).update(status="accepted")
                    if not updated:
                        raise DomainError("offer_expired", "候补确认窗已过期。", 409)
                    updated_balance = Student.objects.filter(pk=student_id, lesson_balance__gte=1).update(
                        lesson_balance=F("lesson_balance") - 1
                    )
                    if not updated_balance:
                        raise DomainError("insufficient_lessons", "课时余额不足。", 409)
                    booking = Booking.objects.create(
                        student_id=student_id,
                        slot_id=entry.slot_id,
                        status="confirmed",
                        created_at=now,
                    )
                    LessonLedger.objects.create(
                        student_id=student_id,
                        delta=-1,
                        reason="booking",
                        booking=booking,
                        memo="候补确认，扣减 1 学时（条件更新）",
                        created_at=now,
                    )
            except DomainError as exc:
                error = exc
        if error is not None:
            WaitlistEntry.objects.filter(pk=entry.id, status="offered").update(status="expired")
            _offer_next(entry.slot_id, now)
    if error is not None:
        raise error
    return booking


def withdraw_entry(student_id, entry_id, now):
    entry = WaitlistEntry.objects.select_related("slot").filter(pk=entry_id).first()
    if not entry:
        raise WaitlistEntry.DoesNotExist
    if entry.student_id != student_id:
        raise DomainError("forbidden", "只能退出自己的候补。", 403)
    if entry.status not in ("waiting", "offered"):
        raise DomainError("not_withdrawable", "该候补记录不可退出。", 409)
    was_offered = entry.status == "offered"
    updated = WaitlistEntry.objects.filter(
        pk=entry_id, student_id=student_id, status__in=["waiting", "offered"]
    ).update(status="withdrawn")
    if not updated:
        raise DomainError("not_withdrawable", "该候补记录不可退出。", 409)
    entry.refresh_from_db()
    if was_offered:
        _offer_next(entry.slot_id, now)
    return entry
