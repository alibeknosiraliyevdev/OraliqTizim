from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'student', _("Talaba")
        TEACHER = 'teacher', _("Öqituvçi")
        ADMIN = 'admin', _("Admin")

    class Language(models.TextChoices):
        # Til nomlari tarjima qilinmaydi: har doim o'z tilida ko'rinadi
        UZ = 'uz', "Özbekça"
        RU = 'ru', 'Русский'
        EN = 'en', 'English'

    role = models.CharField(_("Rol"), max_length=10, choices=Role.choices, default=Role.STUDENT)
    lms_id = models.CharField(_("LMS ID"), max_length=20, unique=True, null=True, blank=True)
    group = models.ForeignKey(
        'StudentGroup', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='students', verbose_name=_("Guruh"),
    )
    language = models.CharField(
        _("Interfeys tili"), max_length=2, default=Language.UZ,
        choices=Language.choices,
    )

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        if self.role == self.Role.ADMIN:
            self.is_staff = True
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = _("Foydalanuvçi")
        verbose_name_plural = _("Foydalanuvçilar")

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"


class StudentGroup(models.Model):
    name = models.CharField(_("Guruh"), max_length=50, unique=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='teaching_groups', verbose_name=_("Öqituvçi"),
        limit_choices_to={'role__in': ['teacher', 'admin']},
    )

    class Meta:
        verbose_name = _("Guruh")
        verbose_name_plural = _("Guruhlar")

    def __str__(self):
        return self.name
