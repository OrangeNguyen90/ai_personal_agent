"""Copy unowned legacy rows; never assign or mutate the original tables."""
import hashlib
import json
from django.db import migrations


def quarantine(apps, schema_editor):
    LegacyRecord = apps.get_model('dashboard', 'LegacyRecord')
    alias = schema_editor.connection.alias
    tables = schema_editor.connection.introspection.table_names()
    for kind, table, fields in [
        ('task', 'tasks', ['id', 'title', 'status', 'created']),
        ('memory', 'memories', ['id', 'content', 'created']),
    ]:
        if table not in tables:
            continue
        quote = schema_editor.quote_name
        with schema_editor.connection.cursor() as cursor:
            cursor.execute('SELECT ' + ', '.join(quote(f) for f in fields) + ' FROM ' + quote(table))
            while True:
                rows = cursor.fetchmany(500)
                if not rows:
                    break
                records = []
                for row in rows:
                    data = dict(zip(fields, row))
                    checksum = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                    records.append(LegacyRecord(kind=kind, legacy_id=data['id'], payload=data, checksum=checksum))
                LegacyRecord.objects.using(alias).bulk_create(records, ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0002_loginthrottle_securityevent_usermemory_and_more')]
    operations = [migrations.RunPython(quarantine, migrations.RunPython.noop)]

