from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext

from apps.exams.i18n import UI

from .forms import LanguageForm, StyledPasswordChangeForm


class SafeLogoutView(LogoutView):
    """Oraliq davom etayotgan talaba tizimdan chiqa olmaydi."""

    def post(self, request, *args, **kwargs):
        from apps.exams.services import get_active_attempt
        attempt = get_active_attempt(request.user)
        if attempt is not None:
            messages.error(
                request,
                gettext("Oraliq davom etmoqda. Avval javoblaringizni topşiring, "
                        "şundan keyin tizimdan çiqişingiz mumkin."))
            return redirect('student_exam', exam_id=attempt.exam_id)
        return super().post(request, *args, **kwargs)


@login_required
def profile_settings(request):
    user = request.user
    is_student = user.role == 'student'
    tab = request.GET.get('tab', 'password')
    if tab not in ('password', 'language'):
        tab = 'password'

    pw_form = StyledPasswordChangeForm(user)
    lang_form = LanguageForm(initial={'language': request.session.get('lang') or user.language})

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'password':
            tab = 'password'
            pw_form = StyledPasswordChangeForm(user, request.POST)
            if pw_form.is_valid():
                pw_form.save()
                update_session_auth_hash(request, pw_form.user)
                messages.success(request, gettext("Parol muvaffaqiyatli özgartirildi."))
                return redirect(reverse('profile_settings') + '?tab=password')
        elif action == 'language':
            tab = 'language'
            lang_form = LanguageForm(request.POST)
            if lang_form.is_valid():
                user.language = lang_form.cleaned_data['language']
                user.save(update_fields=['language'])
                request.session['lang'] = user.language
                translation.activate(user.language)   # xabar yangi tilda chiqsin
                messages.success(request, gettext("Til özgartirildi."))
                return redirect(reverse('profile_settings') + '?tab=language')

    ctx = {'tab': tab, 'pw_form': pw_form, 'lang_form': lang_form}
    if is_student:
        ctx['ui'] = UI[request.session.get('lang') or user.language]
    return render(request, 'accounts/profile.html', ctx)
