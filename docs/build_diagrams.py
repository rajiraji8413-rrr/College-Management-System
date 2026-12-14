import subprocess, os, sys, django
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"; django.setup()
from django.apps import apps
def dot(name,body,extra="rankdir=LR"):
    g=f'digraph G {{ {extra}; dpi=170; node[fontname="Helvetica",fontsize=11,shape=box,style="rounded,filled",fillcolor="#eef3ff"]; edge[fontname="Helvetica",fontsize=9]; {body} }}'
    subprocess.run(["dot","-Tpng","-o",f"diagrams/{name}.png"],input=g.encode(),check=True)
    open(f"diagrams/{name}.dot","w").write(g)
dot("architecture",'B[label="Web browser\\nBootstrap 5, Chart.js"]; P[label="Postman / API client"]; subgraph cluster_d{label="Django 5.2 application"; U[label="URL router"]; M[label="Middleware\\nsession, CSRF, authentication"]; W[label="Web views\\nweb.py, views.py, extras.py"]; A[label="DRF viewsets and serializers\\napi.py"]; R[label="Permission and scope layer\\nresources.py"]; O[label="Models and ORM"]; T[label="Templates"]; } D[label="MySQL 8",shape=cylinder]; B->M; P->M; M->U; U->W; U->A; W->R; A->R; R->O; W->T; O->D',"rankdir=TB")
uc={"admin":("Administrator",["Manage users","Manage students and faculty","Manage departments, courses, subjects","Manage enrollments","Manage fees and record payments","Manage timetable","Publish notices","Export reports"]),
"faculty":("Faculty",["Mark and update attendance","Manage examinations","Enter marks and publish results","Publish own notices","View assigned students and timetable","Export permitted reports"]),
"student":("Student",["View attendance","View published results","View fees and payments","Download fee receipt","View timetable","Read notices"])}
for k,(a,l) in uc.items():
    dot("usecase_"+k, f'A[label="«actor»\\n{a}",shape=box,style=filled,fillcolor="#ffe9b3"]; L[label="Log in",shape=ellipse]; subgraph cluster_s{{label="College Management System"; '+"".join(f'u{i}[label="{t}",shape=ellipse];' for i,t in enumerate(l))+'L;}'+"".join(f"A->u{i}[arrowhead=none]; u{i}->L[style=dashed,label=\"include\",constraint=false];" if i==0 else f"A->u{i}[arrowhead=none];" for i,t in enumerate(l))+"A->L[arrowhead=none]")
def activity(name,steps,decision,no):
    b='s[shape=circle,label="",fillcolor=black,width=.2]; e[shape=doublecircle,label="",fillcolor=black,width=.15];'
    nodes=["s"]
    for i,t in enumerate(steps): b+=f'n{i}[label="{t}"];'; nodes.append(f"n{i}")
    d=decision[0]; b+=f'd[shape=diamond,label="{decision[1]}"]; x[label="{no}",fillcolor="#ffe0e0"];'
    nodes.insert(d+1,"d"); nodes.append("e")
    for a,c in zip(nodes,nodes[1:]): b+=f'{a}->{c}'+('[label="yes"]' if a=="d" else "")+";"
    b+='d->x[label="no"]; x->e;'
    dot(name,b,"rankdir=TB")
activity("act_login",["Open login page","Enter username and password","Create session","Show dashboard for role"],(2,"Credentials valid\\nand account active?"),"Show error message")
activity("act_attendance",["Select subject and date","Load enrolled active students","Tick students present","Save all records in one transaction","Show confirmation"],(1,"Assigned subject and\\ndate not in future?"),"Refuse request")
activity("act_payment",["Select student fee","Enter amount","Lock fee row","Save payment","Receipt available"],(3,"Amount within\\npending balance?"),"Show validation error")
activity("act_result",["Create examination","Enter marks","Set published flag","Student views score, percentage, grade"],(2,"Student enrolled and\\nscore within maximum?"),"Reject marks")
def seq(name,actors,msgs):
    fig,ax=plt.subplots(figsize=(9,1.2+.55*len(msgs)),dpi=170); n=len(msgs)
    for i,a in enumerate(actors):
        ax.text(i,n+.8,a,ha="center",va="center",fontsize=9,bbox=dict(boxstyle="round",fc="#eef3ff")); ax.plot([i,i],[-.3,n+.45],"--",color="grey",lw=.8)
    for j,(a,b,t) in enumerate(msgs):
        y=n-j-.1; ax.annotate("",xy=(b,y),xytext=(a,y),arrowprops=dict(arrowstyle="->")); ax.text((a+b)/2,y+.1,f"{j+1}. {t}",ha="center",fontsize=8)
    ax.set_xlim(-.5,len(actors)-.5); ax.set_ylim(-.4,n+1.2); ax.axis("off"); fig.savefig(f"diagrams/{name}.png",bbox_inches="tight"); plt.close(fig)
