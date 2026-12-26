from django.db import IntegrityError, transaction
from rest_framework.test import APITestCase

from .models import User, Ejercicio, Favorito


class FavoriteTests(APITestCase):
    def setUp(self):
        self.a, self.b = [User.objects.create_user(i, email=i+'@example.org') for i in 'ab']
        self.ex = Ejercicio.objects.create(nombre='Remo', categoria='Espalda', tipo='Fuerza')
        self.root = '/api/favoritos/'
        self.url = f'{self.root}{self.ex.pk}/'

    def test_private(self):
        for response in (self.client.get(self.root), self.client.put(self.url), self.client.delete(self.url)):
            self.assertEqual(response.status_code, 401)

    def test_sync(self):
        for user in [self.a, self.b]:
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(self.root).data, [])
            for _ in range(2):
                self.assertEqual(self.client.put(self.url, {'usuario': self.b.pk}).status_code, 204)
            self.assertEqual(self.client.get(self.root).data, [{'ejercicio_id': self.ex.pk}])
        for _ in range(2):
            self.assertEqual(self.client.delete(self.url).status_code, 204)
        self.assertEqual(self.client.get(self.root).data, [])
        self.client.force_authenticate(self.a)
        self.assertEqual(self.client.get(self.root).data, [{'ejercicio_id': self.ex.pk}])
        self.assertEqual(self.client.put(self.root+'9999/').status_code, 404)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Favorito.objects.create(usuario=self.a, ejercicio=self.ex)
