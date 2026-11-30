"""Database-backed account throttle, shared across Django processes."""
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.backends import ModelBackend
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from .models import LoginThrottle, SecurityEvent
from .mfa import required_for
from .services import record_event


class ThrottledBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        # otp_token is consumed below; passing it to ModelBackend would add it
        # to the user lookup and break the normal password authentication path.
        submitted_token = kwargs.pop('otp_token', None)
        key = salted_hmac('login-throttle', str(username).strip().casefold()).hexdigest()
        now = timezone.now()
        with transaction.atomic():
            LoginThrottle.objects.get_or_create(key=key, defaults={'window_started': now})
            throttle = LoginThrottle.objects.select_for_update().get(key=key)
            if throttle.locked_until and throttle.locked_until > now:
                record_event(None, 'login.throttled', key, 'denied')
                return None
            if now - throttle.window_started >= timedelta(seconds=settings.LOGIN_LOCK_SECONDS):
                throttle.failures = 0
                throttle.locked_until = None
                throttle.window_started = now
            user = super().authenticate(request, username=username, password=password, **kwargs)
            if user is not None and required_for(user):
                from django_otp import verify_token
                from django_otp.plugins.otp_totp.models import TOTPDevice
                token = submitted_token or (request.POST.get('otp_token', '') if request else '')
                devices = list(TOTPDevice.objects.filter(user=user, confirmed=True, name='primary')[:2])
                device = verify_token(user, devices[0].persistent_id, token) if len(devices) == 1 and token else None
                if device is None:
                    user = None
                else:
                    user.otp_device = device
            if user is None:
                throttle.failures += 1
                if throttle.failures >= settings.LOGIN_MAX_FAILURES:
                    throttle.locked_until = now + timedelta(seconds=settings.LOGIN_LOCK_SECONDS)
                record_event(None, 'login.failed', key, 'denied')
            else:
                throttle.failures = 0
                throttle.locked_until = None
                record_event(user, 'login.success')
            throttle.save()
            return user

