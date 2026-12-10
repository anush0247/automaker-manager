from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView
from django.views.generic.detail import SingleObjectMixin
from django_filters.views import FilterView

from core.mixins import DeletePageMixin, FormPageMixin, SecuredMixin
from plants.models import Plant

from .filters import DowntimeEventFilter, ProductionLineFilter, ProductionLogFilter, ProductionOrderFilter
from .forms import (
    DowntimeEventForm, LineStatusForm, ProductionLineForm, ProductionLogForm,
    ProductionOrderForm, StationForm, VehicleModelForm,
)
from .models import DowntimeEvent, ProductionLine, ProductionLog, ProductionOrder, Station, VehicleModel


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "production/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = timezone.localdate()
        week_ago = today - timedelta(days=6)

        lines = ProductionLine.objects.all()
        status_counts = dict(lines.values_list("status").annotate(n=Count("id")))
        active_statuses = [
            ProductionOrder.Status.RELEASED, ProductionOrder.Status.IN_PROGRESS, ProductionOrder.Status.ON_HOLD
        ]
        today_logs = ProductionLog.objects.filter(date=today)
        today_totals = today_logs.aggregate(produced=Sum("units_produced"), scrapped=Sum("units_scrapped"))

        ctx.update(
            {
                "today": today,
                "plant_count": Plant.objects.filter(is_active=True).count(),
                "line_count": lines.count(),
                "status_counts": [
                    (label, status_counts.get(value, 0), value) for value, label in ProductionLine.Status.choices
                ],
                "units_today": today_totals["produced"] or 0,
                "scrap_today": today_totals["scrapped"] or 0,
                "active_orders": ProductionOrder.objects.filter(status__in=active_statuses).count(),
                "overdue_orders": ProductionOrder.objects.filter(planned_end__lt=today)
                .exclude(status__in=[ProductionOrder.Status.COMPLETED, ProductionOrder.Status.CANCELLED])
                .select_related("line", "vehicle_model")[:10],
                "open_downtime": DowntimeEvent.objects.filter(ended_at__isnull=True)
                .select_related("line", "station"),
                "weekly_output": ProductionLog.objects.filter(date__range=(week_ago, today))
                .values("date")
                .annotate(produced=Sum("units_produced"), good=Sum(F("units_produced") - F("units_scrapped")))
                .order_by("date"),
                "plants": Plant.objects.filter(is_active=True).annotate(
                    running=Count(
                        "shops__lines",
                        filter=Q(shops__lines__status=ProductionLine.Status.RUNNING),
                        distinct=True,
                    ),
                    total_lines=Count("shops__lines", distinct=True),
                    units_today=Sum("shops__lines__logs__units_produced", filter=Q(shops__lines__logs__date=today)),
                ),
            }
        )
        max_output = max([d["produced"] or 0 for d in ctx["weekly_output"]] or [0])
        ctx["weekly_max"] = max_output or 1
        return ctx


# ---- Vehicle models ---------------------------------------------------------
class VehicleModelListView(SecuredMixin, ListView):
    model = VehicleModel
    permission_required = "production.view_vehiclemodel"
    paginate_by = 25

    def get_queryset(self):
        return VehicleModel.objects.annotate(line_count=Count("lines")).order_by("-model_year", "name")


class VehicleModelCreateView(FormPageMixin, CreateView):
    model = VehicleModel
    form_class = VehicleModelForm
    permission_required = "production.add_vehiclemodel"


class VehicleModelUpdateView(FormPageMixin, UpdateView):
    model = VehicleModel
    form_class = VehicleModelForm
    permission_required = "production.change_vehiclemodel"


class VehicleModelDeleteView(DeletePageMixin, DeleteView):
    model = VehicleModel
    permission_required = "production.delete_vehiclemodel"
    success_url = reverse_lazy("production:vehiclemodel-list")


