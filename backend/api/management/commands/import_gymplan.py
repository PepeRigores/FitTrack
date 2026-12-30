"""Importa la edición CC0 fijada del catálogo GymPlan, sin repetir ni borrar IDs."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import requests
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from api.exercise_media import media_enabled, media_endpoint, validate_video, UPLOAD_URL, VIDEO_LIMIT
from api.models import Ejercicio

MANIFEST = Path(__file__).resolve().parents[2] / 'catalog' / 'gymplan-v2.2.0.json'
BASE = 'https://raw.githubusercontent.com/namnq/workout-free-videos/v2.2.0/'


def normal(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if c.isalnum())


def plan(records):
    existing = list(Ejercicio.objects.order_by('pk'))
    keys = {e.catalog_key for e in existing if e.catalog_key}
    used = set()
    for row in records:
        if row['key'] in keys:
            yield row, 'skip', None
            continue
        names = {normal(value) for value in [row['fields']['nombre'], *row['aliases']]}
        matches = [e for e in existing if not e.catalog_key and normal(e.nombre) in names]
        if len(matches) > 1 or any(e.pk in used for e in matches):
            raise CommandError('Coincidencia ambigua: ' + row['key'])
        if matches:
            used.add(matches[0].pk)
            yield row, 'update', matches[0]
        else:
            yield row, 'create', None


def load_video(row, local_dir):
    rel = row['video_path']
    if not re.fullmatch(r'media/video/[a-z0-9-]+\.mp4', rel) or not 0 < row['bytes'] <= VIDEO_LIMIT:
        raise CommandError('Ruta o tamaño inesperado')
    if local_dir:
        raw = (Path(local_dir) / rel).read_bytes()
    else:
        with requests.get(BASE + rel, timeout=(10, 35), stream=True) as response:
            response.raise_for_status()
            raw = b''
            for chunk in response.iter_content(chunk_size=65536):
                raw += chunk
                if len(raw) > row['bytes']:
                    raise CommandError('Archivo mayor que el manifiesto')
    if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise CommandError('Checksum incorrecto: ' + row['key'])
    # Verifica estructura MP4 con la misma función que usa el formulario.
    return validate_video(SimpleUploadedFile(Path(rel).name, raw, content_type='video/mp4'))


def upload(row, file):
    # Nombre determinista, sin sobrescribir. Si un proceso se corta después de subir
    # y antes del commit SQL, se puede reanudar verificando el vídeo ya almacenado.
    slug = row['key'].removeprefix('gymplan:')
    if not re.fullmatch(r'[a-z0-9-]+', slug):
        raise CommandError('Identificador inválido')
    filename = f'gymplan-{slug}-{row["sha256"][:12]}.mp4'
    expected = media_endpoint() + '/fittrack/exercises/' + filename
    auth = (settings.IMAGEKIT_PRIVATE_KEY, '')
    file.seek(0)
    result = requests.post(UPLOAD_URL, auth=auth, files={'file': (filename, file, 'video/mp4')},
                           data={'fileName': filename, 'folder': '/fittrack/exercises', 'useUniqueFileName': 'false',
                                 'overwriteFile': 'false'}, timeout=(10,45))
    if result.ok:
        if result.json().get('url') != expected:
            raise CommandError('ImageKit devolvió una URL inesperada')
    elif result.status_code in (400,409):
        # Solo reutilizamos exactamente el archivo CC0 esperado; nunca sobreescribimos.
        existing = requests.get(expected, timeout=(10,30))
        if not existing.ok or hashlib.sha256(existing.content).hexdigest() != row['sha256']:
            raise CommandError(f'ImageKit rechazó la subida ({result.status_code})')
    else:
        raise CommandError(f'ImageKit rechazó la subida ({result.status_code})')
    return expected


def save_row(row, mode, old, video):
    fields = dict(row['fields'])
    fields['video'] = video
    fields['catalog_key'] = row['key']
    with transaction.atomic():
        if mode == 'update':
            ex = Ejercicio.objects.select_for_update().get(pk=old.pk)
            if ex.catalog_key:
                raise CommandError('Ejercicio cambiado durante la importación')
            # Se conserva el nombre con que los usuarios conocen sus entrenamientos,
            # su ID y su imagen como respaldo. Se mejoran clasificación y vídeo.
            fields.pop('nombre')
            fields.pop('unidad')
            for name, value in fields.items():
                setattr(ex, name, value)
            ex.save(update_fields=list(fields))
            return ex
        return Ejercicio.objects.create(**fields)


class Command(BaseCommand):
    help = 'Importación reanudable de GymPlan CC0 v2.2.0. Sin --apply solo muestra el plan.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--local-dir', default=None)
        parser.add_argument('--limit', type=int, default=143)

    def handle(self, *args, **opts):
        records = json.loads(MANIFEST.read_text())['records']
        changes = list(plan(records))
        for mode in ('create', 'update', 'skip'):
            self.stdout.write(f'{mode.upper()}: {sum(action==mode for _,action,_ in changes)}')
        for row, mode, old in changes:
            if mode == 'update':
                self.stdout.write(f'Conservar ID {old.pk}: {old.nombre} <- {row["fields"]["nombre"]}')
        if not opts['apply']:
            return
        if not media_enabled():
            raise CommandError('ImageKit no está habilitado')
        if not 1 <= opts['limit'] <= 143:
            raise CommandError('Límite fuera de rango')
        processed = 0
        for row, mode, old in changes:
            if mode == 'skip':
                continue
            if processed >= opts['limit']:
                break
            try:
                file = load_video(row, opts['local_dir'])
                video = upload(row,file)
                ex = save_row(row,mode,old,video)
            except Exception as error:
                # No se imprimen las claves ni los cuerpos de respuesta externos.
                raise CommandError(f'{row["key"]}: {type(error).__name__}. Importación reanudable.') from None
            processed += 1
            self.stdout.write(f'{processed}: {mode} #{ex.pk} {ex.nombre}')
        self.stdout.write(self.style.SUCCESS(f'IMPORTADOS {processed}; TOTAL GYMPLAN {Ejercicio.objects.filter(catalog_key__startswith="gymplan:").count()}'))
