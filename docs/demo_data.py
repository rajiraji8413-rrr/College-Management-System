from datetime import date, timedelta
from accounts.models import User
from academics.models import *
from operations.models import *
admin=User.objects.get(username="admin"); fac=Faculty.objects.get(); sem=Semester.objects.get(); sub=Subject.objects.get()
d2=Department.objects.create(code="CM",name="Commerce"); c2=Course.objects.create(code="MCOM",name="Master of Commerce",department=d2); Semester.objects.create(course=c2,number=1)
sub2=Subject.objects.create(code="MCA102",name="Database Systems",semester=sem,faculty=fac)
exam=Examination.objects.get(); fs=FeeStructure.objects.get()
for i,(f,l) in enumerate([("Arun","Kumar"),("Divya","Raman"),("Karthik","S"),("Meena","Lakshmi"),("Rahul","Nair")]):
    u=User.objects.create_user(f.lower(),password="Demo@12345",first_name=f,last_name=l)
    s=Student.objects.create(user=u,course=sem.course); Enrollment.objects.create(student=s,semester=sem,academic_year="2026-2027")
    Marks.objects.create(exam=exam,student=s,score=55+i*9); fee=StudentFee.objects.create(student=s,structure=fs); Payment.objects.create(fee=fee,amount=5000*(i+1))
for k in range(1,6):
    for n,s in enumerate(Student.objects.filter(enrollment__semester=sem)):
        for j in (sub,sub2):
            Attendance.objects.get_or_create(student=s,subject=j,date=date.today()-timedelta(days=k),defaults={"present":(n+k+j.pk)%4!=0})
Timetable.objects.create(subject=sub2,faculty=fac,day=2,period=2,room="A102")
Notice.objects.create(title="Internal examination",body="Internal 2 begins next month.",author=fac.user)
