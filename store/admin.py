import uuid

from django.contrib import admin
from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.html import format_html_join

from .delivery_services import active_reservation_cutoff, download_counts
from .financial_exception_codes import classify_exception
from .file_versions import register_uploaded_version
from .catalog_sync import CatalogSyncPending, sync_test_catalog
from .commercial_reference import format_commercial_reference, parse_commercial_reference
from .admin_display import monetary_amount, recorded_environment
from .admin_presentation import (FIELD_LABELS, MODEL_LABELS, admin_reference,
                                 labeled_column, labeled_filter)
from .models import (CheckoutClosureEvidence, CheckoutRequest, DeliveryAccess, DeliveryDownloadAttempt,
    DeliveryEntitlement, DeliveryRecoveryItem, DeliveryRecoveryRequest, DigitalProduct, FinancialInvestigation,
    FinancialInvestigationObservation, FinancialVerification,
    Order, PaymentAttempt, PaymentProviderEvent)


class DigitalProductAdminForm(forms.ModelForm):
    commercial_file = forms.FileField(
        label='Nueva versión del archivo comercial', required=False,
        help_text='PDF, XLSX o ZIP, máximo 50 MB. Cada carga conserva las versiones anteriores.',
    )

    class Meta:
        model = DigitalProduct
        fields = '__all__'

    def clean_commercial_file(self):
        uploaded = self.cleaned_data.get('commercial_file')
        if uploaded:
            suffix = uploaded.name.rsplit('.', 1)[-1].lower() if '.' in uploaded.name else ''
            if suffix not in {'pdf', 'xlsx', 'zip'} or not 0 < uploaded.size <= 50 * 1024 * 1024:
                raise forms.ValidationError('Carga un PDF, XLSX o ZIP de hasta 50 MB.')
            prefix = uploaded.read(4)
            uploaded.seek(0)
            if not (prefix.startswith(b'%PDF') if suffix == 'pdf' else prefix.startswith(b'PK')):
                raise forms.ValidationError('El contenido no coincide con el formato del archivo.')
        return uploaded


class StorePresentationMixin:
    def get_list_display(self, request):
        checker = getattr(self, 'can_view_related_record', None)
        can_view = (lambda target: checker(request, target)) if checker else None
        return tuple(labeled_column(field, FIELD_LABELS[field], can_view=can_view)
                     if isinstance(field, str) and field in FIELD_LABELS else field
                     for field in super().get_list_display(request))

    def get_list_filter(self, request):
        return tuple(labeled_filter(self.model, field, FIELD_LABELS[field])
                     if isinstance(field, str) and field in FIELD_LABELS else field
                     for field in super().get_list_filter(request))

    def changelist_view(self, request, extra_context=None):
        title = MODEL_LABELS[self.model][1]
        return super().changelist_view(request, {**(extra_context or {}), 'title': title})

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        singular = MODEL_LABELS[self.model][0]
        title = f'Detalle de {singular.lower()}' if object_id else f'Añadir {singular.lower()}'
        return super().changeform_view(
            request, object_id, form_url, {**(extra_context or {}), 'title': title})

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        for field_name, field in form.base_fields.items():
            if field_name in FIELD_LABELS:
                field.label = FIELD_LABELS[field_name]
        return form


