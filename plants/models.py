from django.conf import settings
from django.db import models
from django.urls import reverse


class Plant(models.Model):
    """A physical manufacturing facility (e.g. an assembly plant)."""

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True, help_text="Short plant code, e.g. DET-01")
    city = models.CharField(max_length=80)
    country = models.CharField(max_length=80)
    daily_capacity = models.PositiveIntegerField(help_text="Planned vehicles per day")
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="managed_plants",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"

    def get_absolute_url(self):
        return reverse("plants:plant-detail", args=[self.pk])


class Shop(models.Model):
    """A major area inside a plant (stamping, body, paint, assembly...)."""

    class ShopType(models.TextChoices):
        STAMPING = "stamping", "Stamping / Press"
        BODY = "body", "Body in White"
        PAINT = "paint", "Paint"
        ASSEMBLY = "assembly", "General Assembly"
        POWERTRAIN = "powertrain", "Powertrain"
        QUALITY = "quality", "Quality / End of Line"

    plant = models.ForeignKey(Plant, on_delete=models.CASCADE, related_name="shops")
    name = models.CharField(max_length=120)
    shop_type = models.CharField(max_length=20, choices=ShopType.choices)
    supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="supervised_shops",
    )

    class Meta:
        ordering = ["plant", "shop_type", "name"]
        unique_together = [("plant", "name")]

    def __str__(self):
        return f"{self.plant.code} / {self.name}"

    def get_absolute_url(self):
        return reverse("plants:shop-detail", args=[self.pk])


class Shift(models.Model):
    """A recurring work shift at a plant."""

    plant = models.ForeignKey(Plant, on_delete=models.CASCADE, related_name="shifts")
    name = models.CharField(max_length=40, help_text="e.g. A-Shift, Night")
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["plant", "start_time"]
        unique_together = [("plant", "name")]

    def __str__(self):
        return f"{self.plant.code} {self.name} ({self.start_time:%H:%M}-{self.end_time:%H:%M})"
