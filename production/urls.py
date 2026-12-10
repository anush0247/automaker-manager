from django.urls import path

from . import views

app_name = "production"

urlpatterns = [
    # Vehicle models
    path("models/", views.VehicleModelListView.as_view(), name="vehiclemodel-list"),
    path("models/new/", views.VehicleModelCreateView.as_view(), name="vehiclemodel-create"),
    path("models/<int:pk>/edit/", views.VehicleModelUpdateView.as_view(), name="vehiclemodel-update"),
    path("models/<int:pk>/delete/", views.VehicleModelDeleteView.as_view(), name="vehiclemodel-delete"),
    # Lines
    path("lines/", views.ProductionLineListView.as_view(), name="line-list"),
    path("lines/new/", views.ProductionLineCreateView.as_view(), name="line-create"),
    path("lines/<int:pk>/", views.ProductionLineDetailView.as_view(), name="line-detail"),
    path("lines/<int:pk>/edit/", views.ProductionLineUpdateView.as_view(), name="line-update"),
    path("lines/<int:pk>/delete/", views.ProductionLineDeleteView.as_view(), name="line-delete"),
    path("lines/<int:pk>/status/", views.LineStatusUpdateView.as_view(), name="line-status"),
    # Stations
    path("stations/new/", views.StationCreateView.as_view(), name="station-create"),
    path("stations/<int:pk>/edit/", views.StationUpdateView.as_view(), name="station-update"),
    path("stations/<int:pk>/delete/", views.StationDeleteView.as_view(), name="station-delete"),
    # Orders
    path("orders/", views.ProductionOrderListView.as_view(), name="order-list"),
    path("orders/new/", views.ProductionOrderCreateView.as_view(), name="order-create"),
    path("orders/<int:pk>/", views.ProductionOrderDetailView.as_view(), name="order-detail"),
    path("orders/<int:pk>/edit/", views.ProductionOrderUpdateView.as_view(), name="order-update"),
    path("orders/<int:pk>/delete/", views.ProductionOrderDeleteView.as_view(), name="order-delete"),
    # Shift output logs
    path("logs/", views.ProductionLogListView.as_view(), name="log-list"),
    path("logs/new/", views.ProductionLogCreateView.as_view(), name="log-create"),
    path("logs/<int:pk>/edit/", views.ProductionLogUpdateView.as_view(), name="log-update"),
    path("logs/<int:pk>/delete/", views.ProductionLogDeleteView.as_view(), name="log-delete"),
    # Downtime
    path("downtime/", views.DowntimeEventListView.as_view(), name="downtime-list"),
    path("downtime/new/", views.DowntimeEventCreateView.as_view(), name="downtime-create"),
    path("downtime/<int:pk>/edit/", views.DowntimeEventUpdateView.as_view(), name="downtime-update"),
    path("downtime/<int:pk>/close/", views.DowntimeEventCloseView.as_view(), name="downtime-close"),
    path("downtime/<int:pk>/delete/", views.DowntimeEventDeleteView.as_view(), name="downtime-delete"),
]
