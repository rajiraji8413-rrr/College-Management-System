from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError

def need_role(obj, role):
    if obj.user_id and obj.user.role != role:
        raise ValidationError({'user': f'User must have the {role} role.'})
M, F = models, models.ForeignKey

class Department(M.Model):
    code = M.CharField(max_length=10, unique=True)
    name = M.CharField(max_length=100, unique=True)
    head = F("Faculty", M.SET_NULL, null=True, blank=True, related_name="heads")
    def __str__(self): return self.name

class Faculty(M.Model):
    user = M.OneToOneField(settings.AUTH_USER_MODEL, M.CASCADE)
    employee_id = M.CharField(max_length=20, unique=True)
    department = F(Department, M.PROTECT)
    def clean(self): need_role(self, 'FACULTY')
    def __str__(self): return self.user.get_full_name() or self.employee_id

class Course(M.Model):
    code = M.CharField(max_length=10, unique=True)
    name = M.CharField(max_length=100)
    department = F(Department, M.PROTECT)
    def __str__(self): return self.name

class Semester(M.Model):
    course = F(Course, M.CASCADE)
    number = M.PositiveSmallIntegerField()
    class Meta:
        constraints = [M.UniqueConstraint(fields=["course", "number"], name="uniq_semester")]
    def __str__(self): return f"{self.course.code} Sem {self.number}"

class Subject(M.Model):
    code = M.CharField(max_length=15, unique=True)
    name = M.CharField(max_length=100)
    semester = F(Semester, M.CASCADE)
    faculty = F(Faculty, M.SET_NULL, null=True, blank=True)
    def __str__(self): return f"{self.code} {self.name}"

class Student(M.Model):
    user = M.OneToOneField(settings.AUTH_USER_MODEL, M.CASCADE)
    student_id = M.CharField(max_length=20, unique=True, blank=True)
    course = F(Course, M.PROTECT)
    def clean(self): need_role(self, 'STUDENT')
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.student_id:
            self.student_id = f"STU{self.pk:05d}"
            super().save(update_fields=["student_id"])
    def __str__(self): return f"{self.student_id} {self.user.get_full_name()}"

class Enrollment(M.Model):
    student = F(Student, M.CASCADE)
    semester = F(Semester, M.PROTECT)
    academic_year = M.CharField(max_length=9)
    class Meta:
        constraints = [M.UniqueConstraint(fields=["student", "semester", "academic_year"], name="uniq_enrollment")]
