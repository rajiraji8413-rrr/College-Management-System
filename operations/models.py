from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone
from academics.models import Student, Faculty, Subject, Semester, Enrollment
M, F = models, models.ForeignKey

def enrolled(student_id, semester):
    if not Enrollment.objects.filter(student_id=student_id, semester=semester).exists():
        raise ValidationError('Student is not enrolled in this semester.')

def uniq(name, *fields): return M.UniqueConstraint(fields=list(fields), name=name)

class Attendance(M.Model):
    student = F(Student, M.CASCADE)
    subject = F(Subject, M.CASCADE)
    date = M.DateField(db_index=True)
    present = M.BooleanField(default=True)
    class Meta: constraints = [uniq("uniq_attendance", "student", "subject", "date")]
    def clean(self):
        if self.date and self.date > timezone.localdate():
            raise ValidationError({'date': 'Attendance cannot be in the future.'})
        if self.student_id and self.subject_id: enrolled(self.student_id, self.subject.semester)

class Examination(M.Model):
    name = M.CharField(max_length=100)
    subject = F(Subject, M.CASCADE)
    date = M.DateField()
    max_marks = M.PositiveIntegerField(default=100, validators=[MinValueValidator(1)])
    published = M.BooleanField(default=False)
    def clean(self):
        if self.pk and self.max_marks and self.marks_set.filter(score__gt=self.max_marks).exists():
            raise ValidationError({'max_marks': 'Existing scores exceed this value.'})
    def __str__(self): return f"{self.name} - {self.subject.code}"

class Marks(M.Model):
    exam = F(Examination, M.CASCADE)
    student = F(Student, M.CASCADE)
    score = M.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])
    class Meta: constraints = [uniq("uniq_marks", "exam", "student")]
    def clean(self):
        if self.exam_id and self.student_id: enrolled(self.student_id, self.exam.subject.semester)
        if self.exam_id and self.score is not None and self.score > self.exam.max_marks:
            raise ValidationError({"score": "Score exceeds maximum marks."})
    @property
    def percentage(self): return round(float(self.score) * 100 / self.exam.max_marks, 2)
    @property
    def grade(self):
        return next((g for m, g in ((90, "O"), (80, "A+"), (70, "A"), (60, "B+"), (50, "B")) if self.percentage >= m), "F")

class FeeStructure(M.Model):
    semester = F(Semester, M.CASCADE)
    title = M.CharField(max_length=100)
    amount = M.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(1)])
    def clean(self):
        if self.pk and self.amount and any(f.paid > self.amount for f in self.studentfee_set.all()):
            raise ValidationError({"amount": "Payments already exceed this amount."})
    def __str__(self): return f"{self.title} ({self.semester})"

class StudentFee(M.Model):
    student = F(Student, M.CASCADE)
    structure = F(FeeStructure, M.PROTECT)
    class Meta: constraints = [uniq("uniq_student_fee", "student", "structure")]
    @property
    def paid(self): return self.payment_set.aggregate(t=M.Sum("amount"))["t"] or 0
    @property
    def pending(self): return self.structure.amount - self.paid
    def clean(self):
        if self.student_id and self.structure_id: enrolled(self.student_id, self.structure.semester)
        if self.pk and self.payment_set.exists():
            old = StudentFee.objects.get(pk=self.pk)
            if (old.student_id, old.structure_id) != (self.student_id, self.structure_id):
                raise ValidationError("A fee with payments cannot be reassigned.")
    def __str__(self): return f"{self.student} - {self.structure.title}"

class Payment(M.Model):
    fee = F(StudentFee, M.PROTECT)
    amount = M.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(1)])
    paid_on = M.DateTimeField(auto_now_add=True)
    def clean(self):
        if self.fee_id and self.amount and self.amount > self.fee.structure.amount - (self.fee.payment_set.exclude(pk=self.pk).aggregate(t=M.Sum('amount'))['t'] or 0):
            raise ValidationError({"amount": "Payment exceeds pending fee."})

class Timetable(M.Model):
    subject = F(Subject, M.CASCADE)
    faculty = F(Faculty, M.CASCADE)
    day = M.PositiveSmallIntegerField(choices=list(enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], 1)))
    period = M.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    room = M.CharField(max_length=20)
    semester = F(Semester, M.CASCADE, editable=False)
    class Meta:
        ordering = ["day", "period"]
        constraints = [uniq("tt_faculty", "faculty", "day", "period"), uniq("tt_room", "room", "day", "period"), uniq("tt_class", "semester", "day", "period")]
    def clean(self):
        if self.subject_id:
            self.semester = self.subject.semester
            if Timetable.objects.filter(semester=self.semester, day=self.day, period=self.period).exclude(pk=self.pk).exists():
                raise ValidationError("This class already has a subject in that period.")
    def save(self, *args, **kwargs):
        self.semester = self.subject.semester
        super().save(*args, **kwargs)

class Notice(M.Model):
    title = M.CharField(max_length=150)
    body = M.TextField()
    author = F(settings.AUTH_USER_MODEL, M.CASCADE)
    published_on = M.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-published_on"]
