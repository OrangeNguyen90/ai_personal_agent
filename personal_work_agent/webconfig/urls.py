from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from dashboard.login_forms import AgentLoginForm
urlpatterns = [path('admin/',admin.site.urls),path('accounts/login/',auth_views.LoginView.as_view(template_name='dashboard/login.html', authentication_form=AgentLoginForm),name='login'),path('accounts/logout/',auth_views.LogoutView.as_view(),name='logout'),path('',include('dashboard.urls'))]
