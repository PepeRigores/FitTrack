import os
from unittest.mock import patch
from tempfile import TemporaryDirectory

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase


@patch.dict(os.environ, CONTACT_RECIPIENT='owner@example.org')
@override_settings(DEBUG=True, EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class ContactTests(APITestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, FITTRACK_MAIL_DIR=directory.name,
                         FITTRACK_AUTH_RECIPIENTS='sample@example.org')
        env.start()
        self.addCleanup(env.stop)
        cache.clear()
        self.addCleanup(cache.clear)

    def submit(self, **fields):
        return self.client.post('/api/contacto/', {'message': 'Añadir remo', **fields}, format='json')

    def test_anonymous(self):
        self.assertTrue(self.submit().data['simulated'])
        self.assertEqual(self.submit(email='visitor@example.org').status_code, 202)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[-1].recipients(), ['owner@example.org'])
        self.assertFalse(mail.outbox[-1].reply_to)

    def test_rejected(self):
        for fields in [dict(to='other@example.org'), {'from': 'other@example.org'},
                       dict(website='bot'), dict(message=' '), dict(message=42),
                       dict(message='x'*1201), dict(name='x'*81), dict(email='bad'),
                       dict(name='x\nBcc: other@example.org')]:
            cache.clear()
            self.assertEqual(self.submit(**fields).status_code, 400)
        cache.clear()
        self.assertEqual(self.submit(message='x'*8500).status_code, 413)
        self.assertFalse(mail.outbox)

    def test_throttling(self):
        for i in range(4):
            self.client.credentials(HTTP_X_FORWARDED_FOR=f'192.0.2.{i}')
            self.assertEqual(self.submit().status_code, 202)
        self.assertEqual(self.submit().status_code, 429)
        self.client.defaults['REMOTE_ADDR'] = '192.0.2.55'
        self.assertEqual(self.submit().status_code, 202)

    def test_disabled(self):
        with self.settings(DEBUG=False):
            self.assertEqual(self.submit().status_code, 503)
        os.environ['CONTACT_RECIPIENT'] = ''
        self.assertEqual(self.submit().status_code, 503)
        self.assertFalse(mail.outbox)

    @override_settings(DEBUG=False, EMAIL_BACKEND='api.resend_backend.ResendBackend',
                       RESEND_API_KEY='mock', DEFAULT_FROM_EMAIL='test@fitnessmail.joseconesa.com')
    @patch('api.resend_backend.requests.post')
    def test_provider(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {'id': 'accepted'}
        self.assertFalse(self.submit(email='visitor@example.org').data['simulated'])
        payload = post.call_args.kwargs['json']
        self.assertEqual(payload['to'], ['owner@example.org'])
        self.assertEqual(payload['from'], 'test@fitnessmail.joseconesa.com')
        post.return_value.status_code = 429
        with self.assertLogs(level='ERROR'):
            self.assertEqual(self.submit().status_code, 503)
        with self.settings(DEFAULT_FROM_EMAIL='other@example.org'):
            self.assertEqual(self.submit().status_code, 503)
        self.assertEqual(post.call_count, 2)

    def test_foreign_origin(self):
        self.client.credentials(HTTP_ORIGIN='https://untrusted.example')
        self.assertEqual(self.submit().status_code, 403)
        self.assertFalse(mail.outbox)

    @override_settings(DEBUG=False, EMAIL_BACKEND='api.resend_backend.ResendBackend',
                       RESEND_API_KEY='mock', DEFAULT_FROM_EMAIL='test@fitnessmail.joseconesa.com')
    @patch('api.resend_backend.requests.post')
    def test_budget(self, post):
        from .mail_budget import reserve, BudgetExceeded
        for _ in range(10):
            reserve(True)
        cache.clear()
        self.assertEqual(self.submit().status_code, 429)
        post.assert_not_called()
        for _ in range(70):
            reserve(False)
        with self.assertRaises(BudgetExceeded):
            reserve(False)
        with patch('api.mail_budget.time.time', return_value=10**10):
            reserve(True)
            reserve(False)
