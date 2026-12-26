import os
import logging
import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import Throttled
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .emails import normalize
from .models import EmailAction, VerifiedEmail


class AuthThrottle(AnonRateThrottle):
    rate = '30/minute'
    scope = 'accounts'


class Address(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return normalize(value)


class Credentials(Address):
    password = serializers.CharField(trim_whitespace=False, max_length=256)


class Confirmation(serializers.Serializer):
    token = serializers.CharField(max_length=128)
    password = serializers.CharField(trim_whitespace=False, max_length=256)


def validate_new(password, user):
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise serializers.ValidationError({'password': exc.messages})


def verified(user):
    return VerifiedEmail.objects.filter(user=user, email=user.email).exists()


def fingerprint(text):
    return sha256(text.encode()).hexdigest()


def digest(user, purpose, token):
    return fingerprint(f'{purpose}:{user.pk}:{user.password}:{user.email}:{token}')


def issue(user, purpose):
    token = secrets.token_urlsafe(32)
    verify = purpose == 'verify'
    seconds = settings.VERIFY_SECONDS if verify else settings.RESET_SECONDS
    EmailAction.objects.update_or_create(user=user, purpose=purpose, defaults={
        'digest': digest(user, purpose, token),
        'expires': timezone.now() + timedelta(seconds=seconds),
    })
    title = 'Verifica tu correo' if verify else 'Restablece tu contraseña'
    url = f'{settings.FRONTEND_URL}/{purpose}#{user.pk}.{token}'
    body = f'{title} en {seconds // 60} minutos. Si no lo pediste, ignora este mensaje.\n{url}'
    if settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend':
        # Keep SMTP latency out of public account discovery requests.
        if mail_slots.acquire(blocking=False):
            try:
                job = mail_pool.submit(deliver, title, body, user.email)
            except RuntimeError:
                mail_slots.release()
                logger.error('Envío de correo no disponible')
            else:
                job.add_done_callback(lambda _: mail_slots.release())
        else:
            logger.error('Cola de correo llena')
    else:
        deliver(title, body, user.email)


logger = logging.getLogger(__name__)
mail_pool = ThreadPoolExecutor(max_workers=2)
mail_slots = BoundedSemaphore(32)


def deliver(title, body, recipient):
    try:
        send_mail(f'Fitness Tracker · {title}', body, None, [recipient])
    except Exception:
        logger.error('No se pudo entregar el correo de autenticación')


def limit(key, count, seconds):
    key = 'auth:' + fingerprint(key)
    if cache.add(key, 1, seconds):
        return
    try:
        attempts = cache.incr(key)
    except ValueError:  # The window expired between add and incr.
        cache.add(key, 1, seconds)
        return
    if attempts > count:
        raise Throttled(wait=seconds)


class Public(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthThrottle]


class MailRequest(Public):
    purpose = 'verify'

    def post(self, request):
        register = self.purpose == 'register'
        form = (Credentials if register else Address)(data=request.data)
        form.is_valid(raise_exception=True)
        email = form.validated_data['email']
        limit('mail:' + email, 5, 900)
        accepted = Response({'detail': 'Si procede, recibirás un correo.'}, status=202)
        pilot = os.environ.get("FITTRACK_PILOT_EMAIL")
        if pilot is not None and email != pilot.strip().lower():
            return accepted
        if register:
            user = User(username='u_' + uuid4().hex, email=email)
            password = form.validated_data['password']
            validate_new(password, user)
            user.set_password(password)
            try:
                with transaction.atomic():
                    user.save(force_insert=True)
            except IntegrityError:
                return accepted
            issue(user, 'verify')
        else:
            user = User.objects.filter(email=email, is_active=True).first()
            if user and user.email == email and user.has_usable_password():
                if verified(user) == (self.purpose == 'reset'):
                    issue(user, self.purpose)
        return accepted


class Login(Public):
    def post(self, request):
        form = Credentials(data=request.data)
        form.is_valid(raise_exception=True)
        email = form.validated_data['email']
        limit('login:' + email, 12, 300)
        user = User.objects.filter(email=email).first()
        password = form.validated_data['password']
        if not user or not user.has_usable_password():
            User().set_password(password)
            return Response(status=401)
        if not user.check_password(password) or not user.is_active or user.email != email:
            return Response(status=401)
        if not verified(user):
            return Response({'code': 'verification_required'}, status=403)
        refresh = RefreshToken.for_user(user)
        return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})


class Confirm(Public):
    purpose = 'verify'

    @transaction.atomic
    def post(self, request):
        form = Confirmation(data=request.data)
        form.is_valid(raise_exception=True)
        pk, _, token = form.validated_data['token'].partition('.')
        invalid = Response({'code': 'invalid_or_expired'}, status=400)
        if not pk.isascii() or not pk.isdecimal() or len(pk) > 10 or not token:
            return invalid
        user = User.objects.select_for_update().filter(pk=int(pk), is_active=True).first()
        if not user:
            return invalid
        actions = EmailAction.objects.filter(
            user=user, purpose=self.purpose, expires__gt=timezone.now(),
            digest=digest(user, self.purpose, token))
        if not actions.exists():
            return invalid
        password = form.validated_data['password']
        if self.purpose == 'reset':
            if not verified(user):
                return invalid
            validate_new(password, user)
            user.set_password(password)
            user.save(update_fields=['password'])
        else:
            if not user.check_password(password):
                return invalid
            VerifiedEmail.objects.update_or_create(user=user, defaults={'email': user.email})
        EmailAction.objects.filter(user=user).delete()
        return Response(status=204)


class RefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        try:
            data = super().validate(attrs)
        except User.DoesNotExist:
            raise AuthenticationFailed()
        # Check account status and password revocation before returning a new JWT.
        JWTAuthentication().get_user(self.token_class(attrs['refresh']))
        return data
