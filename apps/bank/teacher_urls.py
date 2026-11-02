from django.urls import path

from . import teacher_views as v

urlpatterns = [
    path('', v.question_list, name='teacher_questions'),
    path('upload/', v.question_upload, name='teacher_question_upload'),
    path('<int:pk>/remove/', v.question_remove, name='teacher_question_remove'),
]