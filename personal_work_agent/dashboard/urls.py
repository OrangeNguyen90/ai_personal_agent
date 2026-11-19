from django.urls import path, include
from . import views
urlpatterns = [path('',views.home,name='dashboard'),path('chat/',views.chat,name='chat'),path('tasks/',views.tasks,name='tasks'),path('documents/',include('documents.urls')),path('legacy-documents/',views.documents,name='legacy_documents'),path('memories/',views.memories,name='memories')]
