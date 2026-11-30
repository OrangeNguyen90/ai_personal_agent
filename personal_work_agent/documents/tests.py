import io
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Document, DocumentPermission, DocumentAuditLog
from .services import ingest
from .extraction import extract


class DocumentsTests(TestCase):
    def setUp(self):
        self.storage = tempfile.TemporaryDirectory()
        self.addCleanup(self.storage.cleanup)
        self.settings = override_settings(MEDIA_ROOT=self.storage.name)
        self.settings.enable()
        self.addCleanup(self.settings.disable)
        self.a = get_user_model().objects.create_user('owner', password='test-password')
        self.b = get_user_model().objects.create_user('other', password='test-password', is_staff=True, is_superuser=True)
        self.client.force_login(self.a)

    def upload(self, content=b'Internal policy', name='policy.txt', user=None, document=None):
        return ingest(SimpleUploadedFile(name, content), user or self.a, document)

    def test_upload_and_search_vietnamese(self):
        response = self.client.post(reverse('documents'), {'files': [SimpleUploadedFile('a.txt', 'Quy định nghỉ phép'.encode()), SimpleUploadedFile('b.txt', b'Second document')]})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Document.objects.count(), 2)
        self.assertContains(self.client.get(reverse('documents'), {'q': 'nghỉ phép'}), 'a.txt')
        self.assertNotContains(self.client.get(reverse('documents'), {'q': 'nghỉ phép'}), 'b.txt')

    def test_duplicate_scoped_to_owner(self):
        self.upload()
        with self.assertRaises(ValidationError):
            self.upload()
        self.upload(user=self.b)
        self.assertEqual(Document.objects.count(), 2)

    def test_invalid_extensions_and_signatures(self):
        for name, content in [('payload.py', b'print(1)'), ('fake.pdf', b'not pdf'), ('fake.docx', b'PKbad'), ('empty.txt', b'')]:
            with self.subTest(name=name), self.assertRaises(ValidationError):
                self.upload(content, name)
        self.assertFalse(Document.objects.exists())

    @override_settings(DOCUMENT_MAX_BYTES=5)
    def test_size_limit(self):
        with self.assertRaises(ValidationError):
            self.upload()

    def test_error_status_and_no_exception_disclosure(self):
        with patch('documents.services.extract', side_effect=RuntimeError('secret-content-path')):
            version = self.upload()
        self.assertEqual(version.status, 'error')
        self.assertNotIn('secret', version.error)
        self.assertFalse(version.pages.exists())
        self.assertTrue(Path(version.file.path).exists())

    def test_versions_review_and_approval(self):
        first = self.upload()
        second = self.upload(b'Updated policy', document=first.document)
        self.assertEqual(second.version_number, 2)
        self.assertEqual(Path(first.file.path).read_bytes(), b'Internal policy')
        url = reverse('document_detail', args=[first.document_id])
        self.client.post(url, {'action': 'approve', 'version': second.pk})
        second.refresh_from_db()
        self.assertEqual(second.status, 'approved')
        self.client.post(url, {'action': 'review', 'version': second.pk, 'page': second.pages.get().pk, 'content': 'Corrected text'})
        second.refresh_from_db()
        self.assertEqual(second.status, 'review')
        self.client.post(url, {'action': 'reject', 'version': second.pk})
        second.refresh_from_db()
        self.assertEqual(second.status, 'rejected')
        self.assertEqual(Path(second.file.path).read_bytes(), b'Updated policy')

    def test_isolation_including_superuser_and_revocation(self):
        version = self.upload()
        detail = reverse('document_detail', args=[version.document_id])
        download = reverse('document_download', args=[version.document_id, version.pk])
        self.client.force_login(self.b)
        self.assertNotContains(self.client.get(reverse('documents')), 'policy.txt')
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(download).status_code, 404)
        permission = DocumentPermission.objects.create(document=version.document, user=self.b)
        self.assertEqual(self.client.get(detail).status_code, 200)
        response = self.client.get(download)
        self.assertEqual(b''.join(response.streaming_content), b'Internal policy')
        # Django's test client closes the streaming iterator on exhaustion.
        # Closing it twice fires request_finished outside the test wrapper and
        # closes PostgreSQL's connection inside TestCase's transaction.
        self.assertTrue(response.closed)
        self.assertEqual(self.client.post(detail, {'action': 'approve', 'version': version.pk}).status_code, 404)
        permission.delete()
        self.assertEqual(self.client.get(download).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(download).status_code, 302)
        self.assertEqual(self.client.get('/media/' + version.file.name).status_code, 404)

    def test_group_permissions_and_audit(self):
        version = self.upload()
        group = Group.objects.create(name='Readers')
        self.b.groups.add(group)
        DocumentPermission.objects.create(document=version.document, group=group)
        self.assertTrue(Document.objects.visible_to(self.b).exists())
        self.b.groups.remove(group)
        self.assertFalse(Document.objects.visible_to(self.b).exists())
        self.assertEqual(DocumentAuditLog.objects.filter(document=version.document).count(), 2)

    def test_csrf(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        self.assertEqual(client.post(reverse('documents'), {}).status_code, 403)

    def test_docx_and_xlsx_real_parsers(self):
        from docx import Document as WordDocument
        from openpyxl import Workbook
        word = WordDocument()
        word.add_paragraph('Vietnamese policy')
        stream = io.BytesIO()
        word.save(stream)
        version = self.upload(stream.getvalue(), 'policy.docx')
        self.assertEqual(version.status, 'review')
        self.assertIn('Vietnamese policy', version.pages.get().content)
        book = Workbook()
        book.active.append(['Name', 'Value'])
        book.active.append(['Policy', 42])
        stream = io.BytesIO()
        book.save(stream)
        book.close()
        version = self.upload(stream.getvalue(), 'policy.xlsx')
        self.assertEqual(version.status, 'review')
        self.assertIn('42', version.pages.get().content)

    def test_pdf_text_real_parser(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        writer = PdfWriter()
        page = writer.add_blank_page(width=200, height=200)
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
        content = DecodedStreamObject()
        content.set_data(b'BT /F1 12 Tf 10 100 Td (Policy text) Tj ET')
        page[NameObject('/Contents')] = writer._add_object(content)
        stream = io.BytesIO()
        writer.write(stream)
        version = self.upload(stream.getvalue(), 'policy.pdf')
        self.assertEqual(version.status, 'review')
        self.assertIn('Policy text', version.pages.get().content)

    def test_scan_pipeline_mock_ocr_not_acceptance(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        stream = io.BytesIO()
        writer.write(stream)
        with patch('documents.extraction.ocr', return_value='OCR test fixture') as mocked:
            version = self.upload(stream.getvalue(), 'scan.pdf')
        self.assertEqual(version.status, 'review')
        self.assertEqual(version.pages.get().method, 'ocr')
        mocked.assert_called_once()

    def test_image_pipeline_mock_ocr_not_acceptance(self):
        from PIL import Image
        stream = io.BytesIO()
        Image.new('RGB', (100, 100), 'white').save(stream, format='PNG')
        with patch('documents.extraction.ocr', return_value='OCR fixture'):
            version = self.upload(stream.getvalue(), 'scan.png')
        self.assertEqual(version.status, 'review')

    def test_web_agent_disables_shared_legacy_tools(self):
        from agent.core import PersonalAgent
        agent = PersonalAgent(user=self.a)
        self.assertNotIn('read_document', agent.functions)
        self.assertNotIn('search_memory', agent.functions)
        self.assertNotIn('complete_task', agent.functions)

    def test_sync_only_configured_folder_and_tracks_versions(self):
        from django.core.management import call_command, CommandError
        from .models import DocumentImport
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'policy.txt'
            source.write_text('First version', encoding='utf-8')
            with self.assertRaises(CommandError):
                call_command('sync_documents', root=folder, owner='owner', stdout=io.StringIO())
            with override_settings(DOCUMENT_IMPORT_ROOTS=[folder]):
                call_command('sync_documents', root=folder, owner='owner', stdout=io.StringIO())
                self.assertFalse(Document.objects.exists())
                call_command('sync_documents', root=folder, owner='owner', apply=True, stdout=io.StringIO())
                mapping = DocumentImport.objects.get()
                self.assertEqual(mapping.document.versions.count(), 1)
                call_command('sync_documents', root=folder, owner='owner', apply=True, stdout=io.StringIO())
                self.assertEqual(mapping.document.versions.count(), 1)
                source.write_text('Second version', encoding='utf-8')
                call_command('sync_documents', root=folder, owner='owner', apply=True, stdout=io.StringIO())
                self.assertEqual(mapping.document.versions.count(), 2)
                self.assertEqual(source.read_text(encoding='utf-8'), 'Second version')

    def test_filters_and_invalid_date(self):
        self.upload()
        self.assertContains(self.client.get(reverse('documents'), {'uploader': 'owner'}), 'policy.txt')
        self.assertNotContains(self.client.get(reverse('documents'), {'from': '2099-01-01'}), 'policy.txt')
        self.assertEqual(self.client.get(reverse('documents'), {'from': '2026-02-31'}).status_code, 200)

    @override_settings(DEBUG=True)
    def test_too_many_uploads_returns_friendly_error_before_csrf(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        client.cookies['csrftoken'] = 'a' * 32
        response = client.post(reverse('documents'), {
            'files': [SimpleUploadedFile(f'{i}.txt', b'test') for i in range(11)]})
        self.assertContains(response, 'Chỉ được tải tối đa 10 tệp mỗi lần', status_code=400)
        self.assertNotContains(response, 'Traceback', status_code=400)
        self.assertFalse(Document.objects.exists())

    def test_ten_uploads_with_real_csrf_check(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        client.cookies['csrftoken'] = 'a' * 32
        response = client.post(reverse('documents'), {
            'csrfmiddlewaretoken': 'a' * 32,
            'files': [SimpleUploadedFile(f'{i}.txt', f'Document {i}'.encode()) for i in range(10)]})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Document.objects.count(), 10)
