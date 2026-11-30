"""Personal operations shared by HTML, API and account-bound agent tools."""
from django.core.exceptions import ValidationError
import uuid
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .db_context import actor_context
from .models import SecurityEvent, Task, UserMemory, UserPreference
from .audit_context import correlation_id


def record_event(user, action, object_id='', result='ok'):
    SecurityEvent.objects.create(
        actor=user, action=action, object_id=str(object_id), result=result,
        correlation_id=correlation_id.get() or uuid.uuid4(),
    )


def save_task(user, *, title, task_id=None, status='todo', due_at=None):
    with actor_context(user):
        task = get_object_or_404(Task.objects.for_user(user), pk=task_id) if task_id else Task(owner=user)
        task.title = title
        task.status = status
        task.due_at = due_at
        task.full_clean()
        task.save()
        record_event(user, 'task.update' if task_id else 'task.create', task.pk)
        return task


def complete_task(user, task_id):
    with actor_context(user):
        task = get_object_or_404(Task.objects.for_user(user), pk=task_id)
        task.status = 'done'
        task.save(update_fields=['status', 'updated_at'])
        record_event(user, 'task.complete', task.pk)
        return task


def delete_task(user, task_id):
    with actor_context(user):
        task = get_object_or_404(Task.objects.for_user(user), pk=task_id)
        record_event(user, 'task.delete', task.pk)
        task.delete()


def save_memory(user, *, content, memory_id=None, expires_at=None):
    with actor_context(user):
        preference, _ = UserPreference.objects.get_or_create(owner=user)
        if not preference.memory_enabled:
            raise ValidationError('Bạn đang tắt ghi nhớ. Bật lại tại Bộ nhớ cá nhân để lưu.')
        item = get_object_or_404(UserMemory.objects.for_user(user), pk=memory_id) if memory_id else UserMemory(owner=user)
        item.content = content
        item.expires_at = expires_at
        item.full_clean()
        item.save()
        record_event(user, 'memory.update' if memory_id else 'memory.create', item.pk)
        return item


def delete_memory(user, memory_id):
    with actor_context(user):
        item = get_object_or_404(UserMemory.objects.for_user(user), pk=memory_id)
        record_event(user, 'memory.delete', item.pk)
        item.delete()


def set_memory_enabled(user, enabled):
    with actor_context(user):
        preference, _ = UserPreference.objects.get_or_create(owner=user)
        preference.memory_enabled = enabled
        preference.save(update_fields=['memory_enabled'])
        record_event(user, 'memory.enable' if enabled else 'memory.disable')


def usable_memories(user):
    from django.db.models import Q
    return UserMemory.objects.for_user(user).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()),
        approval_status='approved',
    )

