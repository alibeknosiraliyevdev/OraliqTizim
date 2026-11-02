from django.contrib.auth.backends import ModelBackend
from .models import User


class LMSIDBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        lms_id = username or kwargs.get('lms_id')

        if lms_id is None or password is None:
            return None

        try:
            user = User.objects.get(lms_id=lms_id)
        except User.DoesNotExist:
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user

        return None