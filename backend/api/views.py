from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes, action
from django.db.models.deletion import ProtectedError
from .models import GoogleIdentity
from .exercise_media import media_enabled, IMAGE_LIMIT, VIDEO_LIMIT
from .models import Ejercicio, Entrenamiento, RegistroEjercicio
from .serializers import (
    EjercicioSerializer,
    EntrenamientoSerializer, RegistroEjercicioSerializer
)

def role(user):
    if user.is_superuser:
        return 'admin'
    if (user.groups.filter(name='Entrenadores').exists()
            and user.has_perms(['api.add_ejercicio', 'api.change_ejercicio'])):
        return 'entrenador'
    return 'usuario'


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def me(request):
    user = request.user
    return Response({
        'id': user.pk, 'username': user.username, 'email': user.email, 'role': role(user),
        'google_linked': GoogleIdentity.objects.filter(user=user).exists(),
    })


class CatalogPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        if not request.user.is_authenticated:
            return False
        if request.method == 'DELETE':
            return request.user.is_superuser
        return role(request.user) in ('admin', 'entrenador')


class EjercicioViewSet(viewsets.ModelViewSet):
    queryset = Ejercicio.objects.all()
    serializer_class = EjercicioSerializer
    permission_classes = [CatalogPermission]

    @action(detail=False, methods=['get'])
    def media_config(self, request):
        return Response({'enabled': media_enabled(), 'image_limit': IMAGE_LIMIT, 'video_limit': VIDEO_LIMIT})

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response({'detail': 'Este ejercicio tiene registros.'}, status=409)


class EntrenamientoViewSet(viewsets.ModelViewSet):
    serializer_class = EntrenamientoSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Entrenamiento.objects.filter(usuario=self.request.user).prefetch_related('registros__ejercicio', 'registros__series_detalle').order_by('-fecha')

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)

class RegistroEjercicioViewSet(viewsets.ModelViewSet):
    serializer_class = RegistroEjercicioSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return RegistroEjercicio.objects.filter(entrenamiento__usuario=self.request.user).select_related('ejercicio').prefetch_related('series_detalle')

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def estadisticas(request):
    user = request.user
    
    # Basic Stats
    total_entrenamientos = Entrenamiento.objects.filter(usuario=user).count()
    total_ejercicios_registrados = RegistroEjercicio.objects.filter(entrenamiento__usuario=user).count()
    
    # Workouts per week (last 4 weeks)
    from django.utils import timezone
    from datetime import timedelta
    from django.db.models import Count
    
    today = timezone.now().date()
    four_weeks_ago = today - timedelta(weeks=4)
    
    entrenamientos_ultimos_mes = Entrenamiento.objects.filter(
        usuario=user, 
        fecha__date__gte=four_weeks_ago
    ).values('fecha__date').annotate(count=Count('id')).order_by('fecha__date')
    
    # Format for chart (simplification: just list of dates and counts)
    # Ideally we would fill in missing dates or group by week
    
    # Most frequent exercises
    ejercicios_frecuentes = RegistroEjercicio.objects.filter(
        entrenamiento__usuario=user
    ).values('ejercicio__nombre').annotate(
        count=Count('ejercicio')
    ).order_by('-count')[:5]
    
    return Response({
        'total_entrenamientos': total_entrenamientos,
        'total_ejercicios_registrados': total_ejercicios_registrados,
        'entrenamientos_chart': list(entrenamientos_ultimos_mes),
        'ejercicios_frecuentes': list(ejercicios_frecuentes),
    })
