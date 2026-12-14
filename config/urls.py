from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path, include, reverse_lazy
from accounts.views import dashboard

from accounts import web, api, extras

urlpatterns = web.urls + api.urls + extras.urls + [
    path("accounts/", include("django.contrib.auth.urls")),
    path("", dashboard, name="dashboard"),
    path("login/", auth.LoginView.as_view(), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("password/", auth.PasswordChangeView.as_view(template_name="password.html", success_url=reverse_lazy("dashboard")), name="password"),
    path("admin/", admin.site.urls),
]
