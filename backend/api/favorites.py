from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Ejercicio, Favorito


class Favorites(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = Favorito.objects.filter(usuario=request.user).order_by('ejercicio_id')
        return Response(list(rows.values('ejercicio_id')))


class Favorite(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        exercise = get_object_or_404(Ejercicio, pk=pk)
        Favorito.objects.get_or_create(usuario=request.user, ejercicio=exercise)
        return Response(status=204)

    def delete(self, request, pk):
        Favorito.objects.filter(usuario=request.user, ejercicio_id=pk).delete()
        return Response(status=204)
