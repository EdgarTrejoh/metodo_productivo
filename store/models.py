import re
import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import connection, models, transaction
from django.db.models import Q
from django.utils import timezone

from content.models import MediaAsset, PublicationStatus


TEST_PAYMENT_LINK = re.compile(r'https://buy\.stripe\.com/test_[A-Za-z0-9]+\Z')


class DigitalProduct(models.Model):
    class StripeEnvironment(models.TextChoices):
        TEST = 'test', 'TEST'
        LIVE = 'live', 'LIVE'

    name = models.CharField('nombre', max_length=180)
    slug = models.SlugField('slug', max_length=180, unique=True)
    summary = models.CharField('resumen', max_length=360, blank=True)
    description = models.TextField('descripción', blank=True)
    benefits = models.TextField('beneficios', blank=True, help_text='Un beneficio comprobable por línea. Se muestra como texto, sin HTML.')
    image = models.ForeignKey(MediaAsset, verbose_name='imagen', null=True, blank=True, on_delete=models.PROTECT, related_name='store_products')
    status = models.CharField('estado', max_length=12, choices=PublicationStatus.choices, default=PublicationStatus.DRAFT)
    version = models.CharField('versión visible', max_length=40, blank=True)
    software_requirements = models.TextField('requisitos de software', blank=True)
    contents = models.TextField('contenido del producto', blank=True)
    delivery_terms = models.TextField('condiciones de entrega', blank=True)
    price = models.DecimalField('precio', max_digits=10, decimal_places=2, null=True, blank=True)
    currency = models.CharField('moneda ISO 4217', max_length=3, default='MXN')
    stripe_environment = models.CharField('entorno Stripe', max_length=4, choices=StripeEnvironment.choices, blank=True)
    stripe_product_id = models.CharField('Stripe Product ID', max_length=100, blank=True)
    stripe_price_id = models.CharField('Stripe Price ID', max_length=100, blank=True)
    catalog_sync_started_at = models.DateTimeField(null=True, blank=True, editable=False)
    catalog_sync_name_snapshot = models.CharField(max_length=180, blank=True, editable=False)
    stripe_test_payment_url = models.URLField(
        'Enlace de pago Stripe TEST', max_length=500, blank=True,
        help_text='Solo para el piloto local. Usa un Payment Link HTTPS de buy.stripe.com/test_; no habilita ventas reales ni entrega archivos.',
    )
    private_file_key = models.SlugField('identificador lógico del archivo privado', max_length=180, blank=True)
    sellable_file_version = models.ForeignKey('ProductFileVersion', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField('creado', auto_now_add=True)
    updated_at = models.DateTimeField('actualizado', auto_now=True)
    published_at = models.DateTimeField('publicado', null=True, blank=True)

    class Meta:
        ordering = ['-published_at', '-pk']
        verbose_name = 'producto digital'
        verbose_name_plural = 'productos digitales'

    def clean(self):
        super().clean()
        errors = {}
        self.currency = (self.currency or '').upper()
        if not re.fullmatch(r'[A-Z]{3}', self.currency):
            errors['currency'] = 'Indica una moneda con tres letras ISO, por ejemplo MXN.'
        if self.price is not None and self.price <= 0:
            errors['price'] = 'El precio debe ser mayor que cero.'
        if self.stripe_product_id and not re.fullmatch(r'prod_[A-Za-z0-9]+', self.stripe_product_id):
            errors['stripe_product_id'] = 'Indica un ID de producto Stripe válido.'
        if self.stripe_price_id and not re.fullmatch(r'price_[A-Za-z0-9]+', self.stripe_price_id):
            errors['stripe_price_id'] = 'Indica un ID de precio Stripe válido.'
        if (self.stripe_product_id or self.stripe_price_id) and not self.stripe_environment:
            errors['stripe_environment'] = 'Identifica si las referencias son TEST o LIVE.'
        if self.stripe_test_payment_url:
            if not TEST_PAYMENT_LINK.fullmatch(self.stripe_test_payment_url):
                errors['stripe_test_payment_url'] = 'Usa exclusivamente un Payment Link HTTPS de buy.stripe.com/test_.'
            if self.stripe_environment != self.StripeEnvironment.TEST:
                errors['stripe_environment'] = 'Un enlace de pago de prueba requiere el entorno TEST.'
        if self.status == PublicationStatus.PUBLISHED:
            for field in ('summary', 'description', 'benefits', 'version', 'software_requirements', 'contents', 'delivery_terms', 'private_file_key'):
                if not getattr(self, field).strip():
                    errors[field] = 'Completa este campo antes de publicar.'
            if self.price is None:
                errors['price'] = 'Indica el precio antes de publicar.'
        if errors:
            raise ValidationError(errors)
        if self.sellable_file_version_id and self.sellable_file_version.product_id != self.pk:
            raise ValidationError({'sellable_file_version': 'La versión debe pertenecer al producto.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        if self.status == PublicationStatus.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    @classmethod
    def live(cls):
        return cls.objects.filter(status=PublicationStatus.PUBLISHED, published_at__lte=timezone.now())

    def __str__(self):
        return self.name

    @property
    def has_valid_test_payment_url(self):
        return bool(
            self.stripe_environment == self.StripeEnvironment.TEST
            and TEST_PAYMENT_LINK.fullmatch(self.stripe_test_payment_url or '')
        )


class ProductFileVersion(models.Model):
    """Identidad privada; el binario permanece fuera de PostgreSQL."""

    class Backend(models.TextChoices):
        LOCAL = 'local', 'Local de pruebas'
        GCS = 'gcs', 'Google Cloud Storage'

    product = models.ForeignKey(DigitalProduct, on_delete=models.PROTECT, related_name='file_versions')
    backend = models.CharField(max_length=12, choices=Backend.choices)
    object_identifier = models.CharField(max_length=180)
    version_id = models.CharField(max_length=180)
    sha256 = models.CharField(max_length=64, validators=[RegexValidator(r'\A[0-9a-f]{64}\Z')])
    size_bytes = models.PositiveBigIntegerField()
    download_name = models.CharField(max_length=180, blank=True)
    last_verified_at = models.DateTimeField(null=True, blank=True)
    last_verification_result = models.CharField(max_length=24, blank=True)
    available_for_sale = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    IMMUTABLE_FIELDS = ('product_id', 'backend', 'object_identifier', 'version_id', 'sha256', 'size_bytes')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['object_identifier', 'version_id'], name='store_file_version_identity_unique'),
            models.CheckConstraint(condition=Q(size_bytes__gt=0), name='store_file_version_size_positive'),
            models.CheckConstraint(condition=Q(sha256__regex=r'^[0-9a-f]{64}$'), name='store_file_version_sha256_valid'),
            models.CheckConstraint(condition=Q(backend__in=['local', 'gcs']), name='store_file_version_backend_valid'),
            models.CheckConstraint(condition=~Q(object_identifier=''), name='store_file_version_object_required'),
            models.CheckConstraint(condition=~Q(version_id=''), name='store_file_version_revision_required'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            old = type(self).objects.get(pk=self.pk)
            if any(getattr(self, field) != getattr(old, field) for field in self.IMMUTABLE_FIELDS):
                raise ValidationError('La identidad de la versión es inmutable.')
        self.full_clean()
        super().save(*args, **kwargs)


class ProductFileSelectionEvent(models.Model):
    product = models.ForeignKey(DigitalProduct, on_delete=models.PROTECT, related_name='file_selection_events')
    previous_version = models.ForeignKey(ProductFileVersion, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    selected_version = models.ForeignKey(ProductFileVersion, on_delete=models.PROTECT, related_name='+')
    actor_ref = models.CharField(max_length=80, default='system')
    occurred_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('El registro de selección es inmutable.')
        super().save(*args, **kwargs)


class ProtectedWriteQuerySet(models.QuerySet):
    protected_fields = frozenset()

    def update(self, **kwargs):
        if self.protected_fields.intersection(kwargs):
            raise ValidationError('Esta operación requiere el servicio transaccional.')
        return super().update(**kwargs)

    def bulk_update(self, objs, fields, batch_size=None):
        if self.protected_fields.intersection(fields):
            raise ValidationError('Esta operación requiere el servicio transaccional.')
        return super().bulk_update(objs, fields, batch_size=batch_size)

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError('La creación masiva requiere un proceso transaccional auditado.')


class OrderQuerySet(ProtectedWriteQuerySet):
    protected_fields = frozenset((
        'public_id', 'creation_key', 'product', 'product_id', 'environment',
        'product_name_snapshot', 'product_version_snapshot', 'amount_minor', 'currency',
        'delivery_terms_snapshot', 'stripe_product_id_snapshot', 'stripe_price_id_snapshot',
        'file_key_snapshot', 'file_revision_snapshot', 'file_sha256_snapshot',
        'file_size_bytes_snapshot',
        'state', 'paid_at', 'closed_at', 'closed_reason',
    ))


class PaymentAttemptQuerySet(ProtectedWriteQuerySet):
    protected_fields = frozenset((
        'order', 'order_id', 'operation_id', 'request_idempotency_key', 'attempt_number',
        'provider', 'provider_account_id', 'environment', 'amount_minor', 'currency',
        'state', 'completed_at', 'result_code',
    ))


class AuditEventQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError('Los eventos de auditoría no pueden modificarse.')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('Los eventos de auditoría no pueden modificarse.')

    def delete(self):
        raise ValidationError('Los eventos de auditoría no pueden eliminarse.')

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError('Los eventos de auditoría requieren inserción individual.')


class Order(models.Model):
    class State(models.TextChoices):
        CREATED = 'created', 'Creada'
        AWAITING_PAYMENT = 'awaiting_payment', 'En espera de pago'
        PAID = 'paid', 'Pagada'
        CLOSED_UNPAID = 'closed_unpaid', 'Cerrada sin pago'
        REVIEW = 'review', 'Revisión'

    IMMUTABLE_FIELDS = (
        'public_id', 'creation_key', 'product_id', 'environment', 'product_name_snapshot',
        'product_version_snapshot', 'amount_minor', 'currency',
        'delivery_terms_snapshot', 'stripe_product_id_snapshot',
        'stripe_price_id_snapshot', 'file_key_snapshot',
        'file_revision_snapshot', 'file_sha256_snapshot',
        'file_size_bytes_snapshot',
    )

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    creation_key = models.UUIDField(unique=True, editable=False)
    product = models.ForeignKey(DigitalProduct, on_delete=models.PROTECT, related_name='orders')
    environment = models.CharField(max_length=4, choices=DigitalProduct.StripeEnvironment.choices)
    state = models.CharField(max_length=20, choices=State.choices, default=State.CREATED)
    product_name_snapshot = models.CharField(max_length=180)
    product_version_snapshot = models.CharField(max_length=40)
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default='MXN')
    delivery_terms_snapshot = models.TextField()
    stripe_product_id_snapshot = models.CharField(max_length=100, blank=True)
    stripe_price_id_snapshot = models.CharField(max_length=100, blank=True)
    file_key_snapshot = models.CharField(max_length=180)
    # B-02A no dispone aún de un objeto privado versionado. Vacío significa no verificable.
    file_revision_snapshot = models.CharField(max_length=180, blank=True)
    file_sha256_snapshot = models.CharField(max_length=64, blank=True)
    # B-02B: los registros anteriores carecen de una versión privada verificable.
    file_size_bytes_snapshot = models.PositiveBigIntegerField(null=True, blank=True)
    buyer_email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_reason = models.CharField(max_length=80, blank=True)
    objects = OrderQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=['state', 'created_at'], name='store_order_state_created_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(amount_minor__gt=0), name='store_order_positive_amount'),
            models.CheckConstraint(condition=Q(currency='MXN'), name='store_order_mxn_only'),
            models.CheckConstraint(condition=Q(environment__in=['test', 'live']), name='store_order_valid_environment'),
            models.CheckConstraint(condition=Q(file_size_bytes_snapshot__isnull=True) | Q(file_size_bytes_snapshot__gt=0), name='store_order_file_size_positive'),
            models.CheckConstraint(condition=Q(state__in=['created', 'awaiting_payment', 'paid', 'closed_unpaid', 'review']), name='store_order_valid_state'),
            models.CheckConstraint(condition=~Q(state='paid') | Q(paid_at__isnull=False), name='store_order_paid_has_date'),
            models.CheckConstraint(condition=~Q(state='closed_unpaid') | Q(closed_at__isnull=False), name='store_order_closed_has_date'),
        ]

    def save(self, *args, **kwargs):
        creating = self._state.adding
        if self.pk:
            original = type(self).objects.get(pk=self.pk)
            if any(getattr(self, field) != getattr(original, field) for field in self.IMMUTABLE_FIELDS):
                raise ValidationError('La fotografía comercial de la orden no puede modificarse.')
            if any(getattr(self, field) != getattr(original, field) for field in
                   ('state', 'paid_at', 'closed_at', 'closed_reason')):
                raise ValidationError('El estado de la orden requiere el servicio transaccional.')
        elif self.state != self.State.CREATED or self.paid_at or self.closed_at or self.closed_reason:
            raise ValidationError('B-02A solo permite crear órdenes en estado CREATED.')
        self.full_clean(validate_unique=False, validate_constraints=False)
        with transaction.atomic():
            super().save(*args, **kwargs)
            if creating and connection.vendor != 'postgresql':
                OrderAuditEvent.objects.create(
                    order=self, operation_id=uuid.uuid4(), subject=OrderAuditEvent.Subject.ORDER,
                    actor=OrderAuditEvent.Actor.SYSTEM, action='created',
                    to_state=self.State.CREATED, correlation_id=self.creation_key,
                )


class PaymentAttempt(models.Model):
    class State(models.TextChoices):
        PREPARED = 'prepared', 'Preparado'
        SESSION_OPEN = 'session_open', 'Sesión abierta'
        PROCESSING = 'processing', 'Procesando'
        SUCCEEDED = 'succeeded', 'Exitoso'
        FAILED = 'failed', 'Fallido'
        EXPIRED = 'expired', 'Vencido'
        REVIEW = 'review', 'Revisión'

    ACTIVE_STATES = (State.PREPARED, State.SESSION_OPEN, State.PROCESSING)

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='payment_attempts')
    operation_id = models.UUIDField(unique=True, editable=False)
    request_idempotency_key = models.UUIDField(editable=False)
    attempt_number = models.PositiveSmallIntegerField()
    provider = models.CharField(max_length=16, default='stripe')
    provider_account_id = models.CharField(max_length=100)
    environment = models.CharField(max_length=4, choices=DigitalProduct.StripeEnvironment.choices)
    state = models.CharField(max_length=16, choices=State.choices, default=State.PREPARED)
    checkout_session_id = models.CharField(max_length=255, blank=True)
    payment_intent_id = models.CharField(max_length=255, blank=True)
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default='MXN')
    result_code = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    bound_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    objects = PaymentAttemptQuerySet.as_manager()

    class Meta:
        indexes = [
            models.Index(fields=['order', 'created_at'], name='store_att_order_created_idx'),
            models.Index(fields=['environment', 'state', 'created_at'], name='store_attempt_env_state_idx'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(attempt_number__gt=0), name='store_attempt_positive_number'),
            models.CheckConstraint(condition=Q(amount_minor__gt=0), name='store_attempt_positive_amount'),
            models.CheckConstraint(condition=Q(currency='MXN'), name='store_attempt_mxn_only'),
            models.CheckConstraint(condition=Q(environment__in=['test', 'live']), name='store_attempt_valid_environment'),
            models.CheckConstraint(condition=Q(provider='stripe'), name='store_attempt_stripe_only'),
            models.CheckConstraint(condition=~Q(provider_account_id=''), name='store_attempt_has_account'),
            models.CheckConstraint(condition=Q(state__in=['prepared', 'session_open', 'processing', 'succeeded', 'failed', 'expired', 'review']), name='store_attempt_valid_state'),
            models.UniqueConstraint(fields=['order', 'attempt_number'], name='store_attempt_order_number_unique'),
            models.UniqueConstraint(fields=['provider', 'provider_account_id', 'environment', 'request_idempotency_key'], name='store_attempt_request_unique'),
            models.UniqueConstraint(fields=['provider', 'provider_account_id', 'environment', 'checkout_session_id'], condition=~Q(checkout_session_id=''), name='store_attempt_session_unique'),
            models.UniqueConstraint(fields=['provider', 'provider_account_id', 'environment', 'payment_intent_id'], condition=~Q(payment_intent_id=''), name='store_attempt_intent_unique'),
            models.UniqueConstraint(fields=['order'], condition=Q(state__in=['prepared', 'session_open', 'processing']), name='store_attempt_one_active'),
        ]

    def clean(self):
        super().clean()
        if self.order_id and (
            self.environment != self.order.environment
            or self.amount_minor != self.order.amount_minor
            or self.currency != self.order.currency
        ):
            raise ValidationError('El intento debe coincidir con el entorno, importe y moneda de la orden.')

    def save(self, *args, **kwargs):
        creating = self._state.adding
        if self.pk:
            original = type(self).objects.get(pk=self.pk)
            if any(getattr(self, field) != getattr(original, field) for field in
                   ('order_id', 'operation_id', 'request_idempotency_key', 'attempt_number',
                    'provider', 'provider_account_id', 'environment', 'amount_minor',
                    'currency', 'state', 'completed_at', 'result_code')):
                raise ValidationError('El intento requiere el servicio transaccional.')
        elif (self.state != self.State.PREPARED or self.completed_at or self.result_code
              or self.checkout_session_id or self.payment_intent_id or self.bound_at):
            raise ValidationError('B-02A solo permite preparar intentos sin referencias externas.')
        if self.order_id and not self.pk and Order.objects.get(pk=self.order_id).state not in (
            Order.State.CREATED, Order.State.AWAITING_PAYMENT
        ):
            raise ValidationError('No se permiten intentos nuevos en una orden cerrada.')
        self.full_clean(validate_unique=False, validate_constraints=False)
        with transaction.atomic():
            super().save(*args, **kwargs)
            if creating and connection.vendor != 'postgresql':
                OrderAuditEvent.objects.create(
                    order=self.order, attempt=self, operation_id=uuid.uuid4(),
                    subject=OrderAuditEvent.Subject.ATTEMPT,
                    actor=OrderAuditEvent.Actor.SYSTEM, action='prepared',
                    to_state=self.State.PREPARED, correlation_id=self.operation_id,
                )


