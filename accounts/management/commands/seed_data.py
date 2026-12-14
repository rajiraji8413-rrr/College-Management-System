
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from academics.models import *
from operations.models import *


class Command(BaseCommand):
    help = "Create demo data for College Management System"

    def handle(self, *args, **options):

        if not settings.DEBUG:
            raise CommandError(
                "Demo data is only allowed when DEBUG=True."
            )

        password = "Demo@12345"

        # Admin account: reuse existing account
        admin = User.objects.filter(username="admin").first()

        if admin is None:
            admin = User.objects.create_superuser(
                "admin",
                "admin@example.com",
                password
            )

        # Faculty account
        faculty_user, _ = User.objects.get_or_create(
            username="faculty",
            defaults={
                "role": "FACULTY",
                "first_name": "Demo",
                "last_name": "Faculty",
            }
        )

        if not faculty_user.has_usable_password():
            faculty_user.set_password(password)
            faculty_user.save()

        # Student account
        student_user, _ = User.objects.get_or_create(
            username="student",
            defaults={
                "role": "STUDENT",
                "first_name": "Demo",
                "last_name": "Student",
            }
        )

        if not student_user.has_usable_password():
            student_user.set_password(password)
            student_user.save()

        # Department
        department, _ = Department.objects.get_or_create(
            code="CS",
            defaults={"name": "Computer Science"}
        )

        # Faculty
        faculty, _ = Faculty.objects.get_or_create(
            user=faculty_user,
            defaults={
                "employee_id": "FAC001",
                "department": department,
            }
        )

        # Course
        course, _ = Course.objects.get_or_create(
            code="MCA",
            defaults={
                "name": "Master of Computer Applications",
                "department": department,
            }
        )

        # Semester
        semester, _ = Semester.objects.get_or_create(
            course=course,
            number=1
        )

        # Subject
        subject, _ = Subject.objects.get_or_create(
            code="MCA101",
            defaults={
                "name": "Python Programming",
                "semester": semester,
                "faculty": faculty,
            }
        )

        # Student
        student, _ = Student.objects.get_or_create(
            user=student_user,
            defaults={"course": course}
        )

        # Enrollment
        Enrollment.objects.get_or_create(
            student=student,
            semester=semester,
            academic_year="2026-2027"
        )

        # Attendance
        Attendance.objects.get_or_create(
            student=student,
            subject=subject,
            date=date.today(),
            defaults={"present": True}
        )

        # Examination
        exam, _ = Examination.objects.get_or_create(
            name="Internal 1",
            subject=subject,
            defaults={
                "date": date.today(),
                "published": True,
            }
        )

        # Marks
        Marks.objects.get_or_create(
            exam=exam,
            student=student,
            defaults={"score": 82}
        )

        # Fee Structure
        fee_structure, _ = FeeStructure.objects.get_or_create(
            semester=semester,
            title="Tuition",
            defaults={"amount": 25000}
        )

        # Student Fee
        student_fee, _ = StudentFee.objects.get_or_create(
            student=student,
            structure=fee_structure
        )

        # Payment
        Payment.objects.get_or_create(
            fee=student_fee,
            defaults={"amount": 10000}
        )

        # Timetable
        Timetable.objects.get_or_create(
            subject=subject,
            faculty=faculty,
            day=1,
            period=1,
            defaults={"room": "A101"}
        )

        # Notice
        Notice.objects.get_or_create(
            title="Welcome",
            defaults={
                "body": "Classes have started.",
                "author": admin,
            }
        )

        self.stdout.write(
            self.style.SUCCESS(
                "College Management System demo data created successfully!"
            )
        )