class DigitalProductAdmin(StorePresentationMixin, admin.ModelAdmin):
    form = DigitalProductAdminForm
    change_form_template = 'admin/store/digitalproduct/change_form.html'
    list_display = ('name', 'version', 'price', 'currency', 'product_environment',
                    'status', 'commercial_status', 'published_at', 'updated_at')
    list_filter = ('status', 'currency', 'stripe_environment')
    search_fields = ('name', 'slug', 'summary', 'stripe_product_id')
    prepopulated_fields = {'slug': ('name',)}
    autocomplete_fields = ('image',)
    readonly_fields = ('created_at', 'updated_at', 'published_at', 'sellable_file_version', 'commercial_status')
    fields = (
        'name', 'slug', 'summary', 'description', 'benefits', 'image', 'status',
        'version', 'software_requirements', 'contents', 'delivery_terms',
        'price', 'currency', 'private_file_key', 'commercial_file', 'sellable_file_version',
        'commercial_status', 'stripe_environment',
        'stripe_product_id', 'stripe_price_id',
        'published_at', 'created_at', 'updated_at',
    )
    actions = ('retire_selected', 'prepare_test_sale')

    @admin.display(description='Ambiente Stripe del producto', ordering='stripe_environment')
    def product_environment(self, product):
        return recorded_environment(product.stripe_environment)

    @admin.display(description='Disponibilidad comercial')
    def commercial_status(self, product):
        if not product or not product.pk:
            return 'Guarda el borrador y carga el archivo.'
        if product.status != 'published':
            return 'Borrador o retirado'
        if not product.sellable_file_version_id:
            return 'Pendiente de archivo verificado'
        if not (product.stripe_environment == 'test' and product.stripe_product_id and product.stripe_price_id):
            return 'Pendiente de precio Stripe TEST'
        return 'Preparado para Checkout TEST'

    def save_model(self, request, obj, form, change):
        old_price = DigitalProduct.objects.get(pk=obj.pk).price if change else None
        if change and old_price != obj.price:
            obj.stripe_price_id = ''
        super().save_model(request, obj, form, change)
        uploaded = form.cleaned_data.get('commercial_file')
        if uploaded:
            version = register_uploaded_version(product=obj, uploaded_file=uploaded)
            self.message_user(request, f'Versión privada {version.pk} verificada y seleccionada.', messages.SUCCESS)

    def get_urls(self):
        custom = [path('<path:object_id>/preview/', self.admin_site.admin_view(self.preview), name='store_digitalproduct_preview')]
        return custom + super().get_urls()

    def preview(self, request, object_id):
        product = get_object_or_404(DigitalProduct.objects.select_related('image'), pk=object_id)
        if not self.has_view_or_change_permission(request, product):
            raise Http404
        response = render(request, 'store/detail.html', {'product': product, 'preview': True})
        response['Cache-Control'] = 'private, no-store'
        return response

    @admin.action(description='Retirar productos seleccionados', permissions=['change'])
    def retire_selected(self, request, queryset):
        for product in queryset:
            product.status = 'retired'
            product.save()

    @admin.action(description='Preparar venta y precio Stripe TEST', permissions=['change'])
    def prepare_test_sale(self, request, queryset):
        for product in queryset:
            try:
                sync_test_catalog(product.pk)
            except CatalogSyncPending as exc:
                self.message_user(request, f'{product.name}: {exc}', messages.WARNING)
            else:
                self.message_user(request, f'{product.name}: precio TEST verificado.', messages.SUCCESS)


