from django.urls import path
from . import views

urlpatterns = [path('', views.index, name='documents'),
               path('<int:pk>/', views.detail, name='document_detail'),
               path('<int:pk>/download/<int:version_pk>/', views.download, name='document_download')]
