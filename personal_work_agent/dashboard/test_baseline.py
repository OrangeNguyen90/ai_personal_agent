from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from dashboard.models import ChatMessage
from documents.forms import UploadForm


class SecurityRegressionTests(TestCase):
    def test_empty_upload_list_is_required(self):
        self.assertFalse(UploadForm(data={}, files={}).is_valid())

    @override_settings(DATA_UPLOAD_MAX_NUMBER_FILES=1)
    def test_form_and_backend_use_same_count(self):
        from django.utils.datastructures import MultiValueDict
        files = MultiValueDict({'files': [
            SimpleUploadedFile('a.txt', b'a'), SimpleUploadedFile('b.txt', b'b')
        ]})
        self.assertFalse(UploadForm(data={}, files=files).is_valid())

    @override_settings(DOCUMENT_MAX_BYTES=2)
    def test_form_and_backend_use_same_size(self):
        from django.utils.datastructures import MultiValueDict
        files = MultiValueDict({'files': [SimpleUploadedFile('a.txt', b'abc')]})
        self.assertFalse(UploadForm(data={}, files=files).is_valid())

    def test_admin_does_not_bypass_chat_ownership(self):
        users = get_user_model()
        a = users.objects.create_user('private-owner')
        admin = users.objects.create_superuser('infra-admin', password='test-only-password')
        ChatMessage.objects.create(user=a, role='user', content='private-message-marker')
        self.client.force_login(admin)
        response = self.client.get(reverse('admin:dashboard_chatmessage_changelist'))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('private-message-marker', response.content.decode())
        self.assertEqual(response.context['cl'].result_count, 0)

