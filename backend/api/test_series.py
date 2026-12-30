from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.test import APITestCase
from api.models import Ejercicio, Entrenamiento, RegistroEjercicio, SerieEjercicio


class SeriesTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='atleta',email='atleta@example.com')
        self.other = User.objects.create_user(username='otro',email='otro@example.com')
        self.workout = Entrenamiento.objects.create(usuario=self.user,fecha=timezone.now())
        self.exercise = Ejercicio.objects.create(nombre='Press',categoria='Pecho',tipo='Fuerza',unidad='reps')
        self.client.force_authenticate(self.user)
        self.url = '/api/registros/'
        self.rows = [{'cantidad':12,'peso':60,'descanso':60},{'cantidad':10,'peso':65,'descanso':90},{'cantidad':8,'peso':70,'descanso':120}]

    def create(self, rows=None):
        return self.client.post(self.url,{'entrenamiento':self.workout.pk,'ejercicio':self.exercise.pk,'detalle_series':self.rows if rows is None else rows},format='json')

    def test_create_and_edit_individual_sets(self):
        response = self.create()
        self.assertEqual(response.status_code,201,response.data)
        self.assertEqual(response.data['series'],3)
        self.assertEqual([x['peso'] for x in response.data['detalle_series']],[60,65,70])
        self.assertEqual(SerieEjercicio.objects.count(),3)
        path = self.url + f"{response.data['id']}/"
        update = self.client.patch(path,{'detalle_series':self.rows[:2]},format='json')
        self.assertEqual(update.status_code,200,update.data)
        self.assertEqual(update.data['series'],2)
        self.assertEqual([x['numero'] for x in update.data['detalle_series']],[1,2])
        self.assertEqual(SerieEjercicio.objects.count(),2)
        self.assertEqual(self.client.patch(path,{'detalle_series':[{'peso':10}]},format='json').status_code,400)
        nested = self.client.get(f'/api/entrenamientos/{self.workout.pk}/')
        self.assertEqual(nested.data['registros'][0]['detalle_series'],update.data['detalle_series'])
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.patch(path,{'detalle_series':self.rows},format='json').status_code,404)

    def test_legacy_record_and_old_client_update(self):
        old = RegistroEjercicio.objects.create(entrenamiento=self.workout,ejercicio=self.exercise,series=3,cantidad=10,peso=50,descanso=60)
        response = self.client.get(self.url+f'{old.pk}/')
        self.assertEqual([x['peso'] for x in response.data['detalle_series']],[50,50,50])
        self.assertEqual(self.client.patch(self.url+f'{old.pk}/',{'peso':55},format='json').status_code,200)
        created = self.create()
        response = self.client.patch(self.url+f"{created.data['id']}/",{'peso':80},format='json')
        self.assertEqual(response.status_code,400,response.data)
        self.assertEqual(SerieEjercicio.objects.filter(registro_id=created.data['id']).count(),3)
        self.assertEqual(SerieEjercicio.objects.get(registro_id=created.data['id'],numero=3).peso,70)

    def test_validation(self):
        for rows in ([], self.rows*34, [{'cantidad':10,'peso':-1}], [{'cantidad':0,'peso':5}], [{'cantidad':2.5,'peso':5}], [{'cantidad':8,'peso':5,'descanso':-1}], [{'cantidad':'NaN','peso':5}]):
            response = self.create(rows)
            self.assertEqual(response.status_code,400,response.data)
        self.assertEqual(RegistroEjercicio.objects.count(),0)
        self.assertEqual(SerieEjercicio.objects.count(),0)
