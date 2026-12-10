from django.db.models import Count
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.mixins import DeletePageMixin, FormPageMixin, SecuredMixin
from production.models import ProductionLine

from .forms import PlantForm, ShiftForm, ShopForm
from .models import Plant, Shift, Shop


# ---- Plants -----------------------------------------------------------------
class PlantListView(SecuredMixin, ListView):
    model = Plant
    permission_required = "plants.view_plant"
    paginate_by = 20

    def get_queryset(self):
        return (
            Plant.objects.select_related("manager")
            .annotate(shop_count=Count("shops", distinct=True), line_count=Count("shops__lines", distinct=True))
            .order_by("code")
        )


class PlantDetailView(SecuredMixin, DetailView):
    model = Plant
    permission_required = "plants.view_plant"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["shops"] = self.object.shops.annotate(line_count=Count("lines")).select_related("supervisor")
        ctx["shifts"] = self.object.shifts.all()
        ctx["lines"] = ProductionLine.objects.filter(shop__plant=self.object).select_related("shop")
        return ctx


class PlantCreateView(FormPageMixin, CreateView):
    model = Plant
    form_class = PlantForm
    permission_required = "plants.add_plant"


class PlantUpdateView(FormPageMixin, UpdateView):
    model = Plant
    form_class = PlantForm
    permission_required = "plants.change_plant"


class PlantDeleteView(DeletePageMixin, DeleteView):
    model = Plant
    permission_required = "plants.delete_plant"
    success_url = reverse_lazy("plants:plant-list")


# ---- Shops ------------------------------------------------------------------
class ShopDetailView(SecuredMixin, DetailView):
    model = Shop
    permission_required = "plants.view_shop"

    def get_queryset(self):
        return Shop.objects.select_related("plant", "supervisor")


class PlantChildInitialMixin:
    """Pre-select the plant when opened from a plant page (?plant=<id>)."""

    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get("plant"):
            initial["plant"] = self.request.GET["plant"]
        return initial


class ShopCreateView(PlantChildInitialMixin, FormPageMixin, CreateView):
    model = Shop
    form_class = ShopForm
    permission_required = "plants.add_shop"


class ShopUpdateView(FormPageMixin, UpdateView):
    model = Shop
    form_class = ShopForm
    permission_required = "plants.change_shop"


class ShopDeleteView(DeletePageMixin, DeleteView):
    model = Shop
    permission_required = "plants.delete_shop"

    def get_success_url(self):
        return self.object.plant.get_absolute_url()


# ---- Shifts -----------------------------------------------------------------
class ShiftSuccessMixin:
    def get_success_url(self):
        return reverse("plants:plant-detail", args=[self.object.plant_id])


class ShiftCreateView(PlantChildInitialMixin, ShiftSuccessMixin, FormPageMixin, CreateView):
    model = Shift
    form_class = ShiftForm
    permission_required = "plants.add_shift"


class ShiftUpdateView(ShiftSuccessMixin, FormPageMixin, UpdateView):
    model = Shift
    form_class = ShiftForm
    permission_required = "plants.change_shift"


class ShiftDeleteView(ShiftSuccessMixin, DeletePageMixin, DeleteView):
    model = Shift
    permission_required = "plants.delete_shift"
