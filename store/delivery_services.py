"""Acceso web a la versión privada fijada por la confirmación financiera."""

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import connection, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac

from store.file_versions import FileVersionError, LocalVersionStorage, verify_file_version
from store.models import (DeliveryAccess, DeliveryDownloadAttempt, DeliveryEntitlement,
                          DeliveryRecoveryRequest, Order, ProductFileVersion)


class AccessDenied(ValueError):
    pass


def _token(access):
    return salted_hmac('mp-digital-access-v1',
        f'{access.public_id}:{access.token_generation}', secret=settings.SECRET_KEY,
        algorithm='sha256').hexdigest()


def _link(access):
    return settings.CHECKOUT_RETURN_ORIGIN + reverse('store_access', args=[access.public_id, _token(access)])


def ensure_access(entitlement):
    if entitlement.status != DeliveryEntitlement.Status.ACTIVE or not entitlement.order.buyer_email:
        raise AccessDenied('El derecho no tiene correo de entrega activo.')
    with transaction.atomic():
        access, _ = DeliveryAccess.objects.get_or_create(entitlement=entitlement,
            defaults={'email': entitlement.order.buyer_email.strip().lower()})
        if access.email != entitlement.order.buyer_email.strip().lower():
            raise AccessDenied('El correo de entrega cambió; requiere revisión.')
        return access


def send_delivery_notice(access):
    """Un reintento conserva el mismo enlace; SMTP puede entregar dos copias."""
    access.refresh_from_db()
    if access.emailed_generation >= access.token_generation:
        return False
    if access.entitlement.status != DeliveryEntitlement.Status.ACTIVE:
        return False
    body = (f'Tu compra TEST de {access.entitlement.order.product_name_snapshot} fue confirmada.\n\n'
            f'Accede a tu archivo privado: {_link(access)}\n\n'
            'El acceso vence 14 días después del pago y admite tres descargas completas.\n'
            'Si necesitas un enlace nuevo, usa la recuperación de acceso en el portal.\n')
    send_mail('Acceso a tu producto digital | Método Productivo', body,
              settings.DEFAULT_FROM_EMAIL, [access.email], fail_silently=False)
    with transaction.atomic():
        locked = DeliveryAccess.objects.select_for_update().get(pk=access.pk)
        if locked.token_generation == access.token_generation:
            locked.emailed_generation = access.token_generation
            locked.last_emailed_at = timezone.now()
            locked.save(update_fields=['emailed_generation', 'last_emailed_at'])
    return True


def resolve_access(public_id, token):
    if not re.fullmatch(r'[0-9a-f]{64}', token or ''):
        raise AccessDenied('Enlace inválido.')
    access = DeliveryAccess.objects.select_related('entitlement__order').filter(public_id=public_id).first()
    if not access or not hmac.compare_digest(token, _token(access)):
        raise AccessDenied('Enlace inválido o reemplazado.')
    entitlement = access.entitlement
    if entitlement.status != DeliveryEntitlement.Status.ACTIVE or entitlement.expires_at <= timezone.now():
        raise AccessDenied('El acceso ya no está vigente.')
    if entitlement.order.state != Order.State.PAID or entitlement.environment != 'test':
        raise AccessDenied('La compra no tiene confirmación TEST vigente.')
    return access


def completed_count(access):
    return DeliveryDownloadAttempt.objects.filter(access=access,
        state=DeliveryDownloadAttempt.State.COMPLETED).count()


ACTIVE_RESERVATION_WINDOW = timedelta(hours=2)


def active_reservation_cutoff(now):
    return now - ACTIVE_RESERVATION_WINDOW


@dataclass(frozen=True)
class DownloadCounts:
    completed: int
    reserved: int
    remaining: int


def download_counts(access, *, now=None, completed=None, reserved=None):
    """A single quota calculation for download authorization and Admin display."""
    now = now or timezone.now()
    if completed is None:
        completed = completed_count(access)
    if reserved is None:
        reserved = DeliveryDownloadAttempt.objects.filter(access=access,
            state=DeliveryDownloadAttempt.State.RESERVED,
            started_at__gt=active_reservation_cutoff(now)).count()
    return DownloadCounts(completed, reserved,
                          max(0, access.entitlement.download_limit - completed))


