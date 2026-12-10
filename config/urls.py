from django.contrib import admin
from django.urls import include, path

from production.views import DashboardView

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    # Django's built-in auth views: login, logout, password change/reset
    path("accounts/", include("django.contrib.auth.urls")),
    path("accounts/", include("accounts.urls")),
    path("plants/", include("plants.urls")),
    path("production/", include("production.urls")),
    path("admin/", admin.site.urls),
]
