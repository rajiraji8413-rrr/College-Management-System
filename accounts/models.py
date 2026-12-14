from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.core.exceptions import ValidationError

class Manager(UserManager):
    def create_superuser(self, *args, **extra):
        extra.setdefault("role", "ADMIN")
        return super().create_superuser(*args, **extra)

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        FACULTY = "FACULTY", "Faculty"
        STUDENT = "STUDENT", "Student"
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    objects = Manager()
    @property
    def is_admin(self): return self.is_superuser or self.role == "ADMIN"
    def clean(self):
        super().clean()
        for name, role in (("student", "STUDENT"), ("faculty", "FACULTY")):
            if self.pk and hasattr(self, name) and self.role != role:
                raise ValidationError({"role": f"This user has a {name} profile."})