class CheckoutRequest(models.Model):
    """Una solicitud externa por intento; nunca representa pago confirmado."""

    class State(models.TextChoices):
        CALLING = 'calling', 'Solicitud iniciada'
        UNCERTAIN = 'uncertain', 'Resultado incierto'
        BOUND = 'bound', 'Sesión vinculada'

    attempt = models.OneToOneField(PaymentAttempt, on_delete=models.PROTECT, related_name='checkout_request')
    parameters_sha256 = models.CharField(max_length=64, validators=[RegexValidator(r'\A[0-9a-f]{64}\Z')])
    state = models.CharField(max_length=12, choices=State.choices, default=State.CALLING)
    session_id = models.CharField(max_length=255, blank=True)
    session_expires_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(state__in=['calling', 'uncertain', 'bound']), name='store_checkout_request_state'),
            models.CheckConstraint(condition=~Q(state='bound') | ~Q(session_id=''), name='store_checkout_bound_has_session'),
            models.CheckConstraint(condition=Q(state='bound') | Q(session_id=''), name='store_checkout_unbound_no_session'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            old = type(self).objects.get(pk=self.pk)
            if (self.attempt_id != old.attempt_id or self.parameters_sha256 != old.parameters_sha256):
                raise ValidationError('La operación de Checkout es inmutable.')
        self.full_clean()
        super().save(*args, **kwargs)


class CheckoutClosureEvidence(models.Model):
    """Immutable, sanitized provider observation; never proves a payment."""

    class Presence(models.TextChoices):
        ABSENT = 'absent', 'Explicitly absent'
        CANCELED = 'canceled', 'Canceled PaymentIntent'
        UNKNOWN = 'unknown', 'Unknown'
        INCOMPLETE = 'incomplete', 'Incomplete response'
        ERROR = 'error', 'Provider query error'

    class Result(models.TextChoices):
        OBSERVED = 'observed', 'Observed'
        CLOSED = 'closed', 'Closed unpaid'
        REVIEW = 'review', 'Requires review'

    source_key = models.UUIDField(unique=True)
    order = models.ForeignKey('Order', on_delete=models.PROTECT)
    attempt = models.ForeignKey('PaymentAttempt', on_delete=models.PROTECT)
    checkout_request = models.ForeignKey('CheckoutRequest', on_delete=models.PROTECT)
    provider_account_id = models.CharField(max_length=100)
    environment = models.CharField(max_length=4)
    session_id = models.CharField(max_length=255)
    session_status = models.CharField(max_length=20)
    session_payment_status = models.CharField(max_length=20)
    pi_presence = models.CharField(max_length=12, choices=Presence.choices)
    payment_intent_id = models.CharField(max_length=255, blank=True)
    intent_status = models.CharField(max_length=20, blank=True)
    intent_amount_minor = models.PositiveBigIntegerField(null=True, blank=True)
    intent_amount_received = models.PositiveBigIntegerField(null=True, blank=True)
    intent_amount_capturable = models.PositiveBigIntegerField(null=True, blank=True)
    intent_currency = models.CharField(max_length=3, blank=True)
    charge_scan_complete = models.BooleanField(default=False)
    charge_count = models.PositiveIntegerField(null=True, blank=True)
    charge_facts_sha256 = models.CharField(max_length=64, blank=True)
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    price_id = models.CharField(max_length=100)
    product_id = models.CharField(max_length=100)
    quantity = models.PositiveSmallIntegerField()
    source = models.CharField(max_length=40)
    result = models.CharField(max_length=12, choices=Result.choices, default=Result.OBSERVED)
    reason_code = models.CharField(max_length=80, blank=True)
    checked_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['order', 'checked_at'], name='store_close_order_checked_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(environment='test'),
                                   name='store_close_test_only'),
            models.CheckConstraint(condition=Q(pi_presence__in=[
                'absent', 'canceled', 'unknown', 'incomplete', 'error']),
                name='store_close_presence_valid'),
            models.CheckConstraint(condition=Q(result__in=['observed', 'closed', 'review']),
                                   name='store_close_result_valid'),
            models.CheckConstraint(condition=Q(amount_minor__gt=0, quantity=1, currency='MXN'),
                                   name='store_close_terms_valid'),
        ]

    def save(self, *args, **kwargs):
        raise ValidationError('La evidencia negativa requiere la operación financiera restringida.')

    def delete(self, *args, **kwargs):
        raise ValidationError('La evidencia negativa es persistente.')


