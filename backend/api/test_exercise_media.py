from io import BytesIO
import struct
from unittest.mock import Mock, patch

from PIL import Image
from django.contrib.auth.models import Group, Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Ejercicio

ENDPOINT = 'https://ik.imagekit.io/test-fittrack'
IMAGE_URL = ENDPOINT + '/fittrack/exercises/example.png'
VIDEO_URL = ENDPOINT + '/fittrack/exercises/example.mp4'


def image_file():
    out = BytesIO()
    Image.new('RGB', (12, 12), 'red').save(out, format='PNG')
    return SimpleUploadedFile('test.png', out.getvalue(), content_type='image/png')


def video_file():
    def box(kind, data):
        return struct.pack('>I4s', len(data) + 8, kind) + data
    # Fixture estructural ISO BMFF: no se envía al proveedor real.
    raw = box(b'ftyp', b'isom\0\0\0\0') + box(b'moov', b'\0') + box(b'mdat', b'\0')
    return SimpleUploadedFile('test.mp4', raw, content_type='video/mp4')


def response(url, file_id='media123'):
    result = Mock()
    result.json.return_value = {'fileId': file_id, 'url': url}
    return result


@override_settings(IMAGEKIT_PRIVATE_KEY='test-private', IMAGEKIT_URL_ENDPOINT=ENDPOINT)
class ExerciseMediaTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('owner', email='owner@example.com')
        self.normal = User.objects.create_user('athlete', email='athlete@example.com')
        self.trainer = User.objects.create_user('trainer', email='trainer@example.com')
        group, _ = Group.objects.get_or_create(name='Entrenadores')
        group.permissions.set(Permission.objects.filter(content_type__app_label='api', codename__in=['add_ejercicio', 'change_ejercicio']))
        self.trainer.groups.add(group)
        self.data = {'nombre': 'Ejercicio de prueba', 'categoria': 'Piernas', 'tipo': 'Fuerza', 'unidad': 'reps'}
        self.url = '/api/ejercicios/'

    @patch('api.exercise_media.requests.post')
    def test_denied_ordinary_user_and_anonymous(self, post):
        for actor, code in ((None, 401), (self.normal, 403)):
            self.client.force_authenticate(actor)
            result = self.client.post(self.url, {**self.data, 'imagen_archivo': image_file()}, format='multipart')
            self.assertEqual(result.status_code, code)
        post.assert_not_called()

    @patch('api.exercise_media.requests.post')
    def test_trainer_upload_image_and_admin_video(self, post):
        self.client.force_authenticate(self.trainer)
        post.return_value = response(IMAGE_URL)
        created = self.client.post(self.url, {**self.data, 'imagen_archivo': image_file()}, format='multipart')
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['imagen'], IMAGE_URL)
        self.assertEqual(post.call_args.kwargs['data']['folder'], '/fittrack/exercises')
        self.client.force_authenticate(self.admin)
        post.return_value = response(VIDEO_URL)
        updated = self.client.patch(self.url + f"{created.data['id']}/", {'video_archivo': video_file()}, format='multipart')
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data['video'], VIDEO_URL)
        self.assertEqual(updated.data['imagen'], IMAGE_URL)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).data[0]['video'], VIDEO_URL)

    @patch('api.exercise_media.requests.post')
    def test_invalid_uploads_and_reference_rejected(self, post):
        self.client.force_authenticate(self.admin)
        for field, file in [('imagen_archivo', SimpleUploadedFile('not.png', b'<html>', content_type='image/png')),
                            ('video_archivo', SimpleUploadedFile('not.mp4', b'<html>', content_type='video/mp4')),
                            ('video_archivo', SimpleUploadedFile('large.mp4', b'x' * (5 * 1024 * 1024 + 1)))]:
            result = self.client.post(self.url, {**self.data, field: file}, format='multipart')
            self.assertEqual(result.status_code, 400, result.data)
        result = self.client.post(self.url, {**self.data, 'imagen': 'https://example.com/image.jpg'}, format='json')
        self.assertEqual(result.status_code, 400)
        post.assert_not_called()

    @patch('api.exercise_media.requests.delete')
    @patch('api.exercise_media.requests.post')
    def test_failed_second_file_rolls_back_first(self, post, delete):
        import requests
        self.client.force_authenticate(self.admin)
        post.side_effect = [response(IMAGE_URL), requests.ConnectionError()]
        result = self.client.post(self.url, {**self.data, 'imagen_archivo': image_file(), 'video_archivo': video_file()}, format='multipart')
        self.assertEqual(result.status_code, 400, result.data)
        self.assertFalse(Ejercicio.objects.filter(nombre=self.data['nombre']).exists())
        self.assertTrue(delete.call_args.args[0].endswith('/media123'))

    @override_settings(IMAGEKIT_PRIVATE_KEY='')
    @patch('api.exercise_media.requests.post')
    def test_disabled_keeps_legacy_files(self, post):
        self.client.force_authenticate(self.admin)
        self.assertFalse(self.client.get(self.url + 'media_config/').data['enabled'])
        result = self.client.post(self.url, {**self.data, 'imagen_archivo': image_file()}, format='multipart')
        self.assertEqual(result.status_code, 400)
        result = self.client.post(self.url, {**self.data, 'imagen': 'existing.gif'}, format='json')
        self.assertEqual(result.status_code, 201, result.data)
        post.assert_not_called()
