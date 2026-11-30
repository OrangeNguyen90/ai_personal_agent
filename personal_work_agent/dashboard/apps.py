from django.apps import AppConfig
class DashboardConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'dashboard'

    def ready(self):
        from . import signals  # noqa: F401
        from django.contrib import admin
        from django_otp.plugins.otp_totp.models import TOTPDevice
        if admin.site.is_registered(TOTPDevice):
            admin.site.unregister(TOTPDevice)
        from .login_forms import AgentAdminLoginForm
        admin.site.login_form = AgentAdminLoginForm
