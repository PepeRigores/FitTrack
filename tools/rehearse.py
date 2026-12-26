"""Exercise only a disposable copy of a SQLite backup. Run inside a clean extracted bundle."""
import os
import secrets
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
source = Path(sys.argv[1]).resolve(strict=True)
if not __debug__:
    raise SystemExit('Run without optimization')
if (root / '.env').exists() or not (root / 'manage.py').exists():
    raise SystemExit('Expected a clean, extracted backend')
if source.name != 'db.sqlite3' or 'fittrack-backups' not in source.parts:
    raise SystemExit('Provide a private backup only')
os.umask(0o077)
os.chdir(root)
sys.dont_write_bytecode = True
with tempfile.TemporaryDirectory(dir=root) as work:
    copy = Path(work) / 'trial.sqlite3'
    shutil.copyfile(source, copy)
    os.environ.update(DATABASE_URL='sqlite:///' + str(copy), EMAIL_MODE='locmem',
                      GOOGLE_CLIENT_ID='', SECRET_KEY=secrets.token_urlsafe(60),
                      DEBUG='False', DJANGO_SETTINGS_MODULE='fitness_tracker.settings')
    import django
    django.setup()
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connections
    db = settings.DATABASES['default']
    assert db['ENGINE'] == 'django.db.backends.sqlite3' and Path(db['NAME']).resolve() == copy
    assert settings.EMAIL_BACKEND.endswith('locmem.EmailBackend')

    def snapshot():
        con = sqlite3.connect(copy)
        try:
            assert con.execute('pragma integrity_check').fetchone() == ('ok',)
            assert not con.execute('pragma foreign_key_check').fetchall()
            result = []
            for table in ['auth_user', 'api_ejercicio', 'api_entrenamiento', 'api_registroejercicio']:
                fields = 'id, username, is_staff, is_superuser, is_active, password, lower(trim(email))' if table == 'auth_user' else '*'
                result.append(con.execute(f'SELECT {fields} FROM {table} ORDER BY id').fetchall())
            return result
        finally:
            con.close()

    before = snapshot()
    print('BEFORE', [len(r) for r in before])
    call_command('migrate', interactive=False, verbosity=0, skip_checks=True)
    connections.close_all()
    after = snapshot()
    assert before == after
    with sqlite3.connect(copy) as con:
        assert any(row[1] == 'fittrack_email_unique' and row[2] for row in con.execute('pragma index_list(auth_user)'))
        print('AFTER', [len(r) for r in after], 'integrity, foreign keys, contents and index OK')
        print('API migration', con.execute("select max(name) from django_migrations where app='api'").fetchone()[0])
    from django.contrib.auth.hashers import identify_hasher
    from api.accounts import verified
    from api.models import Favorito, User
    from collections import Counter

    counts = Counter()
    for user in User.objects.all():
        if not user.is_active:
            counts['inactive'] += 1
        elif not user.has_usable_password():
            counts['no_password'] += 1
        else:
            try:
                identify_hasher(user.password)
            except ValueError:
                counts['unknown_hasher'] += 1
            else:
                counts['ready' if verified(user) else 'verification_required'] += 1
    print('LOGIN eligibility only', dict(counts))
    assert not Favorito.objects.exists(), 'Do not reverse a populated favorites table'
    for target in ('0007', '0008'):
        call_command('migrate', 'api', target, interactive=False, verbosity=0)
        connections.close_all()
        assert snapshot() == before
        with sqlite3.connect(copy) as con:
            exists = con.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='api_favorito'").fetchone()[0]
            assert exists == int(target == '0008')
    print('0008 rollback and reapply OK')
    try:
        call_command('check')
    except ModuleNotFoundError as exc:
        raise SystemExit('Missing dependency: ' + exc.name) from None
    finally:
        connections.close_all()
