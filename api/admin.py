from django.contrib import admin

from api.models import Asset, Facility, SensorReading


@admin.register(Facility)
class FacilityAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "location", "status")
    search_fields = ("code", "name", "location")
    list_filter = ("status",)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ("name", "facility", "asset_type", "status")
    search_fields = ("name", "facility__name")
    list_filter = ("asset_type", "status", "facility")


@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = ("metric_name", "value", "unit", "asset", "facility", "timestamp", "quality")
    search_fields = ("metric_name", "asset__name", "facility__name")
    list_filter = ("metric_name", "facility", "quality")
    date_hierarchy = "timestamp"
