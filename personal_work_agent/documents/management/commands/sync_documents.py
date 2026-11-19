"""Explicit local import; never scans unconfigured folders or follows external links."""
import hashlib
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from documents.extraction import ALLOWED
from documents.models import DocumentImport
from documents.services import ingest


class Command(BaseCommand):
    help = 'Preview/import configured folder. No recursive traversal. Existing versions remain immutable.'

    def add_arguments(self, parser):
        parser.add_argument('--root', required=True)
        parser.add_argument('--owner', required=True)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        root = Path(options['root']).resolve()
        allowed = {Path(p).resolve() for p in settings.DOCUMENT_IMPORT_ROOTS}
        if root not in allowed or not root.is_dir():
            raise CommandError('Thư mục chưa được cấu hình trong DOCUMENT_IMPORT_ROOTS hoặc không tồn tại.')
        user = get_user_model().objects.filter(username=options['owner'], is_active=True).first()
        if user is None:
            raise CommandError('Không tìm thấy chủ sở hữu đang hoạt động.')
        count = 0
        for source in root.iterdir():
            if source.is_symlink() or not source.is_file() or source.suffix.lower() not in ALLOWED:
                continue
            resolved = source.resolve()
            if not resolved.is_relative_to(root):
                continue
            count += 1
            if count > 1000:
                raise CommandError('Giới hạn 1000 tệp mỗi thư mục.')
            if not 0 < source.stat().st_size <= settings.DOCUMENT_MAX_BYTES:
                self.stderr.write('Bỏ qua tệp rỗng hoặc vượt giới hạn.')
                continue
            with source.open('rb') as stream:
                checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
            key = hashlib.sha256(f'{user.pk}:{str(resolved).casefold()}'.encode()).hexdigest()
            with transaction.atomic():
                get_user_model().objects.select_for_update().get(pk=user.pk)
                mapping = DocumentImport.objects.filter(source_key=key).select_related('document').first()
                if mapping and mapping.checksum == checksum:
                    continue
                if not options['apply']:
                    self.stdout.write('Sẽ nhập phiên bản mới.' if mapping else 'Sẽ nhập tài liệu mới.')
                    continue
                try:
                    with source.open('rb') as stream:
                        version = ingest(File(stream, name=source.name), user, mapping.document if mapping else None)
                except Exception:
                    # Avoid document contents/paths and parser exceptions in logs.
                    raise CommandError('Nhập tệp thất bại; kiểm tra tệp trùng hoặc định dạng.') from None
                DocumentImport.objects.update_or_create(source_key=key, defaults={
                    'source_path': str(resolved), 'document': version.document, 'checksum': version.checksum})
                self.stdout.write(f'Đã nhập tài liệu #{version.document_id}, phiên bản {version.version_number}: {version.status}')
