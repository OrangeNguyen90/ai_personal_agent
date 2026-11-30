from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice


@override_settings(REQUIRE_PRIVILEGED_MFA=True)
class PrivilegedMFATests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('mfa-admin', password='test-password')
        self.user = get_user_model().objects.create_user('standard', password='test-password')
        self.device = TOTPDevice.objects.create(user=self.admin, name='primary', confirmed=True)

    def test_password_alone_denied_for_privileged_account(self):
        self.assertFalse(self.client.login(username='mfa-admin', password='test-password'))
        self.assertTrue(self.client.login(username='standard', password='test-password'))

    def test_valid_totp_login_replay_rejected_and_device_revoke(self):
        token = str(totp(self.device.bin_key)).zfill(6)
        response = self.client.post(reverse('login'), {'username': 'mfa-admin', 'password': 'test-password', 'otp_token': token})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse('tasks')).status_code, 200)
        self.assertFalse(self.client.login(username='mfa-admin', password='test-password', otp_token=token))
        self.device.delete()
        self.assertEqual(self.client.get(reverse('api_tasks')).status_code, 401)

    def test_existing_unverified_staff_session_is_revoked(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('api_tasks')).status_code, 401)

    def test_other_users_token_and_unconfirmed_devices_denied(self):
        other = TOTPDevice.objects.create(user=self.user, name='primary', confirmed=True)
        token = str(totp(other.bin_key)).zfill(6)
        self.assertFalse(self.client.login(username='mfa-admin', password='test-password', otp_token=token))
        self.device.confirmed = False
        self.device.save()
        self.assertFalse(self.client.login(username='mfa-admin', password='test-password', otp_token=str(totp(self.device.bin_key)).zfill(6)))

