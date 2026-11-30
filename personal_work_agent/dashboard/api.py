"""Session JSON API. CSRF is enforced by Django middleware."""
import json
from functools import wraps
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods
from .models import Task, UserMemory, ChatMessage
from .personal_forms import TaskForm, MemoryForm
from . import services
from .db_context import actor_context


def authenticated(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'error': 'Cần đăng nhập.'}, status=401)
        with actor_context(request.user):
            return view(request, *args, **kwargs)
    return wrapped


def task_data(item):
    return {'id': item.pk, 'title': item.title, 'status': item.status, 'due_at': item.due_at}


def memory_data(item):
    return {'id': item.pk, 'content': item.content, 'expires_at': item.expires_at}


def payload(request, allowed):
    try:
        value = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValidationError('JSON không hợp lệ.') from None
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise ValidationError('Trường dữ liệu không được phép.')
    return value


def personal_endpoint(request, kind, pk=None):
    model, form_class, serialize, fields = (
        (Task, TaskForm, task_data, ['title', 'status', 'due_at']) if kind == 'task'
        else (UserMemory, MemoryForm, memory_data, ['content', 'expires_at'])
    )
    queryset = model.objects.for_user(request.user)
    item = get_object_or_404(queryset, pk=pk) if pk is not None else None
    if request.method == 'GET':
        return JsonResponse(serialize(item) if item else {'results': [serialize(row) for row in queryset[:200]]})
    if request.method == 'DELETE':
        (services.delete_task if kind == 'task' else services.delete_memory)(request.user, pk)
        return JsonResponse({'deleted': True})
    try:
        data = payload(request, fields)
        if item:
            data = {**{field: getattr(item, field) for field in fields}, **data}
        elif kind == 'task':
            data.setdefault('status', 'todo')
        form = form_class(data)
        if not form.is_valid():
            return JsonResponse({'errors': form.errors.get_json_data()}, status=400)
        if kind == 'task':
            result = services.save_task(request.user, task_id=pk, **form.cleaned_data)
        else:
            result = services.save_memory(request.user, memory_id=pk, **form.cleaned_data)
        return JsonResponse(serialize(result), status=200 if item else 201)
    except ValidationError as exc:
        return JsonResponse({'errors': exc.messages}, status=400)


@authenticated
@require_http_methods(['GET', 'POST'])
def tasks(request):
    return personal_endpoint(request, 'task')


@authenticated
@require_http_methods(['GET', 'PATCH', 'DELETE'])
def task(request, pk):
    return personal_endpoint(request, 'task', pk)


@authenticated
@require_http_methods(['GET', 'POST'])
def memories(request):
    return personal_endpoint(request, 'memory')


@authenticated
@require_http_methods(['GET', 'PATCH', 'DELETE'])
def memory(request, pk):
    return personal_endpoint(request, 'memory', pk)


@authenticated
@require_http_methods(['GET'])
def history(request):
    return JsonResponse({'results': list(ChatMessage.objects.filter(user=request.user).order_by('-pk').values('id', 'role', 'content', 'created_at')[:50])})

