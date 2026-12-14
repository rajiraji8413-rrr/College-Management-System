# College Management System

Django 5.2, Django REST Framework, MySQL 8, Bootstrap 5. Roles: Administrator, Faculty, Student.

## Install
1. Python 3.10+ and MySQL 8. (Linux: also install `libmysqlclient-dev` and `pkg-config`.)
2. `python -m venv venv`, then `venv\Scripts\activate` (Linux/macOS: `source venv/bin/activate`)
3. `pip install -r requirements.txt`
4. In MySQL:

       CREATE DATABASE college_db CHARACTER SET utf8mb4;
       CREATE USER 'college_user'@'localhost' IDENTIFIED BY 'your-password';
       GRANT ALL ON college_db.* TO 'college_user'@'localhost';
       GRANT ALL ON test_college_db.* TO 'college_user'@'localhost';

5. Copy `.env.example` to `.env`; set `SECRET_KEY` and `DB_PASSWORD`.
6. `python manage.py migrate`
7. `python manage.py seed_data` (logins `admin`, `faculty`, `student`; password `Demo@12345`; local demo only) or `python manage.py createsuperuser`
8. `python manage.py runserver` and open http://127.0.0.1:8000/

The browser needs internet access for Bootstrap and Chart.js.

## Features
Role dashboards with charts; management of users, students, faculty, departments, courses, semesters, subjects, enrollments, attendance (including bulk), exams, marks, fees, payments, timetable and notices; search and filters; CSV/PDF reports; PDF receipts; token-authenticated REST API at `/api/`.

Deleting a user, student or faculty member in the app or API deactivates the login and keeps history (Django `/admin/` still hard-deletes). Password reset e-mails print in the server console.

## Testing
- `python manage.py test`: 15 tests, passed on MySQL 8.0.46
- Postman: import both files in `postman/`, run in order on a freshly seeded database: 34 requests, passed with Newman
- Extra validation cases (30, passed): after `seed_data`, run `python manage.py shell < docs/demo_data.py`, then `python docs/functional.py`

## Documentation
`docs/` holds the report (DOCX and PDF), diagrams, screenshots and test logs.

## Known limitations
"Facultys" label on the admin dashboard; no combined mark totals; students see exams only after publication; payments are simulated; no production deployment settings.
