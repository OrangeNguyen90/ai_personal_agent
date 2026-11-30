from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = 'Read-only check of runtime DB role, personal RLS and quarantine privileges.'

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            raise CommandError('Cần PostgreSQL thật; SQLite không chứng minh RLS.')
        problems = []
        tables = ['dashboard_task', 'dashboard_usermemory', 'dashboard_userpreference',
                  'dashboard_chatmessage', 'dashboard_uploadeddocument']
        with connection.cursor() as cursor:
            cursor.execute('SELECT rolsuper, rolbypassrls, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=current_user')
            if any(cursor.fetchone()):
                problems.append('Runtime role có đặc quyền vượt mức.')
            for name in tables:
                cursor.execute('SELECT relrowsecurity, relforcerowsecurity, pg_get_userbyid(relowner)=current_user FROM pg_class WHERE oid=to_regclass(%s)', [name])
                row = cursor.fetchone()
                if row != (True, True, False):
                    problems.append(f'RLS/ownership chưa đạt: {name}')
            for name in ('tasks', 'memories', 'dashboard_legacyrecord'):
                cursor.execute("SELECT has_table_privilege(current_user, to_regclass(%s), 'SELECT')", [name])
                if cursor.fetchone()[0]:
                    problems.append(f'Runtime vẫn đọc được vùng cách ly: {name}')
            cursor.execute("SELECT has_schema_privilege(current_user, 'public', 'CREATE')")
            if cursor.fetchone()[0]:
                problems.append('Runtime có quyền tạo đối tượng trong schema public.')
        if problems:
            raise CommandError('; '.join(problems))
        self.stdout.write('Runtime role/RLS checks passed. Chưa thay thế kiểm thử ACL, HTTPS hoặc nghiệm thu LAN.')

