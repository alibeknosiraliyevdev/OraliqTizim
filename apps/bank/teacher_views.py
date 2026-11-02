from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import teacher_groups, teacher_required

from .models import Question
from .services import import_questions


def visible_questions(user):
    """O'qituvchi faqat o'z guruhlariga biriktirilgan savollarni ko'radi (admin hammasini)."""
    qs = Question.objects.all()
    if user.role != 'admin':
        qs = qs.filter(groups__in=teacher_groups(user)).distinct()
    return qs


class UploadForm(forms.Form):
    batch_name = forms.CharField(
        label="To'plam nomi", max_length=200, required=False,
        help_text="Oraliq yaratganda shu nom bo'yicha tanlaysiz. Bo'sh qoldirsangiz fayl nomi olinadi.")
    groups = forms.ModelMultipleChoiceField(
        queryset=None, widget=forms.CheckboxSelectMultiple, label="Qaysi guruhlar uchun")
    file = forms.FileField(label="Excel fayl (.xlsx)")

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['groups'].queryset = teacher_groups(user)   # begona guruhni tanlab bo'lmaydi

    def clean_file(self):
        f = self.cleaned_data['file']
        if not f.name.lower().endswith('.xlsx'):
            raise forms.ValidationError("Faqat .xlsx fayl yuklash mumkin.")
        if f.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Fayl 2 MB dan katta bo'lmasligi kerak.")
        return f


@teacher_required
def question_list(request):
    my_groups = list(teacher_groups(request.user))
    my_ids = {g.id for g in my_groups}
    qs = visible_questions(request.user).prefetch_related('groups').order_by('-created_at')
    gid = request.GET.get('group', '')
    if gid.isdigit() and int(gid) in my_ids:
        qs = qs.filter(groups__id=int(gid))
    page = Paginator(qs, 25).get_page(request.GET.get('page'))
    for q in page:
        q.my_groups = [g for g in q.groups.all() if g.id in my_ids]
    return render(request, 'teacher/questions.html', {
        'page': page, 'groups': my_groups, 'selected': gid,
    })


@teacher_required
def question_upload(request):
    has_groups = teacher_groups(request.user).exists()
    if request.method == 'POST':
        form = UploadForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            try:
                f = form.cleaned_data['file']
                res = import_questions(
                    f, user=request.user, groups=form.cleaned_data['groups'],
                    batch_name=form.cleaned_data['batch_name'] or f.name)
            except Exception:
                messages.error(request, "Faylni o'qib bo'lmadi. Namuna shaklidagi .xlsx fayl yuklang.")
            else:
                name = f"«{res.batch.name}» to'plami: " if res.batch else ""
                messages.success(
                    request,
                    f"{name}yangi savollar {res.created}, mavjud savollar guruhga ulandi {res.linked}, "
                    f"takrorlar o'tkazib yuborildi {res.skipped}.")
                for n, msg in res.errors[:10]:
                    messages.warning(request, f"{n}-qator: {msg}")
                return redirect('teacher_questions')
    else:
        form = UploadForm(user=request.user)
    return render(request, 'teacher/question_upload.html',
                  {'form': form, 'has_groups': has_groups})


@teacher_required
@require_POST
def question_remove(request, pk):
    """Savolni o'qituvchining guruhlaridan chiqaradi (boshqa guruhlarda qoladi)."""
    q = get_object_or_404(visible_questions(request.user), pk=pk)
    q.groups.remove(*teacher_groups(request.user))
    messages.success(request, "Savol guruhdan chiqarildi.")
    return redirect('teacher_questions')