from django.contrib import admin

from .models import AiReview, Answer, Attempt, Exam, ExamViolation, Grade


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    can_delete = False
    readonly_fields = ('question', 'items', 'version')


class ViolationInline(admin.TabularInline):
    model = ExamViolation
    extra = 0
    can_delete = False
    readonly_fields = ('kind', 'detail', 'client_time', 'created_at')


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ('title', 'duration_min', 'questions_count', 'question_max_score', 'is_active')


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'status', 'started_at', 'submitted_at')
    list_filter = ('exam', 'status')
    search_fields = ('student__username', 'student__lms_id')
    inlines = [AnswerInline, ViolationInline]


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ('answer', 'score', 'source', 'graded_by')
    list_filter = ('source',)


@admin.register(AiReview)
class AiReviewAdmin(admin.ModelAdmin):
    list_display = ('answer', 'status', 'suggested_score', 'model_name', 'updated_at')
    list_filter = ('status',)
    readonly_fields = ('answer', 'status', 'suggested_score', 'feedback', 'model_name', 'error')