from django.core.management import call_command
from django.test import TestCase, override_settings
from accounts.models import User
from accounts.resources import RES, FACULTY_WRITES
from academics.models import Student, Faculty, Subject, Course
from operations.models import Attendance, Payment, Marks

@override_settings(DEBUG=True)
class FinalTests(TestCase):
    def setUp(self): call_command("seed_data", verbosity=0)
    def login(self, name): self.client.force_login(User.objects.get(username=name))
    def test_permission_matrix(self):
        for name in ("faculty", "student"):
            self.login(name)
            for key, cfg in RES.items():
                read = 403 if cfg[name] is None else 200
                self.assertEqual(self.client.get(f"/api/{key}/").status_code, read, (name, key))
                self.assertEqual(self.client.get(f"/manage/{key}/").status_code, read, (name, key))
                writes = name == "faculty" and key in FACULTY_WRITES
                self.assertEqual(self.client.post(f"/api/{key}/", {}).status_code, 400 if writes else 403, (name, key))
                self.assertEqual(self.client.get(f"/manage/{key}/new/").status_code, 200 if writes else 403, (name, key))
    def test_deletion_keeps_history(self):
        self.login("admin")
        for key, model in (("students", Student), ("faculty", Faculty)):
            pk = model.objects.get().pk
            self.assertEqual(self.client.delete(f"/api/{key}/{pk}/").status_code, 204)
            self.assertEqual(self.client.get(f"/api/{key}/{pk}/").status_code, 404)
            self.assertContains(self.client.get(f"/manage/{key}/?active=0"), "Page 1")
        self.assertEqual((Marks.objects.count(), Payment.objects.count()), (1, 1))
        self.assertIsNone(Subject.objects.get().faculty)
        self.assertEqual(self.client.delete(f"/api/users/{User.objects.get(username='admin').pk}/").status_code, 400)
    def test_reports_receipt_dashboards(self):
        pk = Payment.objects.get().pk
        self.login("admin")
        for key in ("students", "faculty", "attendance", "marks", "student-fees", "payments"):
            for kind in ("csv", "pdf"):
                self.assertEqual(self.client.get(f"/reports/{key}.{kind}").status_code, 200, key)
        for name in ("admin", "faculty", "student"):
            self.login(name); self.assertContains(self.client.get("/"), "Attendance % by subject")
        self.assertTrue(self.client.get(f"/receipt/{pk}/").content.startswith(b"%PDF"))
        User.objects.create_user("other", password="x"); self.login("other")
        self.assertEqual(self.client.get(f"/receipt/{pk}/").status_code, 404)
        self.assertNotIn(b"STU", self.client.get("/reports/payments.csv").content)
        self.assertEqual(self.client.get("/attendance/bulk/").status_code, 403)
    def test_bulk_attendance(self):
        self.login("faculty")
        data = {"subject": Subject.objects.get().pk, "date": "2026-01-05"}
        self.assertContains(self.client.get("/attendance/bulk/", data), "Save attendance")
        for present, expected in (([], False), ([Student.objects.get().pk], True)):
            self.client.post("/attendance/bulk/", {**data, "present": present})
            self.assertEqual(Attendance.objects.get(date="2026-01-05").present, expected)
        self.assertEqual(self.client.post("/attendance/bulk/", {**data, "date": "2999-01-01"}).status_code, 400)
    def test_password_reset_page(self):
        self.assertEqual(self.client.get("/accounts/password_reset/").status_code, 200)
