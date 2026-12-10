"""Acceso web a la versión privada fijada por la confirmación financiera."""

import hashlib
import hmac
import re
import smtplib
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import connection, transaction
from django.db.models import Q
from django.db.models.functions import Lower, Trim
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac

from store.file_versions import FileVersionError, LocalVersionStorage, verify_file_version
from store.commercial_reference import format_commercial_reference
from store.models import (DeliveryAccess, DeliveryDownloadAttempt, DeliveryEntitlement,
                          DeliveryRecoveryItem, DeliveryRecoveryRequest, Order,
                          ProductFileVersion)


class AccessDenied(ValueError):
    pass


def _token(access):
    return salted_hmac('mp-digital-access-v1',
        f'{access.public_id}:{access.token_generation}', secret=settings.SECRET_KEY,
        algorithm='sha256').hexdigest()


def _link(access):
    return settings.CHECKOUT_RETURN_ORIGIN + reverse('store_access', args=[access.public_id, _token(access)])


def _advisory_key(value):
    unsigned = int(hashlib.sha256(value.encode()).hexdigest()[:16], 16)
    return unsigned if unsigned < 2**63 else unsigned - 2**64


@contextmanager
def _email_send_lock(email_digest):
    """Serializa SMTP con nuevas rotaciones sin mantener una transacción abierta."""
    if connection.vendor != 'postgresql':
        yield
        return
    key = _advisory_key(f'email:{email_digest}')
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_lock(%s)', (key,))
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_unlock(%s)', (key,))


def ensure_access(entitlement):
    if entitlement.status != DeliveryEntitlement.Status.ACTIVE or not entitlement.order.buyer_email:
        raise AccessDenied('El derecho no tiene correo de entrega activo.')
    with transaction.atomic():
        access, _ = DeliveryAccess.objects.get_or_create(entitlement=entitlement,
            defaults={'email': entitlement.order.buyer_email.strip().lower()})
        if access.email.strip().lower() != entitlement.order.buyer_email.strip().lower():
            raise AccessDenied('El correo de entrega cambió; requiere revisión.')
        return access


