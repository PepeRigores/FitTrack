from django.contrib import admin
from django import forms
from django.contrib.auth.forms import AdminUserCreationForm
from .emails import normalize
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group, User

from .models import Ejercicio, Entrenamiento, RegistroEjercicio, SerieEjercicio

admin.site.register(Ejercicio)
admin.site.register(Entrenamiento)
class SerieEjercicioInline(admin.TabularInline):
    model = SerieEjercicio
    extra = 0
    fields = ('numero', 'cantidad', 'peso', 'descanso')
    readonly_fields = ('numero', 'cantidad', 'peso', 'descanso')
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(RegistroEjercicio)
class RegistroAdmin(admin.ModelAdmin):
    inlines = [SerieEjercicioInline]
    def get_readonly_fields(self, request, obj=None):
        return ('series', 'cantidad', 'peso', 'descanso') if obj and obj.series_detalle.exists() else ()



@admin.action(description='Autorizar como entrenador')
def grant_trainer(modeladmin, request, queryset):
    Group.objects.get(name='Entrenadores').user_set.add(*queryset.filter(is_superuser=False))


@admin.action(description='Revocar como entrenador')
def revoke_trainer(modeladmin, request, queryset):
    Group.objects.get(name='Entrenadores').user_set.remove(*queryset)


class AccountCreationForm(AdminUserCreationForm):
    email = forms.EmailField(max_length=254)

    def clean_email(self):
        email = normalize(self.cleaned_data['email'])
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('Correo ya registrado.')
        return email


class AccountAdmin(UserAdmin):
    add_form = AccountCreationForm

    def get_readonly_fields(self, request, obj=None):
        return ('email',) if obj else ()

    add_fieldsets = UserAdmin.add_fieldsets + ((None, {'fields': ('email',)}),)
    actions = [grant_trainer, revoke_trainer]


admin.site.unregister(User)
admin.site.register(User, AccountAdmin)