class PaymentProviderEvent(models.Model):
    """Recepción autenticada. No constituye autorización de pago."""

    class State(models.TextChoices):
        VERIFIED = 'verified', 'Firma verificada'
        PENDING = 'pending_reconciliation', 'Pendiente de conciliación'
        CONTRADICTION = 'contradiction', 'Contradicción'
        APPLIED = 'applied', 'Aplicado por incremento posterior'
        CORROBORATED = 'corroborated', 'Corroboración posterior'

    provider = models.CharField(max_length=16, default='stripe')
    provider_account_id = models.CharField(max_length=100)
    environment = models.CharField(max_length=4, choices=DigitalProduct.StripeEnvironment.choices)
    external_event_id = models.CharField(max_length=255)
    event_type = models.CharField(max_length=100)
    external_object_id = models.CharField(max_length=255)
    raw_sha256 = models.CharField(max_length=64)
    provider_created_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField()
    state = models.CharField(max_length=24, choices=State.choices, default=State.VERIFIED)
    reason_code = models.CharField(max_length=80, blank=True)
    order = models.ForeignKey(Order, null=True, blank=True, on_delete=models.PROTECT, related_name='provider_events')
    attempt = models.ForeignKey(PaymentAttempt, null=True, blank=True, on_delete=models.PROTECT, related_name='provider_events')
    claimed_operation_id = models.UUIDField(null=True, blank=True)
    claimed_order_public_id = models.UUIDField(null=True, blank=True)
    claimed_payment_intent_id = models.CharField(max_length=255, blank=True)
    claimed_amount_minor = models.PositiveBigIntegerField(null=True, blank=True)
    claimed_currency = models.CharField(max_length=3, blank=True)
    claimed_payment_status = models.CharField(max_length=24, blank=True)
    conflict_count = models.PositiveIntegerField(default=0)
    retry_count = models.PositiveIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    IMMUTABLE_FIELDS = ('provider', 'provider_account_id', 'environment', 'external_event_id',
        'event_type', 'external_object_id', 'raw_sha256', 'provider_created_at',
        'verified_at', 'claimed_operation_id', 'claimed_order_public_id',
        'claimed_payment_intent_id', 'claimed_amount_minor', 'claimed_currency',
        'claimed_payment_status')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['provider', 'provider_account_id', 'environment', 'external_event_id'], name='store_provider_event_identity_unique'),
            models.CheckConstraint(condition=Q(provider='stripe'), name='store_provider_event_stripe_only'),
            models.CheckConstraint(condition=Q(environment__in=['test', 'live']), name='store_provider_event_environment'),
            models.CheckConstraint(condition=Q(state__in=['verified', 'pending_reconciliation', 'contradiction', 'applied', 'corroborated']), name='store_provider_event_state'),
        ]
        indexes = [models.Index(fields=['state', 'received_at'], name='store_event_state_received_idx')]

    def save(self, *args, **kwargs):
        if self.pk:
            old = type(self).objects.get(pk=self.pk)
            if any(getattr(self, field) != getattr(old, field) for field in self.IMMUTABLE_FIELDS):
                raise ValidationError('La evidencia autenticada es inmutable.')
        self.full_clean(validate_unique=False, validate_constraints=False)
        super().save(*args, **kwargs)


class FinancialVerificationQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError('La verificación financiera requiere la operación restringida.')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('La verificación financiera requiere la operación restringida.')

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError('La verificación financiera requiere la operación restringida.')

    def delete(self):
        raise ValidationError('La verificación financiera es persistente.')


class FinancialVerification(models.Model):
    """Hechos saneados consultados al proveedor; no es por sí sola un derecho."""

    class State(models.TextChoices):
        PENDING_DELIVERY = 'pending_delivery', 'Pago observado, entrega pendiente'
        READY = 'ready', 'Archivo verificado para concesión'
        REVIEW = 'review', 'Revisión'
        APPLIED = 'applied', 'Concesión aplicada'

    source_key = models.UUIDField(unique=True)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='financial_verifications')
    attempt = models.ForeignKey(PaymentAttempt, on_delete=models.PROTECT, related_name='financial_verifications')
    provider_event = models.ForeignKey(PaymentProviderEvent, null=True, blank=True,
        on_delete=models.PROTECT, related_name='financial_verifications')
    provider_account_id = models.CharField(max_length=100)
    environment = models.CharField(max_length=4, choices=DigitalProduct.StripeEnvironment.choices)
    session_id = models.CharField(max_length=255)
    payment_intent_id = models.CharField(max_length=255)
    success_event_id = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_at_source = models.CharField(max_length=60, blank=True)
    capture_method = models.CharField(max_length=24, null=True, blank=True)
    session_status = models.CharField(max_length=20, null=True, blank=True)
    session_payment_status = models.CharField(max_length=20, null=True, blank=True)
    intent_status = models.CharField(max_length=20, null=True, blank=True)
    intent_amount_received = models.PositiveBigIntegerField(null=True, blank=True)
    amount_capturable = models.PositiveBigIntegerField(null=True, blank=True)
    charge_id = models.CharField(max_length=255, null=True, blank=True)
    charge_payment_intent_id = models.CharField(max_length=255, null=True, blank=True)
    charge_account_id = models.CharField(max_length=100, null=True, blank=True)
    charge_environment = models.CharField(max_length=4, null=True, blank=True)
    charge_captured = models.BooleanField(null=True, blank=True)
    charge_amount_minor = models.PositiveBigIntegerField(null=True, blank=True)
    charge_amount_captured = models.PositiveBigIntegerField(null=True, blank=True)
    charge_currency = models.CharField(max_length=3, null=True, blank=True)
    charge_amount_refunded = models.PositiveBigIntegerField(null=True, blank=True)
    charge_disputed = models.BooleanField(null=True, blank=True)
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    price_id = models.CharField(max_length=100)
    product_id = models.CharField(max_length=100)
    quantity = models.PositiveSmallIntegerField()
    state = models.CharField(max_length=20, choices=State.choices)
    reason_code = models.CharField(max_length=80, blank=True)
    checked_at = models.DateTimeField()
    applied_at = models.DateTimeField(null=True, blank=True)
    objects = FinancialVerificationQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=['state', 'checked_at'], name='store_fin_state_checked_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(environment__in=['test', 'live']), name='store_fin_environment'),
            models.CheckConstraint(condition=Q(state__in=['pending_delivery', 'ready', 'review', 'applied']), name='store_fin_state'),
            models.CheckConstraint(condition=Q(amount_minor__gt=0), name='store_fin_amount_positive'),
            models.CheckConstraint(condition=Q(currency='MXN'), name='store_fin_mxn'),
            models.CheckConstraint(condition=Q(quantity=1), name='store_fin_one_item'),
            models.CheckConstraint(condition=Q(capture_method__isnull=True) |
                Q(capture_method='automatic_async'), name='store_fin_capture_method'),
            models.CheckConstraint(condition=Q(state='review') | (Q(paid_at__isnull=False) & ~Q(success_event_id='')),
                name='store_fin_success_has_time'),
            models.CheckConstraint(condition=(Q(paid_at__isnull=True) & Q(paid_at_source='')) |
                (Q(paid_at__isnull=False) & Q(paid_at_source='stripe_pi_succeeded_event_created')),
                name='store_fin_time_source'),
            models.UniqueConstraint(fields=['attempt'], condition=Q(state='applied'), name='store_fin_one_applied_attempt'),
            models.UniqueConstraint(fields=['order'], condition=Q(state='ready'), name='store_fin_one_ready_order'),
        ]

    def save(self, *args, **kwargs):
        raise ValidationError('La verificación financiera requiere la operación restringida.')

    def delete(self, *args, **kwargs):
        raise ValidationError('La verificación financiera es persistente.')


