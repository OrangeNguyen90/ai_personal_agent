import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


def storage_name(instance, filename):
    from pathlib import Path
    return f'{instance.document_id}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}'


class DocumentQuerySet(models.QuerySet):
    def visible_to(self, user):
        if not user or not user.is_authenticated or not user.is_active:
            return self.none()
        # Staff/superuser status does not override content authorization.
        return self.filter(
            Q(uploaded_by=user) | Q(permissions__user=user) |
            Q(permissions__group__in=user.groups.all())
        ).distinct()


class Document(models.Model):
    title = models.CharField(max_length=255)
    category = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = DocumentQuerySet.as_manager()

    class Meta:
        ordering = ['-updated_at', '-pk']


class DocumentVersion(models.Model):
    document = models.ForeignKey(Document, related_name='versions', on_delete=models.CASCADE)
    version_number = models.PositiveIntegerField()
    file = models.FileField(upload_to=storage_name)
    original_filename = models.CharField(max_length=255)
    file_type = models.CharField(max_length=10)
    file_size = models.PositiveBigIntegerField()
    checksum = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=16, default='processing', choices=[
        ('processing', 'Đang xử lý'), ('review', 'Chờ duyệt'),
        ('approved', 'Đã duyệt'), ('rejected', 'Đã loại bỏ'), ('error', 'Lỗi')])
    error = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-version_number']
        constraints = [models.UniqueConstraint(fields=['document', 'version_number'], name='unique_document_version')]


class DocumentPage(models.Model):
    version = models.ForeignKey(DocumentVersion, related_name='pages', on_delete=models.CASCADE)
    page_number = models.PositiveIntegerField()
    source_label = models.CharField(max_length=255, blank=True)
    content = models.TextField()
    method = models.CharField(max_length=16)

    class Meta:
        ordering = ['page_number']
        constraints = [models.UniqueConstraint(fields=['version', 'page_number'], name='unique_document_page')]


class DocumentPermission(models.Model):
    document = models.ForeignKey(Document, related_name='permissions', on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE)
    group = models.ForeignKey('auth.Group', null=True, blank=True, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.CheckConstraint(condition=(Q(user__isnull=False, group__isnull=True) |
                         Q(user__isnull=True, group__isnull=False)), name='document_permission_one_principal')]


class DocumentAuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    document = models.ForeignKey(Document, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=40)
    result = models.CharField(max_length=32, default='ok')
    timestamp = models.DateTimeField(auto_now_add=True)


class DocumentImport(models.Model):
    document = models.OneToOneField(Document, on_delete=models.CASCADE)
    source_path = models.TextField()
    source_key = models.CharField(max_length=64, unique=True)
    checksum = models.CharField(max_length=64)
