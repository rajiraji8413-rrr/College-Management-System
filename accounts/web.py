from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import ProtectedError
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import path
from . import resources as r

def check(request, key, write=False):
    if key not in r.RES: raise Http404
    u = request.user
    allowed = r.can_write(u, key) if write else u.is_admin or r.RES[key]["faculty" if u.role == "FACULTY" else "student"] is not None
    if not allowed: raise PermissionDenied

@login_required
def listing(request, key):
    check(request, key)
    qs = r.scope(request.user, key)
    try: qs = r.search(qs, key, request.GET)
    except ValidationError: qs = qs.none()
    page = Paginator(qs, 10).get_page(request.GET.get("page"))
    fields = r.RES[key]["fields"] + {"marks": ["percentage", "grade"], "student-fees": ["paid", "pending"], "payments": ["paid_on"]}.get(key, [])
    editable = set(r.scope(request.user, key, True).values_list("pk", flat=True)) if r.can_write(request.user, key) and key != "payments" else set()
    rows = [(o.pk, [getattr(o, f"get_{f}_display", lambda: getattr(o, f))() for f in fields], o.pk in editable) for o in page]
    params = request.GET.copy(); params.pop("page", None)
    filters = []
    base = r.scope(request.user, key)
    for f in r.RES[key]["filters"]:
        field = base.model._meta.get_field(f)
        if field.get_internal_type() == "DateField": options = None
        elif field.is_relation:
            options = [(o.pk, str(o)) for o in field.related_model.objects.filter(pk__in=base.values_list(f, flat=True))]
        elif field.choices: options = field.choices
        else: options = [("True", "Yes"), ("False", "No")] if field.get_internal_type() == "BooleanField" else [(v, v) for v in base.order_by(f).values_list(f, flat=True).distinct()]
        filters.append((f, request.GET.get(f, ""), options and [(str(v), label) for v, label in options]))
    return render(request, "list.html", {"key": key, "fields": fields, "rows": rows, "page": page, "query": params.urlencode(), "filters": filters, "can_add": r.can_write(request.user, key)})

def form_for(user, key, obj, data):
    meta = type("Meta", (), {"model": r.RES[key]["model"], "fields": r.RES[key]["fields"]})
    class Form(forms.ModelForm):
        Meta = meta
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            if key == "users":
                self.fields["password"] = forms.CharField(widget=forms.PasswordInput, required=not self.instance.pk)
            r.limit_choices(user, self.fields)
            for name, f in self.fields.items():
                w = f.widget
                if name == "date": w.input_type = "date"
                w.attrs["class"] = "form-check-input" if isinstance(w, forms.CheckboxInput) else "form-select" if isinstance(w, forms.Select) else "form-control"
        def _post_clean(self):
            if key == "notices" and not self.instance.pk: self.instance.author = user
            super()._post_clean()
            if pw := self.cleaned_data.get("password"):
                try:
                    validate_password(pw, self.instance); self.instance.set_password(pw)
                except ValidationError as e: self.add_error("password", e)
    return Form(data, instance=obj)

@login_required
def edit(request, key, pk=None):
    check(request, key, True)
    if pk and key == "payments": raise PermissionDenied
    obj = get_object_or_404(r.scope(request.user, key, True), pk=pk) if pk else None
    form = form_for(request.user, key, obj, request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            r.save(request.user, key, form.instance)
            messages.success(request, "Saved.")
            return redirect("list", key)
        except ValidationError as e: form.add_error(None, e.messages)
    return render(request, "form.html", {"form": form, "key": key})

@login_required
def remove(request, key, pk):
    check(request, key, True)
    if key == "payments": raise PermissionDenied
    obj = get_object_or_404(r.scope(request.user, key, True), pk=pk)
    if obj == request.user: raise PermissionDenied
    if request.method == "POST":
        try:
            r.delete(obj); messages.success(request, "Deleted.")
        except ProtectedError: messages.error(request, "Cannot delete: record is in use.")
        return redirect("list", key)
    return render(request, "form.html", {"key": key, "delete": obj})

urls = [path("manage/<slug:key>/", listing, name="list"), path("manage/<slug:key>/new/", edit, name="add"),
        path("manage/<slug:key>/<int:pk>/", edit, name="edit"), path("manage/<slug:key>/<int:pk>/delete/", remove, name="delete")]
