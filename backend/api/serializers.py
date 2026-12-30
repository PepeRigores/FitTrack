import math
from django.db import transaction
from rest_framework import serializers
from .models import Ejercicio, Entrenamiento, RegistroEjercicio, SerieEjercicio
from .exercise_media import validate_image, validate_video, validate_reference, save_media, discard_media

class CatalogListField(serializers.ListField):
    def get_value(self, dictionary):
        # HTML multipart no puede representar una lista vacía con campos indexados.
        if hasattr(dictionary, 'getlist') and dictionary.getlist(self.field_name) == ['']:
            return []
        return super().get_value(dictionary)


class EjercicioSerializer(serializers.ModelSerializer):
    imagen_archivo = serializers.FileField(write_only=True, required=False, validators=[])
    video_archivo = serializers.FileField(write_only=True, required=False, validators=[])
    musculos_secundarios = CatalogListField(child=serializers.CharField(max_length=60), required=False, max_length=28)
    equipamiento = CatalogListField(child=serializers.CharField(max_length=60), required=False, max_length=20)
    consejos = serializers.CharField(required=False, allow_blank=True, max_length=3500)


    class Meta:
        model = Ejercicio
        fields = '__all__'

    def validate_imagen(self, value):
        return validate_reference(value, getattr(self.instance, 'imagen', None))

    def validate_video(self, value):
        return validate_reference(value, getattr(self.instance, 'video', None))

    def validate_imagen_archivo(self, upload):
        return validate_image(upload)

    def validate_video_archivo(self, upload):
        return validate_video(upload)

    def _save_with_media(self, validated_data, save):
        files = {}
        for field in ('imagen', 'video'):
            upload = validated_data.pop(f'{field}_archivo', None)
            if upload is not None:
                files[field] = upload
        saved, file_ids = save_media(files)
        try:
            return save({**validated_data, **saved})
        except Exception:
            discard_media(file_ids)
            raise

    def create(self, validated_data):
        return self._save_with_media(validated_data, super().create)

    def update(self, instance, validated_data):
        return self._save_with_media(validated_data, lambda data: super(EjercicioSerializer, self).update(instance, data))

MAX_SERIES = 100


class FiniteFloatField(serializers.FloatField):
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if not math.isfinite(value):
            raise serializers.ValidationError('Introduce un número finito.')
        return value


class SerieEjercicioSerializer(serializers.ModelSerializer):
    numero = serializers.IntegerField(read_only=True)
    cantidad = FiniteFloatField(min_value=0.001, max_value=100000)
    peso = FiniteFloatField(min_value=0, max_value=10000)
    descanso = serializers.IntegerField(min_value=0, max_value=86400, required=False, allow_null=True)

    class Meta:
        model = SerieEjercicio
        fields = ['numero', 'cantidad', 'peso', 'descanso']


class RegistroEjercicioSerializer(serializers.ModelSerializer):
    series = serializers.IntegerField(min_value=1, max_value=MAX_SERIES, required=False)
    cantidad = FiniteFloatField(min_value=0.001, max_value=100000, required=False)
    peso = FiniteFloatField(min_value=0, max_value=10000, required=False)
    descanso = serializers.IntegerField(min_value=0, max_value=86400, required=False, allow_null=True)
    detalle_series = SerieEjercicioSerializer(source='series_detalle', many=True, required=False, allow_empty=False, max_length=MAX_SERIES)

    def get_fields(self):
        fields = super().get_fields()
        user = self.context['request'].user
        fields['entrenamiento'].queryset = Entrenamiento.objects.filter(usuario=user)
        return fields

    ejercicio_nombre = serializers.ReadOnlyField(source='ejercicio.nombre')
    ejercicio_imagen = serializers.ReadOnlyField(source='ejercicio.imagen')
    ejercicio_video = serializers.ReadOnlyField(source='ejercicio.video')
    ejercicio_unidad = serializers.ReadOnlyField(source='ejercicio.unidad')

    class Meta:
        model = RegistroEjercicio
        fields = '__all__'

    def validate(self, attrs):
        detail = attrs.get('series_detalle')
        exercise = attrs.get('ejercicio', getattr(self.instance, 'ejercicio', None))
        if detail is not None:
            if any('cantidad' not in row or 'peso' not in row for row in detail):
                raise serializers.ValidationError({'detalle_series': 'Cada serie necesita cantidad y peso.'})
            if exercise and exercise.unidad == 'reps' and any(not row['cantidad'].is_integer() for row in detail):
                raise serializers.ValidationError({'detalle_series': 'Las repeticiones deben ser números enteros.'})
            return attrs
        if self.instance is None and 'cantidad' not in attrs:
            raise serializers.ValidationError({'cantidad': 'Indica la cantidad o las series individuales.'})
        if self.instance:
            old = list(self.instance.series_detalle.all())
            varies = len({(row.cantidad, row.peso, row.descanso) for row in old}) > 1
            if varies and any(key in attrs and attrs[key] != getattr(self.instance, key)
                              for key in ('series','cantidad','peso','descanso')):
                raise serializers.ValidationError({'detalle_series': 'Este ejercicio tiene series distintas. Edítalo desde la versión que admite series individuales.'})
        return attrs

    @staticmethod
    def _summary(attrs, detail):
        first = detail[0]
        attrs.update(series=len(detail), cantidad=first['cantidad'], peso=first['peso'], descanso=first.get('descanso'))

    @staticmethod
    def _replace(registro, detail):
        registro.series_detalle.all().delete()
        SerieEjercicio.objects.bulk_create([
            SerieEjercicio(registro=registro, numero=index, cantidad=row['cantidad'],
                           peso=row['peso'], descanso=row.get('descanso'))
            for index, row in enumerate(detail, 1)
        ])
        if hasattr(registro, '_prefetched_objects_cache'):
            registro._prefetched_objects_cache.pop('series_detalle', None)

    @transaction.atomic
    def create(self, validated_data):
        detail = validated_data.pop('series_detalle', None)
        if detail is not None:
            self._summary(validated_data, detail)
        registro = super().create(validated_data)
        if detail is not None:
            self._replace(registro, detail)
        return registro

    @transaction.atomic
    def update(self, instance, validated_data):
        detail = validated_data.pop('series_detalle', None)
        changed = any(key in validated_data and validated_data[key] != getattr(instance,key)
                      for key in ('series','cantidad','peso','descanso'))
        if detail is not None:
            self._summary(validated_data,detail)
        registro = super().update(instance,validated_data)
        if detail is not None:
            self._replace(registro,detail)
        elif changed:
            # Un cliente antiguo puede seguir editando un registro uniforme;
            # validate impide aplanar un registro con series distintas.
            registro.series_detalle.all().delete()
            if hasattr(registro,'_prefetched_objects_cache'):
                registro._prefetched_objects_cache.pop('series_detalle',None)
        return registro

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not data['detalle_series']:
            # Los registros históricos se interpretan con sus mismos valores.
            data['detalle_series'] = [
                {'numero': index, 'cantidad': instance.cantidad, 'peso': instance.peso, 'descanso': instance.descanso}
                for index in range(1, min(instance.series, MAX_SERIES) + 1)
            ]
        return data


class EntrenamientoSerializer(serializers.ModelSerializer):
    registros = RegistroEjercicioSerializer(many=True, read_only=True)
    usuario = serializers.ReadOnlyField(source='usuario.username')

    class Meta:
        model = Entrenamiento
        fields = '__all__'
