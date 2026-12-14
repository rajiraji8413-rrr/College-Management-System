import os, sys, json, django

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"; django.setup()
from django.conf import settings; settings.ALLOWED_HOSTS=["testserver"]
from django.db import transaction, connection
from rest_framework.test import APIClient
from accounts.models import User
from accounts.resources import RES
from academics.models import *
from operations.models import *
assert connection.vendor=="mysql"
def client(n):
    c=APIClient()
    if n:
        u=User.objects.get(username=n); c.force_authenticate(u); c.force_login(u)
    return c
stu=Student.objects.get(user__username="student"); sub=Subject.objects.get(code="MCA101"); sem=sub.semester; exam=Examination.objects.get(); fee=StudentFee.objects.get(student=stu); fac=Faculty.objects.get(); tt=Timetable.objects.first(); other=Student.objects.exclude(pk=stu.pk).first()
cases=[]
def run(desc,who,method,url,data,exp):
    with transaction.atomic():
        r=getattr(client(who),method)(url,data,**({"format":"json"} if method!="get" else {}))
        transaction.set_rollback(True)
    cases.append([f"V{len(cases)+1:02d}",desc,who or "anonymous",f"{method.upper()} {url}",str(exp),str(r.status_code),"Pass" if r.status_code==exp else "Fail"])
mk={"exam":exam.pk,"student":stu.pk}
run("Anonymous list request",None,"get","/api/students/",None,401)
run("Duplicate department code","admin","post","/api/departments/",{"code":"CS","name":"Other"},400)
run("Duplicate course code","admin","post","/api/courses/",{"code":"MCA","name":"X","department":sem.course.department_id},400)
run("Repeated semester number","admin","post","/api/semesters/",{"course":sem.course_id,"number":1},400)
run("Duplicate subject code","admin","post","/api/subjects/",{"code":"MCA101","name":"X","semester":sem.pk},400)
run("Student profile for faculty user","admin","post","/api/students/",{"user":fac.user_id,"course":sem.course_id},400)
run("Role change of a profiled user","admin","patch",f"/api/users/{stu.user_id}/",{"role":"FACULTY"},400)
run("Weak password","admin","post","/api/users/",{"username":"weak","password":"123","role":"STUDENT"},400)
run("Duplicate enrollment","admin","post","/api/enrollments/",{"student":stu.pk,"semester":sem.pk,"academic_year":"2026-2027"},400)
run("Future attendance date","faculty","post","/api/attendance/",{"student":stu.pk,"subject":sub.pk,"date":"2999-01-01"},400)
run("Marks above maximum","faculty","patch",f"/api/marks/{Marks.objects.get(student=stu).pk}/",{"score":"101"},400)
run("Negative marks","faculty","patch",f"/api/marks/{Marks.objects.get(student=stu).pk}/",{"score":"-1"},400)
run("Duplicate marks","faculty","post","/api/marks/",{**mk,"score":"50"},400)
run("Maximum below existing score","faculty","patch",f"/api/examinations/{exam.pk}/",{"max_marks":10},400)
run("Fee reduced below payments","admin","patch",f"/api/fee-structures/{fee.structure_id}/",{"amount":"1"},400)
run("Zero payment","admin","post","/api/payments/",{"fee":fee.pk,"amount":"0"},400)
run("Edit a payment","admin","patch",f"/api/payments/{Payment.objects.first().pk}/",{"amount":"5"},405)
run("Timetable room clash","admin","post","/api/timetable/",{"subject":sub.pk,"faculty":fac.pk,"day":tt.day,"period":tt.period,"room":tt.room},400)
run("Period out of range","admin","post","/api/timetable/",{"subject":sub.pk,"faculty":fac.pk,"day":3,"period":9,"room":"Z"},400)
run("Delete department in use","admin","delete",f"/api/departments/{sem.course.department_id}/",None,409)
run("Admin deletes own account","admin","delete",f"/api/users/{User.objects.get(username='admin').pk}/",None,400)
run("Faculty creates department","faculty","post","/api/departments/",{"code":"Z","name":"Z"},403)
run("Faculty reads payments","faculty","get","/api/payments/",None,403)
run("Student reads users","student","get","/api/users/",None,403)
run("Student marks attendance","student","post","/api/attendance/",{},403)
run("Student reads another profile","student","get",f"/api/students/{other.pk}/",None,404)
run("Student opens another receipt","student","get",f"/receipt/{Payment.objects.exclude(fee__student=stu).first().pk}/",None,404)
run("Invalid filter value","admin","get","/api/students/?course=abc",None,400)
run("Faculty publishes notice","faculty","post","/api/notices/",{"title":"T","body":"B"},201)
run("Student reads notices","student","get","/api/notices/",None,200)
for c in cases: print(*c, sep=" | ")
print(len(cases), "run,", sum(c[-1]=="Pass" for c in cases), "passed")
