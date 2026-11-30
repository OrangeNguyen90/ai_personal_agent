from django.urls import path, include
from . import views
from . import api
urlpatterns = [path('',views.home,name='dashboard'),path('chat/',views.chat,name='chat'),path('tasks/',views.tasks,name='tasks'),path('documents/',include('documents.urls')),path('legacy-documents/',views.documents,name='legacy_documents'),path('memories/',views.memories,name='memories')]
urlpatterns += [
    path('api/tasks/', api.tasks, name='api_tasks'),
    path('api/tasks/<int:pk>/', api.task, name='api_task'),
    path('api/memories/', api.memories, name='api_memories'),
    path('api/memories/<int:pk>/', api.memory, name='api_memory'),
    path('api/history/', api.history, name='api_history'),
]
