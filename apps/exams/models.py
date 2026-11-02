from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from decimal import Decimal
from apps.bank.models import Question
from apps.base.models import BaseModel


class Exam(BaseModel):
    title = models.CharField("Nomi", max_length=200)
    duration_min = models.PositiveSmallIntegerField("Davomiyligi (daqiqa)", default=40)
    questions_count = models.PositiveSmallIntegerField("Savollar soni", default=3)
    max_items = models.PositiveSmallIntegerField("Ro'yxatdagi maksimal band soni", default=10)
    max_chars = models.PositiveSmallIntegerField("Javobning maksimal belgi soni", default=2000)
    question_max_score = models.DecimalField(
        "Har savol uchun maksimal ball", max_digits=5, decimal_places=2, default=10)
    is_active = models.BooleanField("Faol", default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_exams', verbose_name="Yaratuvchi")
    groups = models.ManyToManyField(
        'accounts.StudentGroup', related_name='exams', blank=True, verbose_name="Guruhlar")
    batches = models.ManyToManyField(
        'bank.QuestionBatch', related_name='exams', blank=True, verbose_name="Excel to'plamlar")
    topics = models.JSONField("Mavzular", default=list, blank=True)
    score_distribution = models.JSONField("Savollar balli (tartib bo'yicha)", default=list, blank=True)

    def slot_scores(self):
        """Har savol o'rni (1-savol, 2-savol...) uchun maksimal ball."""
        if self.score_distribution and len(self.score_distribution) == self.questions_count:
            return [Decimal(str(x)) for x in self.score_distribution]
        return [self.question_max_score] * self.questions_count

    @property
    def max_total(self):
        return sum(self.slot_scores())
    
    class Meta:
        verbose_name = "Oraliq nazorat"
        verbose_name_plural = "Oraliq nazoratlar"

    def __str__(self):
        return self.title


class Attempt(BaseModel):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Qoralama'
        SUBMITTED = 'submitted', 'Topshirilgan'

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
        verbose_name = "Urinish"
        verbose_name_plural = "Urinishlar"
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
    items = models.JSONField("Javob bandlari", default=list, blank=True)
    version = models.PositiveIntegerField(default=1)
    max_score = models.DecimalField("Maksimal ball", max_digits=5, decimal_places=2, null=True, blank=True)

    @property
    def limit(self):
        """Shu savol uchun maksimal ball (eski javoblarda oraliqdagi umumiy qiymat)."""
        return self.max_score if self.max_score is not None else self.attempt.exam.question_max_score

    class Meta:
        verbose_name = "Javob"
        verbose_name_plural = "Javoblar"
        constraints = [
            models.UniqueConstraint(fields=['attempt', 'question'], name='unique_answer_per_question'),
        ]

    def __str__(self):
        return f"{self.attempt} / savol {self.question_id}"


class Grade(BaseModel):
    class Source(models.TextChoices):
        MANUAL = 'manual', "O'qituvchi o'zi baholadi"
        AI_CONFIRMED = 'ai_confirmed', 'AI taklifi tasdiqlandi'
        AI_EDITED = 'ai_edited', "AI taklifi o'zgartirildi"

    answer = models.OneToOneField(Answer, on_delete=models.CASCADE, related_name='grade')
    score = models.DecimalField("Ball", max_digits=5, decimal_places=2)
    comment = models.TextField("Izoh", blank=True)
    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='given_grades',
    )
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.MANUAL)

    class Meta:
        verbose_name = "Baho"
        verbose_name_plural = "Baholar"

    def __str__(self):
        return f"{self.answer} = {self.score}"


class ExamViolation(models.Model):
    class Kind(models.TextChoices):
        TAB_LEAVE = 'tab_leave', "Boshqa oyna/tabga o'tdi"
        COPY_PASTE = 'copy_paste', "Nusxalash/qo'yish urinishi"
        SCREENSHOT = 'screenshot', 'Skrinshot urinishi'
        PRINT = 'print', 'Chop etish urinishi'
        SHORTCUT = 'shortcut', 'Taqiqlangan tugma/amal'
        DEVTOOLS = 'devtools', 'DevTools ochishga urinish'
        RELOAD_LOCK = 'page_reload_during_lock', 'Qulf paytida sahifani yangiladi'

    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='violations')
    kind = models.CharField(max_length=40, choices=Kind.choices)
    detail = models.CharField(max_length=200, blank=True)
    client_time = models.DateTimeField(null=True, blank=True)   # brauzer vaqti
    created_at = models.DateTimeField(auto_now_add=True)        # server vaqti (ishonchli)

    class Meta:
        verbose_name = "Qoida buzilishi"
        verbose_name_plural = "Qoida buzilishlari"
        ordering = ['created_at']

    def __str__(self):
        return f"{self.attempt} — {self.get_kind_display()}"


class AiReview(BaseModel):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Tekshirilmoqda'
        DONE = 'done', 'Tayyor'
        FAILED = 'failed', 'Xato'

    answer = models.OneToOneField(Answer, on_delete=models.CASCADE, related_name='ai_review')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    suggested_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)
    model_name = models.CharField(max_length=60, blank=True)
    error = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "AI tekshiruvi"
        verbose_name_plural = "AI tekshiruvlari"

    def __str__(self):
        return f"AI: {self.answer} ({self.get_status_display()})"