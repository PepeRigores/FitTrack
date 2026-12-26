"""Anonymous suggestions, delivered only to the configured project inbox."""
import logging
import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from .mail_budget import BudgetExceeded
from django.core.validators import validate_email
from django.utils.crypto import salted_hmac
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny

from .accounts import limit


class Suggestion(serializers.Serializer):
    name = serializers.CharField(max_length=80, allow_blank=True, required=False, default='')
    email = serializers.EmailField(max_length=254, allow_blank=True, required=False, default='')
    message = serializers.CharField(min_length=5, max_length=1200)
    website = serializers.CharField(max_length=0, allow_blank=True, required=False)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or data.keys() - self.fields.keys():
            raise serializers.ValidationError({'detail': 'Campos no permitidos.'})
        for key, value in data.items():
            if not isinstance(value, str) or any(
                ord(c) < 32 and not (key == 'message' and c in '\r\n\t') for c in value
            ):
                raise serializers.ValidationError({'detail': 'Contenido no válido.'})
        return super().to_internal_value(data)


class Contact(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request):
        if request.headers.get('Origin', settings.FRONTEND_URL) != settings.FRONTEND_URL:
            return Response(status=403)
        ip = request.META.get('REMOTE_ADDR') or 'unknown'
        limit('contact:' + salted_hmac('contact', ip).hexdigest(), 4, 600)
        if int(request.META.get('CONTENT_LENGTH') or 0) > 8192:
            return Response(status=413)
        form = Suggestion(data=request.data)
        form.is_valid(raise_exception=True)
        fields = form.validated_data
        recipient = os.environ.get('CONTACT_RECIPIENT', '').strip()
        try:
            validate_email(recipient)
        except ValidationError:
            return Response(status=503)
        simulated = settings.EMAIL_BACKEND == 'django.core.mail.backends.locmem.EmailBackend'
        if simulated:
            if not settings.DEBUG:
                return Response(status=503)
        elif (settings.EMAIL_BACKEND != 'api.resend_backend.ResendBackend'
              or settings.DEFAULT_FROM_EMAIL.rpartition('@')[2].lower() != 'fitnessmail.joseconesa.com'):
            return Response(status=503)
        body = (f"Nombre: {fields['name']}\nCorreo sin verificar: {fields['email']}\n\n"
                f"Mensaje:\n{fields['message']}")
        try:
            message = EmailMessage('Fitness Tracker · Sugerencia del catálogo', body,
                                   settings.DEFAULT_FROM_EMAIL, [recipient])
            message.catalog_suggestion = True
            sent = message.send()
        except BudgetExceeded:
            return Response(status=429)
        except Exception:
            logging.getLogger(__name__).error('Fallo de envío del formulario de contacto')
            return Response(status=503)
        if sent != 1:
            return Response(status=503)
        return Response({'simulated': simulated}, status=202)
