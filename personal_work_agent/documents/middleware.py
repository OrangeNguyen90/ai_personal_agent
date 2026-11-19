from django.conf import settings
from django.core.exceptions import TooManyFilesSent
from django.shortcuts import render
from django.utils.deprecation import MiddlewareMixin


class UploadLimitMiddleware(MiddlewareMixin):
    """Handle multipart file limits before CSRF middleware parses request.POST."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        if (request.method == 'POST' and
                request.content_type == 'multipart/form-data' and
                request.resolver_match.url_name in {'documents', 'document_detail'}):
            try:
                request.FILES
            except TooManyFilesSent:
                return render(request, 'documents/upload_limit.html', {
                    'limit': settings.DATA_UPLOAD_MAX_NUMBER_FILES,
                }, status=400)
        return None
