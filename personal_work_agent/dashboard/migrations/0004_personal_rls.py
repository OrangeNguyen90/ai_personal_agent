"""Defense in depth on owner-only data. PostgreSQL integration tests are required."""
from django.db import migrations

TABLES = {
    'dashboard_task': 'owner_id',
    'dashboard_usermemory': 'owner_id',
    'dashboard_userpreference': 'owner_id',
    'dashboard_chatmessage': 'user_id',
    'dashboard_uploadeddocument': 'user_id',
}


def enable(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for table, owner_column in TABLES.items():
        table = schema_editor.quote_name(table)
        owner = schema_editor.quote_name(owner_column)
        policy = f"{owner} = NULLIF(current_setting('agent.user_id', true), '')::bigint"
        schema_editor.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        schema_editor.execute(f'ALTER TABLE {table} FORCE ROW LEVEL SECURITY')
        schema_editor.execute(f'CREATE POLICY personal_owner ON {table} USING ({policy}) WITH CHECK ({policy})')


def disable(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for name in TABLES:
        table = schema_editor.quote_name(name)
        schema_editor.execute(f'DROP POLICY IF EXISTS personal_owner ON {table}')
        schema_editor.execute(f'ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY')
        schema_editor.execute(f'ALTER TABLE {table} DISABLE ROW LEVEL SECURITY')


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0003_quarantine_legacy')]
    operations = [migrations.RunPython(enable, disable)]

