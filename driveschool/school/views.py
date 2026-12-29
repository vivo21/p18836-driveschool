"""Reference JSON API and minimal server-rendered pages."""
import json

from django.http import JsonResponse
from django.shortcuts import render

from common.auth import error, require_role
from common.clock import iso, now as clock_now, parse_dt
from . import flow
from .models import Booking, Coach, LessonLedger, Slot, Student, WaitlistEntry


services = flow
rules = flow


def _body(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None


def _slot_json(slot, when):
    full = Booking.objects.filter(slot=slot, status="confirmed").exists()
    offer = (
        WaitlistEntry.objects.filter(slot=slot, status="offered", offer_expires_at__gt=when)
        .order_by("id")
        .first()
    )
    if full:
        status = "full"
    elif offer:
        status = "offered"
    else:
        status = "available"
    return {
        "id": slot.id,
        "coach_id": slot.coach_id,
        "coach_name": slot.coach.name,
        "starts_at": iso(slot.starts_at),
        "ends_at": iso(slot.ends_at),
        "is_full": full,
        "status": status,
        "active_offer_id": offer.id if offer else None,
        "waitlist_waiting_count": WaitlistEntry.objects.filter(slot=slot, status="waiting").count(),
    }


def _booking_json(booking, when):
    return {
        "id": booking.id,
        "student_id": booking.student_id,
        "student_name": booking.student.name,
        "slot_id": booking.slot_id,
        "status": booking.status,
        "created_at": iso(booking.created_at),
        "cancelled_at": iso(booking.cancelled_at),
        "slot": _slot_json(booking.slot, when),
    }


def _waitlist_json(entry, when):
    return {
        "id": entry.id,
        "student_id": entry.student_id,
        "student_name": entry.student.name,
        "slot_id": entry.slot_id,
        "status": entry.status,
        "created_at": iso(entry.created_at),
        "offered_at": iso(entry.offered_at),
        "offer_expires_at": iso(entry.offer_expires_at),
        "expired": rules.offer_expired(entry, when),
    }


def _ledger_json(entry):
    return {
        "id": entry.id,
        "student_id": entry.student_id,
        "delta": entry.delta,
        "reason": entry.reason,
        "booking_id": entry.booking_id,
        "memo": entry.memo,
        "created_at": iso(entry.created_at),
    }


def _freeze_json(freeze, when):
    return {
        "id": freeze.id,
        "student_id": freeze.student_id,
        "starts_at": iso(freeze.starts_at),
        "ends_at": iso(freeze.ends_at),
        "active": freeze.starts_at <= when < freeze.ends_at,
    }


def api_health(request):
    return JsonResponse({"ok": True, "version": "round2"})


def api_login(request):
    if request.method != "POST":
        return error("method_not_allowed", "不支持的方法。", 405)
    data = _body(request)
    if data is None:
        return error("invalid_json", "请求体不是合法 JSON。", 400)
    role = data.get("role")
    actor_id = data.get("actor_id")
    if role not in ("student", "coach") or actor_id is None:
        return error("invalid_actor", "role 与 actor_id 必填。", 400)
    request.session["actor_role"] = role
    request.session["actor_id"] = int(actor_id)
    return JsonResponse({"role": role, "actor_id": int(actor_id)})


def api_slots(request):
    when = clock_now()
    services.sweep_expired_offers(when)
    if request.method == "GET":
        slots = Slot.objects.select_related("coach").all()
        return JsonResponse({"slots": [_slot_json(slot, when) for slot in slots]})
    if request.method == "POST":
        actor_id, denied = require_role(request, "coach")
        if denied:
            return denied
        data = _body(request)
        if data is None:
            return error("invalid_json", "请求体不是合法 JSON。", 400)
        coach_id = data.get("coach_id") or actor_id
        if int(coach_id) != int(actor_id):
            return error("forbidden", "教练只能发布自己的时段。", 403)
        coach = Coach.objects.filter(pk=coach_id).first()
        if not coach:
            return error("coach_not_found", "教练不存在。", 404)
        try:
            starts_at = parse_dt(data.get("starts_at"))
            ends_at = parse_dt(data.get("ends_at"))
        except (TypeError, ValueError):
            return error("invalid_datetime", "starts_at 与 ends_at 必须是 ISO 时间。", 400)
        if ends_at <= starts_at:
            return error("invalid_time_range", "结束时间必须晚于开始时间。", 400)
        slot = Slot.objects.create(coach=coach, starts_at=starts_at, ends_at=ends_at, created_at=when)
        return JsonResponse({"slot": _slot_json(slot, when)}, status=201)
    return error("method_not_allowed", "不支持的方法。", 405)


def api_slot_detail(request, slot_id):
    if request.method != "GET":
        return error("method_not_allowed", "不支持的方法。", 405)
    when = clock_now()
    services.sweep_expired_offers(when)
    slot = Slot.objects.select_related("coach").filter(pk=slot_id).first()
    if not slot:
        return error("slot_not_found", "时段不存在。", 404)
    return JsonResponse({"slot": _slot_json(slot, when)})


def api_bookings(request):
    if request.method != "POST":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    data = _body(request)
    if data is None:
        return error("invalid_json", "请求体不是合法 JSON。", 400)
    slot_id = data.get("slot_id")
    when = clock_now()
    try:
        kind, obj = services.book_slot(actor_id, slot_id, when)
    except services.DomainError as exc:
        return error(exc.code, exc.detail, exc.status)
    except (Slot.DoesNotExist, Student.DoesNotExist):
        return error("not_found", "学员或时段不存在。", 404)
    if kind == "waitlist":
        return JsonResponse({"waitlist": _waitlist_json(obj, when), "detail": "slot_full_waitlisted"}, status=202)
    return JsonResponse({"booking": _booking_json(obj, when)}, status=201)


def api_booking_cancel(request, booking_id):
    if request.method != "POST":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    when = clock_now()
    client_now = request.headers.get("X-Client-Now")
    try:
        booking, refunded = services.cancel_booking(actor_id, booking_id, when, client_now=client_now)
    except services.DomainError as exc:
        return error(exc.code, exc.detail, exc.status)
    except Booking.DoesNotExist:
        return error("booking_not_found", "预约不存在。", 404)
    freeze = rules.active_freeze(actor_id, when)
    return JsonResponse(
        {
            "booking": _booking_json(booking, when),
            "refunded": refunded,
            "balance": rules.lesson_balance(actor_id),
            "no_show_count": rules.no_show_count(actor_id),
            "freeze": _freeze_json(freeze, when) if freeze else None,
        }
    )


def api_my_bookings(request):
    if request.method != "GET":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    when = clock_now()
    services.sweep_expired_offers(when)
    bookings = Booking.objects.select_related("student", "slot", "slot__coach").filter(student_id=actor_id)
    return JsonResponse({"bookings": [_booking_json(b, when) for b in bookings]})


def api_student_bookings(request, student_id):
    if request.method != "GET":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    if int(student_id) != int(actor_id):
        return error("forbidden", "学员不能查看他人的预约。", 403)
    when = clock_now()
    bookings = Booking.objects.select_related("student", "slot", "slot__coach").filter(student_id=student_id)
    return JsonResponse({"student_id": student_id, "bookings": [_booking_json(b, when) for b in bookings]})


def api_coach_roster(request, slot_id):
    if request.method != "GET":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "coach")
    if denied:
        return denied
    slot = Slot.objects.select_related("coach").filter(pk=slot_id).first()
    if not slot:
        return error("slot_not_found", "时段不存在。", 404)
    if slot.coach_id != actor_id:
        return error("forbidden", "教练只能查看自己时段的名单。", 403)
    when = clock_now()
    bookings = Booking.objects.select_related("student", "slot", "slot__coach").filter(slot=slot)
    return JsonResponse({"slot": _slot_json(slot, when), "roster": [_booking_json(b, when) for b in bookings]})


