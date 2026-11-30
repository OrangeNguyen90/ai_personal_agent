from django.contrib import admin
from .models import SecurityEvent


@admin.register(SecurityEvent)
class SecurityEventAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'actor_id', 'action', 'object_id', 'result']
    actions = None

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm('dashboard.view_security_audit')

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
