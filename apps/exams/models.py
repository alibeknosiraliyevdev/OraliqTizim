from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from decimal import Decimal
from apps.bank.models import Question
from apps.base.models import BaseModel


class Exam(BaseModel):
    title = models.CharField(_("Nomi"), max_length=200)
    duration_min = models.PositiveSmallIntegerField(_("Davomiyligi (daqiqa)"), default=40)
    questions_count = models.PositiveSmallIntegerField(_("Savollar soni"), default=3)
    max_items = models.PositiveSmallIntegerField(_("Röyxatdagi maksimal band soni"), default=10)
    max_chars = models.PositiveSmallIntegerField(_("Javobning maksimal belgi soni"), default=2000)
    question_max_score = models.DecimalField(
        _("Har savol uçun maksimal ball"), max_digits=5, decimal_places=2, default=10)
    is_active = models.BooleanField(_("Faol"), default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_exams', verbose_name=_("Yaratuvçi"))
    groups = models.ManyToManyField(
        'accounts.StudentGroup', related_name='exams', blank=True, verbose_name=_("Guruhlar"))
    batches = models.ManyToManyField(
        'bank.QuestionBatch', related_name='exams', blank=True, verbose_name=_("Excel töplamlar"))
    topics = models.JSONField(_("Mavzular"), default=list, blank=True)
    score_distribution = models.JSONField(_("Savollar balli (tartib böyiça)"), default=list, blank=True)

    def slot_scores(self):
        """Har savol o'rni (1-savol, 2-savol...) uchun maksimal ball."""
        if self.score_distribution and len(self.score_distribution) == self.questions_count:
            return [Decimal(str(x)) for x in self.score_distribution]
        return [self.question_max_score] * self.questions_count

    @property
    def max_total(self):
        return sum(self.slot_scores())
    
    class Meta:
        verbose_name = _("Oraliq nazorat")
        verbose_name_plural = _("Oraliq nazoratlar")

    def __str__(self):
        return self.title


class Attempt(BaseModel):
    class Status(models.TextChoices):
        DRAFT = 'draft', _('Qoralama')
        SUBMITTED = 'submitted', _('Topşirilgan')

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='attempts', limit_choices_to={'role': 'student'},
    )
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='attempts')
    questions = models.ManyToManyField(Question, related_name='attempts', blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Uriniş")
        verbose_name_plural = _("Urinişlar")
        constraints = [
            models.UniqueConstraint(fields=['student', 'exam'], name='unique_attempt_per_exam'),
        ]

    def __str__(self):
        return f"{self.student} — {self.exam}"

    @property
    def deadline(self):
        return self.started_at + timedelta(minutes=self.exam.duration_min)

    @property
    def is_expired(self):
        return timezone.now() > self.deadline


class Answer(BaseModel):
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name='answers')
    items = models.JSONField(_("Javob bandlari"), default=list, blank=True)
    version = models.PositiveIntegerField(default=1)
    max_score = models.DecimalField(_("Maksimal ball"), max_digits=5, decimal_places=2, null=True, blank=True)

    @property
    def limit(self):
        """Shu savol uchun maksimal ball (eski javoblarda oraliqdagi umumiy qiymat)."""
        return self.max_score if self.max_score is not None else self.attempt.exam.question_max_score

    class Meta:
        verbose_name = _("Javob")
        verbose_name_plural = _("Javoblar")
        constraints = [
            models.UniqueConstraint(fields=['attempt', 'question'], name='unique_answer_per_question'),
        ]

    def __str__(self):
        return f"{self.attempt} / savol {self.question_id}"


class Grade(BaseModel):
    class Source(models.TextChoices):
        MANUAL = 'manual', _("Öqituvçi özi baholadi")
        AI_CONFIRMED = 'ai_confirmed', _('AI taklifi tasdiqlandi')
        AI_EDITED = 'ai_edited', _("AI taklifi özgartirildi")

    answer = models.OneToOneField(Answer, on_delete=models.CASCADE, related_name='grade')
    score = models.DecimalField(_("Ball"), max_digits=5, decimal_places=2)
    comment = models.TextField(_("Izoh"), blank=True)
    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='given_grades',
    )
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.MANUAL)

    class Meta:
        verbose_name = _("Baho")
        verbose_name_plural = _("Baholar")

    def __str__(self):
        return f"{self.answer} = {self.score}"


class ExamViolation(models.Model):
    class Kind(models.TextChoices):
        TAB_LEAVE = 'tab_leave', _("Boşqa oyna/tabga ötdi")
        COPY_PASTE = 'copy_paste', _("Nusxalaş/qöyiş urinişi")
        SCREENSHOT = 'screenshot', _('Skrinşot urinişi')
        PRINT = 'print', _('Çop etiş urinişi')
        SHORTCUT = 'shortcut', _('Taqiqlangan tugma/amal')
        DEVTOOLS = 'devtools', _('DevTools oçişga uriniş')
        RELOAD_LOCK = 'page_reload_during_lock', _('Qulf paytida sahifani yangiladi')
        RE_ENTRY = 're_entry', _('Oraliq sahifasiga qayta kirdi')
        FULLSCREEN_EXIT = 'fullscreen_exit', "To'liq ekrandan chiqdi"

    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='violations')
    kind = models.CharField(max_length=40, choices=Kind.choices)
    detail = models.CharField(max_length=200, blank=True)
    client_time = models.DateTimeField(null=True, blank=True)   # brauzer vaqti
    created_at = models.DateTimeField(auto_now_add=True)        # server vaqti (ishonchli)

    class Meta:
        verbose_name = _("Qoida buzilişi")
        verbose_name_plural = _("Qoida buzilişlari")
        ordering = ['created_at']

    def __str__(self):
        return f"{self.attempt} — {self.get_kind_display()}"


class AiReview(BaseModel):
    class Status(models.TextChoices):
        PENDING = 'pending', _('Tekşirilmoqda')
        DONE = 'done', _('Tayyor')
        FAILED = 'failed', _('Xato')

    answer = models.OneToOneField(Answer, on_delete=models.CASCADE, related_name='ai_review')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    suggested_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)
    model_name = models.CharField(max_length=60, blank=True)
    error = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = _("AI tekşiruvi")
        verbose_name_plural = _("AI tekşiruvlari")

    def __str__(self):
        return f"AI: {self.answer} ({self.get_status_display()})"