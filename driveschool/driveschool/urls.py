"""URL routes for the driveschool reference branches."""
from django.contrib import admin
from django.urls import path

from school import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("me/", views.my_bookings_page, name="my-bookings-page"),
    path("waitlist/", views.waitlist_page, name="waitlist-page"),
    path("ledger/", views.ledger_page, name="ledger-page"),
    path("coach/slots/<int:slot_id>/", views.roster_page, name="roster-page"),
    path("coach/slots/", views.coach_slots_page, name="coach-slots-page"),
    path("api/health/", views.api_health, name="api-health"),
    path("api/login/", views.api_login, name="api-login"),
    path("api/slots/", views.api_slots, name="api-slots"),
    path("api/slots/<int:slot_id>/", views.api_slot_detail, name="api-slot-detail"),
    path("api/bookings/", views.api_bookings, name="api-bookings"),
    path("api/bookings/<int:booking_id>/cancel/", views.api_booking_cancel, name="api-booking-cancel"),
    path("api/me/bookings/", views.api_my_bookings, name="api-my-bookings"),
    path("api/me/ledger/", views.api_me_ledger, name="api-me-ledger"),
    path("api/me/balance/", views.api_me_balance, name="api-me-balance"),
    path("api/students/<int:student_id>/bookings/", views.api_student_bookings, name="api-student-bookings"),
    path("api/coach/slots/<int:slot_id>/roster/", views.api_coach_roster, name="api-coach-roster"),
    path("api/waitlist/me/", views.api_waitlist_me, name="api-waitlist-me"),
    path("api/waitlist/sweep/", views.api_waitlist_sweep, name="api-waitlist-sweep"),
    path("api/waitlist/<int:entry_id>/confirm/", views.api_waitlist_confirm, name="api-waitlist-confirm"),
    path("api/waitlist/<int:entry_id>/withdraw/", views.api_waitlist_withdraw, name="api-waitlist-withdraw"),
]
