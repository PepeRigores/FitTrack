from importlib import import_module
from unittest.mock import patch
from time import time

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Entrenamiento, GoogleIdentity


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AccountTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.address = {'email': 'demo@example.com'}
        self.credentials = {**self.address, 'password': 'Sunshine!7812'}

    def post(self, endpoint, data):
        return self.client.post('/api/auth/' + endpoint + '/', data, format='json')

    def token(self):
        return mail.outbox[-1].body.split('#')[-1].strip()

    def register(self):
        response = self.post('register', self.credentials)
        self.assertEqual(response.status_code, 202)
        return self.token()

    def confirm(self):
        token = self.register()
        response = self.post('verify', dict(token=token, password=self.credentials['password']))
        self.assertEqual(response.status_code, 204)
        return self.post('login', self.credentials).data

    def test_normalization_and_unique_index(self):
        first = self.post('register', {**self.credentials, 'email': ' Demo@EXAMPLE.com '})
        second = self.post('register', self.credentials)
        self.assertEqual((first.status_code, first.data), (second.status_code, second.data))
        self.assertEqual(User.objects.get().email, self.address['email'])
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([User(username='collision', email='demo@example.com')])
        with self.assertRaises(ValidationError):
            User.objects.create_user('empty')
        self.assertEqual(len(mail.outbox), 1)

    def test_public_registration_cannot_grant_privileges(self):
        result = self.post('register', dict(self.credentials, role='admin', is_staff=True,
                                            is_superuser=True, groups=[1]))
        self.assertEqual(result.status_code, 202)
        user = User.objects.get()
        self.assertFalse(user.is_staff or user.is_superuser or user.groups.exists())
        self.assertEqual(self.post('verify', dict(self.credentials, token=self.token())).status_code, 204)
        access = self.post('login', self.credentials).data['access']
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + access)
        self.assertEqual(self.client.get('/api/auth/me/').data['role'], 'usuario')
        self.assertEqual(self.client.post('/api/ejercicios/', {}).status_code, 403)

    def test_login_limit(self):
        for _ in range(12):
            self.assertEqual(self.post('login', self.credentials).status_code, 401)
        self.assertEqual(self.post('login', self.credentials).status_code, 429)

    def test_input(self):
        for data in ({}, {'email': 'bad'}, {'email': ''}, {'username': 'tester'}):
            for endpoint in ('register', 'login'):
                self.assertEqual(self.post(endpoint, dict(data, password='test')).status_code, 400)
        self.assertEqual(self.post('register', dict(self.address, password='1234')).status_code, 400)

    def test_verify(self):
        token = self.register()
        self.assertEqual(self.post('login', self.credentials).status_code, 403)
        self.assertEqual(self.post('verify', dict(token=token, password='wrong')).status_code, 400)
        self.assertEqual(self.post('verify/resend', self.address).status_code, 202)
        self.assertEqual(self.post('verify', dict(token=token, **self.credentials)).status_code, 400)
        data = dict(token=self.token(), **self.credentials)
        self.assertEqual(self.post('reset/confirm', data).status_code, 400)
        self.assertEqual(self.post('verify', data).status_code, 204)
        self.assertEqual(self.post('verify', data).status_code, 400)
        self.assertEqual(self.post('login', dict(self.credentials, email='DEMO@EXAMPLE.COM')).status_code, 200)

    @override_settings(VERIFY_SECONDS=-1)
    def test_verify_expired(self):
        data = dict(token=self.register(), **self.credentials)
        self.assertEqual(self.post('verify', data).status_code, 400)

    def test_recovery(self):
        pair = self.confirm()
        a = self.post('reset', self.address)
        b = self.post('reset', {'email': 'unknown@example.com'})
        self.assertEqual((a.data, a.status_code), (b.data, b.status_code))
        self.assertEqual(len(mail.outbox), 2)
        data = dict(token=self.token(), password='Better!2948Safe')
        self.assertEqual(self.post('reset/confirm', dict(data, password='abc')).status_code, 400)
        self.assertEqual(self.post('reset/confirm', data).status_code, 204)
        self.assertEqual(self.post('reset/confirm', data).status_code, 400)
        self.assertEqual(self.post('login', self.credentials).status_code, 401)
        self.assertEqual(self.post('login', dict(self.address, password=data['password'])).status_code, 200)
        self.assertEqual(self.post('refresh', pair).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + pair['access'])
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 401)

    @override_settings(RESET_SECONDS=-1)
    def test_reset_expired(self):
        self.confirm()
        self.post('reset', self.address)
        self.assertEqual(self.post('reset/confirm', dict(token=self.token(), **self.credentials)).status_code, 400)

    def test_limit(self):
        for _ in range(5):
            self.assertEqual(self.post('reset', self.address).status_code, 202)
        self.assertEqual(self.post('reset', self.address).status_code, 429)

    @patch.dict('os.environ', FITTRACK_PILOT_EMAIL=' Invited@example.org ')
    def test_pilot(self):
        from .models import EmailAction, VerifiedEmail
        blocked = self.post('register', self.credentials)
        self.assertEqual(blocked.status_code, 202)
        self.assertFalse(User.objects.filter(**self.address).exists())
        user = User.objects.create_user('other', **self.credentials)
        self.assertEqual(self.post('verify/resend', self.address).data, blocked.data)
        VerifiedEmail.objects.create(user=user, **self.address)
        self.assertEqual(self.post('reset', self.address).data, blocked.data)
        self.assertFalse(EmailAction.objects.exists())
        self.assertFalse(mail.outbox)
        invited = dict(self.credentials, email='invited@example.org')
        self.assertEqual(self.post('register', invited).data, blocked.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_legacy(self):
        audit = import_module('api.migrations.0007_email_index').audit
        with self.assertRaisesRegex(RuntimeError, r'3.*1, 2'):
            audit([(1, 'A@example.com'), (2, ' a@example.com '), (3, '')])
        self.assertEqual(audit([(7, ' TEST@example.com ')]), {7: 'test@example.com'})
        user = User.objects.create_user('legacy', **self.credentials)
        user.groups.add(Group.objects.get(name='Entrenadores'))
        workout = Entrenamiento.objects.create(usuario=user, fecha=timezone.now())
        self.post('reset', self.address)
        self.assertEqual(len(mail.outbox), 0)
        self.post('verify/resend', self.address)
        self.assertEqual(self.post('verify', dict(token=self.token(), **self.credentials)).status_code, 204)
        pair = self.post('login', self.credentials).data
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + pair['access'])
        self.assertEqual(self.client.get('/api/auth/me/').data['role'], 'entrenador')
        self.assertEqual(self.client.get('/api/entrenamientos/').data[0]['id'], workout.id)

    @override_settings(GOOGLE_CLIENT_ID='web')
    @patch('api.google_login.verify_oauth2_token')
    def test_link(self, verify):
        pair = self.confirm()
        verify.return_value = dict(iss='accounts.google.com', aud='web', exp=time()+60,
                                   sub='unique', email_verified=True, **self.address)
        data = dict(credential='mock', consent=True, password=self.credentials['password'])
        self.assertEqual(self.post('google', data).status_code, 409)
        self.assertEqual(self.post('google/link', data).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + pair['access'])
        for invalid in (dict(consent=False), dict(password='wrong')):
            self.assertEqual(self.post('google/link', dict(data, **invalid)).status_code, 403)
        self.assertFalse(GoogleIdentity.objects.exists())
        self.assertEqual(self.post('google/link', data).status_code, 204)
        self.assertEqual(self.post('google', data).status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(self.client.get('/api/auth/me/').data['role'], 'usuario')
