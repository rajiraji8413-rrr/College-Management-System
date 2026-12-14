import copy
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoError
from django.db.models import ProtectedError
from django.urls import path, include
from rest_framework import serializers, viewsets, permissions
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from rest_framework.throttling import AnonRateThrottle
from . import resources as r

def errors(e):
    return serializers.ValidationError(e.message_dict if hasattr(e, "error_dict") else {"non_field_errors": e.messages})

class OptionalBool(serializers.BooleanField):
    default_empty_html = serializers.empty  # omitted means "use the model default", not False

class Base(serializers.ModelSerializer):
    def get_fields(self):
        fields = super().get_fields()
        r.limit_choices(self.context["request"].user, fields)
        return fields

    def validate(self, data):
        obj = copy.copy(self.instance) if self.instance else self.Meta.model()
        password = data.pop("password", None)
        for k, v in data.items(): setattr(obj, k, v)
        try:
            if self.Meta.key == "users":
                if password:
                    validate_password(password, obj)
                    obj.set_password(password)
                elif not self.instance:
                    raise serializers.ValidationError({"password": "This field is required."})
            if self.Meta.key == "notices" and not self.instance:
                obj.author = self.context["request"].user
            if self.Meta.key == "users" and obj.pk == self.context["request"].user.pk and not obj.is_active:
                raise serializers.ValidationError("You cannot deactivate yourself.")
            obj.full_clean()
        except DjangoError as e:
            raise errors(e)
        self.obj = obj
        return data

    def create(self, data): return self.persist()
    def update(self, instance, data): return self.persist()
    def persist(self):
        try:
            return r.save(self.context["request"].user, self.Meta.key, self.obj)
        except DjangoError as e:
            raise errors(e)

class Access(permissions.IsAuthenticated):
    def has_permission(self, request, view):
        if not super().has_permission(request, view): return False
        u, key = request.user, view.key
        if request.method in permissions.SAFE_METHODS:
            return u.is_admin or r.RES[key]["faculty" if u.role == "FACULTY" else "student"] is not None
        return r.can_write(u, key)

def make(key, cfg):
    model_, names = cfg["model"], ["id", *cfg["fields"]]
    attrs = {}
    if key == "users":
        attrs["password"] = serializers.CharField(write_only=True, required=False)
        names.append("password")
    for flag, only in (("is_active", "users"), ("present", "attendance")):
        if key == only: attrs[flag] = OptionalBool(required=False)
    for prop, only in (("percentage", "marks"), ("grade", "marks"), ("pending", "student-fees")):
        if key == only:
            attrs[prop] = serializers.ReadOnlyField(); names.append(prop)
    extra_meta = {"model": model_, "fields": names, "validators": []}
    meta = type("Meta", (), extra_meta); meta.key = key
    serializer = type(model_.__name__ + "Serializer", (Base,), {**attrs, "Meta": meta})

    class View(viewsets.ModelViewSet):
        serializer_class = serializer
        permission_classes = [Access]
        http_method_names = ["get", "post", "head", "options"] if key == "payments" else viewsets.ModelViewSet.http_method_names
        def get_queryset(self):
            return r.scope(self.request.user, self.key, self.request.method not in permissions.SAFE_METHODS)
        def filter_queryset(self, qs):
            try: return r.search(qs, self.key, self.request.query_params)
            except DjangoError as e: raise errors(e)
        def destroy(self, request, *args, **kwargs):
            obj = self.get_object()
            if obj == request.user: return Response({"detail": "You cannot delete yourself."}, status=400)
            try: r.delete(obj)
            except ProtectedError: return Response({"detail": "Record is in use."}, status=409)
            return Response(status=204)
    View.key = key
    return View

router = DefaultRouter()
for key, cfg in r.RES.items():
    router.register(key, make(key, cfg), basename=key + "-api")

class Login(ObtainAuthToken):
    throttle_classes = [AnonRateThrottle]

@api_view(["POST"])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response(status=204)

urls = [path("api/auth/login/", Login.as_view()), path("api/auth/logout/", logout), path("api/", include(router.urls))]
