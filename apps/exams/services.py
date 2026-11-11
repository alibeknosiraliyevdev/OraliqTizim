import random
from datetime import timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.bank.models import Question

from .ai import queue_ai_review
from .models import Answer, Attempt

GRACE = timedelta(seconds=10)   # tarmoq kechikishi uchun qisqa zaxira


class NotEnoughQuestions(Exception):
    """Talaba guruhi uchun faol savollar yetarli emas."""

def question_pool(group, batches=None, topics=None):
    """Guruh uchun oraliqning savollar fondi: tanlangan to'plam YOKI mavzulardan."""
    qs = Question.objects.filter(is_active=True, groups=group)
    cond = Q()
    if batches:
        cond |= Q(batches__in=batches)
    if topics:
        cond |= Q(topic__in=topics)
    if batches or topics:
        qs = qs.filter(cond)
    return qs.distinct()

@transaction.atomic
def get_or_start_attempt(student, exam):
    """Talabaning urinishini qaytaradi; birinchi marta bo'lsa, o'z guruhining
    savollaridan tasodifiy tanlab biriktiradi (FR-03, FR-04)."""
    attempt, created = Attempt.objects.get_or_create(student=student, exam=exam)
    if created:
        group = student.group
        if group is None:
            raise NotEnoughQuestions("Talabaga guruh biriktirilmagan")
        ids = list(question_pool(group, list(exam.batches.all()), exam.topics)
                   .values_list('id', flat=True))
        if len(ids) < exam.questions_count:
            raise NotEnoughQuestions(
                f"Guruh uchun faol savollar {len(ids)} ta, kerak: {exam.questions_count} ta")
        chosen = random.sample(ids, exam.questions_count)
        attempt.questions.set(chosen)
        weights = exam.slot_scores()
        Answer.objects.bulk_create([
            Answer(attempt=attempt, question_id=qid, max_score=weights[i])
            for i, qid in enumerate(chosen)
        ])
    return attempt, created


def finalize_if_expired(attempt):
    """Vaqt tugagan bo'lsa, urinishni avtomatik topshirilgan qiladi (FR-13)."""
    if attempt.status == Attempt.Status.DRAFT and timezone.now() > attempt.deadline + GRACE:
        changed = Attempt.objects.filter(pk=attempt.pk, status='draft').update(
            status='submitted', submitted_at=attempt.deadline)
        attempt.refresh_from_db()
        if changed:                      # faqat birinchi o'tishda AI tekshiruvi boshlanadi
            queue_ai_review(attempt.pk)
    return attempt


def validate_items(exam, items):
    if not isinstance(items, list):
        raise ValueError("items list bölişi kerak")
    if len(items) > exam.max_items:
        raise ValueError(f'band soni {exam.max_items} dan oşmasin')
    cleaned = []
    for it in items:
        if not isinstance(it, str):
            raise ValueError("band matn bölişi kerak")
        it = it.strip()
        if len(it) > exam.max_chars:
            raise ValueError(f'band {exam.max_chars} belgidan oşmasin')
        if it:
            cleaned.append(it)
    return cleaned


def save_answer(attempt, question_id, items, client_version):
    """Qaytaradi: ('ok', yangi_versiya) | ('closed', None) | ('conflict', None)."""
    attempt = finalize_if_expired(attempt)
    if attempt.status != Attempt.Status.DRAFT or not attempt.exam.is_active:
        return 'closed', None
    cleaned = validate_items(attempt.exam, items)
    # Versiya va holat tekshiruvi bitta atomik UPDATE ichida (Therac-25 chorasi)
    updated = Answer.objects.filter(
        attempt=attempt, question_id=question_id,
        version=client_version, attempt__status='draft',
    ).update(items=cleaned, version=F('version') + 1, updated_at=timezone.now())
    if not updated:
        return 'conflict', None
    version = Answer.objects.values_list('version', flat=True).get(
        attempt=attempt, question_id=question_id)
    return 'ok', version


def submit_attempt(attempt):
    """Takroran chaqirilsa ham zarar yo'q (idempotent)."""
    changed = Attempt.objects.filter(pk=attempt.pk, status='draft').update(
        status='submitted', submitted_at=timezone.now())
    attempt.refresh_from_db()
    if changed:                          
        queue_ai_review(attempt.pk)
    return attempt

def get_active_attempt(user, finalize=True):
    """Talabaning hozir davom etayotgan urinishi: ochiq oraliqda, topshirilmagan, vaqti tugamagan."""
    if getattr(user, 'role', None) != 'student':
        return None
    qs = (Attempt.objects
          .filter(student=user, status=Attempt.Status.DRAFT, exam__is_active=True)
          .select_related('exam').order_by('-started_at'))
    for a in qs:
        if finalize:
            a = finalize_if_expired(a)                 # vaqti tugagan bo'lsa, topshirilgan qilinadi
            if a.status != Attempt.Status.DRAFT:
                continue
        elif a.is_expired:
            continue
        return a
    return None