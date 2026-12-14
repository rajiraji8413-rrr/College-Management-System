from django.apps import apps
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class Users(UserAdmin):
    list_display = ("username", "get_full_name", "role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Role", {"fields": ("role",)}),)

for label in ("academics", "operations"):
    for model in apps.get_app_config(label).get_models():
        admin.site.register(model)
