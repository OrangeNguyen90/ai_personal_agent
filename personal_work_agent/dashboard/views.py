from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods, require_GET

from agent.core import PersonalAgent
from .models import ChatMessage, UploadedDocument, Task, UserMemory, UserPreference
from .personal_forms import TaskForm, MemoryForm
from . import services
from documents.models import Document
from .db_context import actor_context


@login_required
@require_GET
def home(request):
    with actor_context(request.user):
        tasks = Task.objects.for_user(request.user)
        context = {
            'total': tasks.count(), 'pending': tasks.filter(status='todo').count(),
            'memory_count': UserMemory.objects.for_user(request.user).count(),
            'documents_count': Document.objects.visible_to(request.user).count(),
        }
    return render(request, 'dashboard/home.html', context)


@login_required
@require_http_methods(['GET', 'POST'])
def chat(request):
    if request.method == 'POST':
        question = request.POST.get('question', '').strip()[:4000]
        if question:
            with actor_context(request.user):
                history = list(ChatMessage.objects.filter(user=request.user).order_by('-id')[:20])[::-1]
            agent = PersonalAgent(user=request.user)
            agent.messages.extend({'role': m.role, 'content': m.content} for m in history)
            try:
                answer = agent.chat(question)
            except Exception:
                answer = 'Trợ lý AI hiện chưa sẵn sàng. Vui lòng thử lại sau hoặc báo quản trị viên.'
            with actor_context(request.user):
                ChatMessage.objects.create(user=request.user, role='user', content=question)
                ChatMessage.objects.create(user=request.user, role='assistant', content=answer)
        return redirect('chat')
    with actor_context(request.user):
        history = list(ChatMessage.objects.filter(user=request.user).order_by('-id')[:50])[::-1]
    return render(request, 'dashboard/chat.html', {'history': history})


def positive_id(value):
    from django.http import Http404
    try:
        result = int(value)
        if result <= 0:
            raise ValueError
        return result
    except (TypeError, ValueError):
        raise Http404 from None


@login_required
@require_http_methods(['GET', 'POST'])
def tasks(request):
    form = TaskForm(initial={'status': 'todo'})
    editing_id = None
    if request.method == 'POST':
        action = request.POST.get('action')
        task_id = positive_id(request.POST.get('task_id')) if action in {'edit', 'complete', 'delete'} else None
        if task_id:
            with actor_context(request.user):
                get_object_or_404(Task.objects.for_user(request.user), pk=task_id)
        if action in {'add', 'edit'}:
            data = request.POST.copy()
            data.setdefault('status', 'todo')
            form = TaskForm(data)
            editing_id = task_id
            if form.is_valid():
                services.save_task(request.user, task_id=task_id, **form.cleaned_data)
                return redirect('tasks')
        elif action == 'complete':
            services.complete_task(request.user, task_id)
            return redirect('tasks')
        elif action == 'delete':
            services.delete_task(request.user, task_id)
            return redirect('tasks')
    with actor_context(request.user):
        user_tasks = list(Task.objects.for_user(request.user)[:200])
    return render(request, 'dashboard/tasks.html', {
        'tasks': user_tasks, 'form': form, 'editing_id': editing_id,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def documents(request):
    if request.method == 'POST':
        return redirect('documents')
    with actor_context(request.user):
        user_documents = list(UploadedDocument.objects.filter(user=request.user))
    return render(request, 'dashboard/documents.html', {'documents': user_documents})


@login_required
@require_http_methods(['GET', 'POST'])
def memories(request):
    form = MemoryForm()
    editing_id = None
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'toggle':
            services.set_memory_enabled(request.user, request.POST.get('enabled') == '1')
            return redirect('memories')
        memory_id = positive_id(request.POST.get('memory_id')) if action in {'edit', 'delete'} else None
        if memory_id:
            with actor_context(request.user):
                get_object_or_404(UserMemory.objects.for_user(request.user), pk=memory_id)
        if action in {'add', 'edit'}:
            form = MemoryForm(request.POST)
            editing_id = memory_id
            if form.is_valid():
                try:
                    services.save_memory(request.user, memory_id=memory_id, **form.cleaned_data)
                except ValidationError as exc:
                    form.add_error(None, exc)
                else:
                    return redirect('memories')
        elif action == 'delete':
            services.delete_memory(request.user, memory_id)
            return redirect('memories')
    with actor_context(request.user):
        preference, _ = UserPreference.objects.get_or_create(owner=request.user)
        user_memories = list(UserMemory.objects.for_user(request.user)[:200])
    return render(request, 'dashboard/memories.html', {
        'memories': user_memories,
        'form': form, 'memory_enabled': preference.memory_enabled, 'editing_id': editing_id,
    })
