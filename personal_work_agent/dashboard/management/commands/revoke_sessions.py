from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db.models import F
from dashboard.db_context import actor_context
from dashboard.models import UserPreference
from dashboard.services import record_event


class Command(BaseCommand):
    help = 'Revoke all sessions of a named active account; requires trusted server console.'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(username=options['username'], is_active=True).first()
        if user is None:
            raise CommandError('Không tìm thấy tài khoản đang hoạt động.')
        with actor_context(user):
            item, _ = UserPreference.objects.get_or_create(owner=user)
            UserPreference.objects.filter(pk=item.pk).update(session_version=F('session_version') + 1)
            record_event(user, 'session.revoke_all')
        self.stdout.write('Đã thu hồi các phiên; có hiệu lực ở yêu cầu kế tiếp.')

