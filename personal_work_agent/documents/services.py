import hashlib
from django.contrib.auth import get_user_model

from django.core.exceptions import ValidationError
from django.db import transaction

from .extraction import extract, validate_file
from .models import Document, DocumentVersion, DocumentPage, DocumentAuditLog


def ingest(upload, user, document=None):
    from dashboard.ownership import require_actor
    require_actor(user)
    ext = validate_file(upload)
    digest = hashlib.sha256()
    for block in upload.chunks():
        digest.update(block)
    upload.seek(0)
    checksum = digest.hexdigest()
    version = None
    try:
        with transaction.atomic():
            # Serialize duplicate detection and version allocation for this owner.
            get_user_model().objects.select_for_update().get(pk=user.pk)
            if document is not None:
                document = Document.objects.select_for_update().get(pk=document.pk, uploaded_by=user)
            duplicates = DocumentVersion.objects.filter(document__uploaded_by=user, checksum=checksum)
            if duplicates.exists():
                raise ValidationError('Tài liệu này đã được tải lên trong tài khoản của bạn.')
            if document is None:
                document = Document.objects.create(title=upload.name[:255], uploaded_by=user)
            last = document.versions.first()
            version = DocumentVersion(document=document, version_number=last.version_number + 1 if last else 1,
                                      original_filename=upload.name[:255], file_type=ext, file_size=upload.size,
                                      checksum=checksum, created_by=user)
            version.file.save(upload.name, upload, save=False)
            version.save()
            DocumentAuditLog.objects.create(user=user, document=document, action='upload')
    except Exception:
        if version is not None and version.file.name:
            version.file.delete(save=False)
        raise
    try:
        pages = extract(version.file.path)
    except Exception:
        # Parser exceptions can contain document text and filesystem details.
        version.status = 'error'
        version.error = 'Không trích xuất được nội dung. Kiểm tra tệp và OCR local (Tesseract vie+eng).'
        version.save(update_fields=['status', 'error'])
        DocumentAuditLog.objects.create(user=user, document=document, action='extract', result='error')
    else:
        with transaction.atomic():
            DocumentPage.objects.bulk_create([DocumentPage(version=version, page_number=n, source_label=label,
                                                          content=text, method=method) for n, label, text, method in pages])
            version.status = 'review'
            version.save(update_fields=['status'])
            DocumentAuditLog.objects.create(user=user, document=document, action='extract')
    return version
