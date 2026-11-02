from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import teacher_groups, teacher_required
from .forms import ExamForm
from .services import submit_attempt
from .ai import queue_ai_review
from .models import AiReview, Attempt, Exam, ExamViolation, Grade


def visible_attempts(user):
    """FR-18: o'qituvchi faqat o'z guruhi talabalarining urinishlarini ko'radi."""
    qs = Attempt.objects.select_related('student', 'student__group', 'exam')
    if user.role == 'admin':
        return qs
    return qs.filter(student__group__teacher=user)


def visible_exams(user):
    """O'qituvchi o'zi yaratgan yoki o'z guruhlariga tegishli oraliqlarni ko'radi."""
    qs = Exam.objects.all()
    if user.role != 'admin':
        qs = qs.filter(Q(created_by=user) | Q(groups__in=teacher_groups(user))).distinct()
    return qs

@teacher_required
def teacher_home(request):
    exams = visible_exams(request.user).prefetch_related('groups', 'batches').order_by('-created_at')
    return render(request, 'teacher/home.html', {'exams': exams})

@teacher_required
def exam_create(request):
    points = request.POST.getlist('points') if request.method == 'POST' else []
    if request.method == 'POST':
        form = ExamForm(request.POST, user=request.user)
        if form.is_valid():
            exam = form.save(commit=False)
            exam.created_by = request.user
            exam.topics = form.cleaned_data['topics']
            pts = form.cleaned_data['points']
            exam.score_distribution = [str(p) for p in pts]
            exam.question_max_score = max(pts)
            exam.save()
            exam.groups.set(form.cleaned_data['groups'])
            exam.batches.set(form.cleaned_data['batches'])
            messages.success(request, f"«{exam.title}» oraliq yaratildi.")
            return redirect('teacher_home')
    else:
        form = ExamForm(user=request.user)
    return render(request, 'teacher/exam_form.html', {'form': form, 'points': points})

@teacher_required
@require_POST
def exam_toggle(request, exam_id):
    exam = get_object_or_404(visible_exams(request.user), pk=exam_id)
    exam.is_active = not exam.is_active
    exam.save(update_fields=['is_active', 'updated_at'])
    if exam.is_active:
        messages.success(request, f"«{exam.title}» qayta ochildi.")
    else:
        n = 0
        for a in Attempt.objects.filter(exam=exam, status=Attempt.Status.DRAFT):
            submit_attempt(a)                 # yozilgani saqlanadi, baholashga o'tadi
            n += 1
        messages.success(
            request,
            f"«{exam.title}» yopildi. Talabalar endi bajara olmaydi, faqat natijani ko'radi. "
            f"Jarayondagi {n} ta ish topshirilgan deb qabul qilindi.")
    return redirect('teacher_home')

@teacher_required
def teacher_attempts(request, exam_id):
    exam = get_object_or_404(visible_exams(request.user), pk=exam_id)
    attempts = (visible_attempts(request.user).filter(exam=exam)
                .annotate(graded=Count('answers__grade'),
                          total=Sum('answers__grade__score'),
                          ai_done=Count('answers__ai_review',
                                        filter=Q(answers__ai_review__status='done')))
                .order_by('student__group__name', 'student__last_name', 'student__username'))
    return render(request, 'teacher/attempts.html', {
        'exam': exam, 'attempts': attempts,
        'max_total': exam.max_total,
        'ai_on': settings.AI_ENABLED,
    })


