"""Run via manage.py shell in the same environment as WSGI. No database access."""
from hashlib import sha256

from django.conf import settings
from rest_framework_simplejwt.settings import api_settings

# Fingerprints of both historical public Django keys, never of deployed secrets.
PUBLIC = {
    "59f6ef70384e029518aa975f8c9f08a593cde78c33c0eb97f9401926027386b9",
    "6f507899964ee0f777ebf2a63b99c2529282180e243f0a987533fa6e8798c071",
}


def check(label, value):
    exposed = not value or sha256(value.encode()).hexdigest() in PUBLIC
    print(label, "ROTAR" if exposed else "sin coincidencia histórica")
    return exposed


results = [check("Django", settings.SECRET_KEY), check("Simple JWT", api_settings.SIGNING_KEY)]
for key in settings.SECRET_KEY_FALLBACKS:
    results.append(check("Fallback", key))
if any(results):
    raise SystemExit(1)
