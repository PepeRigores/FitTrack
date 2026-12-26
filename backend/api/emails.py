from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models.signals import pre_save
from django.dispatch import receiver


def normalize(value):
    email = value.strip().lower()
    validate_email(email)
    if len(email) > 254:
        raise ValidationError('Correo demasiado largo.')
    return email


@receiver(pre_save, sender=User)
def normalize_user(sender, instance, raw, update_fields, **kwargs):
    if not raw and (update_fields is None or 'email' in update_fields):
        instance.email = normalize(instance.email)
