"""Etiquetas y referencias del Admin de tienda, sin cambiar el modelo persistido."""

from django.contrib import admin
from django.db import models

from .commercial_reference import format_commercial_reference
from .models import (CheckoutClosureEvidence, CheckoutRequest, DeliveryAccess,
                     DeliveryDownloadAttempt, DeliveryEntitlement,
                     DeliveryRecoveryRequest, DigitalProduct, FinancialInvestigation,
                     FinancialInvestigationObservation, FinancialVerification,
                     Order, PaymentAttempt, PaymentProviderEvent)


MODEL_LABELS = {
    DigitalProduct: ('Producto digital', 'Productos digitales'),
    Order: ('Compra', 'Compras'),
    PaymentAttempt: ('Intento de pago', 'Intentos de pago'),
    CheckoutRequest: ('Solicitud Checkout', 'Solicitudes Checkout'),
    PaymentProviderEvent: ('Evento del proveedor', 'Eventos del proveedor'),
    FinancialVerification: ('Verificación financiera', 'Verificaciones financieras'),
    FinancialInvestigation: ('Investigación financiera', 'Investigaciones financieras'),
    FinancialInvestigationObservation: ('Observación de investigación', 'Observaciones de investigación'),
    CheckoutClosureEvidence: ('Evidencia de cierre', 'Evidencias de cierre'),
    DeliveryEntitlement: ('Derecho de entrega', 'Derechos de entrega'),
    DeliveryAccess: ('Acceso de entrega', 'Accesos de entrega'),
    DeliveryDownloadAttempt: ('Intento de descarga', 'Intentos de descarga'),
    DeliveryRecoveryRequest: ('Solicitud de recuperación', 'Solicitudes de recuperación'),
}

