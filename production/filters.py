import django_filters
from django import forms

from plants.models import Plant

from .models import DowntimeEvent, ProductionLine, ProductionLog, ProductionOrder


class ProductionLineFilter(django_filters.FilterSet):
    plant = django_filters.ModelChoiceFilter(field_name="shop__plant", queryset=Plant.objects.all())
    name = django_filters.CharFilter(lookup_expr="icontains", label="Name contains")

    class Meta:
        model = ProductionLine
        fields = ["plant", "status", "name"]


class ProductionOrderFilter(django_filters.FilterSet):
    plant = django_filters.ModelChoiceFilter(field_name="line__shop__plant", queryset=Plant.objects.all())
    order_number = django_filters.CharFilter(lookup_expr="icontains", label="Order # contains")
    planned_start = django_filters.DateFromToRangeFilter(
        widget=django_filters.widgets.RangeWidget(attrs={"type": "date"})
    )

    class Meta:
        model = ProductionOrder
        fields = ["plant", "line", "status", "priority", "order_number", "planned_start"]


class ProductionLogFilter(django_filters.FilterSet):
    plant = django_filters.ModelChoiceFilter(field_name="line__shop__plant", queryset=Plant.objects.all())
    date = django_filters.DateFromToRangeFilter(widget=django_filters.widgets.RangeWidget(attrs={"type": "date"}))

    class Meta:
        model = ProductionLog
        fields = ["plant", "line", "shift", "date"]


class DowntimeEventFilter(django_filters.FilterSet):
    plant = django_filters.ModelChoiceFilter(field_name="line__shop__plant", queryset=Plant.objects.all())
    open_only = django_filters.BooleanFilter(
        label="Still open only", widget=forms.CheckboxInput, method="filter_open_only"
    )

    class Meta:
        model = DowntimeEvent
        fields = ["plant", "line", "reason", "open_only"]

    def filter_open_only(self, queryset, name, value):
        # An unchecked checkbox means "show everything", not "closed only".
        return queryset.filter(ended_at__isnull=True) if value else queryset
