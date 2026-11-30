"""Read-only tools bound to an authenticated account, never a model-supplied ID."""
from dashboard.db_context import actor_context
from dashboard.models import Task, UserPreference
from dashboard.services import usable_memories


def for_user(user):
    def list_my_tasks(status: str = 'all') -> str:
        """List the current user's tasks. status is all, todo or done."""
        if status not in {'all', 'todo', 'done'}:
            raise ValueError('Trạng thái không hợp lệ.')
        with actor_context(user):
            rows = Task.objects.for_user(user)
            if status != 'all':
                rows = rows.filter(status=status)
            return '\n'.join(f'#{t.pk} [{t.status}] {t.title}' for t in rows[:100]) or 'Không có công việc.'

    def search_my_memory(keyword: str) -> str:
        """Search the current user's approved, unexpired personal memories."""
        if not isinstance(keyword, str) or not keyword.strip() or len(keyword) > 200:
            raise ValueError('Từ khóa cần có 1–200 ký tự.')
        with actor_context(user):
            if UserPreference.objects.filter(owner=user, memory_enabled=False).exists():
                return 'Chức năng ghi nhớ đang tắt.'
            return '\n'.join(usable_memories(user).filter(content__icontains=keyword).values_list('content', flat=True)[:10]) or 'Không có kết quả.'

    return {f.__name__: f for f in (list_my_tasks, search_my_memory)}