# ---- Production lines -------------------------------------------------------
class ProductionLineListView(SecuredMixin, FilterView):
    model = ProductionLine
    filterset_class = ProductionLineFilter
    permission_required = "production.view_productionline"
    template_name = "production/productionline_list.html"
    paginate_by = 25

    def get_queryset(self):
        return ProductionLine.objects.select_related("shop__plant").annotate(station_count=Count("stations")).order_by("shop__plant__code", "code")


class ProductionLineDetailView(SecuredMixin, DetailView):
    model = ProductionLine
    permission_required = "production.view_productionline"

    def get_queryset(self):
        return ProductionLine.objects.select_related("shop__plant").prefetch_related("vehicle_models")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        line = self.object
        ctx["stations"] = line.stations.all()
        ctx["recent_logs"] = line.logs.select_related("shift")[:10]
        ctx["open_orders"] = line.orders.exclude(
            status__in=[ProductionOrder.Status.COMPLETED, ProductionOrder.Status.CANCELLED]
        ).select_related("vehicle_model")
        ctx["downtime"] = line.downtime_events.select_related("station")[:10]
        ctx["status_form"] = LineStatusForm(instance=line)
        return ctx


class ProductionLineCreateView(FormPageMixin, CreateView):
    model = ProductionLine
    form_class = ProductionLineForm
    permission_required = "production.add_productionline"

    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get("shop"):
            initial["shop"] = self.request.GET["shop"]
        return initial


class ProductionLineUpdateView(FormPageMixin, UpdateView):
    model = ProductionLine
    form_class = ProductionLineForm
    permission_required = "production.change_productionline"


class ProductionLineDeleteView(DeletePageMixin, DeleteView):
    model = ProductionLine
    permission_required = "production.delete_productionline"
    success_url = reverse_lazy("production:line-list")


class LineStatusUpdateView(SecuredMixin, SingleObjectMixin, View):
    """POST-only quick status change, guarded by a custom permission."""

    model = ProductionLine
    permission_required = "production.change_line_status"
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        line = self.get_object()
        form = LineStatusForm(request.POST, instance=line)
        if form.is_valid():
            form.save()
            messages.success(request, f"{line.code} is now {line.get_status_display().lower()}.")
        else:
            messages.error(request, "Invalid status.")
        return redirect(line)


# ---- Stations ---------------------------------------------------------------
class StationSuccessMixin:
    def get_success_url(self):
        return reverse("production:line-detail", args=[self.object.line_id])


class StationCreateView(StationSuccessMixin, FormPageMixin, CreateView):
    model = Station
    form_class = StationForm
    permission_required = "production.add_station"

    def get_initial(self):
        initial = super().get_initial()
        line_id = self.request.GET.get("line")
        if line_id:
            initial["line"] = line_id
            last = Station.objects.filter(line_id=line_id).order_by("-sequence").first()
            initial["sequence"] = (last.sequence + 10) if last else 10
        return initial


class StationUpdateView(StationSuccessMixin, FormPageMixin, UpdateView):
    model = Station
    form_class = StationForm
    permission_required = "production.change_station"


class StationDeleteView(StationSuccessMixin, DeletePageMixin, DeleteView):
    model = Station
    permission_required = "production.delete_station"


# ---- Production orders ------------------------------------------------------
class ProductionOrderListView(SecuredMixin, FilterView):
    model = ProductionOrder
    filterset_class = ProductionOrderFilter
    permission_required = "production.view_productionorder"
    template_name = "production/productionorder_list.html"
    paginate_by = 25

    def get_queryset(self):
        return ProductionOrder.objects.select_related("vehicle_model", "line__shop__plant")


class ProductionOrderDetailView(SecuredMixin, DetailView):
    model = ProductionOrder
    permission_required = "production.view_productionorder"

    def get_queryset(self):
        return ProductionOrder.objects.select_related("vehicle_model", "line__shop__plant", "created_by")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["logs"] = self.object.logs.select_related("shift", "recorded_by")
        return ctx


