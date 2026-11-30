"""RLS context for HTTP and explicitly authorized non-HTTP services."""
from contextlib import contextmanager
from contextvars import ContextVar

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction

from .ownership import require_actor

_actor_id = ContextVar('agent_actor_id', default=None)


@contextmanager
def actor_context(user):
    require_actor(user)
    current = _actor_id.get()
    if current is not None and current != user.pk:
        raise PermissionDenied('Không được đổi tài khoản trong cùng tác vụ.')
    token = _actor_id.set(user.pk)
    try:
        with transaction.atomic():
            previous = ''
            if connection.vendor == 'postgresql':
                with connection.cursor() as cursor:
                    cursor.execute("SELECT current_setting('agent.user_id', true)")
                    previous = cursor.fetchone()[0] or ''
                    cursor.execute("SELECT set_config('agent.user_id', %s, true)", [str(user.pk)])
            try:
                yield
            finally:
                if connection.vendor == 'postgresql' and not connection.needs_rollback:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT set_config('agent.user_id', %s, true)", [previous])
    finally:
        _actor_id.reset(token)

