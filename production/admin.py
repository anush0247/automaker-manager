from django.contrib import admin

from .models import DowntimeEvent, ProductionLine, ProductionLog, ProductionOrder, Station, VehicleModel


class StationInline(admin.TabularInline):
    model = Station
    extra = 0


@admin.register(VehicleModel)
class VehicleModelAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "model_year", "platform", "takt_time_seconds")
    search_fields = ("code", "name", "platform")
    list_filter = ("model_year",)


@admin.register(ProductionLine)
class ProductionLineAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "shop", "status", "target_rate_per_hour")
    list_filter = ("status", "shop__plant", "shop__shop_type")
    search_fields = ("code", "name")
    filter_horizontal = ("vehicle_models",)
    inlines = [StationInline]


@admin.register(ProductionOrder)
class ProductionOrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number", "vehicle_model", "line", "quantity_planned",
        "quantity_completed", "priority", "status", "planned_start", "planned_end",
    )
    list_filter = ("status", "priority", "line__shop__plant")
    search_fields = ("order_number",)
    date_hierarchy = "planned_start"
    readonly_fields = ("created_by", "created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(ProductionLog)
class ProductionLogAdmin(admin.ModelAdmin):
    list_display = ("date", "line", "shift", "units_produced", "units_scrapped", "units_reworked", "recorded_by")
    list_filter = ("line__shop__plant", "line", "shift")
    date_hierarchy = "date"


@admin.register(DowntimeEvent)
class DowntimeEventAdmin(admin.ModelAdmin):
    list_display = ("line", "station", "reason", "started_at", "ended_at", "reported_by")
    list_filter = ("reason", "line__shop__plant", "line")
    date_hierarchy = "started_at"