def begin_download(access):
    """Reserva antes de emitir bytes; admite streams de hasta una hora."""
    entitlement = access.entitlement
    version = ProductFileVersion.objects.filter(
        product_id=entitlement.order.product_id,
        object_identifier=entitlement.file_object_identifier,
        version_id=entitlement.file_version_id,
        sha256=entitlement.file_sha256,
        size_bytes=entitlement.file_size_bytes).first()
    if version is None:
        raise AccessDenied('La versión adquirida no está disponible.')
    try:
        verify_file_version(version)
    except FileVersionError as exc:
        raise AccessDenied('El archivo adquirido requiere revisión.') from exc
    with transaction.atomic():
        access = DeliveryAccess.objects.select_for_update(of=('self',)).select_related('entitlement').get(pk=access.pk)
        entitlement = access.entitlement
        now = timezone.now()
        if entitlement.status != DeliveryEntitlement.Status.ACTIVE or entitlement.expires_at <= now:
            raise AccessDenied('El acceso ya no está vigente.')
        counts = download_counts(access, now=now)
        if counts.completed + counts.reserved >= entitlement.download_limit:
            raise AccessDenied('Se alcanzó el límite de descargas.')
        attempt = DeliveryDownloadAttempt.objects.create(access=access)
    return version, attempt


def stream_private_version(version, attempt):
    """Marca completado solo tras agotar la respuesta; las interrupciones liberan reserva."""
    finished = False
    started = timezone.now()
    try:
        with LocalVersionStorage().open_version(version.object_identifier, version.version_id) as source:
            while True:
                now = timezone.now()
                if (now - started >= timedelta(hours=1)
                        or now >= attempt.access.entitlement.expires_at):
                    break
                chunk = source.read(64 * 1024)
                if not chunk:
                    finished = True
                    break
                yield chunk
    finally:
        with transaction.atomic():
            locked = DeliveryDownloadAttempt.objects.select_for_update().get(pk=attempt.pk)
            if locked.state == DeliveryDownloadAttempt.State.RESERVED:
                locked.state = (DeliveryDownloadAttempt.State.COMPLETED if finished
                                else DeliveryDownloadAttempt.State.INTERRUPTED)
                locked.finished_at = timezone.now()
                locked.save(update_fields=['state', 'finished_at'])


def recover_email(email, source):
    """Respuesta uniforme; límite duradero de 3 solicitudes por correo y 10 por origen/hora."""
    email = email.strip().lower()
    email_digest = hashlib.sha256(email.encode()).hexdigest()
    source_digest = hashlib.sha256(source.encode()).hexdigest()
    since = timezone.now() - timedelta(hours=1)
    with transaction.atomic():
        if connection.vendor == 'postgresql':
            # Serialize simultaneous requests for either limit before counting.
            keys = []
            for value in (f'email:{email_digest}', f'source:{source_digest}'):
                unsigned = int(hashlib.sha256(value.encode()).hexdigest()[:16], 16)
                keys.append(unsigned if unsigned < 2**63 else unsigned - 2**64)
            with connection.cursor() as cursor:
                for key in sorted(keys):
                    cursor.execute('SELECT pg_advisory_xact_lock(%s)', (key,))
        email_count = DeliveryRecoveryRequest.objects.filter(email_sha256=email_digest,
            created_at__gte=since).count()
        source_count = DeliveryRecoveryRequest.objects.filter(source_sha256=source_digest,
            created_at__gte=since).count()
        allowed = email_count < 3 and source_count < 10
        request = DeliveryRecoveryRequest.objects.create(email_sha256=email_digest,
            source_sha256=source_digest, accepted=False)
        if not allowed:
            return False
        access = DeliveryAccess.objects.select_for_update(of=('self',)).select_related('entitlement').filter(email=email,
            entitlement__status=DeliveryEntitlement.Status.ACTIVE,
            entitlement__expires_at__gt=timezone.now()).order_by('-created_at').first()
        if not access:
            return False
        access.token_generation += 1
        access.save(update_fields=['token_generation'])
        request.accepted = True
        request.save(update_fields=['accepted'])
    # El worker reintenta el correo si SMTP falla o se interrumpe este proceso.
    try:
        send_delivery_notice(access)
    except Exception:
        return False
    return True
