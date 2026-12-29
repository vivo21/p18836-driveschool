from django.contrib import admin

from .models import Booking, Coach, Freeze, LessonLedger, Slot, Student, WaitlistEntry

admin.site.register(Student)
admin.site.register(Coach)
admin.site.register(Slot)
admin.site.register(Booking)
admin.site.register(Freeze)
admin.site.register(WaitlistEntry)
admin.site.register(LessonLedger)
