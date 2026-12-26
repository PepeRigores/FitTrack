from rest_framework import serializers
from .models import Ejercicio, Entrenamiento, RegistroEjercicio

class EjercicioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ejercicio
        fields = '__all__'

class RegistroEjercicioSerializer(serializers.ModelSerializer):
    def get_fields(self):
        fields = super().get_fields()
        user = self.context['request'].user
        fields['entrenamiento'].queryset = Entrenamiento.objects.filter(usuario=user)
        return fields

    ejercicio_nombre = serializers.ReadOnlyField(source='ejercicio.nombre')
    ejercicio_imagen = serializers.ReadOnlyField(source='ejercicio.imagen')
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
