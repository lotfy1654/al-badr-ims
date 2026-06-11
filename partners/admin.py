from django.contrib import admin

from .models import Partner


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ('name', 'type', 'phone', 'is_active')
    list_filter = ('type', 'is_active')
    search_fields = ('name', 'phone')

# Register your models here.
