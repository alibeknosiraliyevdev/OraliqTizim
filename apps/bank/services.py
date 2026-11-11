from dataclasses import dataclass, field

from django.db import transaction
from openpyxl import load_workbook

from .models import Question, QuestionBatch

DIFFICULTY = {
    'oson': 'easy', 'easy': 'easy',
    "örta": 'medium', 'orta': 'medium', 'medium': 'medium', "o'rta": 'medium',
    'qiyin': 'hard', 'hard': 'hard',
}
FALSE_VALUES = {"yöq", 'yoq', "yo'q" ,'no', '0', 'false', 'faol emas'}


@dataclass
class ImportResult:
    created: int = 0
    skipped: int = 0
    linked: int = 0          # mavjud savol yangi guruhga ulandi
    errors: list = field(default_factory=list)
    batch: object = None     # yaratilgan to'plam


def _cell(value):
    return str(value).strip() if value is not None else ''


@transaction.atomic
def import_questions(file, user=None, groups=None, batch_name=''):
    groups = list(groups or [])
    wb = load_workbook(file, read_only=True, data_only=True)
    ws = wb.active
    result = ImportResult()

    existing = dict(Question.objects.values_list('text_uz', 'id'))
    seen, to_create, dup_ids = set(), [], set()

    for n, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        cells = [_cell(c) for c in (list(row) + [None] * 6)[:6]]
        text_uz, text_ru, text_en, topic, diff, active = cells
        if not any(cells):
            continue
        if not text_uz:
            result.errors.append((n, "matn_uz böş"))
            continue
        difficulty = DIFFICULTY.get(diff.lower()) if diff else 'medium'
        if difficulty is None:
            result.errors.append((n, f"qiyinlik notöğri: '{diff}'"))
            continue
        if text_uz in existing:
            dup_ids.add(existing[text_uz])
            result.skipped += 1
            continue
        if text_uz in seen:
            result.skipped += 1
            continue
        seen.add(text_uz)
        to_create.append(Question(
            text_uz=text_uz, text_ru=text_ru, text_en=text_en, topic=topic,
            difficulty=difficulty,
            is_active=active.lower() not in FALSE_VALUES, created_by=user,
        ))

    created = Question.objects.bulk_create(to_create)
    result.created = len(created)
    question_ids = [q.id for q in created] + list(dup_ids)

    if groups:
        Through = Question.groups.through
        links = [Through(question_id=qid, studentgroup_id=g.id)
                 for qid in question_ids for g in groups]
        Through.objects.bulk_create(links, ignore_conflicts=True)
        result.linked = len(dup_ids)

    # Faylning barcha savollari (yangi va avvaldan bor) bitta to'plamga birlashtiriladi
    if batch_name and question_ids:
        batch = QuestionBatch.objects.create(name=batch_name[:200], uploaded_by=user)
        BatchThrough = Question.batches.through
        BatchThrough.objects.bulk_create(
            [BatchThrough(question_id=qid, questionbatch_id=batch.id) for qid in question_ids],
            ignore_conflicts=True)
        result.batch = batch
    return result