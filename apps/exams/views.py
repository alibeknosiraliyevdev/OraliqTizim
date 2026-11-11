import json
from datetime import timedelta
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext
from django.views.decorators.http import require_POST
from django.db.models import Count, Sum

from .i18n import LANGS, UI
from .services import (NotEnoughQuestions, finalize_if_expired, get_or_start_attempt,
                       save_answer, submit_attempt)
from django.utils.dateparse import parse_datetime
from .models import Attempt, Exam, ExamViolation


def student_required(view):
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.user.role != 'student':
            return HttpResponseForbidden(gettext("Faqat talabalar uçun"))
        return view(request, *args, **kwargs)
    return wrapper

def get_lang(request):
    lang = request.GET.get('lang')
    if lang in LANGS:
        request.session['lang'] = lang
    lang = request.session.get('lang') or request.user.language or 'uz'
    translation.activate(lang)   # gettext/{% trans %} ham shu tilda ishlasin
    return lang

def student_exams(user):
    """Guruhning barcha oraliqlari (yopilganlari ham: natijani ko'rish uchun)."""
    if not user.group_id:
        return Exam.objects.none()
    return Exam.objects.filter(groups=user.group_id)


@student_required
def student_home(request):
    lang = get_lang(request)
    attempts = {
        a.exam_id: a for a in Attempt.objects.filter(student=request.user)
        .annotate(graded=Count('answers__grade'), total=Sum('answers__grade__score'))
    }
    rows, got, maxsum = [], 0, 0
    for e in student_exams(request.user).order_by('-created_at'):
        a = attempts.get(e.id)
        done = bool(a and a.status == Attempt.Status.SUBMITTED and a.graded >= e.questions_count)
        if done:
            got += a.total or 0
            maxsum += e.max_total
        rows.append({'exam': e, 'attempt': a, 'done': done})
    percent = round(float(got) / float(maxsum) * 100, 1) if maxsum else 0
    return render(request, 'student/home.html', {
        'rows': rows, 'got': got, 'maxsum': maxsum, 'percent': percent,
        'ui': UI[lang], 'lang': lang,
    })


@student_required
def student_exam(request, exam_id):
    lang = get_lang(request)
    exam = get_object_or_404(student_exams(request.user), pk=exam_id)
    if not exam.is_active:                                  # ustoz yopgan
        if Attempt.objects.filter(student=request.user, exam=exam).exists():
            return redirect('student_result', exam_id=exam.id)
        return render(request, 'student/error.html',
                      {'ui': UI[lang], 'lang': lang, 'closed': True}, status=403)
    try:
        attempt, created = get_or_start_attempt(request.user, exam)
    except NotEnoughQuestions:
        return render(request, 'student/error.html', {'ui': UI[lang], 'lang': lang}, status=503)
    attempt = finalize_if_expired(attempt)
    if not created and attempt.status == Attempt.Status.DRAFT:
        recent = attempt.violations.filter(
            kind=ExamViolation.Kind.RE_ENTRY,
            created_at__gte=timezone.now() - timedelta(seconds=20)).exists()
        if not recent:                       # tez-tez yangilashda yozuv ko'payib ketmasin
            ExamViolation.objects.create(attempt=attempt, kind=ExamViolation.Kind.RE_ENTRY)
    if attempt.status == Attempt.Status.SUBMITTED:
        return redirect('student_result', exam_id=exam.id)
    answers = attempt.answers.select_related('question', 'attempt__exam').order_by('id')
    remaining = max(0, int((attempt.deadline - timezone.now()).total_seconds()))
    data = {
        'status': attempt.status,
        'remaining': remaining,
        'maxItems': exam.max_items,
        'maxChars': exam.max_chars,
        'ui': UI[lang],
        'urls': {
            'save': reverse('api_save', args=[exam.id]),
            'submit': reverse('api_submit', args=[exam.id]),
            'violation': reverse('api_violation', args=[exam.id]),
        },
        'questions': [
            {'id': a.question_id, 'text': a.question.get_text(lang), 'items': a.items,
             'version': a.version, 'maxScore': f'{a.limit.normalize():f}'}
            for a in answers
        ],
    }
    return render(request, 'student/exam.html',
                  {'exam': exam, 'data': data, 'ui': UI[lang], 'lang': lang})


@student_required
def student_result(request, exam_id):
    lang = get_lang(request)
    attempt = get_object_or_404(
        Attempt.objects.select_related('exam'), student=request.user, exam_id=exam_id)
    attempt = finalize_if_expired(attempt)
    if attempt.status != Attempt.Status.SUBMITTED:
        return redirect('student_exam', exam_id=exam_id)
    rows = []
    for a in attempt.answers.select_related('question', 'grade', 'attempt__exam').order_by('id'):
        rows.append({'text': a.question.get_text(lang), 'items': a.items,
                     'limit': a.limit, 'grade': getattr(a, 'grade', None)})
    graded = [r['grade'] for r in rows if r['grade']]
    return render(request, 'student/result.html', {
        'exam': attempt.exam, 'rows': rows,
        'complete': len(graded) == len(rows) and bool(rows),
        'total': sum(g.score for g in graded),
        'max_total': sum(r['limit'] for r in rows),
        'ui': UI[lang], 'lang': lang,
    })


@student_required
@require_POST
def api_save(request, exam_id):
    # Faqat o'z urinishi: boshqa talabaniki bo'lsa, 404 (NFR-07)
    attempt = get_object_or_404(Attempt, student=request.user, exam_id=exam_id)
    try:
        payload = json.loads(request.body)
        question_id = int(payload['question_id'])
        version = int(payload['version'])
        items = payload['items']
    except (ValueError, KeyError, TypeError):
        return JsonResponse({'error': 'bad_request'}, status=400)
    try:
        status, new_version = save_answer(attempt, question_id, items, version)
    except ValueError as exc:
        return JsonResponse({'error': 'invalid', 'detail': str(exc)}, status=400)
    if status == 'closed':
        return JsonResponse({'error': 'closed'}, status=403)
    if status == 'conflict':
        return JsonResponse({'error': 'conflict'}, status=409)
    return JsonResponse({'version': new_version})


@student_required
@require_POST
def api_submit(request, exam_id):
    attempt = get_object_or_404(Attempt, student=request.user, exam_id=exam_id)
    submit_attempt(attempt)
    return JsonResponse({'status': 'submitted'})


MAX_VIOLATIONS = 300


@student_required
@require_POST
def api_violation(request, exam_id):
    attempt = get_object_or_404(Attempt, student=request.user, exam_id=exam_id)
    if attempt.status != Attempt.Status.DRAFT:
        return JsonResponse({'ok': False}, status=403)
    try:
        data = json.loads(request.body or '{}')
    except ValueError:
        return JsonResponse({'error': 'bad_request'}, status=400)
    kind = data.get('kind', '')
    if kind not in ExamViolation.Kind.values:
        return JsonResponse({'error': 'bad_kind'}, status=400)
    total = attempt.violations.count()
    if total < MAX_VIOLATIONS:
        ExamViolation.objects.create(
            attempt=attempt, kind=kind,
            detail=str(data.get('detail', ''))[:200],
            client_time=parse_datetime(str(data.get('client_time') or '')),
        )
        total += 1
    return JsonResponse({'ok': True, 'total': total})