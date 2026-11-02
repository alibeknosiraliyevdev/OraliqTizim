from django.urls import path

from . import views

urlpatterns = [
    path('', views.student_home, name='student_home'),
    path('exam/<int:exam_id>/', views.student_exam, name='student_exam'),
    path('exam/<int:exam_id>/save/', views.api_save, name='api_save'),
    path('exam/<int:exam_id>/submit/', views.api_submit, name='api_submit'),
    path('exam/<int:exam_id>/violation/', views.api_violation, name='api_violation'),
    path('exam/<int:exam_id>/result/', views.student_result, name='student_result'),
]