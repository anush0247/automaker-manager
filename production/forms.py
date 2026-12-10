from django import forms

from .models import DowntimeEvent, ProductionLine, ProductionLog, ProductionOrder, Station, VehicleModel

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
DATETIME = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


class VehicleModelForm(forms.ModelForm):
    class Meta:
        model = VehicleModel
        fields = ["name", "code", "platform", "model_year", "takt_time_seconds"]


class ProductionLineForm(forms.ModelForm):
    class Meta:
        model = ProductionLine
        fields = ["shop", "name", "code", "status", "target_rate_per_hour", "vehicle_models"]
        widgets = {"vehicle_models": forms.CheckboxSelectMultiple}


class LineStatusForm(forms.ModelForm):
    class Meta:
        model = ProductionLine
        fields = ["status"]


class StationForm(forms.ModelForm):
    class Meta:
        model = Station
        fields = ["line", "sequence", "name", "cycle_time_seconds", "is_automated"]


class ProductionOrderForm(forms.ModelForm):
    class Meta:
        model = ProductionOrder
        fields = [
            "order_number", "vehicle_model", "line", "quantity_planned", "quantity_completed",
            "priority", "status", "planned_start", "planned_end", "notes",
        ]
        widgets = {"planned_start": DATE, "planned_end": DATE, "notes": forms.Textarea(attrs={"rows": 3})}


class ProductionLogForm(forms.ModelForm):
    class Meta:
        model = ProductionLog
        fields = [
            "line", "shift", "order", "date", "planned_minutes",
            "units_produced", "units_scrapped", "units_reworked", "notes",
        ]
        widgets = {"date": DATE, "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["order"].queryset = ProductionOrder.objects.exclude(
            status__in=[ProductionOrder.Status.COMPLETED, ProductionOrder.Status.CANCELLED]
        )


class DowntimeEventForm(forms.ModelForm):
    class Meta:
        model = DowntimeEvent
        fields = ["line", "station", "reason", "description", "started_at", "ended_at"]
        widgets = {
            "started_at": DATETIME,
            "ended_at": DATETIME,
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("started_at", "ended_at"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M"]
