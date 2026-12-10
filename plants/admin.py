from django.contrib import admin

from .models import Plant, Shift, Shop


class ShopInline(admin.TabularInline):
    model = Shop
    extra = 0


class ShiftInline(admin.TabularInline):
    model = Shift
    extra = 0


@admin.register(Plant)
class PlantAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "country", "daily_capacity", "manager", "is_active")
    list_filter = ("is_active", "country")
    search_fields = ("code", "name", "city")
    inlines = [ShopInline, ShiftInline]


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "plant", "shop_type", "supervisor")
    list_filter = ("shop_type", "plant")
    search_fields = ("name", "plant__code")


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("name", "plant", "start_time", "end_time")
    list_filter = ("plant",)
