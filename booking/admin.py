from django.contrib import admin

# Register your models here.
from .models import Lab, Researcher, Equipment, Booking

admin.site.register(Lab)
admin.site.register(Researcher)
admin.site.register(Equipment)
admin.site.register(Booking)