def send_delivery_notice(access):
    """Un reintento conserva el mismo enlace; SMTP puede entregar dos copias."""
    email_digest = hashlib.sha256(access.email.strip().lower().encode()).hexdigest()
    with _email_send_lock(email_digest):
        access = DeliveryAccess.objects.select_related('entitlement__order').get(pk=access.pk)
        # Los avisos anteriores a 0021 conservan su reintento individual. Las
        # generaciones del nuevo outbox sólo salen por su lote consolidado.
        if access.emailed_generation >= access.token_generation or (
                access.token_generation > 1 and DeliveryRecoveryItem.objects.filter(
                    access=access, generation=access.token_generation).exists()):
            return False
        if access.entitlement.status != DeliveryEntitlement.Status.ACTIVE:
            return False
        right = access.entitlement
        order = right.order
        body = (f'Tu compra TEST de {order.product_name_snapshot} fue confirmada.\n'
                f'Versión adquirida: {order.product_version_snapshot}\n'
                f'Referencia de compra: {format_commercial_reference(order.public_id)}\n\n'
                f'Accede a tu archivo privado: {_link(access)}\n\n'
                f'Vencimiento: {timezone.localtime(right.expires_at):%Y-%m-%d %H:%M %Z}\n'
                f'Descargas restantes: {max(0, right.download_limit - completed_count(access))}\n'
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
    if entitlement.status != DeliveryEntitlement.Status.ACTIVE:
        raise AccessDenied('El acceso no está disponible.')
    if entitlement.expires_at <= timezone.now():
        raise AccessDenied('La vigencia del acceso concluyó.')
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


RECOVERY_CLAIM_LEASE = timedelta(minutes=2)


def _recovery_due(batch, now):
    if batch.delivery_state == DeliveryRecoveryRequest.DeliveryState.SENDING:
        if batch.last_attempt_at and now - batch.last_attempt_at < RECOVERY_CLAIM_LEASE:
            return False
    elif batch.delivery_state != DeliveryRecoveryRequest.DeliveryState.PENDING:
        return False
    if batch.last_attempt_at:
        seconds = min(300, 15 * 2 ** min(max(batch.send_attempts - 1, 0), 4))
        if now < batch.last_attempt_at + timedelta(seconds=seconds):
            return False
    return True


def _recovery_remaining(access, now):
    right = access.entitlement
    if (right.status != DeliveryEntitlement.Status.ACTIVE or right.expires_at <= now
            or right.environment != 'test' or right.order.state != Order.State.PAID):
        return 0
    return download_counts(access, now=now).remaining


def _finish_recovery(batch_id, claim_key, *, sent_access_ids=(), result_code=''):
    with transaction.atomic():
        batch = DeliveryRecoveryRequest.objects.select_for_update().get(pk=batch_id)
        if batch.claim_key != claim_key or batch.delivery_state != batch.DeliveryState.SENDING:
            return False
        if sent_access_ids:
            for access in DeliveryAccess.objects.select_for_update().filter(
                    pk__in=sent_access_ids).order_by('pk'):
                item = batch.items.get(access_id=access.pk)
                if access.token_generation == item.generation:
                    access.emailed_generation = item.generation
                    access.last_emailed_at = timezone.now()
                    access.save(update_fields=['emailed_generation', 'last_emailed_at'])
            batch.delivery_state = batch.DeliveryState.SENT
            batch.sent_at = timezone.now()
            batch.last_result_code = 'smtp_accepted'
        else:
            batch.delivery_state = (batch.DeliveryState.SUPERSEDED if result_code in (
                'no_eligible_at_send', 'generation_superseded', 'identity_mismatch')
                else batch.DeliveryState.PENDING)
            batch.last_result_code = result_code
        batch.claim_key = None
        batch.save(update_fields=['delivery_state', 'sent_at', 'last_result_code', 'claim_key'])
        return bool(sent_access_ids)


def send_recovery_notice(batch_id):
    """Outbox recuperable: un aviso por lote, sin persistir tokens ni cuerpo SMTP."""
    digest = DeliveryRecoveryRequest.objects.only('email_sha256').get(pk=batch_id).email_sha256
    with _email_send_lock(digest):
        with transaction.atomic():
            batch = DeliveryRecoveryRequest.objects.select_for_update().get(pk=batch_id)
            now = timezone.now()
            if not _recovery_due(batch, now):
                return False
            claim_key = uuid.uuid4()
            batch.delivery_state = batch.DeliveryState.SENDING
            batch.claim_key = claim_key
            batch.send_attempts += 1
            batch.last_attempt_at = now
            batch.save(update_fields=['delivery_state', 'claim_key', 'send_attempts',
                                      'last_attempt_at'])
        items = list(DeliveryRecoveryItem.objects.filter(request_id=batch_id)
            .select_related('access__entitlement__order').order_by('access_id'))
        if not items:
            _finish_recovery(batch_id, claim_key, result_code='no_eligible_at_send')
            return False
        recipient = items[0].access.email.strip().lower()
        if hashlib.sha256(recipient.encode()).hexdigest() != digest or any(
                item.access.email.strip().lower() != recipient
                or item.access.token_generation != item.generation
                for item in items):
            _finish_recovery(batch_id, claim_key, result_code='generation_superseded')
            return False
        lines = ['Solicitaste recuperar tus compras TEST en Método Productivo.',
                 'Esto no es una compra nueva. Cada acceso conserva su vigencia y límite original.']
        sent_access_ids = []
        now = timezone.now()
        for item in items:
            access = item.access
            right = access.entitlement
            remaining = _recovery_remaining(access, now)
            if remaining <= 0:
                continue
            lines.extend(('', f'Producto: {right.order.product_name_snapshot}',
                f'Versión adquirida: {right.order.product_version_snapshot}',
                f'Referencia de compra: {format_commercial_reference(right.order.public_id)}',
                f'Vencimiento: {timezone.localtime(right.expires_at):%Y-%m-%d %H:%M %Z}',
                f'Descargas restantes: {remaining}', f'Acceso: {_link(access)}'))
            sent_access_ids.append(access.pk)
        if not sent_access_ids:
            _finish_recovery(batch_id, claim_key, result_code='no_eligible_at_send')
            return False
        lines.extend(('', 'Un enlace nuevo no restablece el límite de descargas.'))
        try:
            sent = send_mail('Recuperación de tus compras | Método Productivo',
                '\n'.join(lines), settings.DEFAULT_FROM_EMAIL, [recipient],
                fail_silently=False)
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused,
                smtplib.SMTPDataError, smtplib.SMTPAuthenticationError):
            _finish_recovery(batch_id, claim_key, result_code='smtp_rejected')
            return False
        except Exception:
            # La conexión pudo interrumpirse después de la aceptación por SMTP.
            _finish_recovery(batch_id, claim_key, result_code='smtp_outcome_uncertain')
            return False
        if sent != 1:
            _finish_recovery(batch_id, claim_key, result_code='smtp_rejected')
            return False
        return _finish_recovery(batch_id, claim_key, sent_access_ids=sent_access_ids)


