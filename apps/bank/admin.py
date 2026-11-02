from django import forms
from django.contrib import admin, messages
from django.shortcuts import redirect, render
from django.urls import path

from apps.accounts.models import StudentGroup

from .models import Question
from .services import import_questions


class ExcelImportForm(forms.Form):
    file = forms.FileField(label="Excel fayl (.xlsx)")

    def clean_file(self):
        f = self.cleaned_data['file']
        if not f.name.lower().endswith('.xlsx'):
            raise forms.ValidationError("Faqat .xlsx fayl yuklash mumkin.")
        if f.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Fayl 2 MB dan katta bo'lmasligi kerak.")
        return f


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('short_text', 'topic', 'difficulty', 'is_active', 'group_names', 'created_by')
    list_filter = ('difficulty', 'is_active', 'topic', 'groups')
    search_fields = ('text_uz', 'text_ru', 'text_en', 'topic')
    list_editable = ('is_active',)
    filter_horizontal = ('groups',)
    readonly_fields = ('created_by',)
    actions = ['attach_to_all_groups']
    change_list_template = 'admin/bank/question/change_list.html'

    @admin.display(description="Savol")
    def short_text(self, obj):
        return obj.text_uz[:70]

    @admin.display(description="Guruhlar")
    def group_names(self, obj):
        return ", ".join(g.name for g in obj.groups.all()) or "—"

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('groups')

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="Tanlangan savollarni barcha guruhlarga ulash")
    def attach_to_all_groups(self, request, queryset):
        groups = StudentGroup.objects.all()
        for q in queryset:
            q.groups.add(*groups)
        self.message_user(
            request, f"{queryset.count()} ta savol {groups.count()} ta guruhga ulandi.")

    def get_urls(self):
        custom = [path('import-excel/',
                       self.admin_site.admin_view(self.import_excel),
                       name='bank_question_import')]
        return custom + super().get_urls()

    def import_excel(self, request):
        if request.method == 'POST':
            form = ExcelImportForm(request.POST, request.FILES)
            if form.is_valid():
                try:
                    result = import_questions(form.cleaned_data['file'], user=request.user)
                except Exception:
                    messages.error(request, "Faylni o'qib bo'lmadi. Namuna shaklidagi .xlsx fayl yuklang.")
                else:
                    messages.success(
                        request,
                        f"Yuklandi: {result.created}, o'tkazib yuborildi (takror): {result.skipped}")
                    for n, msg in result.errors[:10]:
                        messages.warning(request, f"{n}-qator: {msg}")
                return redirect('..')
        else:
            form = ExcelImportForm()
        context = {**self.admin_site.each_context(request), 'form': form,
                   'title': "Savollarni Excel dan yuklash", 'opts': self.model._meta}
        return render(request, 'admin/bank/question/import_excel.html', context)