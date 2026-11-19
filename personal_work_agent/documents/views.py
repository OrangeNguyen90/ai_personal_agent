from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User, Group
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_GET
from django.utils.dateparse import parse_date

from .forms import UploadForm
from .models import Document, DocumentVersion, DocumentAuditLog, DocumentPermission
from .services import ingest


@login_required
@require_http_methods(['GET', 'POST'])
def index(request):
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        for upload in form.cleaned_data['files']:
            try:
                version = ingest(upload, request.user)
                messages.info(request, f'{version.original_filename}: {version.get_status_display()}')
            except ValidationError as exc:
                messages.error(request, '; '.join(exc.messages))
        return redirect('documents')
    docs = Document.objects.visible_to(request.user)
    query = request.GET.get('q', '').strip()[:200]
    if query:
        docs = docs.filter(Q(title__icontains=query) | Q(category__icontains=query) |
                           Q(versions__pages__content__icontains=query)).distinct()
    file_type = request.GET.get('type', '')
    if file_type:
        docs = docs.filter(versions__file_type=file_type).distinct()
    uploader = request.GET.get('uploader', '').strip()[:150]
    if uploader:
        docs = docs.filter(uploaded_by__username=uploader)
    for parameter, lookup in [('from', 'created_at__date__gte'), ('to', 'created_at__date__lte')]:
        try:
            day = parse_date(request.GET.get(parameter, ''))
        except ValueError:
            day = None
        if day:
            docs = docs.filter(**{lookup: day})
    filters = request.GET.copy()
    filters.pop('page', None)
    return render(request, 'documents/index.html', {'form': form, 'page_obj': Paginator(docs, 30).get_page(request.GET.get('page')), 'query': query, 'filters': filters.urlencode()})


@login_required
@require_http_methods(['GET', 'POST'])
def detail(request, pk):
    doc = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    owner = doc.uploaded_by_id == request.user.pk
    if request.method == 'POST':
        if not owner:
            raise Http404
        action = request.POST.get('action')
        if action == 'version':
            form = UploadForm(request.POST, request.FILES)
            if form.is_valid():
                for upload in form.cleaned_data['files']:
                    try:
                        ingest(upload, request.user, doc)
                    except ValidationError as exc:
                        messages.error(request, '; '.join(exc.messages))
            else:
                messages.error(request, 'Chọn tối đa 10 tài liệu hợp lệ.')
        elif action in {'review', 'approve', 'reject'}:
            with transaction.atomic():
                version = get_object_or_404(DocumentVersion.objects.select_for_update(), document=doc, pk=request.POST.get('version'))
                if action == 'reject':
                    version.status = 'rejected'
                elif action == 'review':
                    page = get_object_or_404(version.pages, pk=request.POST.get('page'))
                    content = request.POST.get('content', '').strip()
                    if not content or len(content) > 200000:
                        messages.error(request, 'Nội dung cần có 1–200.000 ký tự.')
                        return redirect('document_detail', pk=pk)
                    page.content = content
                    page.save(update_fields=['content'])
                    version.status = 'review'
                elif version.status == 'review' and version.pages.exists():
                    version.status = 'approved'
                else:
                    messages.error(request, 'Chỉ phê duyệt phiên bản đã trích xuất và đang chờ duyệt.')
                    return redirect('document_detail', pk=pk)
                version.save(update_fields=['status'])
                DocumentAuditLog.objects.create(user=request.user, document=doc, action=action)
        elif action == 'metadata':
            doc.title = request.POST.get('title', '').strip()[:255] or doc.title
            doc.category = request.POST.get('category', '').strip()[:100]
            doc.description = request.POST.get('description', '')[:10000]
            doc.save()
            DocumentAuditLog.objects.create(user=request.user, document=doc, action='metadata')
        elif action == 'grant':
            username = request.POST.get('username', '').strip()
            group_name = request.POST.get('group', '').strip()
            if bool(username) == bool(group_name):
                messages.error(request, 'Nhập một tài khoản hoặc một nhóm.')
            else:
                principal = User.objects.filter(username=username).first() if username else Group.objects.filter(name=group_name).first()
                if principal is None:
                    messages.error(request, 'Không tìm thấy tài khoản/nhóm.')
                else:
                    DocumentPermission.objects.get_or_create(document=doc, **({'user': principal} if username else {'group': principal}))
                    DocumentAuditLog.objects.create(user=request.user, document=doc, action='grant')
        elif action == 'revoke':
            get_object_or_404(DocumentPermission, document=doc, pk=request.POST.get('permission')).delete()
            DocumentAuditLog.objects.create(user=request.user, document=doc, action='revoke')
        return redirect('document_detail', pk=pk)
    DocumentAuditLog.objects.create(user=request.user, document=doc, action='view')
    return render(request, 'documents/detail.html', {'doc': doc, 'owner': owner, 'form': UploadForm(),
                  'versions': doc.versions.prefetch_related('pages'),
                  'audit': DocumentAuditLog.objects.filter(document=doc).order_by('-timestamp')[:50] if owner else [],
                  'permissions': doc.permissions.select_related('user', 'group') if owner else []})


@login_required
@require_GET
def download(request, pk, version_pk):
    doc = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    version = get_object_or_404(DocumentVersion, document=doc, pk=version_pk)
    try:
        stream = version.file.open('rb')
    except OSError:
        raise Http404
    DocumentAuditLog.objects.create(user=request.user, document=doc, action='download')
    response = FileResponse(stream, as_attachment=True, filename=version.original_filename, content_type='application/octet-stream')
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response