class FinancialInvestigation(models.Model):
    """Solicitud y resultado operativo; nunca es una autorización de pago."""

    class Kind(models.TextChoices):
        INVESTIGATE = 'investigate', 'Investigar'
        HOLD = 'hold', 'Reservar'
        RESOLUTION = 'resolution', 'Resolución financiera'
        INCIDENT = 'incident', 'Incidencia posterior'

    class State(models.TextChoices):
        REQUESTED = 'requested', 'Solicitada'
        CLAIMED = 'claimed', 'En investigación'
        PENDING = 'pending', 'Evidencia pendiente'
        REVIEW = 'review', 'Revisión necesaria'
        COMPLETED = 'completed', 'Concluida'

    request_key = models.UUIDField(unique=True)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    state = models.CharField(max_length=12, choices=State.choices, default=State.REQUESTED)
    order = models.ForeignKey('Order', null=True, blank=True, on_delete=models.PROTECT,
                              related_name='financial_investigations')
    provider_event = models.ForeignKey('PaymentProviderEvent', null=True, blank=True,
                                       on_delete=models.PROTECT, related_name='investigations')
    original_verification = models.ForeignKey('FinancialVerification', null=True, blank=True,
                                              on_delete=models.PROTECT, related_name='investigated_as_original')
    result_verification = models.ForeignKey('FinancialVerification', null=True, blank=True,
                                            on_delete=models.PROTECT, related_name='investigated_as_result')
    requested_by = models.ForeignKey('auth.User', null=True, blank=True, on_delete=models.PROTECT,
                                     related_name='financial_investigations')
    reason_code = models.CharField(max_length=80)
    result_code = models.CharField(max_length=80, blank=True)
    hold_active = models.BooleanField(default=False)
    requested_at = models.DateTimeField(auto_now_add=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    retry_count = models.PositiveIntegerField(default=0)

    class Meta:
        permissions = [
            ('request_financial_investigation', 'Puede solicitar una investigación financiera'),
            ('reserve_financial_operation', 'Puede reservar una operación financiera'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(Q(kind='hold', order__isnull=False, provider_event__isnull=True) |
                           Q(kind='resolution', order__isnull=False, provider_event__isnull=True,
                             original_verification__isnull=False, result_verification__isnull=False) |
                           (Q(kind='investigate') &
                            ((Q(order__isnull=False) & Q(provider_event__isnull=True)) |
                             (Q(order__isnull=True) & Q(provider_event__isnull=False)))) |
                           Q(kind='incident', order__isnull=False)),
                name='store_fin_investigation_target'),
            models.UniqueConstraint(fields=['order'], condition=Q(kind='hold', hold_active=True),
                                    name='store_fin_one_active_hold'),
            models.UniqueConstraint(fields=['order', 'reason_code'],
                condition=Q(kind='investigate', order__isnull=False,
                            state__in=['requested', 'claimed', 'pending']),
                name='store_fin_one_open_order_investigation'),
            models.UniqueConstraint(fields=['provider_event', 'reason_code'],
                condition=Q(kind='investigate', provider_event__isnull=False,
                            state__in=['requested', 'claimed', 'pending']),
                name='store_fin_one_open_event_investigation'),
        ]
        indexes = [models.Index(fields=['state', 'requested_at'], name='store_fin_inv_queue_idx')]


class FinancialInvestigationObservation(models.Model):
    """Append-only history of each restricted investigation attempt."""

    investigation = models.ForeignKey(FinancialInvestigation, on_delete=models.PROTECT,
                                      related_name='observations')
    attempt_number = models.PositiveIntegerField()
    state = models.CharField(max_length=12, choices=FinancialInvestigation.State.choices)
    result_code = models.CharField(max_length=80)
    verification = models.ForeignKey(FinancialVerification, null=True, blank=True,
                                     on_delete=models.PROTECT, related_name='investigation_observations')
    observed_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['investigation', 'attempt_number'],
                                               name='store_fin_one_observation_attempt')]


class CheckoutDeliveryIdentityQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError('La evidencia de identidad es inmutable.')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('La evidencia de identidad es inmutable.')

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError('La evidencia de identidad requiere la operación restringida.')

    def delete(self):
        raise ValidationError('La evidencia de identidad no puede eliminarse.')


class CheckoutDeliveryIdentity(models.Model):
    """Observación mínima de identidad; la correlación vive en la verificación."""

    class Result(models.TextChoices):
        VALID = 'valid', 'Válida'
        ABSENT = 'absent', 'Ausente'
        INVALID = 'invalid', 'Inválida'
        CONFLICT = 'conflict', 'Contradictoria'

    verification = models.ForeignKey(FinancialVerification, on_delete=models.PROTECT,
        related_name='delivery_identities')
    observation_key = models.UUIDField(unique=True, editable=False)
    email = models.EmailField(blank=True)
    source = models.CharField(max_length=48, default='stripe_session_customer_details')
    result = models.CharField(max_length=8, choices=Result.choices)
    observed_at = models.DateTimeField()
    objects = CheckoutDeliveryIdentityQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=['verification', 'observed_at'],
            name='store_id_verif_seen_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(result__in=['valid', 'absent', 'invalid', 'conflict']),
                name='store_identity_result'),
            models.CheckConstraint(condition=Q(source='stripe_session_customer_details'),
                name='store_identity_source'),
            models.CheckConstraint(condition=(Q(result__in=['valid', 'conflict']) & ~Q(email='')) |
                (Q(result__in=['absent', 'invalid']) & Q(email='')),
                name='store_identity_email_shape'),
        ]

    def save(self, *args, **kwargs):
        raise ValidationError('La evidencia de identidad requiere la operación restringida.')

    def delete(self, *args, **kwargs):
        raise ValidationError('La evidencia de identidad es inmutable.')


