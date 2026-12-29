"""Reference data model after round 1 and round 2.

Round 1 adds the no-show state, a freeze record and database constraints.
Round 2 adds the waitlist and an append-only lesson ledger.
"""
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone


class Student(models.Model):
    name = models.CharField(max_length=80)
    email = models.EmailField(max_length=120, unique=True)
    # Cached value for v1 compatibility. The ledger is the accounting source
    # of truth on the reference branches; both must agree.
    lesson_balance = models.IntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["id"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # A student created with an opening balance gets one opening ledger
        # row, so balance == sum(delta) from the first moment on.
        if self.lesson_balance and not LessonLedger.objects.filter(student_id=self.pk).exists():
            LessonLedger.objects.create(
                student_id=self.pk,
                delta=self.lesson_balance,
                reason="opening",
                memo="期初课时余额",
                created_at=self.created_at,
            )

    def ledger_balance(self):
        return LessonLedger.objects.filter(student_id=self.pk).aggregate(total=Sum("delta"))["total"] or 0

    def __str__(self):
        return self.name


class Coach(models.Model):
    name = models.CharField(max_length=80)
    car_plate = models.CharField(max_length=20, unique=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Slot(models.Model):
    coach = models.ForeignKey(Coach, on_delete=models.CASCADE, related_name="slots")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["starts_at", "id"]

    @property
    def is_full(self):
        return self.bookings.filter(status="confirmed").count() >= 1

    def __str__(self):
        return f"{self.coach.name} {self.starts_at:%Y-%m-%d %H:%M}"


class Booking(models.Model):
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    STATUS_NO_SHOW = "no_show"
    STATUS_CHOICES = [
        (STATUS_CONFIRMED, "已确认"),
        (STATUS_CANCELLED, "已取消"),
        (STATUS_NO_SHOW, "爽约"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="bookings")
    slot = models.ForeignKey(Slot, on_delete=models.CASCADE, related_name="bookings")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_CONFIRMED)
    created_at = models.DateTimeField(default=timezone.now)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=Q(status="confirmed"),
                name="one_confirmed_booking_per_slot",
            ),
            models.UniqueConstraint(
                fields=["student", "slot"],
                condition=Q(status__in=["confirmed", "no_show"]),
                name="one_active_booking_per_student_slot",
            ),
        ]

    def __str__(self):
        return f"{self.student.name} -> {self.slot_id} ({self.status})"


class Freeze(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="freezes")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    reason = models.CharField(max_length=64, default="two_no_shows")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "id"]


class WaitlistEntry(models.Model):
    STATUS_WAITING = "waiting"
    STATUS_OFFERED = "offered"
    STATUS_ACCEPTED = "accepted"
    STATUS_EXPIRED = "expired"
    STATUS_WITHDRAWN = "withdrawn"
    STATUS_CHOICES = [
        (STATUS_WAITING, "候补中"),
        (STATUS_OFFERED, "待确认"),
        (STATUS_ACCEPTED, "已确认"),
        (STATUS_EXPIRED, "已过期"),
        (STATUS_WITHDRAWN, "已退出"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="waitlist_entries")
    slot = models.ForeignKey(Slot, on_delete=models.CASCADE, related_name="waitlist_entries")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_WAITING)
    created_at = models.DateTimeField(default=timezone.now)
    offered_at = models.DateTimeField(null=True, blank=True)
    offer_expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "slot"],
                condition=Q(status__in=["waiting", "offered"]),
                name="one_active_waitlist_per_student_slot",
            ),
        ]


class LessonLedger(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="ledger_entries")
    delta = models.IntegerField()
    reason = models.CharField(max_length=32)
    booking = models.ForeignKey(Booking, on_delete=models.SET_NULL, null=True, blank=True, related_name="ledger_entries")
    memo = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]
