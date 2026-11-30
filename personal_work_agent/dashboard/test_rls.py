from unittest import skipUnless
from django.contrib.auth import get_user_model
from django.db import connection, transaction, DatabaseError
from django.test import TestCase
from dashboard.db_context import actor_context
from dashboard.models import Task, UserMemory, ChatMessage, UserPreference, UploadedDocument


@skipUnless(connection.vendor == 'postgresql', 'Requires disposable PostgreSQL cluster; SQLite cannot verify RLS.')
class PostgreSQLIsolationTests(TestCase):
    def setUp(self):
        self.a = get_user_model().objects.create_user('rls-a')
        self.b = get_user_model().objects.create_superuser('rls-b', password='synthetic-password')
        for user in (self.a, self.b):
            Task.objects.create(owner=user, title=user.username)
            UserMemory.objects.create(owner=user, content='private')
            UserPreference.objects.create(owner=user)
            ChatMessage.objects.create(user=user, role='user', content='private')
            UploadedDocument.objects.create(user=user, filename='old.txt', stored_name=f'{user.pk}.txt')
        with connection.cursor() as cursor:
            cursor.execute('GRANT USAGE ON SCHEMA public TO phase1_runtime')
            cursor.execute('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO phase1_runtime')
            cursor.execute('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO phase1_runtime')
            cursor.execute('REVOKE ALL ON dashboard_legacyrecord FROM phase1_runtime')
            cursor.execute('SET LOCAL ROLE phase1_runtime')

    def test_missing_context_denies_all_personal_tables(self):
        for model in (Task, UserMemory, ChatMessage, UploadedDocument, UserPreference):
            self.assertEqual(model.objects.count(), 0)
        with self.assertRaises(DatabaseError), transaction.atomic():
            Task.objects.create(owner=self.a, title='no context')

    def test_http_reuses_runtime_connection_without_cross_user_rows(self):
        for user in (self.a, self.b, self.a):
            self.client.force_login(user)
            response = self.client.get('/api/tasks/')
            self.assertEqual(response.status_code, 200)
            self.assertEqual([row['title'] for row in response.json()['results']], [user.username])
            self.assertEqual(Task.objects.count(), 0)

    def test_raw_sql_isolation_and_write_checks(self):
        with actor_context(self.a):
            for model in (Task, UserMemory, ChatMessage, UploadedDocument, UserPreference):
                self.assertEqual(model.objects.count(), 1)
            with connection.cursor() as cursor:
                cursor.execute('SELECT owner_id FROM dashboard_task')
                self.assertEqual(cursor.fetchall(), [(self.a.pk,)])
                cursor.execute('UPDATE dashboard_task SET title=%s WHERE owner_id=%s', ['attack', self.b.pk])
                self.assertEqual(cursor.rowcount, 0)
            with self.assertRaises(DatabaseError), transaction.atomic():
                Task.objects.create(owner=self.b, title='spoof')
        with actor_context(self.b):
            self.assertEqual(Task.objects.get().owner_id, self.b.pk)

    def test_context_reset_after_success_and_exception(self):
        with actor_context(self.a):
            self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(Task.objects.count(), 0)
        with self.assertRaises(RuntimeError):
            with actor_context(self.b):
                raise RuntimeError('synthetic failure')
        self.assertEqual(Task.objects.count(), 0)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('agent.user_id', true)")
            self.assertIn(cursor.fetchone()[0], ('', None))

    def test_runtime_cannot_bypass_rls_or_read_quarantine(self):
        with connection.cursor() as cursor:
            cursor.execute('SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user')
            self.assertEqual(cursor.fetchone(), (False, False))
            cursor.execute("SELECT tableowner=current_user FROM pg_tables WHERE tablename='dashboard_task'")
            self.assertFalse(cursor.fetchone()[0])
        with self.assertRaises(DatabaseError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('ALTER TABLE dashboard_task DISABLE ROW LEVEL SECURITY')
        with self.assertRaises(DatabaseError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SELECT * FROM dashboard_legacyrecord')

