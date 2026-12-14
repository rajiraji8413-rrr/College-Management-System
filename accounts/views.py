from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from academics.models import Student, Faculty, Department, Course, Subject
from .resources import scope
from operations.models import Payment, Attendance, Marks, StudentFee, Timetable, Notice

@login_required
def dashboard(request):
    user, cards, sections = request.user, [], []
    if user.is_admin:
        cards = [(m._meta.verbose_name_plural.title(), (m.objects.filter(user__is_active=True) if m in (Student, Faculty) else m.objects).count()) for m in (Student, Faculty, Department, Course)]
    elif user.role == "FACULTY":
        sections = [("My subjects", Subject.objects.filter(faculty__user=user)),
                    ("My timetable", [f"{t.get_day_display()} P{t.period}: {t.subject} ({t.room})" for t in Timetable.objects.filter(faculty__user=user)])]
    else:
        att = Attendance.objects.filter(student__user=user)
        total = att.count()
        cards = [("Attendance", f"{att.filter(present=True).count() * 100 / total:.1f}%" if total else "N/A")]
        sections = [
            ("Results", [f"{m.exam}: {m.score}/{m.exam.max_marks}, grade {m.grade}" for m in Marks.objects.filter(student__user=user, exam__published=True)]),
            ("Fees", [f"{f.structure.title}: pending ₹{f.pending}" for f in StudentFee.objects.filter(student__user=user)]),
            ("Timetable", [f"{t.get_day_display()} P{t.period}: {t.subject} ({t.room})" for t in Timetable.objects.filter(semester__enrollment__student__user=user).distinct()])]
    sections.append(("Notices", [f"{n.published_on:%d %b %Y} - {n.title}: {n.body}" for n in Notice.objects.all()[:5]]))
    return render(request, "dashboard.html", {"charts": charts(user), "cards": cards, "sections": sections})

def chart(title, type, pairs):
    return {"title": title, "type": type, "labels": [str(a) for a, _ in pairs], "data": [float(b) for _, b in pairs]}

def charts(user):
    att = scope(user, "attendance")
    by_subject = [(s.code, round(att.filter(subject=s, present=True).count() * 100 / att.filter(subject=s).count(), 1))
                  for s in Subject.objects.filter(pk__in=att.values("subject"))]
    result = [chart("Attendance % by subject", "bar", by_subject)]
    if user.is_admin:
        paid = sum(p.amount for p in Payment.objects.all())
        due = sum(f.pending for f in StudentFee.objects.all())
        result += [chart("Fees (INR)", "doughnut", [("Collected", paid), ("Pending", due)]),
                   chart("Students by course", "bar", [(c.code, c.student_set.filter(user__is_active=True).count()) for c in Course.objects.all()])]
    return result