class RelatedAdminMixin(StorePresentationMixin):
    presentation_fields = set(FIELD_LABELS)

    def can_view_related_record(self, request, target):
        if request is None or target is None:
            return False
        model_admin = self.admin_site._registry.get(type(target))
        return (model_admin is not None
                and model_admin.has_view_or_change_permission(request, target)
                and model_admin.get_queryset(request).filter(pk=target.pk).exists())

    def get_object(self, request, object_id, from_field=None):
        obj = super().get_object(request, object_id, from_field)
        if obj is not None:
            obj._admin_relation_request = request
        return obj

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if obj is None:
            return tuple(fields)
        labeled = tuple(f'admin_{field.name}' for field in self.model._meta.fields
                        if field.name in self.presentation_fields)
        return tuple(fields) + ('related_records',) + labeled

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if obj is None:
            return fieldsets
        seen = set()
        result = []
        for title, options in fieldsets:
            visible = []
            for field in options.get('fields', ()):
                if isinstance(field, (tuple, list)):
                    mapped = tuple(f'admin_{item}' if item in self.presentation_fields else item
                                   for item in field)
                    mapped = tuple(item for item in mapped if item not in seen)
                    seen.update(mapped)
                    if mapped:
                        visible.append(mapped)
                else:
                    mapped = f'admin_{field}' if field in self.presentation_fields else field
                    if mapped not in seen:
                        visible.append(mapped)
                        seen.add(mapped)
            result.append((title, {**options, 'fields': tuple(visible)}))
        return tuple(result)

    @admin.display(description='Registros relacionados')
    def related_records(self, obj):
        request = getattr(obj, '_admin_relation_request', None)
        if request is None:
            return 'Sin contexto autorizado'
        targets = []
        if isinstance(obj, Order):
            targets += list(PaymentAttempt.objects.filter(order=obj).order_by('pk'))
            targets += list(CheckoutRequest.objects.filter(attempt__order=obj).order_by('pk'))
            targets += list(PaymentProviderEvent.objects.filter(order=obj).order_by('pk'))
            targets += list(FinancialVerification.objects.filter(order=obj).order_by('pk'))
            targets += list(FinancialInvestigation.objects.filter(order=obj).order_by('pk'))
            targets += list(CheckoutClosureEvidence.objects.filter(order=obj).order_by('pk'))
            targets += list(DeliveryEntitlement.objects.filter(order=obj).order_by('pk'))
            targets += list(DeliveryAccess.objects.filter(entitlement__order=obj).order_by('pk'))
            targets += list(DeliveryRecoveryRequest.objects.filter(
                items__access__entitlement__order=obj).distinct().order_by('pk'))
        elif isinstance(obj, PaymentAttempt):
            targets = [obj.order]
            targets += list(CheckoutRequest.objects.filter(attempt=obj))
            targets += list(PaymentProviderEvent.objects.filter(attempt=obj).order_by('pk'))
            targets += list(FinancialVerification.objects.filter(attempt=obj).order_by('pk'))
            targets += list(DeliveryEntitlement.objects.filter(source_attempt=obj))
        elif isinstance(obj, CheckoutRequest):
            targets = [obj.attempt, obj.attempt.order]
        elif isinstance(obj, PaymentProviderEvent):
            targets = [item for item in (obj.order, obj.attempt) if item is not None]
            targets += list(FinancialVerification.objects.filter(provider_event=obj).order_by('pk'))
            targets += list(FinancialInvestigation.objects.filter(provider_event=obj).order_by('pk'))
        elif isinstance(obj, FinancialVerification):
            targets = [item for item in (obj.order, obj.attempt, obj.provider_event)
                       if item is not None]
        elif isinstance(obj, FinancialInvestigation):
            targets = [item for item in (obj.order, obj.provider_event,
                       obj.original_verification, obj.result_verification) if item is not None]
        elif isinstance(obj, CheckoutClosureEvidence):
            targets = [obj.order, obj.attempt, obj.checkout_request]
        elif isinstance(obj, DeliveryEntitlement):
            targets = [obj.order, obj.source_attempt]
            targets += list(DeliveryAccess.objects.filter(entitlement=obj))
        elif isinstance(obj, DeliveryAccess):
            targets = [obj.entitlement, obj.entitlement.order]
            targets += list(DeliveryDownloadAttempt.objects.filter(access=obj).order_by('pk'))
            targets += list(DeliveryRecoveryRequest.objects.filter(items__access=obj)
                            .distinct().order_by('pk'))
        elif isinstance(obj, DeliveryDownloadAttempt):
            targets = [obj.access, obj.access.entitlement, obj.access.entitlement.order]
        elif isinstance(obj, DeliveryRecoveryRequest):
            targets = list(DeliveryAccess.objects.filter(recovery_items__request=obj)
                           .order_by('pk'))
        links = []
        for target in targets:
            if not self.can_view_related_record(request, target):
                continue
            url = reverse(f'{self.admin_site.name}:{target._meta.app_label}_{target._meta.model_name}_change',
                          args=[target.pk])
            links.append((url, admin_reference(
                target, can_view=lambda related: self.can_view_related_record(request, related))))
        if not links:
            return 'Sin relaciones acreditadas o autorizadas'
        return format_html_join(', ', '<a href="{}">{}</a>', links)


