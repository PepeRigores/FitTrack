from rest_framework import serializers
from .models import Ejercicio, Entrenamiento, RegistroEjercicio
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

class RegistroEjercicioSerializer(serializers.ModelSerializer):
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

class EntrenamientoSerializer(serializers.ModelSerializer):
    registros = RegistroEjercicioSerializer(many=True, read_only=True)
    usuario = serializers.ReadOnlyField(source='usuario.username')

    class Meta:
        model = Entrenamiento
        fields = '__all__'
