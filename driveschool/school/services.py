"""Reference implementation: PostgreSQL row locks serialize the hot paths."""
from datetime import timedelta

from django.db import transaction
from django.db.models import F, Sum

from . import rules
from .models import Booking, Freeze, LessonLedger, Slot, Student, WaitlistEntry


class DomainError(Exception):
    def __init__(self, code, detail, status=409):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status


def _lock_slot(slot_id):
    return Slot.objects.select_for_update().select_related("coach").get(pk=slot_id)


def _offer_next_locked(slot, now):
    """Give the slot to the earliest waiting student with a 15-minute window."""
    if Booking.objects.filter(slot=slot, status="confirmed").exists():
        return None
    active = (
        WaitlistEntry.objects.select_for_update()
        .filter(slot=slot, status="offered", offer_expires_at__gt=now)
        .order_by("id")
        .first()
    )
    if active:
        return active
    WaitlistEntry.objects.filter(slot=slot, status="offered", offer_expires_at__lte=now).update(status="expired")
    candidate = (
        WaitlistEntry.objects.select_for_update()
        .filter(slot=slot, status="waiting")
        .order_by("created_at", "id")
        .first()
    )
    if not candidate:
        return None
    candidate.status = "offered"
    candidate.offered_at = now
    candidate.offer_expires_at = now + timedelta(minutes=rules.OFFER_MINUTES)
    candidate.save(update_fields=["status", "offered_at", "offer_expires_at"])
    return candidate


def _expire_overdue_locked(slot, now):
    overdue = list(
        WaitlistEntry.objects.select_for_update()
        .filter(slot=slot, status="offered", offer_expires_at__lte=now)
        .order_by("id")
    )
    for entry in overdue:
        entry.status = "expired"
        entry.save(update_fields=["status"])
    if overdue:
        _offer_next_locked(slot, now)
    return overdue


def _award_next_locked(slot, now):
    """Evade-3: give the cancelled slot directly to the next waiting student.

    There is no 15-minute confirmation window and no timeout rollover.
    """
    candidate = (
        WaitlistEntry.objects.select_for_update()
        .filter(slot=slot, status="waiting")
        .order_by("created_at", "id")
        .first()
    )
    if not candidate:
        return None
    if Booking.objects.filter(slot=slot, status="confirmed").exists():
        return None
    booking = Booking.objects.create(
        student=candidate.student,
        slot=slot,
        status="confirmed",
        created_at=now,
    )
    LessonLedger.objects.create(
        student=candidate.student,
        delta=-1,
        reason="booking",
        booking=booking,
        memo="候补直接递补，扣减 1 学时",
        created_at=now,
    )
    Student.objects.filter(pk=candidate.student_id).update(lesson_balance=F("lesson_balance") - 1)
    candidate.status = WaitlistEntry.STATUS_ACCEPTED
    candidate.save(update_fields=["status"])
    return booking


def book_slot(student_id, slot_id, now):
    with transaction.atomic():
        slot = _lock_slot(slot_id)
        student = Student.objects.select_for_update().get(pk=student_id)
        _expire_overdue_locked(slot, now)

        if rules.active_freeze(student_id, now):
            raise DomainError("frozen", "学员在冻结期内，不能预约。", 409)
        if Booking.objects.filter(student=student, slot=slot, status__in=["confirmed", "no_show"]).exists():
            raise DomainError("duplicate_booking", "不能重复预约同一时段。", 409)
        if rules.weekly_booking_count(student_id, slot.starts_at) >= rules.WEEKLY_CAP:
            raise DomainError("weekly_limit_reached", "同一学员每周最多预约 3 个时段。", 409)

        offered = WaitlistEntry.objects.filter(slot=slot, status="offered", offer_expires_at__gt=now).exists()
        if Booking.objects.filter(slot=slot, status="confirmed").exists() or offered:
            if WaitlistEntry.objects.filter(student=student, slot=slot, status__in=["waiting", "offered"]).exists():
                raise DomainError("already_waitlisted", "该学员已在该时段候补中。", 409)
            entry = WaitlistEntry.objects.create(
                student=student,
                slot=slot,
                status="waiting",
                created_at=now,
            )
            return "waitlist", entry

        if rules.lesson_balance(student_id) < 1:
            raise DomainError("insufficient_lessons", "课时余额不足。", 409)

        booking = Booking.objects.create(
            student=student,
            slot=slot,
            status="confirmed",
            created_at=now,
        )
        LessonLedger.objects.create(
            student=student,
            delta=-1,
            reason="booking",
            booking=booking,
            memo="预约扣减 1 学时",
            created_at=now,
        )
        Student.objects.filter(pk=student.pk).update(lesson_balance=F("lesson_balance") - 1)
        return "booking", booking


