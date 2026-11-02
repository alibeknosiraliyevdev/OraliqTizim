from django.conf import settings
from django.db import models

from apps.base.models import BaseModel

class QuestionBatch(BaseModel):
    """Bitta Excel fayldan yuklangan savollar to'plami."""
    name = models.CharField("Nomi", max_length=200)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='question_batches')

    class Meta:
        verbose_name = "Savollar to'plami (Excel)"
        verbose_name_plural = "Savollar to'plamlari (Excel)"
        ordering = ['-created_at']

    def __str__(self):
        return self.name

class Question(BaseModel):
    class Difficulty(models.TextChoices):
        EASY = 'easy', 'Oson'
        MEDIUM = 'medium', "O'rta"
        HARD = 'hard', 'Qiyin'

    text_uz = models.TextField("Savol matni (o'zbekcha)")
    text_ru = models.TextField("Savol matni (ruscha)", blank=True)
    text_en = models.TextField("Savol matni (inglizcha)", blank=True)
    topic = models.CharField("Mavzu", max_length=100, blank=True)
    difficulty = models.CharField(
        "Qiyinlik", max_length=10, choices=Difficulty.choices, default=Difficulty.MEDIUM
    )
    is_active = models.BooleanField("Faol", default=True)
    reference_answer = models.TextField(
        "Etalon javob / baholash mezoni (AI uchun)", blank=True)
    groups = models.ManyToManyField(
        'accounts.StudentGroup', related_name='questions', blank=True, verbose_name="Guruhlar")
    batches = models.ManyToManyField(
        'QuestionBatch', related_name='questions', blank=True, verbose_name="Excel to'plamlar")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Muallif",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
        limit_choices_to={'role__in': ['teacher', 'admin']},
    )

    class Meta:
        verbose_name = "Savol"
        verbose_name_plural = "Savollar"
        ordering = ['-created_at']

    def __str__(self):
        return self.text_uz[:60]

    def get_text(self, lang='uz'):
        """Tanlangan tildagi matn; tarjima yo'q bo'lsa, o'zbekchasi qaytadi."""
        return getattr(self, f'text_{lang}', '') or self.text_uz