class ProductionOrderCreateView(FormPageMixin, CreateView):
    model = ProductionOrder
    form_class = ProductionOrderForm
    permission_required = "production.add_productionorder"

    def get_initial(self):
        today = timezone.localdate()
        stamp = timezone.now().strftime("%Y%m%d-%H%M%S")
        return {"order_number": f"PO-{stamp}", "planned_start": today, "planned_end": today + timedelta(days=7)}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ProductionOrderUpdateView(FormPageMixin, UpdateView):
    model = ProductionOrder
    form_class = ProductionOrderForm
    permission_required = "production.change_productionorder"


class ProductionOrderDeleteView(DeletePageMixin, DeleteView):
    model = ProductionOrder
    permission_required = "production.delete_productionorder"
    success_url = reverse_lazy("production:order-list")


# ---- Production logs (shift output) ----------------------------------------
class ProductionLogListView(SecuredMixin, FilterView):
    model = ProductionLog
    filterset_class = ProductionLogFilter
    permission_required = "production.view_productionlog"
    template_name = "production/productionlog_list.html"
    paginate_by = 30

    def get_queryset(self):
        return ProductionLog.objects.select_related("line__shop__plant", "shift", "order", "recorded_by")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["totals"] = ctx["filter"].qs.aggregate(
            produced=Sum("units_produced"), scrapped=Sum("units_scrapped"), reworked=Sum("units_reworked")
        )
        return ctx


class ProductionLogCreateView(FormPageMixin, CreateView):
    model = ProductionLog
    form_class = ProductionLogForm
    permission_required = "production.add_productionlog"
    success_url = reverse_lazy("production:log-list")
    page_title = "Record shift output"

    def get_initial(self):
        initial = super().get_initial()
        for key in ("line", "order"):
            if self.request.GET.get(key):
                initial[key] = self.request.GET[key]
        return initial

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        return super().form_valid(form)


class ProductionLogUpdateView(FormPageMixin, UpdateView):
    model = ProductionLog
    form_class = ProductionLogForm
    permission_required = "production.change_productionlog"
    success_url = reverse_lazy("production:log-list")


class ProductionLogDeleteView(DeletePageMixin, DeleteView):
    model = ProductionLog
    permission_required = "production.delete_productionlog"
    success_url = reverse_lazy("production:log-list")


# ---- Downtime ---------------------------------------------------------------
class DowntimeEventListView(SecuredMixin, FilterView):
    model = DowntimeEvent
    filterset_class = DowntimeEventFilter
    permission_required = "production.view_downtimeevent"
    template_name = "production/downtimeevent_list.html"
    paginate_by = 30

    def get_queryset(self):
        return DowntimeEvent.objects.select_related("line__shop__plant", "station", "reported_by")


class DowntimeEventCreateView(FormPageMixin, CreateView):
    model = DowntimeEvent
    form_class = DowntimeEventForm
    permission_required = "production.add_downtimeevent"
    page_title = "Report downtime"

    def get_initial(self):
        initial = {"started_at": timezone.localtime().replace(second=0, microsecond=0)}
        if self.request.GET.get("line"):
            initial["line"] = self.request.GET["line"]
        return initial

    def form_valid(self, form):
        form.instance.reported_by = self.request.user
        return super().form_valid(form)


class DowntimeEventUpdateView(FormPageMixin, UpdateView):
    model = DowntimeEvent
    form_class = DowntimeEventForm
    permission_required = "production.change_downtimeevent"


class DowntimeEventCloseView(SecuredMixin, View):
    permission_required = "production.change_downtimeevent"
    http_method_names = ["post"]

    def post(self, request, pk):
        event = get_object_or_404(DowntimeEvent, pk=pk, ended_at__isnull=True)
        event.ended_at = timezone.now()
        event.save(update_fields=["ended_at"])
        messages.success(request, f"Downtime on {event.line.code} closed after {event.duration_minutes} min.")
        next_url = request.POST.get("next")
        if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, request.is_secure()):
            return redirect(next_url)
        return redirect("production:downtime-list")


class DowntimeEventDeleteView(DeletePageMixin, DeleteView):
    model = DowntimeEvent
    permission_required = "production.delete_downtimeevent"
    success_url = reverse_lazy("production:downtime-list")
