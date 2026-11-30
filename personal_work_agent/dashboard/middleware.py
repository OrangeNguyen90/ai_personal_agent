import uuid

from django.contrib.auth import logout
from django.http import JsonResponse
from django.shortcuts import redirect

from .audit_context import correlation_id
from .db_context import actor_context
from .mfa import required_for
from .models import UserPreference


class PrivateRequestMiddleware:
    """Apply per-request security headers without holding a DB transaction open."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.correlation_id = uuid.uuid4()
        token = correlation_id.set(request.correlation_id)
        try:
            return self.handle(request)
        finally:
            correlation_id.reset(token)

    def handle(self, request):
        if request.user.is_authenticated:
            with actor_context(request.user):
                preference, _ = UserPreference.objects.get_or_create(owner=request.user)
                session_version = preference.session_version
                invalid = (
                    (request.session.get('security_session_version') not in (None, session_version))
                    or (required_for(request.user) and not request.user.is_verified())
                )
            if invalid:
                logout(request)
                if request.path.startswith('/api/'):
                    response = JsonResponse({'error': 'Login session revoked.'}, status=401)
                else:
                    response = redirect('login')
            else:
                request.session['security_session_version'] = session_version
                # Model calls may take a while; keep DB transactions short around queries.
                response = self.get_response(request)
        else:
            response = self.get_response(request)
        response['Cache-Control'] = 'private, no-store'
        response['X-Request-ID'] = str(request.correlation_id)
        return response
