"""Reports, fee receipts and bulk attendance."""
import csv, io
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse, Http404, HttpResponseBadRequest
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import path
from django.utils import timezone
from django.utils.dateparse import parse_date
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, Paragraph
from operations.models import Attendance
from academics.models import Student
from . import resources as r
from .web import check

REPORTS = {"students", "faculty", "attendance", "marks", "student-fees", "payments"}

def pdf(name, title, rows):
    buffer, style = io.BytesIO(), getSampleStyleSheet()
    table = Table(rows, repeatRows=1, style=[("GRID", (0, 0), (-1, -1), .5, "grey"), ("BACKGROUND", (0, 0), (-1, 0), "#dbe7ff")])
    SimpleDocTemplate(buffer, pagesize=landscape(A4)).build([Paragraph(title, style["Title"]), table])
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{name}.pdf"'
    return response

@login_required
def report(request, key, kind):
    if key not in REPORTS or kind not in ("csv", "pdf"): raise Http404
    check(request, key)
    try: qs = r.search(r.scope(request.user, key), key, request.GET)
    except ValidationError: return HttpResponseBadRequest("Invalid filter")
    fields = r.RES[key]["fields"] + {"marks": ["percentage", "grade"], "student-fees": ["paid", "pending"], "payments": ["paid_on"]}.get(key, [])
    rows = [fields] + [[str(getattr(o, f)) for f in fields] for o in qs]
    if kind == "pdf": return pdf(key, key.title() + " report", rows)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{key}.csv"'
    csv.writer(response).writerows([["'" + c if c.startswith(("=", "+", "-", "@")) else c for c in row] for row in rows])
    return response

@login_required
def receipt(request, pk):
    p = get_object_or_404(r.scope(request.user, "payments"), pk=pk)
    return pdf(f"receipt-{p.pk}", "Fee Receipt (academic simulation)", [
        ["Receipt no.", f"RCP{p.pk:06d}"], ["Student", str(p.fee.student)], ["Fee", p.fee.structure.title],
        ["Amount (INR)", str(p.amount)], ["Paid on", timezone.localtime(p.paid_on).strftime("%d %b %Y %H:%M")]])

@login_required
def bulk(request):
    if not r.can_write(request.user, "attendance"): raise PermissionDenied
    subjects = r.scope(request.user, "subjects")
    if not request.user.is_admin: subjects = subjects.filter(faculty__user=request.user)
    params = request.POST if request.method == "POST" else request.GET
    subject, students, day = None, [], params.get("date") or str(timezone.localdate())
    if pk := params.get("subject"):
        if not pk.isdigit(): raise Http404
        subject = get_object_or_404(subjects, pk=pk)
        try: date = parse_date(day)
        except ValueError: date = None
        if not date or date > timezone.localdate(): return HttpResponseBadRequest("Invalid date")
        students = list(Student.objects.filter(enrollment__semester=subject.semester, user__is_active=True).distinct().order_by("student_id"))
        saved = dict(Attendance.objects.filter(subject=subject, date=date).values_list("student_id", "present"))
        if request.method == "POST":
            present = set(request.POST.getlist("present"))
            with transaction.atomic():
                for s in students:
                    Attendance.objects.update_or_create(student=s, subject=subject, date=date, defaults={"present": str(s.pk) in present})
            messages.success(request, f"Attendance saved for {len(students)} students.")
            return redirect("list", "attendance")
        for s in students: s.present = saved.get(s.pk, True)
    return render(request, "bulk.html", {"subjects": subjects, "subject": subject, "students": students, "date": day})

urls = [path("reports/<slug:key>.<slug:kind>", report, name="report"), path("receipt/<int:pk>/", receipt, name="receipt"), path("attendance/bulk/", bulk, name="bulk")]
