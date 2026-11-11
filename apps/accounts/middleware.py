from django.conf import settings
from django.utils import translation


class UserLanguageMiddleware:
    """Foydalanuvchi tilini (session yoki profil) har so'rovda faollashtiradi."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = request.session.get('lang')
        if not lang and request.user.is_authenticated:
            lang = request.user.language
        if lang not in ('uz', 'ru', 'en'):
            lang = settings.LANGUAGE_CODE
        translation.activate(lang)
        request.LANGUAGE_CODE = lang
        try:
            return self.get_response(request)
        finally:
            translation.deactivate()