from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from django.utils.translation import gettext_lazy as _

from .models import User


class StyledPasswordChangeForm(PasswordChangeForm):
    error_messages = {
        **PasswordChangeForm.error_messages,
        'password_incorrect': _("Eski parol notöğri kiritilgan."),
        'password_mismatch': _("Yangi parollar bir-biriga mos kelmadi."),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hints = {
            'old_password': _('Eski parolni kiriting'),
            'new_password1': _('Yangi parolni kiriting'),
            'new_password2': _('Yangi parolni takrorlang'),
        }
        for name, text in hints.items():
            self.fields[name].widget.attrs['placeholder'] = text
        self.fields['new_password1'].help_text = _(
            "Kamida 8 belgi bölsin; faqat raqamlardan iborat bölmasin va oddiy parol bölmasin.")


class LanguageForm(forms.Form):
    # Til nomlari tarjima qilinmaydi: har doim o'z tilida ko'rinadi
    language = forms.ChoiceField(choices=User.Language.choices, widget=forms.RadioSelect)
