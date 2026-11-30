"""Explicit evidence-based release. Preview by default; source is immutable."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from dashboard.db_context import actor_context
from dashboard.models import LegacyRecord, Task, UserMemory
from dashboard.services import record_event


class Command(BaseCommand):
    help = 'Review one quarantined record; --apply requires evidence and a permitted reviewer.'

    def add_arguments(self, parser):
        parser.add_argument('--record', type=int, required=True)
        parser.add_argument('--reviewer', required=True)
        parser.add_argument('--owner', required=True)
        parser.add_argument('--evidence', required=True)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        users = get_user_model().objects.filter(is_active=True)
        reviewer = users.filter(username=options['reviewer']).first()
        owner = users.filter(username=options['owner']).first()
        if reviewer is None or not reviewer.has_perm('dashboard.review_legacyrecord') or owner is None:
            raise CommandError('Thiếu người duyệt có quyền hoặc chủ sở hữu hợp lệ.')
        if len(options['evidence'].strip()) < 10:
            raise CommandError('Ghi căn cứ xác định chủ sở hữu, tối thiểu 10 ký tự.')
        with transaction.atomic():
            record = LegacyRecord.objects.select_for_update().filter(pk=options['record']).first()
            if record is None or record.status != 'quarantined':
                raise CommandError('Bản ghi không tồn tại hoặc đã được xử lý.')
            if not options['apply']:
                self.stdout.write(f'Preview: bản ghi #{record.pk}, loại {record.kind}; chưa thay đổi dữ liệu.')
                return
            with actor_context(owner):
                if record.kind == 'task':
                    target = Task(owner=owner, title=record.payload['title'], status=record.payload['status'])
                else:
                    target = UserMemory(owner=owner, content=record.payload['content'], source='legacy_review')
                target.full_clean()
                target.save()
            record.status = 'released'
            record.reviewed_by = reviewer
            record.assigned_to = owner
            record.evidence = options['evidence'].strip()
            record.target_id = target.pk
            record.save()
            record_event(reviewer, 'legacy.release', record.pk)
        self.stdout.write('Đã chuyển bản sao có chủ sở hữu; giữ nguyên dữ liệu nguồn.')

