import os
import time
from django.core.exceptions import ValidationError
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request
from google.oauth2.id_token import verify_oauth2_token
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from .models import GoogleIdentity, VerifiedEmail
from .accounts import AuthThrottle, verified
from .emails import normalize


class LinkThrottle(UserRateThrottle):
    rate = '5/minute'
    scope = 'link'


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def google_login(request):
    return exchange(request, link=False)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([LinkThrottle])
def link_google(request):
    return exchange(request, link=True)


def exchange(request, link):
    audience = settings.GOOGLE_CLIENT_ID
    if not audience:
        return Response({'detail': 'Google no está configurado.'}, status=503)
    token = request.data.get('credential') if isinstance(request.data, dict) else None
    if not isinstance(token, str) or not token or len(token) > 8192:
        return Response(status=400)
    try:
        claims = verify_oauth2_token(token, Request(), audience=audience)
        sub = claims.get('sub')
        email = claims.get('email')
        if (claims.get('iss') not in ('accounts.google.com', 'https://accounts.google.com')
                or claims.get('aud') != audience or claims['exp'] <= time.time()
                or not isinstance(sub, str) or not sub.strip() or len(sub) > 255
                or claims.get('email_verified') is not True
                or not isinstance(email, str) or not email or len(email) > 254):
            return Response(status=401)
        email = normalize(email)
    except TransportError:
        return Response(status=503)
    except (ValidationError, ValueError, GoogleAuthError, KeyError, TypeError):
        return Response(status=401)

    pilot = os.environ.get("FITTRACK_PILOT_EMAIL")
    if pilot is not None and email != pilot.strip().lower():
        return Response(status=403)
    identity = GoogleIdentity.objects.select_related('user').filter(subject=sub).first()
    if link:
        user = request.user
        password = request.data.get('password')
        if (request.data.get('consent') is not True or not isinstance(password, str)
                or len(password) > 256 or email != user.email or not verified(user)
                or not user.check_password(password)):
            return Response(status=403)
        try:
            with transaction.atomic():
                GoogleIdentity.objects.create(user=user, subject=sub)
        except IntegrityError:
            return Response(status=409)
        return Response(status=204)
    if identity and identity.subject != sub:  # Case-insensitive MySQL collation
        return Response(status=409)
    if identity:
        user = identity.user
    else:
        if User.objects.filter(email__iexact=email).exists():
            return Response({'detail': 'Usa tu método de acceso original.'}, status=409)
        try:
            with transaction.atomic():
                user = User.objects.create_user(username=f'g_{uuid4().hex}', email=email)
                GoogleIdentity.objects.create(subject=sub, user=user)
                VerifiedEmail.objects.create(user=user, email=email)
        except IntegrityError:
            return Response(status=409)
    if not user.is_active:
        return Response(status=403)
    refresh = RefreshToken.for_user(user)
    return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})
