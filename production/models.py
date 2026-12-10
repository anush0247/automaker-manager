from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

from plants.models import Shift, Shop


class VehicleModel(models.Model):
    """A vehicle model/variant that can be built on a line."""

    name = models.CharField(max_length=80)
    code = models.CharField(max_length=20, unique=True)
    platform = models.CharField(max_length=40, blank=True)
    model_year = models.PositiveIntegerField()
    takt_time_seconds = models.PositiveIntegerField(
        help_text="Target time between finished vehicles, in seconds"
    )

    class Meta:
        ordering = ["-model_year", "name"]

    def __str__(self):
        return f"{self.name} {self.model_year} ({self.code})"

    def get_absolute_url(self):
        return reverse("production:vehiclemodel-list")


class ProductionLine(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        IDLE = "idle", "Idle"
        MAINTENANCE = "maintenance", "Planned maintenance"
        DOWN = "down", "Down"

    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="lines")
    name = models.CharField(max_length=80)
    code = models.CharField(max_length=20, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IDLE)
    target_rate_per_hour = models.PositiveIntegerField(help_text="Planned units per hour")
    vehicle_models = models.ManyToManyField(VehicleModel, blank=True, related_name="lines")

    class Meta:
        ordering = ["shop__plant__code", "code"]
        permissions = [("change_line_status", "Can change production line status")]

    def __str__(self):
        return f"{self.code} - {self.name}"

    @property
    def plant(self):
        return self.shop.plant

    def get_absolute_url(self):
        return reverse("production:line-detail", args=[self.pk])


class Station(models.Model):
    """A work station along a production line."""

    line = models.ForeignKey(ProductionLine, on_delete=models.CASCADE, related_name="stations")
    sequence = models.PositiveIntegerField()
    name = models.CharField(max_length=80)
    cycle_time_seconds = models.PositiveIntegerField()
    is_automated = models.BooleanField(default=False)

    class Meta:
        ordering = ["line", "sequence"]
        unique_together = [("line", "sequence")]

    def __str__(self):
        return f"{self.line.code}-{self.sequence:03d} {self.name}"


