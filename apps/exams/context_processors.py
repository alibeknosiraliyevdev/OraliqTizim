from .services import get_active_attempt


def exam_lock(request):
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        return {'active_attempt': get_active_attempt(user, finalize=False)}
    return {}