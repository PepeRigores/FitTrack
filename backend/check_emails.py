"""Read-only preflight, run with python manage.py shell < check_emails.py."""
from importlib import import_module

from django.contrib.auth.models import User

audit = import_module('api.migrations.0007_email_index').audit
rows = audit(User.objects.values_list('pk', 'email'))
print(f'{len(rows)} correos válidos y distintos tras normalizar.')
