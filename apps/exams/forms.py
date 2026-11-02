from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.permissions import teacher_groups
from apps.bank.models import QuestionBatch
from apps.bank.teacher_views import visible_questions

from .models import Exam
from .services import question_pool


class ExamForm(forms.ModelForm):
    groups = forms.ModelMultipleChoiceField(
        queryset=None, widget=forms.CheckboxSelectMultiple, label="Qaysi guruhlar topshiradi")
    batches = forms.ModelMultipleChoiceField(
        queryset=None, required=False, widget=forms.CheckboxSelectMultiple,
        label="Yuklagan Excel fayllaringizdan")
    topics = forms.MultipleChoiceField(
        required=False, widget=forms.CheckboxSelectMultiple, label="Mavzular bo'yicha")

    class Meta:
        model = Exam
        fields = ['title', 'duration_min', 'questions_count',
                  'question_max_score', 'max_items', 'max_chars']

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
        groups, count = data.get('groups'), data.get('questions_count')
        if not groups or not count:
            return data
        if count < 1:
            self.add_error('questions_count', "Kamida 1 ta savol bo'lishi kerak.")
            return data
        batches = list(data.get('batches') or [])
        topics = data.get('topics') or []
        for g in groups:
            available = question_pool(g, batches, topics).count()
            if available < count:
                raise ValidationError(
                    f"«{g.name}» guruhi uchun tanlangan manbalarda {available} ta faol savol bor, "
                    f"kerak: {count} ta. Ko'proq to'plam yoki mavzu belgilang.")
        return data