FIELD_LABELS = {
    'accepted': 'Solicitud aceptada', 'access': 'Acceso',
    'amount_capturable': 'Importe capturable', 'amount_minor': 'Importe en unidades menores',
    'applied_at': 'Aplicado el', 'attempt': 'Intento', 'attempt_number': 'Número de intento',
    'benefits': 'Beneficios', 'bound_at': 'Vinculado el',
    'buyer_email': 'Correo del comprador', 'capture_method': 'Método de captura',
    'catalog_sync_name_snapshot': 'Nombre sincronizado del catálogo',
    'catalog_sync_started_at': 'Sincronización iniciada el',
    'charge_account_id': 'Cuenta de la Charge',
    'charge_amount_captured': 'Importe capturado de la Charge',
    'charge_amount_minor': 'Importe de la Charge',
    'charge_amount_refunded': 'Importe reembolsado de la Charge',
    'charge_captured': 'Charge capturada', 'charge_count': 'Cantidad de Charges',
    'charge_currency': 'Moneda de la Charge', 'charge_disputed': 'Charge en disputa',
    'charge_environment': 'Ambiente de la Charge',
    'charge_facts_sha256': 'Huella de hechos de Charge (SHA-256)',
    'charge_id': 'Charge ID', 'charge_payment_intent_id': 'PaymentIntent ID de la Charge',
    'charge_scan_complete': 'Consulta de Charges completa',
    'checked_at': 'Consultado el', 'checkout_request': 'Solicitud Checkout',
    'checkout_session_id': 'Checkout Session ID', 'claim_key': 'Clave de reclamación',
    'claimed_amount_minor': 'Importe declarado', 'claimed_at': 'Reclamado el',
    'claimed_currency': 'Moneda declarada', 'claimed_operation_id': 'Operación declarada',
    'claimed_order_public_id': 'UUID de compra declarado',
    'claimed_payment_intent_id': 'PaymentIntent ID declarado',
    'claimed_payment_status': 'Estado de pago declarado',
    'closed_at': 'Cerrado el', 'closed_reason': 'Motivo de cierre',
    'completed_at': 'Completado el', 'conflict_count': 'Número de contradicciones',
    'contents': 'Contenido', 'created_at': 'Creado el',
    'creation_key': 'Clave de creación', 'currency': 'Moneda',
    'delivery_state': 'Estado del aviso', 'delivery_terms': 'Condiciones de entrega',
    'delivery_terms_snapshot': 'Condiciones adquiridas',
    'description': 'Descripción', 'download_limit': 'Límite de descargas',
    'email': 'Correo de entrega', 'email_sha256': 'Huella de correo (SHA-256)',
    'emailed_generation': 'Generación avisada', 'entitlement': 'Derecho de entrega',
    'environment': 'Ambiente persistido', 'event_type': 'Tipo de evento',
    'expires_at': 'Vence el', 'external_event_id': 'Event ID externo',
    'external_object_id': 'Objeto externo', 'file_key_snapshot': 'Archivo adquirido',
    'file_object_identifier': 'Identificador del archivo privado',
    'file_revision_snapshot': 'Revisión adquirida del archivo',
    'file_sha256': 'SHA-256 del archivo', 'file_sha256_snapshot': 'SHA-256 adquirido',
    'file_size_bytes': 'Tamaño del archivo en bytes',
    'file_size_bytes_snapshot': 'Tamaño adquirido en bytes',
    'file_version_id': 'Versión privada del archivo', 'finished_at': 'Finalizado el',
    'grant_correlation_id': 'Correlación de concesión', 'hold_active': 'Reserva activa',
    'id': 'ID interno', 'image': 'Imagen', 'intent_amount_capturable': 'Importe capturable del PI',
    'intent_amount_minor': 'Importe del PI', 'intent_amount_received': 'Importe recibido del PI',
    'intent_currency': 'Moneda del PI', 'intent_status': 'Estado del PI',
    'investigation': 'Investigación', 'kind': 'Tipo de investigación',
    'last_attempt_at': 'Último intento el', 'last_emailed_at': 'Último aviso el',
    'last_result_code': 'Resultado saneado', 'lease_until': 'Reclamación vence el',
    'name': 'Nombre', 'observed_at': 'Observado el', 'operation_id': 'ID de operación',
    'order': 'Compra', 'paid_at': 'Pagado el', 'paid_at_source': 'Fuente de fecha de pago',
    'parameters_sha256': 'Huella de parámetros (SHA-256)',
    'payment_intent_id': 'PaymentIntent ID', 'pi_presence': 'Presencia de PaymentIntent',
    'price': 'Precio', 'price_id': 'Price ID', 'private_file_key': 'Clave del archivo privado',
    'processed_at': 'Procesado el', 'product': 'Producto', 'product_id': 'Product ID',
    'product_name_snapshot': 'Producto adquirido',
    'product_version_snapshot': 'Versión adquirida', 'provider': 'Proveedor',
    'provider_account_id': 'Cuenta del proveedor',
    'provider_created_at': 'Creado por proveedor el',
    'provider_event': 'Evento del proveedor', 'public_id': 'UUID técnico',
    'published_at': 'Publicado el', 'quantity': 'Cantidad',
    'raw_sha256': 'Huella del evento (SHA-256)', 'reason_code': 'Motivo técnico',
    'received_at': 'Recibido el', 'request_idempotency_key': 'Clave de idempotencia',
    'request_key': 'Clave de solicitud', 'requested_at': 'Solicitado el',
    'requested_by': 'Solicitado por', 'result': 'Resultado',
    'result_code': 'Resultado técnico', 'retry_count': 'Número de reintentos',
    'revoked_at': 'Revocado el', 'sellable_file_version': 'Versión disponible para venta',
    'send_attempts': 'Intentos de envío', 'sent_at': 'Enviado el',
    'session_expires_at': 'Vencimiento de la sesión',
    'session_id': 'Checkout Session ID', 'session_payment_status': 'Estado de pago de la sesión',
    'session_status': 'Estado de la sesión', 'slug': 'Identificador URL',
    'software_requirements': 'Requisitos de software',
    'source': 'Procedencia', 'source_attempt': 'Intento de origen',
    'source_key': 'Clave de procedencia', 'source_sha256': 'Huella de origen (SHA-256)',
    'started_at': 'Iniciado el', 'state': 'Estado', 'status': 'Estado',
    'status_reason_code': 'Motivo técnico de estado',
    'stripe_environment': 'Ambiente Stripe', 'stripe_price_id': 'Stripe Price ID',
    'stripe_price_id_snapshot': 'Stripe Price ID adquirido',
    'stripe_product_id': 'Stripe Product ID',
    'stripe_product_id_snapshot': 'Stripe Product ID adquirido',
    'stripe_test_payment_url': 'URL de pago Stripe TEST',
    'success_event_id': 'Event ID de éxito',
    'successful_downloads': 'Contador histórico de descargas',
    'summary': 'Resumen', 'suspended_at': 'Suspendido el',
    'token_generation': 'Generación del acceso', 'updated_at': 'Actualizado el',
    'verification': 'Verificación financiera', 'verified_at': 'Verificado el',
    'version': 'Versión', 'original_verification': 'Verificación original',
    'result_verification': 'Verificación resultante',
}


