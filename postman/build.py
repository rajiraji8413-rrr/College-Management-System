import json
items = []
def add(name, method, url, status, body=None, token="admin_token", save=None):
    script = [f'pm.test("status {status}", () => pm.response.to.have.status({status}));']
    if save: script.append(f'pm.environment.set("{save[0]}", pm.response.json().{save[1]});')
    head = [{"key": "Content-Type", "value": "application/json"}]
    if token: head.append({"key": "Authorization", "value": "Token {{%s}}" % token})
    req = {"method": method, "header": head, "url": "{{base_url}}" + url}
    if body is not None: req["body"] = {"mode": "raw", "raw": json.dumps(body)}
    items.append({"name": name, "request": req, "event": [{"listen": "test", "script": {"exec": script}}]})
for who in ("admin", "student"):
    add(f"Login {who}", "POST", "/auth/login/", 200, {"username": who, "password": "{{password}}"}, None, (f"{who}_token", "token"))
add("Invalid login", "POST", "/auth/login/", 400, {"username": "admin", "password": "bad"}, None)
for k in "users students faculty departments courses semesters subjects enrollments attendance examinations marks fee-structures student-fees payments timetable notices".split():
    add(f"List {k}", "GET", f"/{k}/", 200)
add("Unauthorized", "GET", "/students/", 401, token=None)
add("Forbidden", "POST", "/departments/", 403, {}, "student_token")
add("Missing fields", "POST", "/students/", 400, {})
add("Nonexistent", "GET", "/students/999999/", 404)
add("Invalid ID", "GET", "/students/abc/", 404)
add("Create user", "POST", "/users/", 201, {"username": "pm_{{$timestamp}}", "password": "Str0ng!Pass9", "role": "STUDENT"}, save=("user_id", "id"))
add("Create student", "POST", "/students/", 201, {"user": "{{user_id}}", "course": 1}, save=("student_id", "id"))
add("Duplicate student", "POST", "/students/", 400, {"user": "{{user_id}}", "course": 1})
add("Update student", "PATCH", "/students/{{student_id}}/", 200, {"course": 1})
add("Enroll", "POST", "/enrollments/", 201, {"student": "{{student_id}}", "semester": 1, "academic_year": "2026-2027"})
add("Mark attendance", "POST", "/attendance/", 201, {"student": "{{student_id}}", "subject": 1, "date": "2026-12-01", "present": True})
add("Results", "GET", "/marks/", 200, token="student_token")
add("Record payment", "POST", "/payments/", 201, {"fee": 1, "amount": "1.00"})
add("Overpayment", "POST", "/payments/", 400, {"fee": 1, "amount": "999999"})
add("Delete student", "DELETE", "/students/{{student_id}}/", 204)
json.dump({"info": {"name": "College Management API", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"}, "item": items}, open("postman/college_management_api_collection.json", "w"), indent=1)
env = {"base_url": "http://127.0.0.1:8000/api", "password": "Demo@12345", "admin_token": "", "student_token": ""}
json.dump({"name": "College local", "values": [{"key": k, "value": v, "enabled": True} for k, v in env.items()]}, open("postman/college_management_environment.json", "w"), indent=1)
