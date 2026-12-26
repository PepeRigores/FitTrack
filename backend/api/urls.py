from .contact import Contact
from .favorites import Favorites, Favorite
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView
from .accounts import Confirm, Login, MailRequest
from .google_login import google_login, link_google
from .views import (
    me, EjercicioViewSet,
    EntrenamientoViewSet, RegistroEjercicioViewSet,
    estadisticas
)

router = DefaultRouter()

router.register(r'ejercicios', EjercicioViewSet)
router.register(r'entrenamientos', EntrenamientoViewSet, basename='entrenamiento')
router.register(r'registros', RegistroEjercicioViewSet, basename='registro')

urlpatterns = [
    path("contacto/", Contact.as_view()),
    path("favoritos/", Favorites.as_view()),
    path("favoritos/<int:pk>/", Favorite.as_view()),
    path('', include(router.urls)),
    path('auth/register/', MailRequest.as_view(purpose='register'), name='register'),
    path('auth/verify/', Confirm.as_view()),
    path('auth/verify/resend/', MailRequest.as_view()),
    path('auth/reset/', MailRequest.as_view(purpose='reset')),
    path('auth/reset/confirm/', Confirm.as_view(purpose='reset')),
    path('auth/google/link/', link_google),
    path('auth/me/', me),
    path('auth/google/', google_login),
    path('auth/login/', Login.as_view(), name='token_obtain_pair'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('estadisticas/', estadisticas, name='estadisticas'),
]