def _related_display(field_name):
    def display(self, obj):
        target = getattr(obj, field_name)
        if target is None:
            return '—'
        if hasattr(target, '_meta'):
            request = getattr(obj, '_admin_relation_request', None)
            if not self.can_view_related_record(request, target):
                return 'Detalle restringido por permisos'
            return admin_reference(
                target, can_view=lambda related: self.can_view_related_record(request, related))
        choice_display = getattr(obj, f'get_{field_name}_display', None)
        return choice_display() if callable(choice_display) else target

    display.__name__ = f'admin_{field_name}'
    display.short_description = FIELD_LABELS.get(field_name, field_name.replace('_', ' ').capitalize())
    return display


for _presentation_field in RelatedAdminMixin.presentation_fields:
    setattr(RelatedAdminMixin, f'admin_{_presentation_field}', _related_display(_presentation_field))


class StoreReadOnlyAdmin(RelatedAdminMixin, admin.ModelAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class FinancialDisplayAdmin(StoreReadOnlyAdmin):
    readonly_fields = ('contract_amount', 'persistent_environment')

    @admin.display(description='Importe', ordering='amount_minor')
    def contract_amount(self, obj):
        return monetary_amount(obj.amount_minor, obj.currency)

    @admin.display(description='Ambiente del registro', ordering='environment')
    def persistent_environment(self, obj):
        return recorded_environment(obj.environment)


class OrderAdmin(FinancialDisplayAdmin):
    list_display = ('commercial_reference', 'public_id', 'product_name_snapshot', 'buyer_email', 'contract_amount',
                    'persistent_environment', 'state', 'created_at', 'paid_at')
    list_filter = ('state', 'environment', 'currency', 'created_at')
    search_fields = ('public_id', 'buyer_email', 'product_name_snapshot')
    readonly_fields = FinancialDisplayAdmin.readonly_fields + ('commercial_reference',)
    fieldsets = (
        ('Identificación', {'fields': ('commercial_reference', 'public_id', 'creation_key',
                                      'buyer_email', 'product')}),
        ('Snapshot comercial', {'fields': ('product_name_snapshot', 'product_version_snapshot',
                                          'delivery_terms_snapshot', 'file_key_snapshot',
                                          'file_revision_snapshot', 'file_sha256_snapshot',
                                          'file_size_bytes_snapshot', 'stripe_product_id_snapshot',
                                          'stripe_price_id_snapshot')}),
        ('Importe y ambiente', {'fields': ('contract_amount', 'amount_minor', 'currency',
                                         'persistent_environment', 'environment')}),
        ('Estado y fechas', {'fields': ('state', 'created_at', 'updated_at', 'paid_at',
                                      'closed_at', 'closed_reason')}),
        ('Seguimiento', {'fields': ('related_records',)}),
    )

    @admin.display(description='Referencia comercial')
    def commercial_reference(self, obj):
        return format_commercial_reference(obj.public_id) if obj and obj.pk else '—'

    def get_search_results(self, request, queryset, search_term):
        results, may_have_duplicates = super().get_search_results(
            request, queryset, search_term)
        try:
            identifier = parse_commercial_reference(search_term.strip())
        except ValueError:
            return results, may_have_duplicates
        return results | queryset.filter(public_id=identifier), may_have_duplicates


class PaymentAttemptAdmin(FinancialDisplayAdmin):
    list_display = ('order', 'attempt_number', 'state', 'provider_account_id',
                    'checkout_session_id', 'contract_amount', 'persistent_environment',
                    'created_at', 'completed_at')
    list_filter = ('state', 'environment', 'created_at')
    search_fields = ('checkout_session_id', 'payment_intent_id', 'order__buyer_email')


class CheckoutRequestAdmin(StoreReadOnlyAdmin):
    list_display = ('attempt', 'state', 'request_environment', 'started_at', 'session_expires_at')
    list_filter = ('state', 'started_at')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('attempt')

    @admin.display(description='Ambiente del intento', ordering='attempt__environment')
    def request_environment(self, obj):
        return recorded_environment(obj.attempt.environment)


class CheckoutClosureEvidenceAdmin(FinancialDisplayAdmin):
    list_display = ('order', 'attempt', 'session_id', 'pi_presence',
                    'result', 'reason_code', 'contract_amount', 'persistent_environment', 'operational_class',
                    'investigation_action', 'checked_at', 'closed_at')
    list_filter = ('pi_presence', 'result', 'checked_at')
    search_fields = ('order__public_id', 'session_id', 'payment_intent_id')
    readonly_fields = FinancialDisplayAdmin.readonly_fields + ('operational_class', 'investigation_action')

    @admin.display(description='Clasificación operativa')
    def operational_class(self, obj):
        if obj.result == CheckoutClosureEvidence.Result.REVIEW:
            return 'Contradicción: revisión financiera pendiente'
        if obj.pi_presence in ('unknown', 'incomplete', 'error'):
            return 'Evidencia temporalmente insuficiente'
        if obj.result == CheckoutClosureEvidence.Result.CLOSED:
            return 'Cierre impago acreditado'
        return 'Evidencia impaga observada; cierre pendiente'

    @admin.display(description='Seguimiento')
    def investigation_action(self, obj):
        if obj.result != CheckoutClosureEvidence.Result.REVIEW:
            return '—'
        url = reverse(f'{self.admin_site.name}:store_financialinvestigation_add')
        return format_html('<a href="{}?kind=investigate&order={}&reason_code=operator_review">'
                           'Solicitar investigación</a>', url, obj.order_id)


class PaymentProviderEventAdmin(StoreReadOnlyAdmin):
    list_display = ('external_event_id', 'event_type', 'state', 'reason_code',
                    'event_interpretation', 'claimed_amount', 'event_environment', 'verified_at')
    list_filter = ('state', 'event_type', 'environment', 'verified_at')
    search_fields = ('external_event_id', 'external_object_id')
    readonly_fields = ('claimed_amount', 'event_environment', 'event_interpretation')

    @admin.display(description='Lectura operativa')
    def event_interpretation(self, obj):
        if obj.reason_code == 'unsupported_event':
            return 'Tipo de evento no soportado; conservado para revisión, sin acreditar pago ni atribuir orden'
        if obj.state == PaymentProviderEvent.State.CORROBORATED:
            return 'Corrobora una aplicación anterior; no concede otro derecho'
        if obj.state == PaymentProviderEvent.State.APPLIED:
            return 'Participó en una aplicación financiera autorizada'
        if obj.state == PaymentProviderEvent.State.CONTRADICTION:
            return 'Contradicción: requiere investigación financiera'
        if obj.order_id is None or obj.attempt_id is None:
            return 'Sin correlación exacta con orden e intento locales'
        return 'Correlacionado; procesamiento o revisión pendiente'

    @admin.display(description='Importe declarado', ordering='claimed_amount_minor')
    def claimed_amount(self, obj):
        return monetary_amount(obj.claimed_amount_minor, obj.claimed_currency)

    @admin.display(description='Ambiente del evento', ordering='environment')
    def event_environment(self, obj):
        return recorded_environment(obj.environment)


class FinancialVerificationAdmin(FinancialDisplayAdmin):
    list_display = ('order', 'state', 'reason_code', 'exception_category',
                    'contract_amount', 'persistent_environment', 'paid_at', 'checked_at', 'applied_at')
    list_filter = ('state', 'environment', 'checked_at')
    search_fields = ('session_id', 'payment_intent_id', 'order__buyer_email')

    @admin.display(description='Clasificación')
    def exception_category(self, obj):
        return classify_exception(obj.reason_code) if obj.reason_code else '—'


class FinancialInvestigationAdminForm(forms.ModelForm):
    request_key = forms.UUIDField(widget=forms.HiddenInput)
    kind = forms.ChoiceField(label='Operación', choices=[
        (FinancialInvestigation.Kind.INVESTIGATE, 'Investigar'),
        (FinancialInvestigation.Kind.HOLD, 'Reservar'),
    ])
    reason_code = forms.ChoiceField(label='Motivo', choices=[
        ('operator_review', 'Revisión individual'),
        ('historical_hold', 'Reserva para aceptación controlada'),
        ('event_origin', 'Origen de evento no correlacionado'),
    ])

    class Meta:
        model = FinancialInvestigation
        fields = ('kind', 'order', 'provider_event', 'reason_code', 'request_key')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.fields['request_key'].initial = uuid.uuid4()

    def clean(self):
        values = super().clean()
        kind = values.get('kind')
        order = values.get('order')
        event = values.get('provider_event')
        if kind not in (FinancialInvestigation.Kind.INVESTIGATE,
                        FinancialInvestigation.Kind.HOLD):
            raise forms.ValidationError('Sólo se permiten solicitudes de investigación o reserva.')
        if (kind == FinancialInvestigation.Kind.HOLD and (not order or event)) or (
                kind == FinancialInvestigation.Kind.INVESTIGATE and bool(order) == bool(event)):
            raise forms.ValidationError('Selecciona una orden o un evento exacto.')
        return values

    def validate_unique(self):
        # The database key identifies a repeated POST; save_model returns its
        # existing row after verifying the same target and reason.
        return


class FinancialInvestigationAdmin(RelatedAdminMixin, admin.ModelAdmin):
    form = FinancialInvestigationAdminForm
    actions = None
    list_display = ('id', 'kind', 'order', 'attempt_reference', 'session_reference',
                    'investigation_environment',
                    'provider_event', 'state', 'reason_code', 'exception_category',
                    'result_code', 'hold_active', 'requested_at', 'finished_at')
    list_filter = ('kind', 'state', 'hold_active', 'requested_at')
    search_fields = ('order__public_id', 'provider_event__external_event_id')
    readonly_fields = ('request_key', 'state', 'result_code', 'hold_active',
                       'requested_by', 'requested_at', 'claimed_at', 'lease_until',
                       'finished_at', 'retry_count', 'original_verification',
                       'result_verification')

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        return tuple(field for field in fields if obj is not None or field != 'request_key')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'order', 'provider_event__attempt').prefetch_related('order__payment_attempts')

    def _attempt(self, obj):
        if obj.provider_event_id and obj.provider_event.attempt_id:
            return obj.provider_event.attempt
        if obj.order_id:
            return max(obj.order.payment_attempts.all(),
                       key=lambda attempt: attempt.attempt_number, default=None)
        return None

    @admin.display(description='Intento')
    def attempt_reference(self, obj):
        attempt = self._attempt(obj)
        return attempt.pk if attempt else '—'

    @admin.display(description='Checkout Session')
    def session_reference(self, obj):
        attempt = self._attempt(obj)
        return (attempt.checkout_session_id if attempt else
                obj.provider_event.external_object_id if obj.provider_event_id else '—')

    @admin.display(description='Ambiente de la operación')
    def investigation_environment(self, obj):
        if obj.order_id:
            return recorded_environment(obj.order.environment)
        if obj.provider_event_id:
            return recorded_environment(obj.provider_event.environment)
        return recorded_environment(None)

    @admin.display(description='Clasificación')
    def exception_category(self, obj):
        return classify_exception(obj.result_code or obj.reason_code,
                                  after_grant=obj.kind == FinancialInvestigation.Kind.INCIDENT)

    def has_add_permission(self, request):
        return request.user.has_perm('store.request_financial_investigation')

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm('store.view_financialinvestigation')

    def save_model(self, request, obj, form, change):
        if change or not self.has_add_permission(request):
            raise PermissionDenied('No se permite modificar investigaciones.')
        if obj.kind == FinancialInvestigation.Kind.HOLD and not request.user.has_perm(
                'store.reserve_financial_operation'):
            raise PermissionDenied('La reserva requiere permiso específico.')
        obj.request_key = form.cleaned_data['request_key']
        obj.requested_by = request.user
        obj.state = FinancialInvestigation.State.REQUESTED
        obj.hold_active = obj.kind == FinancialInvestigation.Kind.HOLD
        try:
            with transaction.atomic():
                super().save_model(request, obj, form, change)
        except IntegrityError:
            matching = FinancialInvestigation.objects.filter(
                request_key=obj.request_key, kind=obj.kind, order=obj.order,
                provider_event=obj.provider_event, reason_code=obj.reason_code).first()
            if matching is None and obj.kind == FinancialInvestigation.Kind.HOLD:
                matching = FinancialInvestigation.objects.filter(
                    kind='hold', order=obj.order, hold_active=True).first()
            if matching is None and obj.kind == FinancialInvestigation.Kind.INVESTIGATE:
                matching = FinancialInvestigation.objects.filter(
                    kind='investigate', order=obj.order,
                    provider_event=obj.provider_event, reason_code=obj.reason_code,
                    state__in=('requested', 'claimed', 'pending')).first()
            if matching is None:
                raise PermissionDenied('La solicitud entra en conflicto con otra operación.')
            obj.pk = matching.pk