class OrderAuditEvent(models.Model):
    class Actor(models.TextChoices):
        SYSTEM = 'system', 'Sistema'
        ADMIN = 'admin', 'Administrador'

    class Subject(models.TextChoices):
        ORDER = 'order', 'Orden'
        ATTEMPT = 'attempt', 'Intento'

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='audit_events')
    attempt = models.ForeignKey(PaymentAttempt, null=True, blank=True, on_delete=models.PROTECT, related_name='audit_events')
    operation_id = models.UUIDField(unique=True, editable=False)
    subject = models.CharField(max_length=12, choices=Subject.choices)
    actor = models.CharField(max_length=12, choices=Actor.choices)
    actor_ref = models.CharField(max_length=80, blank=True)
    action = models.CharField(max_length=48)
    from_state = models.CharField(max_length=20, blank=True)
    to_state = models.CharField(max_length=20, blank=True)
    reason = models.CharField(max_length=200, blank=True)
    correlation_id = models.UUIDField(null=True, blank=True)
    occurred_at = models.DateTimeField(auto_now_add=True)
    objects = AuditEventQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=['order', 'occurred_at'], name='store_audit_order_date_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(actor__in=['system', 'admin']), name='store_audit_valid_actor'),
            models.CheckConstraint(condition=Q(subject__in=['order', 'attempt']), name='store_audit_valid_subject'),
            models.CheckConstraint(condition=Q(subject='order') | Q(attempt__isnull=False), name='store_audit_attempt_required'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Los eventos de auditoría son inmutables.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Los eventos de auditoría no pueden eliminarse.')


class DeliveryEntitlementQuerySet(models.QuerySet):
    """B-02B solo define el derecho; sus cambios operativos llegan en B-03 a B-06."""

    def update(self, **kwargs):
        raise ValidationError('Los derechos todavía no admiten modificaciones operativas.')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('Los derechos todavía no admiten modificaciones operativas.')

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError('Los derechos requieren una concesión transaccional auditada.')

    def delete(self):
        raise ValidationError('Los derechos no pueden eliminarse.')


class DeliveryEntitlement(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Activo'
        SUSPENDED = 'suspended', 'Suspendido'
        REVOKED = 'revoked', 'Revocado'

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name='delivery_entitlement')
    source_attempt = models.OneToOneField(
        PaymentAttempt, on_delete=models.PROTECT, related_name='delivery_entitlement',
    )
    grant_correlation_id = models.UUIDField(unique=True, editable=False)
    environment = models.CharField(max_length=4, choices=DigitalProduct.StripeEnvironment.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    paid_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    file_object_identifier = models.CharField(max_length=180)
    file_version_id = models.CharField(max_length=180)
    file_sha256 = models.CharField(
        max_length=64, validators=[RegexValidator(r'\A[0-9a-f]{64}\Z', 'Indica un SHA-256 hexadecimal en minúsculas.')],
    )
    file_size_bytes = models.PositiveBigIntegerField()
    download_limit = models.PositiveSmallIntegerField(default=3)
    successful_downloads = models.PositiveSmallIntegerField(default=0)
    suspended_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    status_reason_code = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = DeliveryEntitlementQuerySet.as_manager()

    class Meta:
        indexes = [
            models.Index(fields=['environment', 'status', 'expires_at'], name='store_ent_env_status_exp_idx'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(environment__in=['test', 'live']), name='store_ent_valid_environment'),
            models.CheckConstraint(condition=Q(status__in=['active', 'suspended', 'revoked']), name='store_ent_valid_status'),
            models.CheckConstraint(condition=Q(download_limit=3), name='store_ent_three_downloads'),
            models.CheckConstraint(condition=Q(successful_downloads__gte=0, successful_downloads__lte=3), name='store_ent_download_range'),
            models.CheckConstraint(condition=Q(file_size_bytes__gt=0), name='store_ent_positive_file_size'),
            models.CheckConstraint(condition=~Q(file_object_identifier=''), name='store_ent_has_object'),
            models.CheckConstraint(condition=~Q(file_version_id=''), name='store_ent_has_version'),
            models.CheckConstraint(condition=Q(file_sha256__regex=r'^[0-9a-f]{64}$'), name='store_ent_valid_sha256'),
            models.CheckConstraint(condition=Q(expires_at__gt=models.F('paid_at')), name='store_ent_positive_term'),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.order_id and self.source_attempt_id:
            order = self.order
            attempt = self.source_attempt
            if order.state != Order.State.PAID or order.paid_at is None:
                errors['order'] = 'El derecho requiere una orden pagada y verificada.'
            if attempt.order_id != order.pk or attempt.state != PaymentAttempt.State.SUCCEEDED:
                errors['source_attempt'] = 'El intento confirmado debe pertenecer a la orden.'
            if self.environment != order.environment or self.environment != attempt.environment:
                errors['environment'] = 'El entorno debe coincidir con orden e intento.'
            if self.paid_at != order.paid_at:
                errors['paid_at'] = 'La vigencia comienza en el pago efectivo de la orden.'
            if self.file_object_identifier != order.file_key_snapshot or not order.file_revision_snapshot:
                errors['file_object_identifier'] = 'La orden requiere un objeto privado versionado.'
            if self.file_version_id != order.file_revision_snapshot:
                errors['file_version_id'] = 'La versión debe coincidir con la orden.'
            if self.file_sha256 != order.file_sha256_snapshot:
                errors['file_sha256'] = 'El digest debe coincidir con la orden.'
            if self.file_size_bytes != order.file_size_bytes_snapshot:
                errors['file_size_bytes'] = 'El tamaño debe coincidir con la orden.'
        if self.paid_at and self.expires_at != self.paid_at + timedelta(hours=336):
            errors['expires_at'] = 'El vencimiento debe ser exactamente 336 horas después del pago.'
        if self._state.adding and (self.status != self.Status.ACTIVE or self.successful_downloads != 0
                                   or self.suspended_at or self.revoked_at or self.status_reason_code):
            errors['status'] = 'B-02B solo define el estado inicial sin operaciones administrativas.'
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('Los derechos todavía no admiten modificaciones operativas.')
        self.full_clean()
        with transaction.atomic():
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Los derechos no pueden eliminarse.')


class DeliveryAccess(models.Model):
    """Enlace rotativo para un derecho financiero ya concedido."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    entitlement = models.OneToOneField(DeliveryEntitlement, on_delete=models.PROTECT, related_name='browser_access')
    email = models.EmailField()
    token_generation = models.PositiveIntegerField(default=1)
    emailed_generation = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    last_emailed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return str(self.public_id)


class DeliveryDownloadAttempt(models.Model):
    class State(models.TextChoices):
        RESERVED = 'reserved', 'Reserva activa'
        COMPLETED = 'completed', 'Descarga completada'
        INTERRUPTED = 'interrupted', 'Descarga interrumpida'

    access = models.ForeignKey(DeliveryAccess, on_delete=models.PROTECT, related_name='download_attempts')
    state = models.CharField(max_length=12, choices=State.choices, default=State.RESERVED)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)


class DeliveryRecoveryRequest(models.Model):
    class DeliveryState(models.TextChoices):
        NONE = 'none', 'Sin aviso'
        PENDING = 'pending', 'Pendiente de envío'
        SENDING = 'sending', 'En envío'
        SENT = 'sent', 'Enviado'
        SUPERSEDED = 'superseded', 'Sustituido o no elegible'

    email_sha256 = models.CharField(max_length=64)
    source_sha256 = models.CharField(max_length=64)
    accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    delivery_state = models.CharField(max_length=12, choices=DeliveryState.choices,
                                      default=DeliveryState.NONE)
    send_attempts = models.PositiveSmallIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    last_result_code = models.CharField(max_length=40, blank=True)
    claim_key = models.UUIDField(null=True, blank=True, editable=False)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['email_sha256', 'created_at'], name='store_deliv_email_s_1c8c09_idx'),
                   models.Index(fields=['source_sha256', 'created_at'], name='store_deliv_source__b1015a_idx'),
                   models.Index(fields=['delivery_state', 'last_attempt_at'],
                                name='store_recovery_outbox_idx')]


class DeliveryRecoveryItem(models.Model):
    """Generación de un derecho incluida en una solicitud; nunca almacena el token."""

    request = models.ForeignKey(DeliveryRecoveryRequest, on_delete=models.PROTECT,
                                related_name='items')
    access = models.ForeignKey(DeliveryAccess, on_delete=models.PROTECT,
                               related_name='recovery_items')
    generation = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['request', 'access'],
                                               name='store_recovery_one_item_per_access')]
