from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver
from .db_context import actor_context
from .models import UserPreference, SecurityEvent
from .services import record_event


@receiver(user_logged_in)
def stamp_session(sender, request, user, **kwargs):
    with actor_context(user):
        preference, _ = UserPreference.objects.get_or_create(owner=user)
        request.session['security_session_version'] = preference.session_version


@receiver(user_logged_out)
def audit_logout(sender, request, user, **kwargs):
    if user is not None:
        record_event(user, 'logout')

