import os
from unittest.mock import patch
from tempfile import TemporaryDirectory
from requests import Timeout
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase


@override_settings(EMAIL_BACKEND='api.resend_backend.ResendBackend', EMAIL_TIMEOUT=5,
                   RESEND_API_KEY='mock', DEFAULT_FROM_EMAIL='sender@example.org',
                   FRONTEND_URL='https://example.org')
@patch('api.resend_backend.requests.post')
class ResendTests(APITestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, FITTRACK_MAIL_DIR=directory.name,
                         FITTRACK_AUTH_RECIPIENTS='sample@example.org')
        env.start()
        self.addCleanup(env.stop)
        cache.clear()
        self.addCleanup(cache.clear)
        self.data = {'email': 'sample@example.org', 'password': 'TestOnly-Z9934!'}

    def submit(self, path, data=None):
        return self.client.post('/api/auth/' + path + '/', data or self.data, format='json')

    def test_flow(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {'id': 'accepted'}
        self.assertEqual(self.submit('register').status_code, 202)
        self.assertEqual(self.submit('login').status_code, 403)
        self.assertEqual(post.call_args.args, ('https://api.resend.com/emails',))
        args = post.call_args.kwargs
        self.assertFalse(args['allow_redirects'])
        self.assertEqual(args['headers']['Authorization'], 'Bearer mock')
        self.assertEqual(args['json']['to'], [self.data['email']])
        token = args['json']['text'].split('https://example.org/verify#')[1]
        self.assertEqual(self.submit('verify', dict(self.data, token=token)).status_code, 204)
        self.assertEqual(self.submit('login').status_code, 200)
        self.assertEqual(self.submit('reset').status_code, 202)
        self.assertIn('https://example.org/reset#', post.call_args.kwargs['json']['text'])

    def test_failure(self, post):
        post.side_effect = Timeout('private')
        with self.assertLogs(level='ERROR') as logs:
            first = self.submit('register')
            post.side_effect = None
            post.return_value.status_code = 429
            second = self.submit('verify/resend')
        self.assertEqual(len(logs.output), 2)
        self.assertNotIn('private', str(logs.output))
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.data, first.data)
        self.assertEqual(self.submit('login').status_code, 403)

    def test_pilot_excludes_unapproved_addresses(self, post):
        with self.assertLogs(level='ERROR'):
            response = self.submit('register', dict(self.data, email='legacy@example.org'))
        self.assertEqual(response.status_code, 202)
        post.assert_not_called()