def admin_reference(obj, can_view=None):
    """Referencia operacional inequívoca; nunca incluye correo ni token."""
    if can_view is not None and not can_view(obj):
        return 'Detalle restringido por permisos'

    def related(target):
        return can_view is not None and can_view(target)

    if isinstance(obj, Order):
        return f'Compra {format_commercial_reference(obj.public_id)}'
    if isinstance(obj, PaymentAttempt):
        label = f'Intento #{obj.pk}'
        return (f'{label} · compra {format_commercial_reference(obj.order.public_id)}'
                if related(obj.order) else label)
    if isinstance(obj, CheckoutRequest):
        label = f'Solicitud Checkout #{obj.pk}'
        return f'{label} · intento #{obj.attempt_id}' if related(obj.attempt) else label
    if isinstance(obj, PaymentProviderEvent):
        return f'Evento #{obj.pk} · {obj.external_event_id}'
    if isinstance(obj, FinancialVerification):
        label = f'Verificación #{obj.pk}'
        return (f'{label} · compra {format_commercial_reference(obj.order.public_id)}'
                if related(obj.order) else label)
    if isinstance(obj, FinancialInvestigation):
        return f'Investigación #{obj.pk}'
    if isinstance(obj, FinancialInvestigationObservation):
        label = f'Observación #{obj.pk}'
        return f'{label} · investigación #{obj.investigation_id}' if related(obj.investigation) else label
    if isinstance(obj, CheckoutClosureEvidence):
        label = f'Evidencia de cierre #{obj.pk}'
        return (f'{label} · compra {format_commercial_reference(obj.order.public_id)}'
                if related(obj.order) else label)
    if isinstance(obj, DeliveryEntitlement):
        label = f'Derecho #{obj.pk}'
        return (f'{label} · compra {format_commercial_reference(obj.order.public_id)}'
                if related(obj.order) else label)
    if isinstance(obj, DeliveryAccess):
        label = f'Acceso #{obj.pk}'
        return f'{label} · derecho #{obj.entitlement_id}' if related(obj.entitlement) else label
    if isinstance(obj, DeliveryDownloadAttempt):
        label = f'Descarga #{obj.pk}'
        return f'{label} · acceso #{obj.access_id}' if related(obj.access) else label
    if isinstance(obj, DeliveryRecoveryRequest):
        return f'Recuperación #{obj.pk}'
    if isinstance(obj, DigitalProduct):
        return f'Producto #{obj.pk} · {obj.name}'
    return str(obj)


def labeled_column(field_name, label, can_view=None):
    def column(obj):
        value = getattr(obj, field_name)
        if isinstance(value, models.Model):
            if can_view is None:
                return 'Detalle restringido por permisos'
            return admin_reference(value, can_view=can_view)
        display = getattr(obj, f'get_{field_name}_display', None)
        return display() if callable(display) else value

    column.__name__ = f'admin_column_{field_name}'
    column.short_description = label
    column.admin_order_field = field_name
    return column


def labeled_filter(model, field_name, label):
    field = model._meta.get_field(field_name)
    if isinstance(field, (models.DateField, models.DateTimeField)):
        base = admin.DateFieldListFilter
    elif isinstance(field, models.BooleanField):
        base = admin.BooleanFieldListFilter
    elif field.choices:
        base = admin.ChoicesFieldListFilter
    else:
        base = admin.AllValuesFieldListFilter

    class Filter(base):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.title = label

    return field_name, Filter