@teacher_required
def teacher_grade(request, attempt_id):
    attempt = get_object_or_404(visible_attempts(request.user), pk=attempt_id)
    answers = list(attempt.answers.select_related(
        'question', 'grade', 'ai_review', 'attempt__exam').order_by('id'))
    posted = request.POST if request.method == 'POST' else None
    errors, to_save = {}, []

    if posted is not None:
        if attempt.status != Attempt.Status.SUBMITTED:
            messages.error(request, "Talaba hali topshirmagan, baholab bo'lmaydi.")
            return redirect('teacher_attempts', exam_id=attempt.exam_id)
        for a in answers:
            raw = posted.get(f'score_{a.id}', '').strip().replace(',', '.')
            if raw == '':
                continue
            try:
                score = Decimal(raw)
            except InvalidOperation:
                errors[a.id] = "Ball son bo'lishi kerak"
                continue
            if not score.is_finite() or score < 0 or score > a.limit:
                errors[a.id] = f"Ball 0 dan {a.limit.normalize()} gacha bo'lishi kerak"
                continue
            score = score.quantize(Decimal('0.01'))
            comment = posted.get(f'comment_{a.id}', '').strip()[:1000]
            ai = getattr(a, 'ai_review', None)
            if ai and ai.status == AiReview.Status.DONE:
                source = (Grade.Source.AI_CONFIRMED if ai.suggested_score == score
                          else Grade.Source.AI_EDITED)
            else:
                source = Grade.Source.MANUAL
            to_save.append((a, score, comment, source))
        if not errors:
            with transaction.atomic():
                for a, score, comment, source in to_save:
                    Grade.objects.update_or_create(
                        answer=a,
                        defaults={'score': score, 'comment': comment,
                                  'graded_by': request.user, 'source': source})
            messages.success(request, f"Saqlandi: {len(to_save)} ta savol baholandi.")
            return redirect('teacher_attempts', exam_id=attempt.exam_id)

    rows = []
    for a in answers:
        grade = getattr(a, 'grade', None)
        ai = getattr(a, 'ai_review', None)
        ai_ready = ai is not None and ai.status == AiReview.Status.DONE
        prefilled = False
        if posted is not None:
            score_val = posted.get(f'score_{a.id}', '')
            comment_val = posted.get(f'comment_{a.id}', '')
        elif grade:
            score_val, comment_val = grade.score, grade.comment
        elif ai_ready:
            score_val, comment_val, prefilled = ai.suggested_score, ai.feedback, True
        else:
            score_val, comment_val = '', ''
        rows.append({'answer': a, 'text': a.question.get_text('uz'), 'limit': a.limit,
                     'score': score_val, 'comment': comment_val, 'error': errors.get(a.id),
                     'ai': ai, 'grade': grade, 'prefilled': prefilled})
    return render(request, 'teacher/grade.html', {
        'attempt': attempt, 'rows': rows,
        'max_total': sum(r['limit'] for r in rows),
        'can_grade': attempt.status == Attempt.Status.SUBMITTED,
        'ai_on': settings.AI_ENABLED,
    })

@teacher_required
@require_POST
def teacher_ai_review(request, attempt_id):
    attempt = get_object_or_404(visible_attempts(request.user), pk=attempt_id)
    if not settings.AI_ENABLED:
        messages.error(request, "AI tekshiruvi o'chirilgan.")
    elif attempt.status != Attempt.Status.SUBMITTED:
        messages.error(request, "Talaba hali topshirmagan.")
    elif queue_ai_review(attempt.id, force=True):
        messages.info(request, "AI tekshiruvi boshlandi. Bir necha soniyadan keyin sahifani yangilang.")
    else:
        messages.error(request, "AI sozlanmagan (API kalit yo'q).")
    return redirect('teacher_grade', attempt_id=attempt.id)


@teacher_required
def teacher_violations(request, exam_id):
    exam = get_object_or_404(visible_exams(request.user), pk=exam_id)
    attempts = (visible_attempts(request.user).filter(exam=exam)
                .annotate(v_count=Count('violations'))
                .order_by('-v_count', 'student__username'))
    return render(request, 'teacher/violations.html', {'exam': exam, 'attempts': attempts})


@teacher_required
def teacher_violation_detail(request, attempt_id):
    attempt = get_object_or_404(visible_attempts(request.user), pk=attempt_id)
    summary = [
        (ExamViolation.Kind(k).label, n)
        for k, n in attempt.violations.values_list('kind').annotate(n=Count('id')).order_by('-n')
    ]
    return render(request, 'teacher/violation_detail.html', {
        'attempt': attempt, 'violations': attempt.violations.all(), 'summary': summary,
    })