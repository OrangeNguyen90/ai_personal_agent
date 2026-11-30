from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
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

    def test_admin_does_not_expose_personal_chat_or_upload_tables(self):
        from dashboard.models import ChatMessage, UploadedDocument
        self.assertFalse(admin.site.is_registered(ChatMessage))
        self.assertFalse(admin.site.is_registered(UploadedDocument))