def drain_recovery_outbox(*, limit=20):
    """El worker puede reconstruir lotes pendientes tras reiniciar el proceso."""
    now = timezone.now()
    due = Q(last_attempt_at__isnull=True)
    for attempts, seconds in ((1, 15), (2, 30), (3, 60), (4, 120)):
        due |= Q(send_attempts=attempts,
                 last_attempt_at__lte=now - timedelta(seconds=seconds))
    due |= Q(send_attempts__gte=5, last_attempt_at__lte=now - timedelta(seconds=240))
    states = (Q(delivery_state=DeliveryRecoveryRequest.DeliveryState.PENDING)
        | Q(delivery_state=DeliveryRecoveryRequest.DeliveryState.SENDING,
            last_attempt_at__lte=now - RECOVERY_CLAIM_LEASE))
    candidates = list(DeliveryRecoveryRequest.objects.filter(
        Q(accepted=True) & states & due).order_by('last_attempt_at', 'pk')
        .values_list('pk', flat=True)[:limit])
    return sum(bool(send_recovery_notice(batch_id)) for batch_id in candidates)


def recover_email(email, source):
    """Una solicitud, un lote durable; respuesta pública uniforme y límites vigentes."""
    email = email.strip().lower()
    email_digest = hashlib.sha256(email.encode()).hexdigest()
    source_digest = hashlib.sha256(source.encode()).hexdigest()
    since = timezone.now() - timedelta(hours=1)
    with transaction.atomic():
        if connection.vendor == 'postgresql':
            keys = sorted(_advisory_key(value) for value in (
                f'email:{email_digest}', f'source:{source_digest}'))
            with connection.cursor() as cursor:
                for key in keys:
                    cursor.execute('SELECT pg_advisory_xact_lock(%s)', (key,))
        email_count = DeliveryRecoveryRequest.objects.filter(email_sha256=email_digest,
            created_at__gte=since).count()
        source_count = DeliveryRecoveryRequest.objects.filter(source_sha256=source_digest,
            created_at__gte=since).count()
        request = DeliveryRecoveryRequest.objects.create(email_sha256=email_digest,
            source_sha256=source_digest, accepted=False)
        if email_count >= 3 or source_count >= 10:
            return False
        now = timezone.now()
        rights = list(DeliveryEntitlement.objects.select_related('order')
            .annotate(normalized_email=Lower(Trim('order__buyer_email')))
            .filter(normalized_email=email, status=DeliveryEntitlement.Status.ACTIVE,
                expires_at__gt=now, environment='test', order__state=Order.State.PAID)
            .order_by('pk'))
        accesses = []
        for right in rights:
            try:
                access = ensure_access(right)
            except AccessDenied:
                continue
            accesses.append(access)
        accesses = list(DeliveryAccess.objects.select_for_update(of=('self',))
            .select_related('entitlement__order').filter(pk__in=[access.pk for access in accesses])
            .order_by('pk'))
        eligible = [access for access in accesses if _recovery_remaining(access, now) > 0]
        if not eligible:
            return False
        DeliveryRecoveryRequest.objects.filter(email_sha256=email_digest,
            delivery_state__in=(DeliveryRecoveryRequest.DeliveryState.PENDING,
                                DeliveryRecoveryRequest.DeliveryState.SENDING)).update(
            delivery_state=DeliveryRecoveryRequest.DeliveryState.SUPERSEDED,
            last_result_code='newer_request', claim_key=None)
        for access in eligible:
            access.token_generation += 1
            access.save(update_fields=['token_generation'])
            DeliveryRecoveryItem.objects.create(request=request, access=access,
                                                generation=access.token_generation)
        request.accepted = True
        request.delivery_state = request.DeliveryState.PENDING
        request.save(update_fields=['accepted', 'delivery_state'])
    return True
