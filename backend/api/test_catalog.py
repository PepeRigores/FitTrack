from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase
from unittest.mock import patch
from .models import Ejercicio, Entrenamiento, RegistroEjercicio, Favorito
from .management.commands.import_gymplan import MANIFEST, plan, save_row
from django.utils import timezone
import json


class CatalogTests(TestCase):
    def test_import_preserves_ids_and_is_idempotent(self):
        old = Ejercicio.objects.create(nombre='Press banca barra',categoria='Pecho',tipo='Fuerza',unidad='reps',imagen='old.gif')
        user = User.objects.create_user(username='tester',email='tester@example.com')
        workout = Entrenamiento.objects.create(usuario=user, fecha=timezone.now())
        record = RegistroEjercicio.objects.create(entrenamiento=workout,ejercicio=old,cantidad=10)
        favorite = Favorito.objects.create(usuario=user,ejercicio=old)
        rows = json.loads(MANIFEST.read_text())['records']
        row = next(r for r in rows if r['key']=='gymplan:barbell-bench-press')
        changes = list(plan([row]))
        self.assertEqual(changes[0][1],'update')
        result = save_row(row,'update',changes[0][2],'https://ik.imagekit.io/test/fittrack/exercises/gymplan.mp4')
        self.assertEqual(result.pk,old.pk)
        self.assertEqual(result.imagen,'old.gif')
        self.assertEqual(result.musculo_principal,'Pectorales')
        self.assertEqual(result.nombre,'Press banca barra')
        self.assertEqual(record.ejercicio_id,result.pk)
        self.assertEqual(favorite.ejercicio_id,result.pk)
        self.assertEqual(list(plan([row]))[0][1],'skip')
        self.assertEqual(Ejercicio.objects.count(),1)


class CatalogApiTests(APITestCase):
    def test_catalog_metadata_json_and_multipart(self):
        self.client.force_authenticate(User.objects.create_superuser('owner',email='owner@example.com'))
        item = self.client.post('/api/ejercicios/',{'nombre':'Prueba','categoria':'Pecho','tipo':'Fuerza','musculo_principal':'Pectorales','equipamiento':['Barra','Banco'],'musculos_secundarios':['Tríceps'],'nivel':'Principiante'},format='json')
        self.assertEqual(item.status_code,201,item.data)
        self.assertEqual(item.data['equipamiento'],['Barra','Banco'])
        url = f"/api/ejercicios/{item.data['id']}/"
        update = self.client.patch(url,{'equipamiento':['Mancuernas','Banco'],'musculos_secundarios':''},format='multipart')
        self.assertEqual(update.status_code,200,update.data)
        self.assertEqual(update.data['equipamiento'],['Mancuernas','Banco'])
        self.assertEqual(update.data['musculos_secundarios'],[])
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(url).data['musculo_principal'],'Pectorales')


class LegacyClassificationTests(TestCase):
    def test_only_empty_metadata_is_filled(self):
        old = Ejercicio.objects.create(nombre='Prensa inclinada',categoria='Piernas',tipo='Fuerza',unidad='reps',imagen='old.gif',equipamiento=['Otro'])
        call_command('classify_legacy',apply=True)
        old.refresh_from_db()
        self.assertEqual(old.musculo_principal,'Cuádriceps')
        self.assertEqual(old.equipamiento,['Otro'])
        self.assertEqual(old.imagen,'old.gif')
        self.assertEqual(Ejercicio.objects.count(),1)
