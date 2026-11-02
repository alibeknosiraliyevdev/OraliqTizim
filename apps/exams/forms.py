from decimal import Decimal, InvalidOperation

from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.permissions import teacher_groups
from apps.bank.models import QuestionBatch
from apps.bank.teacher_views import visible_questions

from .models import Exam
from .services import question_pool


class ExamForm(forms.ModelForm):
    total_score = forms.DecimalField(
        label="Oraliqning jami bali", min_value=Decimal('0.5'),
        max_digits=6, decimal_places=2, initial=10)
    groups = forms.ModelMultipleChoiceField(
        queryset=None, widget=forms.CheckboxSelectMultiple, label="Qaysi guruhlar topshiradi")
    batches = forms.ModelMultipleChoiceField(
        queryset=None, required=False, widget=forms.CheckboxSelectMultiple,
        label="Yuklagan Excel fayllaringizdan")
    topics = forms.MultipleChoiceField(
        required=False, widget=forms.CheckboxSelectMultiple, label="Mavzular bo'yicha")

    class Meta:
        model = Exam
        fields = ['title', 'duration_min', 'questions_count', 'max_chars']

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['groups'].queryset = teacher_groups(user)
        batches = QuestionBatch.objects.all()
        if user.role != 'admin':
            batches = batches.filter(uploaded_by=user)
        self.fields['batches'].queryset = batches
        topics = (visible_questions(user).exclude(topic='')
                  .values_list('topic', flat=True).distinct().order_by('topic'))
        self.fields['topics'].choices = [(t, t) for t in topics]

    def clean(self):
        data = super().clean()
        count, total = data.get('questions_count'), data.get('total_score')
        groups = data.get('groups')
        if not count or total is None:
            return data
        if count < 1:
            self.add_error('questions_count', "Kamida 1 ta savol bo'lishi kerak.")
            return data

        # ---- ballar taqsimoti: har savol o'rni uchun ball, yig'indisi jami ballga teng ----
        raw = [x.strip().replace(',', '.') for x in self.data.getlist('points')]
        try:
            points = [Decimal(x).quantize(Decimal('0.01')) for x in raw]
        except (InvalidOperation, ValueError):
            raise ValidationError("Savollar balli son bo'lishi kerak.")
        if len(points) != count:
            raise ValidationError(f"Har bir savol uchun ball kiriting ({count} ta).")
        if any(p <= 0 for p in points):
            raise ValidationError("Har bir savolning bali 0 dan katta bo'lishi kerak.")
        if sum(points) != total.quantize(Decimal('0.01')):
            raise ValidationError(
                f"Savollar ballari yig'indisi ({sum(points)}) jami ball ({total}) ga teng emas.")
        data['points'] = points

        # ---- tanlangan manbada yetarli savol bormi ----
        if groups:
            batches = list(data.get('batches') or [])
            topics = data.get('topics') or []
            for g in groups:
                available = question_pool(g, batches, topics).count()
                if available < count:
                    raise ValidationError(
                        f"«{g.name}» guruhi uchun tanlangan manbalarda {available} ta faol savol bor, "
                        f"kerak: {count} ta. Ko'proq to'plam yoki mavzu belgilang.")
        return data