class FinancialInvestigationObservationAdmin(StoreReadOnlyAdmin):
    list_display = ('investigation', 'attempt_number', 'state', 'result_code',
                    'verification', 'observed_at')
    list_filter = ('state', 'observed_at')
    search_fields = ('investigation__request_key', 'investigation__order__public_id')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('investigation', 'verification')


class DeliveryEntitlementAdmin(StoreReadOnlyAdmin):
    list_display = ('order_reference', 'product_snapshot', 'persisted_status', 'operational_availability', 'original_download_limit',
                    'completed_downloads', 'remaining_downloads', 'paid_at', 'expires_at')
    list_filter = ('status', 'environment', 'expires_at')
    search_fields = ('order__buyer_email', 'order__product_name_snapshot')
    readonly_fields = ('order_reference', 'product_snapshot', 'persisted_status',
                       'operational_availability', 'original_download_limit',
                       'completed_downloads', 'remaining_downloads',
                       'access_generations', 'download_history')
    fields = ('order', 'source_attempt', 'grant_correlation_id', 'environment',
              'order_reference', 'product_snapshot',
              'persisted_status', 'operational_availability', 'paid_at', 'expires_at',
              'original_download_limit', 'completed_downloads', 'remaining_downloads',
              'access_generations', 'download_history',
              'file_version_id', 'file_size_bytes', 'suspended_at', 'revoked_at',
              'status_reason_code', 'created_at', 'updated_at', 'related_records')

    def get_queryset(self, request):
        cutoff = active_reservation_cutoff(timezone.now())
        return super().get_queryset(request).select_related('order', 'browser_access').annotate(
            _completed_downloads=Count('browser_access__download_attempts',
                filter=Q(browser_access__download_attempts__state=DeliveryDownloadAttempt.State.COMPLETED),
                distinct=True),
            _active_reservations=Count('browser_access__download_attempts',
                filter=Q(browser_access__download_attempts__state=DeliveryDownloadAttempt.State.RESERVED,
                         browser_access__download_attempts__started_at__gt=cutoff),
                distinct=True),
        )

    def _usage(self, obj):
        if not hasattr(obj, '_admin_download_usage'):
            try:
                access = obj.browser_access
            except DeliveryAccess.DoesNotExist:
                access = None
            obj._admin_access_present = access is not None
            obj._admin_download_usage = (download_counts(access, now=timezone.now(),
                completed=getattr(obj, '_completed_downloads', None),
                reserved=getattr(obj, '_active_reservations', None)) if access else None)
        return obj._admin_download_usage

    @admin.display(description='Referencia comercial')
    def order_reference(self, obj):
        return format_commercial_reference(obj.order.public_id)

    @admin.display(description='Producto y versión adquiridos')
    def product_snapshot(self, obj):
        return f'{obj.order.product_name_snapshot} · {obj.order.product_version_snapshot}'

    @admin.display(description='Acceso y generaciones')
    def access_generations(self, obj):
        request = getattr(obj, '_admin_relation_request', None)
        if request is None or not self.can_view_related_record(request, obj.order):
            return 'Detalle restringido por permisos'
        try:
            access = obj.browser_access
        except DeliveryAccess.DoesNotExist:
            return 'Sin acceso registrado'
        if not self.can_view_related_record(request, access):
            return 'Detalle restringido por permisos'
        return (f'Generación actual: {access.token_generation}; '
                f'última generación avisada: {access.emailed_generation}')

    @admin.display(description='Historial de descargas')
    def download_history(self, obj):
        request = getattr(obj, '_admin_relation_request', None)
        attempt_admin = self.admin_site._registry.get(DeliveryDownloadAttempt)
        if (request is None or attempt_admin is None
                or not self.can_view_related_record(request, obj.order)):
            return 'Detalle restringido por permisos'
        try:
            access = obj.browser_access
        except DeliveryAccess.DoesNotExist:
            return 'Sin intentos de descarga'
        if not self.can_view_related_record(request, access):
            return 'Detalle restringido por permisos'
        attempts = list(attempt_admin.get_queryset(request).filter(access=access)
                        .order_by('started_at', 'pk'))
        attempts = [attempt for attempt in attempts
                    if self.can_view_related_record(request, attempt)]
        if not attempts:
            return 'Sin intentos de descarga'
        return format_html_join('<br>', '#{} · {} · inicio {} · fin {}', (
            (attempt.pk, attempt.get_state_display(), attempt.started_at,
             attempt.finished_at or 'pendiente') for attempt in attempts))

    @admin.display(description='Estado del derecho')
    def persisted_status(self, obj):
        return obj.get_status_display()

    @admin.display(description='Límite original de descargas')
    def original_download_limit(self, obj):
        return obj.download_limit

    @admin.display(description='Descargas completadas')
    def completed_downloads(self, obj):
        counts = self._usage(obj)
        return counts.completed if counts else 0

    @admin.display(description='Descargas restantes')
    def remaining_downloads(self, obj):
        counts = self._usage(obj)
        return counts.remaining if counts else obj.download_limit

    @admin.display(description='Disponibilidad operativa')
    def operational_availability(self, obj):
        counts = self._usage(obj)
        if obj.status != DeliveryEntitlement.Status.ACTIVE or obj.environment != 'test' or obj.order.state != Order.State.PAID or not obj._admin_access_present:
            return 'No utilizable'
        if obj.expires_at <= timezone.now():
            return 'Vencida'
        if counts.completed >= obj.download_limit:
            return 'Agotada'
        if counts.completed + counts.reserved >= obj.download_limit:
            return 'No utilizable (reservas activas)'
        return 'Disponible'


