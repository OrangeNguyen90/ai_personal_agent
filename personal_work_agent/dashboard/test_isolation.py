import io
import json
from datetime import timedelta
from importlib import import_module
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission, AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command, CommandError
from django.db import connection
from django.http import Http404
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone

from agent.core import PersonalAgent
from dashboard.db_context import actor_context
from dashboard.models import Task, UserMemory, UserPreference, ChatMessage, LegacyRecord, SecurityEvent
from dashboard import services


class PersonalIsolationTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.a = users.objects.create_user('alice', password='example-password-A')
        self.b = users.objects.create_user('bob', password='example-password-B')
        self.staff = users.objects.create_superuser('infra', password='example-password-admin')
        self.task = services.save_task(self.b, title='B-private-task')
        self.memory = services.save_memory(self.b, content='B-private-memory')
        ChatMessage.objects.create(user=self.b, role='user', content='B-private-chat')
        self.client.force_login(self.a)

    def test_html_and_counts_are_isolated_for_user_and_superuser(self):
        for user in (self.a, self.staff):
            self.client.force_login(user)
            for url in ('tasks', 'memories', 'chat'):
                self.assertNotContains(self.client.get(reverse(url)), 'B-private')
            home = self.client.get(reverse('dashboard'))
            self.assertEqual(home.context['total'], 0)
            self.assertEqual(home.context['memory_count'], 0)

    def test_html_idor_cannot_modify_or_delete(self):
        for action in ('complete', 'edit', 'delete'):
            response = self.client.post(reverse('tasks'), {'action': action, 'task_id': self.task.pk, 'title': 'stolen'})
            self.assertEqual(response.status_code, 404)
        for action in ('edit', 'delete'):
            response = self.client.post(reverse('memories'), {'action': action, 'memory_id': self.memory.pk, 'content': 'stolen'})
            self.assertEqual(response.status_code, 404)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'todo')
        self.memory.refresh_from_db()
        self.assertEqual(self.memory.content, 'B-private-memory')

    def test_api_list_detail_and_idor(self):
        for name in ('api_tasks', 'api_memories', 'api_history'):
            self.assertEqual(self.client.get(reverse(name)).json()['results'], [])
        for name, pk in (('api_task', self.task.pk), ('api_memory', self.memory.pk)):
            url = reverse(name, args=[pk])
            for method in ('get', 'patch', 'delete'):
                response = self.client.generic(method.upper(), url, data='{}', content_type='application/json')
                self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get(reverse('api_task', args=[999999])).status_code, 404)

    def test_api_crud_and_owner_spoof(self):
        url = reverse('api_tasks')
        for owner_field in ('owner', 'owner_id', 'user_id', 'workspace_id'):
            response = self.client.post(url, json.dumps({'title': 'spoof', owner_field: self.b.pk}), content_type='application/json')
            self.assertEqual(response.status_code, 400)
        response = self.client.post(url, json.dumps({'title': 'My work'}), content_type='application/json')
        self.assertEqual(response.status_code, 201)
        pk = response.json()['id']
        self.assertEqual(Task.objects.get(pk=pk).owner_id, self.a.pk)
        detail = reverse('api_task', args=[pk])
        self.assertEqual(self.client.patch(detail, '{"status":"done"}', content_type='application/json').status_code, 200)
        self.assertEqual(self.client.delete(detail).status_code, 200)

    def test_memory_crud_toggle_and_expiration(self):
        item = services.save_memory(self.a, content='apple fact', expires_at=timezone.now() - timedelta(seconds=1))
        tools = PersonalAgent(user=self.a).functions
        self.assertNotIn('apple', tools['search_my_memory']('apple'))
        services.save_memory(self.a, content='apple fresh', memory_id=item.pk)
        self.assertIn('apple fresh', tools['search_my_memory']('apple'))
        services.set_memory_enabled(self.a, False)
        with self.assertRaises(ValidationError):
            services.save_memory(self.a, content='cannot save')
        self.assertNotIn('apple fresh', tools['search_my_memory']('apple'))
        services.delete_memory(self.a, item.pk)
        self.assertFalse(UserMemory.objects.filter(pk=item.pk).exists())

    def test_account_bound_tools_and_disabled_worker_actor(self):
        agent = PersonalAgent(user=self.a)
        for tool in ('read_document', 'list_files', 'system_info', 'complete_task', 'remember'):
            self.assertNotIn(tool, agent.functions)
        self.assertNotIn('B-private', agent.functions['list_my_tasks']())
        self.assertNotIn('B-private', agent.functions['search_my_memory']('private'))
        with self.assertRaises(TypeError):
            agent.functions['list_my_tasks'](user_id=self.b.pk)
        self.a.is_active = False
        self.a.save(update_fields=['is_active'])
        # A worker/tool retaining an old User instance must recheck the DB.
        with self.assertRaises(PermissionDenied):
            agent.functions['list_my_tasks']()
        with self.assertRaises(PermissionDenied):
            services.save_task(self.a, title='worker denied')

    def test_service_and_context_cannot_switch_actor(self):
        with self.assertRaises(Http404):
            services.complete_task(self.a, self.task.pk)
        with self.assertRaises(PermissionDenied):
            with actor_context(self.a):
                services.save_task(self.b, title='wrong context')
        with self.assertRaises(PermissionDenied):
            services.save_task(AnonymousUser(), title='anonymous')
        with self.assertRaises(PermissionDenied):
            PersonalAgent()

    def test_session_revocation_no_store_and_anonymous_api(self):
        response = self.client.get(reverse('tasks'))
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        self.assertIn('X-Request-ID', response)
        call_command('revoke_sessions', username='alice', stdout=io.StringIO())
        self.assertEqual(self.client.get(reverse('api_tasks')).status_code, 401)
        self.assertEqual(self.client.get(reverse('api_tasks')).status_code, 401)

    def test_csrf_required_for_json_and_html(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        self.assertEqual(client.post(reverse('tasks'), {'action': 'add', 'title': 'x'}).status_code, 403)
        self.assertEqual(client.post(reverse('api_tasks'), '{"title":"x"}', content_type='application/json').status_code, 403)

    def test_invalid_json_and_stored_xss(self):
        for body in ('[]', '{', '{"title":""}', '{"title":"x","status":"wrong"}'):
            self.assertEqual(self.client.post(reverse('api_tasks'), body, content_type='application/json').status_code, 400)
        services.save_task(self.a, title='<script>alert(1)</script>')
        response = self.client.get(reverse('tasks'))
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotContains(response, '<script>alert')
        self.assertFalse(SecurityEvent.objects.filter(object_id__contains='script').exists())

    @override_settings(LOGIN_MAX_FAILURES=2, LOGIN_LOCK_SECONDS=900)
    def test_login_throttle_and_audit(self):
        self.client.logout()
        self.assertFalse(self.client.login(username='alice', password='wrong'))
        self.assertFalse(self.client.login(username='alice', password='wrong'))
        self.assertFalse(self.client.login(username='alice', password='example-password-A'))
        self.assertTrue(SecurityEvent.objects.filter(action='login.throttled').exists())

    def test_admin_direct_object_does_not_leak(self):
        from django.contrib import admin
        self.assertFalse(admin.site.is_registered(ChatMessage))


class LegacyQuarantineTests(TestCase):
    def test_snapshot_release_preview_and_original_preserved(self):
        # Equivalent legacy schema with synthetic data, using real SQL and migration code.
        with connection.cursor() as cursor:
            cursor.execute('CREATE TABLE tasks (id BIGINT PRIMARY KEY, title TEXT, status TEXT, created TEXT)')
            cursor.execute("INSERT INTO tasks VALUES (77, 'legacy synthetic', 'todo', '2020-01-01')")
        try:
            migration = import_module('dashboard.migrations.0003_quarantine_legacy')
            migration.quarantine(apps, connection.schema_editor())
            migration.quarantine(apps, connection.schema_editor())
            self.assertEqual(LegacyRecord.objects.count(), 1)
            self.assertFalse(Task.objects.exists())
            record = LegacyRecord.objects.get()
            users = get_user_model()
            reviewer = users.objects.create_user('reviewer', is_staff=True)
            owner = users.objects.create_user('verified-owner')
            args = dict(record=record.pk, reviewer=reviewer.username, owner=owner.username,
                        evidence='Approved evidence case TEST-77', stdout=io.StringIO())
            with self.assertRaises(CommandError):
                call_command('review_legacy', **args)
            reviewer.user_permissions.add(Permission.objects.get(codename='review_legacyrecord'))
            call_command('review_legacy', **args)
            self.assertFalse(Task.objects.exists())
            call_command('review_legacy', apply=True, **args)
            self.assertEqual(Task.objects.get().owner_id, owner.pk)
            with self.assertRaises(CommandError):
                call_command('review_legacy', apply=True, **args)
            with connection.cursor() as cursor:
                cursor.execute('SELECT title FROM tasks WHERE id=77')
                self.assertEqual(cursor.fetchone()[0], 'legacy synthetic')
        finally:
            with connection.cursor() as cursor:
                cursor.execute('DROP TABLE tasks')

