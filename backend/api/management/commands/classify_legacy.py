"""Completa metadatos de los ejercicios originales que no tienen equivalente inequívoco."""
from django.core.management.base import BaseCommand
from django.db import transaction
from api.models import Ejercicio
from .import_gymplan import normal

# No se deduce una máquina concreta ni un nivel a partir de un nombre ambiguo.
LEGACY = {
    'Extensión tríceps mancuerna': ('Tríceps', [], ['Mancuernas'], '', 'Aislamiento'),
    'Caminar': ('Cuerpo completo', [], ['Peso corporal'], 'Principiante', ''),
    'Plancha': ('Abdominales', ['Oblicuos', 'Deltoides'], ['Peso corporal'], '', ''),
    'Zancada mancuerna': ('Cuádriceps', ['Glúteos','Isquiotibiales'], ['Mancuernas'], '', 'Compuesto'),
    'Curl femoral': ('Isquiotibiales', [], ['Máquina'], '', 'Aislamiento'),
    'Prensa horizontal': ('Cuádriceps', ['Glúteos','Isquiotibiales'], ['Máquina'], '', 'Compuesto'),
    'Sentadilla con peso': ('Cuádriceps', ['Glúteos','Isquiotibiales'], [], '', 'Compuesto'),
    'Press militar mancuernas': ('Deltoides', ['Tríceps'], ['Mancuernas'], '', 'Compuesto'),
    'Prensa inclinada': ('Cuádriceps', ['Glúteos','Isquiotibiales'], ['Máquina'], '', 'Compuesto'),
    'Extensión piernas máquina': ('Cuádriceps', [], ['Máquina'], '', 'Aislamiento'),
}
FIELDS = ('musculo_principal','musculos_secundarios','equipamiento','nivel','tipo_movimiento')


class Command(BaseCommand):
    help = 'Rellena exclusivamente metadatos conocidos y vacíos de los ejercicios originales.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **opts):
        lookup = {normal(name): values for name,values in LEGACY.items()}
        count = 0
        with transaction.atomic():
            for ex in Ejercicio.objects.filter(catalog_key__isnull=True).order_by('pk'):
                values = lookup.get(normal(ex.nombre))
                if not values:
                    self.stdout.write(f'Sin clasificar: #{ex.pk} {ex.nombre}')
                    continue
                updates = {field:value for field,value in zip(FIELDS,values) if value and not getattr(ex,field)}
                if normal(ex.nombre) == normal('Sentadilla con peso') and ex.categoria == 'Pecho':
                    updates['categoria'] = 'Piernas'
                if not updates:
                    continue
                self.stdout.write(f'Completar #{ex.pk} {ex.nombre}: {", ".join(updates)}')
                if opts['apply']:
                    Ejercicio.objects.filter(pk=ex.pk,catalog_key__isnull=True).update(**updates)
                count += 1
        self.stdout.write(f'{"ACTUALIZADOS" if opts["apply"] else "PLAN"}: {count}')
