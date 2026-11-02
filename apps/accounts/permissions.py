from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

from .models import StudentGroup


def teacher_required(view):
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.user.role not in ('teacher', 'admin'):
            return HttpResponseForbidden("Faqat o'qituvchilar uchun")
        return view(request, *args, **kwargs)
    return wrapper


def teacher_groups(user):
    """O'qituvchining guruhlari (admin uchun hammasi)."""
    qs = StudentGroup.objects.all()
    return qs if user.role == 'admin' else qs.filter(teacher=user)