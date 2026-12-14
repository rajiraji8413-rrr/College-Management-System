from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from accounts.models import User
from operations.models import Marks, Payment, StudentFee, Timetable

@override_settings(DEBUG=True)
class CoreTests(TestCase):
    def setUp(self): call_command("seed_data", verbosity=0)
    def test_login_required(self):
        self.assertEqual(self.client.get("/").status_code, 302)
    def test_each_role_dashboard(self):
        for name in ("admin", "faculty", "student"):
            self.client.force_login(User.objects.get(username=name))
            self.assertContains(self.client.get("/"), "Dashboard")
    def test_student_blocked_from_admin(self):
        self.client.force_login(User.objects.get(username="student"))
        self.assertEqual(self.client.get("/admin/").status_code, 302)
    def test_student_cannot_see_others_fees(self):
        other = User.objects.create_user("other", password="x")
        self.client.force_login(other)
        self.assertNotContains(self.client.get("/"), "Tuition")
    def test_validation(self):
        m = Marks.objects.get(); m.score = 101
        with self.assertRaises(ValidationError): m.full_clean()
        with self.assertRaises(ValidationError): Payment(fee=StudentFee.objects.get(), amount=20000).full_clean()
        t = Timetable.objects.get()
        with self.assertRaises(ValidationError):
            Timetable(subject=t.subject, faculty=t.faculty, day=1, period=1, room="B2").full_clean()
