"""Single source of truth for API and web permissions."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from academics.models import *
from operations.models import *
from .models import User

def R(model, fields, search="", filters="", faculty=None, student=None):
    return dict(model=model, fields=fields.split(), search=search.split(), filters=filters.split(), faculty=faculty, student=student)

# faculty/student: None = no access, "" = read all, otherwise ORM path to own user
RES = {
 "users": R(User, "username first_name last_name email role is_active", "username first_name last_name", "role is_active"),
 "departments": R(Department, "code name head", "code name", "", "", ""),
 "courses": R(Course, "code name department", "code name", "department", "", ""),
 "semesters": R(Semester, "course number", "course__code", "course", "", ""),
 "subjects": R(Subject, "code name semester faculty", "code name", "semester faculty", "", ""),
 "faculty": R(Faculty, "user employee_id department", "employee_id user__first_name user__last_name", "department", "user"),
 "students": R(Student, "user student_id course", "student_id user__first_name user__last_name", "course", "enrollment__semester__subject__faculty__user", "user"),
 "enrollments": R(Enrollment, "student semester academic_year", "student__student_id", "semester academic_year", "semester__subject__faculty__user", "student__user"),
 "attendance": R(Attendance, "student subject date present", "student__student_id subject__code", "student subject date present", "subject__faculty__user", "student__user"),
 "examinations": R(Examination, "name subject date max_marks published", "name subject__code", "subject published", "subject__faculty__user", "subject__semester__enrollment__student__user"),
 "marks": R(Marks, "exam student score", "student__student_id exam__name", "exam student", "exam__subject__faculty__user", "student__user"),
 "fee-structures": R(FeeStructure, "semester title amount", "title", "semester", None, "studentfee__student__user"),
 "student-fees": R(StudentFee, "student structure", "student__student_id structure__title", "student structure", None, "student__user"),
 "payments": R(Payment, "fee amount", "fee__student__student_id", "fee", None, "fee__student__user"),
 "timetable": R(Timetable, "subject faculty day period room", "subject__code room", "faculty day semester", "faculty__user", "semester__enrollment__student__user"),
 "notices": R(Notice, "title body", "title body", "", "", ""),
}
FACULTY_WRITES = {"attendance", "examinations", "marks", "notices"}

def can_write(user, key):
    return user.is_admin or (user.role == "FACULTY" and key in FACULTY_WRITES)

def scope(user, key, write=False):
    cfg = RES[key]
    qs = cfg["model"].objects.all()
    if user.is_admin:
        if key == "users" and not user.is_superuser: qs = qs.filter(is_superuser=False)
    else:
        path = cfg["faculty" if user.role == "FACULTY" else "student"]
        if write and key == "notices": path = "author"
        if path is None: return qs.none()
        if path: qs = qs.filter(**{path: user})
        if user.role == "STUDENT" and key == "examinations": qs = qs.filter(published=True)
        if user.role == "STUDENT" and key == "marks": qs = qs.filter(exam__published=True)
    return (qs if qs.ordered else qs.order_by("pk")).distinct()

def search(qs, key, params):
    try:
        if key in ("students", "faculty"):
            qs = qs.filter(user__is_active=params.get("active") != "0")
        if term := params.get("search"):
            q = Q()
            for f in RES[key]["search"]: q |= Q(**{f + "__icontains": term})
            qs = qs.filter(q)
        for f in RES[key]["filters"]:
            if params.get(f): qs = qs.filter(**{f: params[f]})
        return qs
    except (ValueError, ValidationError):
        raise ValidationError("Invalid filter value.")

@transaction.atomic
def save(user, key, obj):
    if key == "payments":
        StudentFee.objects.select_for_update().get(pk=obj.fee_id)
    obj.full_clean()
    obj.save()
    if not scope(user, key, write=True).filter(pk=obj.pk).exists():
        raise PermissionDenied("That record is outside your assigned classes.")
    return obj

@transaction.atomic
def delete(obj):
    """People are deactivated, never erased, so academic and fee history survives."""
    if isinstance(obj, (User, Student, Faculty)):
        user = obj if isinstance(obj, User) else obj.user
        if hasattr(user, "faculty"):
            Subject.objects.filter(faculty=user.faculty).update(faculty=None)
            Department.objects.filter(head=user.faculty).update(head=None)
            Timetable.objects.filter(faculty=user.faculty).delete()
        user.is_active = False
        user.save(update_fields=["is_active"])
    else:
        obj.delete()

def limit_choices(user, fields):
    """Faculty may only pick records they are allowed to see."""
    if user.is_admin: return
    for field in fields.values():
        field = getattr(field, "child_relation", field)
        qs = getattr(field, "queryset", None)
        for key, cfg in RES.items():
            if qs is not None and qs.model is cfg["model"]:
                field.queryset = scope(user, key)
                if key == "subjects" and user.role == "FACULTY":
                    field.queryset = field.queryset.filter(faculty__user=user)

def menu(request):
    u = request.user
    if not u.is_authenticated: return {}
    role = "faculty" if u.role == "FACULTY" else "student"
    return {"menu": [(k, k.replace("-", " ").title()) for k, c in RES.items() if u.is_admin or c[role] is not None]}