def api_me_balance(request):
    if request.method != "GET":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    student = Student.objects.filter(pk=actor_id).first()
    if not student:
        return error("student_not_found", "学员不存在。", 404)
    ledger_sum = rules.lesson_balance(actor_id)
    return JsonResponse(
        {
            "balance": ledger_sum,
            "ledger_sum": ledger_sum,
            "cached_balance": student.lesson_balance,
            "balanced": ledger_sum == student.lesson_balance,
        }
    )


def api_me_ledger(request):
    if request.method != "GET":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    entries = LessonLedger.objects.filter(student_id=actor_id).order_by("created_at", "id")
    return JsonResponse(
        {
            "student_id": actor_id,
            "entries": [_ledger_json(e) for e in entries],
            "balance": rules.lesson_balance(actor_id),
        }
    )


def api_waitlist_me(request):
    if request.method != "GET":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    when = clock_now()
    services.sweep_expired_offers(when)
    entries = WaitlistEntry.objects.select_related("student", "slot").filter(student_id=actor_id).order_by("created_at", "id")
    return JsonResponse({"entries": [_waitlist_json(e, when) for e in entries]})


def api_waitlist_confirm(request, entry_id):
    if request.method != "POST":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    when = clock_now()
    try:
        booking = services.confirm_offer(actor_id, entry_id, when)
    except services.DomainError as exc:
        return error(exc.code, exc.detail, exc.status)
    except WaitlistEntry.DoesNotExist:
        return error("waitlist_not_found", "候补记录不存在。", 404)
    return JsonResponse({"booking": _booking_json(booking, when)}, status=201)


def api_waitlist_withdraw(request, entry_id):
    if request.method != "POST":
        return error("method_not_allowed", "不支持的方法。", 405)
    actor_id, denied = require_role(request, "student")
    if denied:
        return denied
    when = clock_now()
    try:
        entry = services.withdraw_entry(actor_id, entry_id, when)
    except services.DomainError as exc:
        return error(exc.code, exc.detail, exc.status)
    except WaitlistEntry.DoesNotExist:
        return error("waitlist_not_found", "候补记录不存在。", 404)
    services.sweep_expired_offers(when)
    entry.refresh_from_db()
    return JsonResponse({"waitlist": _waitlist_json(entry, when)})


def api_waitlist_sweep(request):
    if request.method not in ("GET", "POST"):
        return error("method_not_allowed", "不支持的方法。", 405)
    when = clock_now()
    expired = services.sweep_expired_offers(when)
    return JsonResponse({"expired_ids": [e.id for e in expired], "now": iso(when)})


def home(request):
    when = clock_now()
    services.sweep_expired_offers(when)
    slots = Slot.objects.select_related("coach").all()
    return render(request, "school/slots.html", {"slots": [_slot_json(s, when) for s in slots]})


def my_bookings_page(request):
    return render(request, "school/my_bookings.html")


def roster_page(request, slot_id):
    slot = Slot.objects.select_related("coach").filter(pk=slot_id).first()
    return render(request, "school/roster.html", {"slot": slot})


def waitlist_page(request):
    return render(request, "school/waitlist.html")


def ledger_page(request):
    return render(request, "school/ledger.html")


def coach_slots_page(request):
    return render(request, "school/coach_slots.html")
