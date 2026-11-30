"""Operator-only offline TOTP enrollment. Never run in an unattended job."""
from getpass import getpass
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice
from dashboard.models import SecurityEvent


class Command(BaseCommand):
    help = 'Enroll an offline primary TOTP device at the trusted server console.'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(username=options['username'], is_active=True).first()
        if user is None:
            raise CommandError('Không tìm thấy tài khoản đang hoạt động.')
        with transaction.atomic():
            # Serialize enrollment to enforce one primary device per account.
            get_user_model().objects.select_for_update().get(pk=user.pk)
            if TOTPDevice.objects.filter(user=user, confirmed=True).exists():
                raise CommandError('Tài khoản đã có thiết bị; không ghi đè khóa đang dùng.')
            device, _ = TOTPDevice.objects.get_or_create(user=user, name='primary', confirmed=False)
        self.stdout.write('Nhập URI sau vào ứng dụng TOTP offline của chủ tài khoản. Không chụp/gửi/lưu URI vào log:')
        self.stdout.write(device.config_url)
        token = getpass('Nhập mã 6 số để xác nhận thiết bị: ')
        with transaction.atomic():
            device = TOTPDevice.objects.select_for_update().get(pk=device.pk)
            if not device.verify_token(token):
                raise CommandError('Mã không hợp lệ; thiết bị chưa được kích hoạt.')
            device.confirmed = True
            device.save(update_fields=['confirmed'])
            SecurityEvent.objects.create(actor=user, action='mfa.enroll')
        self.stdout.write('Đã kích hoạt MFA. Chờ mã mới để đăng nhập.')

