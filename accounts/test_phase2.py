from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase
from accounts.models import User
from accounts.resources import RES, scope
from academics.models import Student, Course, Department
from operations.models import Payment

@override_settings(DEBUG=True)
class Phase2Tests(APITestCase):
    def setUp(self): call_command("seed_data", verbosity=0)
    def login(self, name):
        u = User.objects.get(username=name)
        self.client.force_authenticate(u); self.client.force_login(u)
        return u
    def test_every_list_and_form_renders(self):
        self.login("admin")
        for key in RES:
            for url in (f"/api/{key}/", f"/manage/{key}/?search=a", f"/manage/{key}/new/"):
                self.assertEqual(self.client.get(url).status_code, 200, url)
            obj = scope(User.objects.get(username="admin"), key).first()
            self.assertEqual(self.client.get(f"/api/{key}/{obj.pk}/").status_code, 200, key)
            if key != "payments":
                self.assertEqual(self.client.get(f"/manage/{key}/{obj.pk}/").status_code, 200, key)
                r = self.client.patch(f"/api/{key}/{obj.pk}/", {}, format="json")
                self.assertEqual(r.status_code, 200, (key, r.content))
    def test_crud_api_and_web(self):
        self.login("admin")
        r = self.client.post("/api/users/", {"username": "new", "password": "Str0ng!Pass9", "role": "STUDENT"})
        self.assertEqual(r.status_code, 201, r.content)
        self.assertNotIn("password", r.data)
        r = self.client.post("/api/students/", {"user": r.data["id"], "course": Course.objects.get().pk})
        self.assertEqual(r.status_code, 201, r.content)
        url = f"/api/students/{r.data['id']}/"
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(User.objects.get(username="new").is_active)
        self.client.post("/manage/departments/new/", {"code": "EE", "name": "Electrical"})
        d = Department.objects.get(code="EE")
        self.client.post(f"/manage/departments/{d.pk}/", {"code": "EE", "name": "Electronics"})
        self.client.post(f"/manage/departments/{d.pk}/delete/")
        self.assertFalse(Department.objects.filter(code="EE").exists())
        self.assertEqual(self.client.delete(f"/api/departments/{Department.objects.get().pk}/").status_code, 409)
    def test_validation(self):
        self.login("admin")
        p = Payment.objects.get()
        self.assertEqual(self.client.post("/api/payments/", {"fee": p.fee_id, "amount": 999999}).status_code, 400)
        self.assertEqual(self.client.post("/api/departments/", {"code": "CS", "name": "x"}).status_code, 400)
        self.assertEqual(self.client.get("/api/students/?course=abc").status_code, 400)
        self.assertEqual(self.client.get("/api/students/999/").status_code, 404)
    def test_student_isolation(self):
        other = User.objects.create_user("other", password="x")
        Student.objects.create(user=other, course=Course.objects.get())
        self.login("other")
        for key in ("attendance", "marks", "student-fees", "payments"):
            self.assertEqual(self.client.get(f"/api/{key}/").data["count"], 0, key)
        self.assertEqual(self.client.get(f"/api/payments/{Payment.objects.get().pk}/").status_code, 404)
        self.assertEqual(self.client.post("/api/notices/", {}).status_code, 403)
        self.assertEqual(self.client.get("/manage/users/").status_code, 403)
    def test_faculty_limits(self):
        u = User.objects.create_user("f2", password="x", role="FACULTY")
        from academics.models import Faculty, Subject
        Faculty.objects.create(user=u, employee_id="F2", department=Department.objects.get())
        self.login("f2")
        data = {"name": "X", "subject": Subject.objects.get().pk, "date": "2026-12-01", "max_marks": 50}
        self.assertEqual(self.client.post("/api/examinations/", data).status_code, 400)
        from operations.models import Examination
        self.assertFalse(Examination.objects.filter(name="X").exists())
        self.assertEqual(self.client.get("/api/payments/").status_code, 403)
        self.login("faculty")
        self.assertEqual(self.client.post("/api/examinations/", data).status_code, 201)
