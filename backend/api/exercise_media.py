"""Media de catálogo: ficheros persistentes, referencias compatibles y límites."""
from io import BytesIO
import re
import struct
import uuid
import warnings

from django.conf import settings
from django.core.files.base import ContentFile
from urllib.parse import urlsplit
import requests
from rest_framework import serializers
from PIL import Image, ImageOps, UnidentifiedImageError

IMAGE_LIMIT = 2 * 1024 * 1024
VIDEO_LIMIT = 5 * 1024 * 1024
LEGACY = re.compile(r'[^/\\\x00-\x1f]+\.(?:jpg|jpeg|png|webp|gif|mp4|webm)\Z', re.IGNORECASE)


def media_endpoint():
    endpoint = getattr(settings, 'IMAGEKIT_URL_ENDPOINT', '').rstrip('/')
    parts = urlsplit(endpoint)
    if parts.scheme == 'https' and parts.netloc == 'ik.imagekit.io' and re.fullmatch(r'/[A-Za-z0-9_-]+', parts.path) and not (parts.query or parts.fragment):
        return endpoint
    return ''


def media_enabled():
    return bool(getattr(settings, 'IMAGEKIT_PRIVATE_KEY', '') and media_endpoint())


def validate_reference(value, current=None):
    if not value or value == current:
        return value
    if not LEGACY.fullmatch(value) or value.startswith('.'):
        raise serializers.ValidationError('Usa un nombre de archivo sin carpetas o selecciona un archivo.')
    return value


def validate_image(upload):
    if upload.size > IMAGE_LIMIT:
        raise serializers.ValidationError('La imagen no puede superar 2 MiB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(upload) as source:
                formats = {'JPEG': ('jpg', 'JPEG'), 'PNG': ('png', 'PNG'), 'WEBP': ('webp', 'WEBP')}
                if source.format not in formats or getattr(source, 'is_animated', False):
                    raise ValueError('unsupported image')
                if source.width * source.height > 4_000_000:
                    raise ValueError('too many pixels')
                suffix, fmt = formats[source.format]
                image = ImageOps.exif_transpose(source)
                image.load()
                if fmt == 'JPEG':
                    image = image.convert('RGB')
                elif image.mode not in ('RGB', 'RGBA', 'L'):
                    image = image.convert('RGBA')
                out = BytesIO()
                image.save(out, format=fmt)
        content = out.getvalue()
        if len(content) > IMAGE_LIMIT:
            raise serializers.ValidationError('La imagen procesada supera 2 MiB. Reduce su tamaño.')
        return ContentFile(content, name=f'{uuid.uuid4().hex}.{suffix}')
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise serializers.ValidationError('Selecciona una imagen JPG, PNG o WebP válida, de hasta 4 megapíxeles.')


def validate_video(upload):
    if upload.size > VIDEO_LIMIT:
        raise serializers.ValidationError('El vídeo MP4 no puede superar 5 MiB.')
    if not upload.name.lower().endswith('.mp4'):
        raise serializers.ValidationError('Selecciona un vídeo MP4.')
    # Comprobar la estructura ISO BMFF y no confiar en la extensión/MIME del cliente.
    boxes = set()
    position = 0
    try:
        while position < upload.size:
            upload.seek(position)
            size, kind = struct.unpack('>I4s', upload.read(8))
            header = 8
            if size == 1:
                size = struct.unpack('>Q', upload.read(8))[0]
                header = 16
            elif size == 0:
                size = upload.size - position
            if size < header or position + size > upload.size:
                raise ValueError('invalid box')
            if position == 0 and (kind != b'ftyp' or size < 16):
                raise ValueError('not ISO BMFF')
            boxes.add(kind)
            position += size
        if not {b'ftyp', b'moov', b'mdat'} <= boxes:
            raise ValueError('missing media boxes')
        upload.seek(0)
        return ContentFile(upload.read(), name=f'{uuid.uuid4().hex}.mp4')
    except (ValueError, struct.error, OSError):
        raise serializers.ValidationError('El archivo no parece un vídeo MP4 válido.')


UPLOAD_URL = 'https://upload.imagekit.io/api/v1/files/upload'
DELETE_URL = 'https://api.imagekit.io/v1/files/'


def save_media(files):
    if not files:
        return {}, []
    if not media_enabled():
        raise serializers.ValidationError({'detail': 'La subida de archivos aún no está habilitada.'})
    saved, ids = {}, []
    try:
        for field, file in files.items():
            file.seek(0)
            mime = {'jpg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp', 'mp4': 'video/mp4'}[file.name.rsplit('.', 1)[-1]]
            response = requests.post(UPLOAD_URL, auth=(settings.IMAGEKIT_PRIVATE_KEY, ''),
                files={'file': (file.name, file, mime)},
                data={'fileName': file.name, 'folder': '/fittrack/exercises',
                      'useUniqueFileName': 'true', 'overwriteFile': 'false'}, timeout=(5, 35))
            response.raise_for_status()
            result = response.json()
            file_id, url = result.get('fileId'), result.get('url')
            if isinstance(file_id, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,100}', file_id):
                ids.append(file_id)
            else:
                raise ValueError('missing file id')
            if not isinstance(url, str) or len(url) > 255 or not re.fullmatch(re.escape(media_endpoint()) + r'/fittrack/exercises/[A-Za-z0-9_.-]+', url):
                raise ValueError('unexpected media URL')
            saved[field] = url
    except (requests.RequestException, ValueError, TypeError):
        discard_media(ids)
        raise serializers.ValidationError({'detail': 'No se pudo guardar el archivo en ImageKit. Comprueba el formato, la conexión y el espacio disponible.'})
    return saved, ids


def discard_media(ids):
    # Solo se eliminan archivos que acabamos de crear y cuyo guardado ha fallado.
    for file_id in ids:
        try:
            requests.delete(DELETE_URL + file_id, auth=(settings.IMAGEKIT_PRIVATE_KEY, ''), timeout=(5, 10))
        except requests.RequestException:
            pass