class ProductionOrder(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        RELEASED = "released", "Released"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        ON_HOLD = "on_hold", "On hold"
        CANCELLED = "cancelled", "Cancelled"

    class Priority(models.IntegerChoices):
        LOW = 1, "Low"
        NORMAL = 2, "Normal"
        HIGH = 3, "High"
        URGENT = 4, "Urgent"

    order_number = models.CharField(max_length=30, unique=True)
    vehicle_model = models.ForeignKey(VehicleModel, on_delete=models.PROTECT, related_name="orders")
    line = models.ForeignKey(ProductionLine, on_delete=models.PROTECT, related_name="orders")
    quantity_planned = models.PositiveIntegerField()
    quantity_completed = models.PositiveIntegerField(default=0)
    priority = models.IntegerField(choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    planned_start = models.DateField()
    planned_end = models.DateField()
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="production_orders",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-priority", "planned_start"]
        permissions = [("release_productionorder", "Can release production orders")]

    def __str__(self):
        return self.order_number

    def clean(self):
        if self.planned_end and self.planned_start and self.planned_end < self.planned_start:
            raise ValidationError({"planned_end": "Planned end cannot be before planned start."})
        if self.quantity_completed > self.quantity_planned:
            raise ValidationError({"quantity_completed": "Completed cannot exceed planned quantity."})
        if (
            self.line_id
            and self.vehicle_model_id
            and self.line.vehicle_models.exists()
            and not self.line.vehicle_models.filter(pk=self.vehicle_model_id).exists()
        ):
            raise ValidationError({"vehicle_model": "This line is not configured for that vehicle model."})

    @property
    def progress_percent(self):
        if not self.quantity_planned:
            return 0
        return round(100 * self.quantity_completed / self.quantity_planned)

    @property
    def is_overdue(self):
        return (
            self.status not in (self.Status.COMPLETED, self.Status.CANCELLED)
            and self.planned_end < timezone.localdate()
        )

    def get_absolute_url(self):
        return reverse("production:order-detail", args=[self.pk])


class ProductionLog(models.Model):
    """Output recorded for one line during one shift on one date."""

    line = models.ForeignKey(ProductionLine, on_delete=models.CASCADE, related_name="logs")
    shift = models.ForeignKey(Shift, on_delete=models.PROTECT, related_name="logs")
    order = models.ForeignKey(
        ProductionOrder, null=True, blank=True, on_delete=models.SET_NULL, related_name="logs"
    )
    date = models.DateField(default=timezone.localdate)
    planned_minutes = models.PositiveIntegerField(default=480, help_text="Planned run time this shift")
    units_produced = models.PositiveIntegerField(default=0)
    units_scrapped = models.PositiveIntegerField(default=0)
    units_reworked = models.PositiveIntegerField(default=0)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="production_logs"
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "line"]
        unique_together = [("line", "shift", "date")]

    def __str__(self):
        return f"{self.line.code} {self.date} {self.shift.name}"

    def clean(self):
        if self.units_scrapped > self.units_produced:
            raise ValidationError({"units_scrapped": "Scrapped units cannot exceed units produced."})
        if self.shift_id and self.line_id and self.shift.plant_id != self.line.shop.plant_id:
            raise ValidationError({"shift": "Shift belongs to a different plant than the line."})

    @property
    def good_units(self):
        return self.units_produced - self.units_scrapped

    @property
    def first_pass_yield(self):
        """Share of units that were neither scrapped nor reworked."""
        if not self.units_produced:
            return None
        good_first_time = self.units_produced - self.units_scrapped - self.units_reworked
        return round(100 * max(good_first_time, 0) / self.units_produced, 1)

    @property
    def downtime_minutes(self):
        events = DowntimeEvent.objects.filter(line=self.line, started_at__date=self.date)
        return sum(e.duration_minutes for e in events)

    @property
    def availability(self):
        if not self.planned_minutes:
            return None
        run = max(self.planned_minutes - self.downtime_minutes, 0)
        return round(100 * run / self.planned_minutes, 1)

    @property
    def attainment(self):
        """Good units vs. the line's target for the planned minutes."""
        target = self.line.target_rate_per_hour * self.planned_minutes / 60
        if not target:
            return None
        return round(100 * self.good_units / target, 1)


class DowntimeEvent(models.Model):
    class Reason(models.TextChoices):
        BREAKDOWN = "breakdown", "Equipment breakdown"
        MATERIAL = "material", "Material shortage"
        QUALITY = "quality", "Quality hold"
        CHANGEOVER = "changeover", "Changeover"
        PLANNED = "planned", "Planned maintenance"
        STAFFING = "staffing", "Staffing"
        OTHER = "other", "Other"

    line = models.ForeignKey(ProductionLine, on_delete=models.CASCADE, related_name="downtime_events")
    station = models.ForeignKey(
        Station, null=True, blank=True, on_delete=models.SET_NULL, related_name="downtime_events"
    )
    reason = models.CharField(max_length=20, choices=Reason.choices)
    description = models.TextField(blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True, help_text="Leave empty while still down")
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="downtime_reports"
    )

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.line.code} {self.get_reason_display()} @ {self.started_at:%Y-%m-%d %H:%M}"

    def clean(self):
        if self.ended_at and self.started_at and self.ended_at < self.started_at:
            raise ValidationError({"ended_at": "End time cannot be before start time."})
        if self.station_id and self.line_id and self.station.line_id != self.line_id:
            raise ValidationError({"station": "Station is not on the selected line."})

    @property
    def is_open(self):
        return self.ended_at is None

    @property
    def duration(self):
        end = self.ended_at or timezone.now()
        return max(end - self.started_at, timedelta(0))

    @property
    def duration_minutes(self):
        return round(self.duration.total_seconds() / 60)

    def get_absolute_url(self):
        return reverse("production:downtime-list")