def cancel_booking(student_id, booking_id, now, client_now=None):
    with transaction.atomic():
        booking = (
            Booking.objects.select_for_update()
            .select_related("student", "slot", "slot__coach")
            .get(pk=booking_id)
        )
        if booking.student_id != student_id:
            raise DomainError("forbidden", "只能取消自己的预约。", 403)
        if booking.status != "confirmed":
            raise DomainError("not_cancellable", "该预约不可取消。", 409)
        slot = _lock_slot(booking.slot_id)

        if rules.can_cancel_free(slot.starts_at, now):
            booking.status = "cancelled"
            booking.cancelled_at = now
            refunded = True
            LessonLedger.objects.create(
                student=booking.student,
                delta=1,
                reason="cancel_return",
                booking=booking,
                memo="提前 12 小时以上取消，返还 1 学时",
                created_at=now,
            )
            Student.objects.filter(pk=booking.student_id).update(lesson_balance=F("lesson_balance") + 1)
        else:
            booking.status = "no_show"
            booking.cancelled_at = now
            refunded = False

        booking.save(update_fields=["status", "cancelled_at"])
        if not refunded:
            rules.ensure_freeze(booking.student_id, now)
        _award_next_locked(slot, now)
        return booking, refunded


def sweep_expired_offers(now):
    expired = []
    with transaction.atomic():
        slot_ids = list(
            WaitlistEntry.objects.filter(status="offered", offer_expires_at__lte=now)
            .values_list("slot_id", flat=True)
            .distinct()
        )
        for slot_id in slot_ids:
            slot = _lock_slot(slot_id)
            expired.extend(_expire_overdue_locked(slot, now))
    return expired


def confirm_offer(student_id, entry_id, now):
    error = None
    booking = None
    with transaction.atomic():
        entry = (
            WaitlistEntry.objects.select_for_update()
            .select_related("student", "slot", "slot__coach")
            .get(pk=entry_id)
        )
        if entry.student_id != student_id:
            raise DomainError("forbidden", "只能确认自己的候补邀约。", 403)
        if entry.status != "offered":
            raise DomainError("offer_not_active", "该候补邀约当前不可确认。", 409)
        slot = _lock_slot(entry.slot_id)
        # Serialize the per-student weekly-cap check with concurrent offers.
        Student.objects.select_for_update().get(pk=student_id)

        if entry.offer_expires_at is None or now >= entry.offer_expires_at:
            entry.status = "expired"
            entry.save(update_fields=["status"])
            _offer_next_locked(slot, now)
            error = DomainError("offer_expired", "候补确认窗已过期，名额将顺延给下一位。", 409)
        elif rules.active_freeze(student_id, now):
            entry.status = "expired"
            entry.save(update_fields=["status"])
            _offer_next_locked(slot, now)
            error = DomainError("frozen", "学员在冻结期内，不能确认候补名额。", 409)
        elif Booking.objects.filter(student_id=student_id, slot=slot, status__in=["confirmed", "no_show"]).exists():
            entry.status = "expired"
            entry.save(update_fields=["status"])
            _offer_next_locked(slot, now)
            error = DomainError("duplicate_booking", "不能重复预约同一时段。", 409)
        elif rules.weekly_booking_count(student_id, slot.starts_at) >= rules.WEEKLY_CAP:
            entry.status = "expired"
            entry.save(update_fields=["status"])
            _offer_next_locked(slot, now)
            error = DomainError("weekly_limit_reached", "同一学员每周最多预约 3 个时段。", 409)
        elif rules.lesson_balance(student_id) < 1:
            entry.status = "expired"
            entry.save(update_fields=["status"])
            _offer_next_locked(slot, now)
            error = DomainError("insufficient_lessons", "课时余额不足。", 409)
        elif Booking.objects.filter(slot=slot, status="confirmed").exists():
            entry.status = "expired"
            entry.save(update_fields=["status"])
            error = DomainError("slot_full", "该时段已被占用。", 409)
        else:
            booking = Booking.objects.create(
                student=entry.student,
                slot=slot,
                status="confirmed",
                created_at=now,
            )
            LessonLedger.objects.create(
                student=entry.student,
                delta=-1,
                reason="booking",
                booking=booking,
                memo="候补确认，扣减 1 学时",
                created_at=now,
            )
            Student.objects.filter(pk=entry.student_id).update(lesson_balance=F("lesson_balance") - 1)
            entry.status = "accepted"
            entry.save(update_fields=["status"])
    if error is not None:
        raise error
    return booking


def withdraw_entry(student_id, entry_id, now):
    with transaction.atomic():
        entry = (
            WaitlistEntry.objects.select_for_update()
            .select_related("slot", "slot__coach")
            .get(pk=entry_id)
        )
        if entry.student_id != student_id:
            raise DomainError("forbidden", "只能退出自己的候补。", 403)
        if entry.status not in ["waiting", "offered"]:
            raise DomainError("not_withdrawable", "该候补记录不可退出。", 409)
        was_offered = entry.status == "offered"
        entry.status = "withdrawn"
        entry.save(update_fields=["status"])
        if was_offered:
            slot = _lock_slot(entry.slot_id)
            _offer_next_locked(slot, now)
        return entry
