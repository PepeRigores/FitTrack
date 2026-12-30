from django.db import models
from django.contrib.auth.models import User

class Ejercicio(models.Model):
    CATEGORIA_CHOICES = [
        ('Pecho', 'Pecho'),
        ('Espalda', 'Espalda'),
        ('Piernas', 'Piernas'),
        ('Hombros', 'Hombros'),
        ('Brazos', 'Brazos'),
        ('Cardio', 'Cardio'),
        ('Core', 'Core'),
        ('Otro', 'Otro'),
    ]
    
    TIPO_CHOICES = [
        ('Fuerza', 'Fuerza'),
        ('Cardio', 'Cardio'),
        ('Calistenia', 'Calistenia'),
        ('Yoga', 'Yoga'),
        ('Flexibilidad', 'Flexibilidad'),
    ]

    UNIDAD_CHOICES = [
        ('reps', 'Repeticiones'),
        ('minutos', 'Minutos'),
        ('km', 'Kilómetros'),
    ]

    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=50, choices=CATEGORIA_CHOICES)
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    unidad = models.CharField(max_length=20, choices=UNIDAD_CHOICES, default='reps')
    imagen = models.CharField(max_length=255, blank=True, null=True, help_text="Nombre del archivo en /exercises/")
    video = models.CharField(max_length=255, blank=True, null=True, help_text="Nombre del archivo en /exercises/")
    musculo_principal = models.CharField(max_length=60, blank=True, default='')
    musculos_secundarios = models.JSONField(default=list, blank=True)
    equipamiento = models.JSONField(default=list, blank=True)
    nivel = models.CharField(max_length=20, choices=[('Principiante', 'Principiante'), ('Intermedio', 'Intermedio'), ('Avanzado', 'Avanzado')], blank=True, default='')
    tipo_movimiento = models.CharField(max_length=25, choices=[('Compuesto', 'Compuesto'), ('Aislamiento', 'Aislamiento'), ('Movilidad', 'Movilidad'), ('Recuperación', 'Recuperación')], blank=True, default='')
    consejos = models.TextField(blank=True, default='')
    catalog_key = models.CharField(max_length=120, blank=True, null=True, unique=True, editable=False)


    def __str__(self):
        return self.nombre

class Entrenamiento(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='entrenamientos')
    fecha = models.DateTimeField()
    lugar = models.CharField(max_length=100, default='Gimnasio')
    notas = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.usuario.username} - {self.fecha.strftime('%Y-%m-%d')}"

class RegistroEjercicio(models.Model):
    entrenamiento = models.ForeignKey(Entrenamiento, on_delete=models.CASCADE, related_name='registros')
    ejercicio = models.ForeignKey(Ejercicio, on_delete=models.PROTECT)
    series = models.PositiveIntegerField(default=1)
    cantidad = models.FloatField(help_text="Repeticiones, minutos o km")
    peso = models.FloatField(help_text="kg", default=0)
    descanso = models.PositiveIntegerField(help_text="segundos", blank=True, null=True)

    def __str__(self):
        return f"{self.ejercicio.nombre} - {self.series}x{self.cantidad} ({self.ejercicio.unidad})"



class SerieEjercicio(models.Model):
    """Una serie individual de un ejercicio registrado."""
    registro = models.ForeignKey(RegistroEjercicio, on_delete=models.CASCADE, related_name='series_detalle')
    numero = models.PositiveIntegerField()
    cantidad = models.FloatField(help_text='Repeticiones, minutos o km')
    peso = models.FloatField(default=0, help_text='kg')
    descanso = models.PositiveIntegerField(blank=True, null=True, help_text='segundos')

    class Meta:
        ordering = ['numero']
        constraints = [
            models.UniqueConstraint(fields=['registro', 'numero'], name='serie_numero_por_registro'),
            models.CheckConstraint(condition=models.Q(numero__gte=1), name='serie_numero_positivo'),
            models.CheckConstraint(condition=models.Q(cantidad__gt=0), name='serie_cantidad_positiva'),
            models.CheckConstraint(condition=models.Q(peso__gte=0), name='serie_peso_no_negativo'),
        ]

    def __str__(self):
        return f'{self.registro} · serie {self.numero}'


class GoogleIdentity(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    subject = models.CharField(max_length=255, unique=True)


class VerifiedEmail(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    email = models.EmailField(max_length=254, unique=True)


class EmailAction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    purpose = models.CharField(max_length=10)
    digest = models.CharField(max_length=64, unique=True)
    expires = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'purpose'], name='one_email_action')
        ]


class Favorito(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE)
    ejercicio = models.ForeignKey(Ejercicio, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'ejercicio'], name='favorito_por_usuario')
        ]