class DeliveryAccessAdmin(StoreReadOnlyAdmin):
    list_display = ('entitlement', 'token_generation', 'emailed_generation', 'last_emailed_at')
    list_filter = ('created_at', 'last_emailed_at')
    search_fields = ('email', 'public_id')
    fields = ('entitlement', 'token_generation', 'emailed_generation',
              'created_at', 'last_emailed_at', 'related_records')


class DeliveryDownloadAttemptAdmin(StoreReadOnlyAdmin):
    list_display = ('order_reference', 'state', 'started_at', 'finished_at')
    list_filter = ('state', 'started_at')
    search_fields = ('access__email',)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('access__entitlement__order')

    @admin.display(description='Compra')
    def order_reference(self, obj):
        return format_commercial_reference(obj.access.entitlement.order.public_id)


class DeliveryRecoveryRequestAdmin(StoreReadOnlyAdmin):
    list_display = ('created_at', 'accepted', 'delivery_state', 'send_attempts',
                    'last_attempt_at', 'last_result_code', 'sent_at')
    list_filter = ('accepted', 'delivery_state', 'created_at')
    readonly_fields = ('recovery_items',)
    fields = ('created_at', 'accepted', 'delivery_state', 'send_attempts',
              'last_attempt_at', 'last_result_code', 'sent_at',
              'recovery_items', 'related_records')

    @admin.display(description='Compras y generaciones incluidas')
    def recovery_items(self, obj):
        request = getattr(obj, '_admin_relation_request', None)
        if request is None:
            return 'Detalle restringido por permisos'
        items = list(DeliveryRecoveryItem.objects.filter(request=obj)
                     .select_related('access__entitlement__order').order_by('pk'))
        lines = []
        for item in items:
            if (not self.can_view_related_record(request, item.access)
                    or not self.can_view_related_record(request, item.access.entitlement)
                    or not self.can_view_related_record(request, item.access.entitlement.order)):
                continue
            order = item.access.entitlement.order
            lines.append((format_commercial_reference(order.public_id),
                          order.product_name_snapshot, order.product_version_snapshot,
                          item.generation))
        if not lines:
            return 'Sin compras incluidas o autorizadas'
        return format_html_join('<br>', '{} · {} · versión {} · generación {}', lines)
