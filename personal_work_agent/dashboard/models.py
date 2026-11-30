from django.conf import settings
from django.db import models
from .ownership import OwnedQuerySet
class ChatMessage(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=12, choices=[('user','User'),('assistant','Assistant')])
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['created_at','id']
class UploadedDocument(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    filename = models.CharField(max_length=255)
    stored_name = models.CharField(max_length=255, unique=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-uploaded_at']


class Task(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=250)
    status = models.CharField(max_length=8, default='todo', choices=[('todo', 'Chưa xong'), ('done', 'Đã xong')])
    due_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = OwnedQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at', '-pk']
        indexes = [models.Index(fields=['owner', 'status'], name='task_owner_status')]
        constraints = [models.CheckConstraint(condition=models.Q(status__in=['todo', 'done']), name='task_valid_status')]


class UserMemory(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    content = models.TextField(max_length=2000)
    source = models.CharField(max_length=24, default='user', choices=[('user', 'Người dùng'), ('legacy_review', 'Dữ liệu cũ đã duyệt')])
    sensitivity = models.CharField(max_length=16, default='private', editable=False)
    approval_status = models.CharField(max_length=16, default='approved', choices=[('approved', 'Đã duyệt'), ('revoked', 'Đã thu hồi')])
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = OwnedQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at', '-pk']


class UserPreference(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    memory_enabled = models.BooleanField(default=True)
    session_version = models.PositiveIntegerField(default=1)
    objects = OwnedQuerySet.as_manager()


class LegacyRecord(models.Model):
    kind = models.CharField(max_length=10, choices=[('task', 'Task'), ('memory', 'Memory')])
    legacy_id = models.BigIntegerField()
    payload = models.JSONField()
    checksum = models.CharField(max_length=64)
    status = models.CharField(max_length=16, default='quarantined')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    evidence = models.TextField(blank=True)
    target_id = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['kind', 'legacy_id'], name='legacy_source_unique')]
        permissions = [('review_legacyrecord', 'Review quarantined records with ownership evidence')]


class SecurityEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64, blank=True)
    result = models.CharField(max_length=16, default='ok')
    correlation_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        permissions = [('view_security_audit', 'View security metadata without private content')]


class LoginThrottle(models.Model):
    key = models.CharField(max_length=64, unique=True)
    failures = models.PositiveIntegerField(default=0)
    window_started = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)
