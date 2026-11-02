from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
# Create your models here.

class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'student', 'Talaba'
        TEACHER = 'teacher', "O'qituvchi"
        ADMIN = 'admin', 'Admin'

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    lms_id = models.CharField(max_length=20, unique=True, null=True, blank=True)
    group = models.ForeignKey(
        'StudentGroup', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='students', verbose_name="Guruh",
    )

    def save(self, *args, **kwargs):
        if self.is_superuser:                  
            self.role = self.Role.ADMIN
        if self.role == self.Role.ADMIN:       
            self.is_staff = True
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Foydalanuvchi"
        verbose_name_plural= 'Foydalanuvchilar'

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

class StudentGroup(models.Model):
    name = models.CharField("Guruh", max_length=50, unique=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='teaching_groups', verbose_name="O'qituvchi",
        limit_choices_to={'role__in': ['teacher', 'admin']},
    )

    class Meta:
        verbose_name = "Guruh"
        verbose_name_plural = "Guruhlar"

    def __str__(self):
        return self.name

