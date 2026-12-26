from collections import defaultdict

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import migrations, transaction


def audit(rows):
    by_email = defaultdict(list)
    invalid = []
    for pk, value in rows:
        email = (value or '').strip().lower()
        try:
            validate_email(email)
        except ValidationError:
            invalid.append(pk)
            continue
        if len(email) > 254:
            invalid.append(pk)
            continue
        by_email[email].append(pk)
    repeated = [ids for ids in by_email.values() if len(ids) > 1]
    if invalid or repeated:
        raise RuntimeError(f'Correos ausentes o inválidos (IDs): {invalid}. Duplicados (IDs): {repeated}')
    return {ids[0]: email for email, ids in by_email.items()}


def forwards(apps, schema_editor):
    db = schema_editor.connection.alias
    users = apps.get_model('auth', 'User').objects.using(db)
    google = apps.get_model('api', 'GoogleIdentity').objects.using(db)
    verified = apps.get_model('api', 'VerifiedEmail').objects.using(db)
    normalized = audit(users.values_list('pk', 'email'))
    with transaction.atomic(using=db):
        for pk, email in normalized.items():
            users.filter(pk=pk).update(email=email)
        for pk in google.values_list('user_id', flat=True):
            verified.update_or_create(user_id=pk, defaults={'email': normalized[pk]})
    # SQLite defaults to case-sensitive comparison. MySQL uses the column collation.
    expr = 'lower(trim(email))' if schema_editor.connection.vendor == 'sqlite' else 'email'
    schema_editor.execute(f'CREATE UNIQUE INDEX fittrack_email_unique ON auth_user ({expr})')


def backwards(apps, schema_editor):
    suffix = ' ON auth_user' if schema_editor.connection.vendor == 'mysql' else ''
    schema_editor.execute('DROP INDEX fittrack_email_unique' + suffix)


class Migration(migrations.Migration):
    dependencies = [('api', '0006_email_actions'), ('auth', '0012_alter_user_first_name_max_length')]
    operations = [migrations.RunPython(forwards, backwards)]
