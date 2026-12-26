from datetime import timedelta
from unittest.mock import patch

import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth.models import User
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Ejercicio, Entrenamiento, RegistroEjercicio


class AccessTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('athlete', email='athlete@example.com')
        self.other = User.objects.create_user('other', email='other@example.com')
        self.admin = User.objects.create_superuser('owner', email='owner@example.com')
        self.data = dict(nombre='Press', categoria='Pecho', tipo='Fuerza')
        self.exercise = Ejercicio.objects.create(**self.data)
        self.url = f'/api/ejercicios/{self.exercise.pk}/'
        self.workout = Entrenamiento.objects.create(usuario=self.user, fecha=timezone.now())
        self.foreign = Entrenamiento.objects.create(usuario=self.other, fecha=timezone.now())
        self.record = RegistroEjercicio.objects.create(
            ejercicio=self.exercise, entrenamiento=self.workout, cantidad=5)

    def test_anonymous(self):
        for path in ('auth/me', 'registros', 'entrenamientos', 'estadisticas'):
            self.assertEqual(self.client.get(f'/api/{path}/').status_code, 401)
        self.assertEqual(self.client.post('/api/ejercicios/', self.data).status_code, 401)
        self.assertEqual(self.client.patch(self.url, self.data).status_code, 401)
        self.assertEqual(self.client.delete(self.url).status_code, 401)

    def test_registration_and_user_routes(self):
        result = self.client.post('/api/auth/register/', {
            'email': 'new@example.com', 'password': 'example-password', 'is_staff': True,
            'is_superuser': True, 'groups': [1], 'role': 'admin', 'user_permissions': [1],
        }, format='json')
        self.assertEqual(result.status_code, 202)
        user = User.objects.get(email='new@example.com')
        self.assertFalse(user.is_staff or user.is_superuser or user.groups.exists()
                         or user.user_permissions.exists())
        for actor in (None, user):
            self.client.force_authenticate(actor)
            self.assertEqual(self.client.get('/api/users/').status_code, 404)
            self.assertEqual(self.client.patch(f'/api/users/{self.admin.pk}/', {}).status_code, 404)

    def test_roles_and_revocation(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post('/api/ejercicios/', self.data).status_code, 403)
        self.assertEqual(self.client.patch(self.url, self.data).status_code, 403)
        self.client.force_login(self.admin)
        path = '/admin/auth/user/'
        for action, expected in [('grant_trainer', 'entrenador'), ('revoke_trainer', 'usuario')]:
            response = self.client.post(path, {'action': action, '_selected_action': self.user.pk})
            self.assertEqual(response.status_code, 302)
            self.client.force_authenticate(User.objects.get(pk=self.user.pk))
            self.assertEqual(self.client.get('/api/auth/me/').data['role'], expected)
            trainer = expected == 'entrenador'
            self.assertEqual(self.client.post('/api/ejercicios/', self.data).status_code,
                             201 if trainer else 403)
            self.assertEqual(self.client.patch(self.url, self.data).status_code, 200 if trainer else 403)
            self.assertEqual(self.client.delete(self.url).status_code, 403)
            self.assertEqual(self.client.get('/api/users/').status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(path).status_code, 302)

    def test_admin_history(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/auth/me/').data['role'], 'admin')
        self.assertEqual(self.client.delete(self.url).status_code, 409)
        self.assertTrue(RegistroEjercicio.objects.filter(pk=self.record.pk).exists())
        unused = self.client.post('/api/ejercicios/', self.data)
        self.assertEqual(self.client.delete(f"/api/ejercicios/{unused.data['id']}/").status_code, 204)

    def test_isolation(self):
        self.client.force_authenticate(self.user)
        data = {'usuario': self.other.pk, 'fecha': timezone.now().isoformat()}
        created = self.client.post('/api/entrenamientos/', data)
        self.assertEqual(created.data['usuario'], self.user.username)
        path = f'/api/entrenamientos/{self.workout.pk}/'
        self.assertEqual(self.client.patch(path, data).data['usuario'], self.user.username)
        record = f'/api/registros/{self.record.pk}/'
        payload = dict(entrenamiento=self.foreign.pk, ejercicio=self.exercise.pk, cantidad=2)
        self.assertEqual(self.client.post('/api/registros/', payload).status_code, 400)
        self.assertEqual(self.client.patch(record, payload).status_code, 400)
        self.assertEqual(self.client.put(record, payload).status_code, 400)
        self.client.force_authenticate(self.other)
        for url in (path, record):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.patch(url, {}).status_code, 404)
            self.assertEqual(self.client.delete(url).status_code, 404)


@override_settings(GOOGLE_CLIENT_ID='client')
class GoogleTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = timezone.now()
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'test')])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(cls.key.public_key()).serial_number(1).not_valid_before(now)
                .not_valid_after(now + timedelta(days=1)).sign(cls.key, hashes.SHA256()))
        cls.pem = cert.public_bytes(serialization.Encoding.PEM).decode()

    def sign_in(self, **changes):
        now = int(timezone.now().timestamp())
        claims = dict(iss='https://accounts.google.com', aud='client', sub='123',
                      iat=now, exp=now+300, email='a@example.com', email_verified=True)
        claims.update(changes)
        token = jwt.encode(claims, self.key, algorithm='RS256', headers={'kid': 'test'})
        with patch('google.oauth2.id_token._fetch_certs', return_value={'test': self.pem}):
            return self.client.post('/api/auth/google/', {
                'credential': token, 'role': 'admin', 'is_superuser': True, 'groups': [1],
            }, format='json')

    @patch.dict('os.environ', FITTRACK_PILOT_EMAIL=' A@example.com ')
    def test_google_pilot(self):
        self.assertEqual(self.sign_in(email='other@example.org').status_code, 403)
        self.assertFalse(User.objects.exists())
        self.assertEqual(self.sign_in().status_code, 200)
        self.assertEqual(self.sign_in(email='other@example.org').status_code, 403)
        with patch.dict('os.environ', FITTRACK_PILOT_EMAIL=''):
            self.assertEqual(self.sign_in().status_code, 403)

    def test_identity(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200)
        user = User.objects.get()
        self.assertFalse(user.has_usable_password() or user.is_staff or user.is_superuser
                         or user.groups.exists())
        self.assertEqual(self.sign_in(email='changed@example.com').status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + response.data['access'])
        self.assertEqual(self.client.get('/api/auth/me/').data['id'], user.pk)
        user.is_active = False
        user.save()
        self.assertEqual(self.sign_in().status_code, 403)

    def test_no_link(self):
        User.objects.create_superuser('admin', email='A@example.com')
        self.assertEqual(self.sign_in().status_code, 409)
        self.assertEqual(User.objects.count(), 1)

    def test_reject(self):
        for change in (dict(iss='bad'), dict(aud='bad'), dict(exp=1), dict(sub=''),
                       dict(email_verified=False)):
            self.assertEqual(self.sign_in(**change).status_code, 401)
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.assertEqual(self.sign_in().status_code, 401)
        self.assertFalse(User.objects.exists())

    @override_settings(GOOGLE_CLIENT_ID='')
    def test_disabled(self):
        self.assertEqual(self.sign_in().status_code, 503)
        self.assertFalse(User.objects.exists())