seq("seq_token",["API client","Login view","Auth backend","MySQL"],[(0,1,"POST username, password"),(1,2,"authenticate()"),(2,3,"fetch user"),(3,2,"user row"),(2,1,"user object"),(1,3,"get or create token"),(1,0,"200 token")])
seq("seq_payment",["Admin","PaymentViewSet","Serializer","resources.save","MySQL"],[(0,1,"POST fee, amount"),(1,2,"validate"),(2,4,"full_clean: pending balance"),(2,3,"save(user, payments, obj)"),(3,4,"SELECT FOR UPDATE on fee"),(3,4,"full_clean, then INSERT"),(1,0,"201 payment")])
seq("seq_bulk",["Faculty","bulk view","resources.scope","MySQL"],[(0,1,"GET subject, date"),(1,2,"subjects for user"),(1,3,"enrolled students"),(1,0,"checklist"),(0,1,"POST present IDs"),(1,3,"update_or_create (transaction)"),(1,0,"redirect with message")])
seq("seq_result",["Student","Web view","resources.scope","MySQL"],[(0,1,"GET /manage/marks/"),(1,2,"scope(student, marks)"),(2,3,"own rows, published only"),(3,1,"marks"),(1,0,"table with grade")])
ms=[m for l in ("accounts","academics","operations") for m in apps.get_app_config(l).get_models()]
groups={"academic":["User","Department","Faculty","Course","Semester","Subject","Student","Enrollment"],"operations":["Student","Subject","Attendance","Examination","Marks","FeeStructure","StudentFee","Payment","Timetable","Notice"]}
by={m.__name__:m for m in ms}
for g,names in groups.items():
    er=cl=""
    for n in names:
        m=by[n]; fs=[f for f in m._meta.concrete_fields if not(n=="User" and f.name in("password","last_login","is_superuser","is_staff","date_joined"))]
        er+=f'{n}[shape=record,style=filled,label="{n}|'+"".join(("PK " if f.primary_key else "FK " if f.is_relation else "")+f.column+"\\l" for f in fs)+'"];'
        meth=[a for a,v in m.__dict__.items() if a in("clean","save","is_admin","paid","pending","percentage","grade")]
        cl+=f'{n}[shape=record,style=filled,label="{n}|'+"".join(f"{f.name}: {f.get_internal_type().replace('Field','')}\\l" for f in fs)+"|"+"".join(a+"()\\l" for a in meth)+'"];'
        for f in m._meta.concrete_fields:
            if f.is_relation and f.related_model.__name__ in names:
                card="1:1" if f.one_to_one else "N:1"
                er+=f'{n}->{f.related_model.__name__}[label="{card}",dir=none];'; cl+=f'{n}->{f.related_model.__name__}[label="{f.name} {card}",arrowhead=vee];'
    dot("er_"+g,er,"rankdir=LR; nodesep=.2"); dot("class_"+g,cl,"rankdir=LR; nodesep=.2")
ext='A[label="Administrator"];F[label="Faculty"];S[label="Student"];'
dot("dfd0",ext+'P[shape=circle,label="0\\nCollege\\nManagement\\nSystem"]; A->P[label="master data, fees, notices"]; P->A[label="statistics, reports"]; F->P[label="attendance, marks"]; P->F[label="classes, timetable"]; S->P[label="login, queries"]; P->S[label="results, receipts"]')
b=""
for i,(p,store,who,inp) in enumerate([("Authentication","D1 users","All users","credentials"),("Academic records","D2 academic records","Administrator","profiles, courses"),("Attendance","D3 attendance","Faculty","presence"),("Examinations","D4 exams and marks","Faculty","scores"),("Fees","D5 fees and payments","Administrator","fees, payments"),("Timetable and notices","D6 timetable, notices","Administrator / Faculty","slots, notices"),("Reports and views","D3, D4, D5 (read)","Student","requests / own results")],1):
    b+=f'e{i}[label="{who}",fillcolor="#ffe9b3",width=2]; p{i}[shape=ellipse,label="{i}.0 {p}",width=2.4]; d{i}[shape=cylinder,label="{store}",width=2]; e{i}->p{i}[label="{inp}"{",dir=both" if i==7 else ""}]; p{i}->d{i}[dir={"back" if i==7 else "both"}];'
dot("dfd1",b,"rankdir=LR; nodesep=.25; ranksep=1.1")
