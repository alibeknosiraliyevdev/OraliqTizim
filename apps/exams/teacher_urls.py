from django.urls import path

from . import teacher_views as v

urlpatterns = [
    path('', v.teacher_home, name='teacher_home'),
    path('exam/new/', v.exam_create, name='teacher_exam_create'),
    path('exam/<int:exam_id>/toggle/', v.exam_toggle, name='teacher_exam_toggle'),
    path('exam/<int:exam_id>/attempts/', v.teacher_attempts, name='teacher_attempts'),
    path('attempt/<int:attempt_id>/grade/', v.teacher_grade, name='teacher_grade'),
    path('attempt/<int:attempt_id>/ai/', v.teacher_ai_review, name='teacher_ai_review'),
    path('exam/<int:exam_id>/violations/', v.teacher_violations, name='teacher_violations'),
    path('attempt/<int:attempt_id>/violations/', v.teacher_violation_detail,
         name='teacher_violation_detail'),
]