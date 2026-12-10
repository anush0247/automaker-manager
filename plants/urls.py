from django.urls import path

from . import views

app_name = "plants"

urlpatterns = [
    path("", views.PlantListView.as_view(), name="plant-list"),
    path("new/", views.PlantCreateView.as_view(), name="plant-create"),
    path("<int:pk>/", views.PlantDetailView.as_view(), name="plant-detail"),
    path("<int:pk>/edit/", views.PlantUpdateView.as_view(), name="plant-update"),
    path("<int:pk>/delete/", views.PlantDeleteView.as_view(), name="plant-delete"),
    path("shops/new/", views.ShopCreateView.as_view(), name="shop-create"),
    path("shops/<int:pk>/", views.ShopDetailView.as_view(), name="shop-detail"),
    path("shops/<int:pk>/edit/", views.ShopUpdateView.as_view(), name="shop-update"),
    path("shops/<int:pk>/delete/", views.ShopDeleteView.as_view(), name="shop-delete"),
    path("shifts/new/", views.ShiftCreateView.as_view(), name="shift-create"),
    path("shifts/<int:pk>/edit/", views.ShiftUpdateView.as_view(), name="shift-update"),
    path("shifts/<int:pk>/delete/", views.ShiftDeleteView.as_view(), name="shift-delete"),
]
