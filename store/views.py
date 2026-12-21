import os
import uuid
from decimal import Decimal
from functools import wraps

from django import forms
from django.conf import settings
from django.db import DatabaseError, transaction
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import patch_cache_control, patch_vary_headers
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from store.checkout_services import CheckoutPending, start_checkout
from store.commercial_reference import format_commercial_reference
from store.delivery_services import (AccessDenied, begin_download, completed_count,
    recover_email, resolve_access, stream_private_version)
from store.file_versions import FileVersionError
from store.financial_policy import (checkout_lineage_is_safe,
                                    closed_checkout_is_safe)
from store.order_services import InvalidOrderOperation, OrderConflict, create_order
from store.stripe_test_provider import StripeProviderDataError, StripeTestProvider
from store.webhook_evidence import WebhookEndpointConfig, receive_webhook_http

from .models import (CheckoutClosureEvidence, DeliveryEntitlement,
                     DigitalProduct, FinancialInvestigation, FinancialVerification, Order,
                     OrderAuditEvent,
                     PaymentAttempt, PaymentProviderEvent)


class RecoveryEmailForm(forms.Form):
    email = forms.EmailField(label='Correo para recibir el acceso', max_length=254)


def _ready(product):
    # Staging solo puede vender en Stripe TEST: no existe adaptador LIVE y el
    # producto debe declarar stripe_environment == 'test'.
    return bool(settings.DJANGO_ENV in ('local', 'staging') and settings.STRIPE_TEST_ADAPTER_ENABLED
                and product.stripe_environment == 'test' and product.stripe_product_id
                and product.stripe_price_id and product.sellable_file_version_id)


def index(request):
    return render(request, 'store/index.html', {'products': DigitalProduct.live().select_related('image')})


def detail(request, slug):
    product = get_object_or_404(DigitalProduct.live().select_related('image'), slug=slug)
    intent = None
    if _ready(product):
        session_key = f'checkout_intent_{product.pk}'
        intent = request.session.get(session_key)
        if not isinstance(intent, dict) or intent.get('product_id') != product.pk:
            intent = {'creation_key': str(uuid.uuid4()), 'operation_id': str(uuid.uuid4()),
                      'request_key': str(uuid.uuid4()), 'product_id': product.pk}
            predecessor = request.session.pop(f'checkout_predecessor_{product.pk}', None)
            if predecessor is not None:
                intent['predecessor_order_id'] = predecessor
            request.session[session_key] = intent
    return render(request, 'store/detail.html', {
        'product': product,
        'show_test_checkout': _ready(product),
        'checkout_intent': intent['creation_key'] if intent else None,
    })


def _checkout_error(request, product, intent_key, message, *, order=None, check_restart=False):
    """Limit TI-03 actions to the submitted intention and TI-04 session scope."""
    context = {'message': message}
    intent = request.session.get(f'checkout_intent_{product.pk}')
    if (intent_key and isinstance(intent, dict) and intent.get('product_id') == product.pk
            and intent.get('creation_key') == intent_key):
        # Use fresh, authorized data even when checkout failed before returning an order.
        authorized = next((candidate for candidate in _session_result_orders(request)
            if candidate.product_id == product.pk and str(candidate.creation_key) == intent_key
            and (order is None or candidate.public_id == order.public_id)), None)
        if authorized is not None:
            context['result_url'] = _result_url(authorized)
            if check_restart and _result_payload(request, authorized)['can_restart']:
                context.update(restart_url=reverse('store_restart_checkout', args=[product.slug]),
                               expected_order=authorized.public_id, expected_intent=authorized.creation_key)
    return _private_result(render(request, 'store/checkout_error.html', context, status=409))


def _checkout_message(exc):
    if isinstance(exc, StripeProviderDataError) or isinstance(exc.__cause__, StripeProviderDataError):
        return 'No pudimos verificar la información con el proveedor de pagos.'
    if isinstance(exc, CheckoutPending):
        return str(exc)
    if isinstance(exc, FileVersionError) or isinstance(exc.__cause__, FileVersionError):
        return 'No pudimos verificar el archivo del producto.'
    if isinstance(exc, OrderConflict):
        return 'Hay un conflicto con otra operación de compra.'
    return 'No pudimos continuar con esta operación.'


def checkout(request, slug):
    if request.method != 'POST':
        return redirect('store_detail', slug=slug)
    product = get_object_or_404(DigitalProduct.live(), slug=slug)
    if not _ready(product):
        return _checkout_error(request, product, request.POST.get('intent'),
                               'Este producto aún no está preparado para venta TEST.')
    session_key = f'checkout_intent_{product.pk}'
    intention = request.session.get(session_key)
    if (not isinstance(intention, dict) or intention.get('product_id') != product.pk
            or request.POST.get('intent') != intention.get('creation_key')
            or not intention.get('operation_id') or not intention.get('request_key')):
        return _checkout_error(request, product, request.POST.get('intent'),
                               'La intención de compra no corresponde a esta sesión y producto.')
    order = None
    try:
        order = create_order(product_id=product.pk,
            creation_key=uuid.UUID(intention['creation_key']), environment='test',
            predecessor_order_id=intention.get('predecessor_order_id'))
        request.session['last_checkout_order'] = str(order.public_id)
        result_orders = request.session.get('checkout_result_orders', [])
        if not isinstance(result_orders, list):
            result_orders = []
        request.session['checkout_result_orders'] = (
            [item for item in result_orders if item != str(order.public_id)]
            + [str(order.public_id)])[-20:]
        if order.state == Order.State.PAID:
            return redirect(_result_url(order))
        result = start_checkout(order_id=order.pk,
            operation_id=uuid.UUID(intention['operation_id']),
            request_idempotency_key=uuid.UUID(intention['request_key']),
            provider=StripeTestProvider.from_environment(),
            return_origin=settings.CHECKOUT_RETURN_ORIGIN)
    except (CheckoutPending, InvalidOrderOperation, OrderConflict, StripeProviderDataError, FileVersionError) as exc:
        return _checkout_error(request, product, intention['creation_key'], _checkout_message(exc),
                               order=order, check_restart=not isinstance(exc, CheckoutPending))
    return redirect(result.url)


def _restart_eligibility(order):
    lineage_safe = checkout_lineage_is_safe(order, lock=False)
    paid_and_granted = (order.state == Order.State.PAID
        and FinancialVerification.objects.filter(order=order, state='applied').exists()
        and DeliveryEntitlement.objects.filter(order=order).exists()
        and lineage_safe)
    safely_closed = (closed_checkout_is_safe(order)
                     and lineage_safe
                     and not OrderAuditEvent.objects.filter(
                         action='checkout_restarted_from_closed',
                         correlation_id=order.public_id).exists())
    return paid_and_granted, safely_closed


def restart_checkout(request, slug):
    if request.method != 'POST':
        return HttpResponse(status=405)
    product = get_object_or_404(DigitalProduct.live(), slug=slug)
    session_key = f'checkout_intent_{product.pk}'
    intention = request.session.get(session_key)
    try:
        expected_order = uuid.UUID(request.POST.get('expected_order'))
        expected_intent = uuid.UUID(request.POST.get('expected_intent'))
    except (TypeError, ValueError, AttributeError):
        return HttpResponse(status=409)
    if (not isinstance(intention, dict)
            or intention.get('creation_key') != str(expected_intent)):
        return HttpResponse(status=409)
    predecessor_id = None
    if isinstance(intention, dict) and intention.get('creation_key'):
        with transaction.atomic():
            order = Order.objects.select_for_update().filter(
                creation_key=intention['creation_key'], product=product).first()
            if order is None:
                return redirect('store_detail', slug=slug)
            if order.public_id != expected_order:
                return HttpResponse(status=409)
            paid_and_granted, safely_closed = _restart_eligibility(order)
            if not checkout_lineage_is_safe(order, lock=True):
                paid_and_granted = safely_closed = False
            if not (paid_and_granted or safely_closed):
                return _checkout_error(request, product, str(expected_intent),
                    'Esta intención aún tiene una compra o sesión pendiente de resolver. '
                    'Consulta su estado antes de iniciar otra.', order=order)
            if safely_closed:
                predecessor_id = order.pk
    request.session.pop(session_key, None)
    if predecessor_id is not None:
        request.session[f'checkout_predecessor_{product.pk}'] = predecessor_id
    return redirect('store_detail', slug=slug)


def _result_url(order):
    return reverse('store_result') + '?pedido=' + str(order.public_id)


def _session_result_orders(request):
    references = request.session.get('checkout_result_orders', [])
    if not isinstance(references, list):
        references = []
    references = references[-20:] + [request.session.get('last_checkout_order')]
    identifiers = []
    for reference in references:
        try:
            identifiers.append(uuid.UUID(reference))
        except (TypeError, ValueError, AttributeError):
            continue
    orders = {order.public_id: order for order in
        Order.objects.select_related('product').filter(public_id__in=identifiers)}
    current_intents = {}
    for key, value in request.session.items():
        if not key.startswith('checkout_intent_') or not isinstance(value, dict):
            continue
        try:
            current_intents[uuid.UUID(value.get('creation_key'))] = value.get('product_id')
        except (TypeError, ValueError, AttributeError):
            continue
    for order in Order.objects.select_related('product').filter(
            creation_key__in=current_intents):
        if current_intents[order.creation_key] == order.product_id:
            orders[order.public_id] = order
    return sorted(orders.values(), key=lambda order: (order.created_at, order.pk))


def _authorized_result_order(request):
    choices = _session_result_orders(request)
    requested = request.GET.get('pedido')
    if requested is None:
        return None, choices
    try:
        identifier = uuid.UUID(requested)
    except (TypeError, ValueError, AttributeError):
        return None, []
    return next((order for order in choices if order.public_id == identifier), None), []


def _result_projection(order):
    granted = (order.state == Order.State.PAID
        and DeliveryEntitlement.objects.filter(order=order).exists())
    if granted:
        return ('confirmed', 'Compra confirmada',
            'El pago TEST está confirmado y se concedió el acceso. '
            'El aviso de entrega puede tardar; también puedes recuperar el acceso.', True)
    incident = FinancialInvestigation.objects.filter(order=order,
        kind=FinancialInvestigation.Kind.INCIDENT,
        state__in=(FinancialInvestigation.State.REQUESTED,
                   FinancialInvestigation.State.CLAIMED,
                   FinancialInvestigation.State.PENDING,
                   FinancialInvestigation.State.REVIEW)).exists()
    closed_unsafe = (order.state == Order.State.CLOSED_UNPAID
        and (not closed_checkout_is_safe(order)
             or not checkout_lineage_is_safe(order)))
    review = (order.state in (Order.State.REVIEW, Order.State.PAID)
        or incident or closed_unsafe
        or FinancialInvestigation.objects.filter(order=order,
            kind=FinancialInvestigation.Kind.HOLD, hold_active=True).exists()
        or FinancialVerification.objects.filter(order=order,
            state=FinancialVerification.State.REVIEW).exists()
        or PaymentAttempt.objects.filter(order=order,
            state=PaymentAttempt.State.REVIEW).exists()
        or CheckoutClosureEvidence.objects.filter(order=order, result='review').exists()
        or PaymentProviderEvent.objects.filter(order=order,
            state=PaymentProviderEvent.State.CONTRADICTION).exists())
    if review and not FinancialVerification.objects.filter(order=order,
            paid_at__isnull=False).exists():
        return ('issue', 'Operación en revisión',
            'Hay una incidencia que requiere revisión. No realices otro pago '
            'para esta operación; consulta nuevamente o contacta con soporte.', True)
    observed = FinancialVerification.objects.filter(order=order,
        paid_at__isnull=False).exists()
    if observed:
        return ('observed', 'Entrega en revisión',
            'El pago TEST está registrado, pero la entrega requiere revisión. '
            'No realices otro pago para esta operación; consulta nuevamente.', False)
    if order.state == Order.State.CLOSED_UNPAID and not review:
        return ('closed', 'Operación cerrada sin pago',
            'Esta operación terminó sin pago acreditado. Puedes iniciar una '
            'compra nueva si la opción está disponible.', True)
    if review:
        return ('issue', 'Operación en revisión',
            'Hay una incidencia que requiere revisión. No realices otro pago '
            'para esta operación; consulta nuevamente o contacta con soporte.', True)
    return ('pending', 'Verificando la operación',
        'Aún no hay confirmación del pago. No realices otro pago mientras '
        'esta operación siga pendiente; consulta nuevamente en unos momentos.', False)


def _result_payload(request, order):
    state, title, message, terminal = _result_projection(order)
    paid_at = order.paid_at if state == 'confirmed' else None
    if state == 'observed':
        paid_at = FinancialVerification.objects.filter(order=order,
            paid_at__isnull=False).order_by('-checked_at', '-pk').values_list('paid_at', flat=True).first()
    intention = request.session.get(f'checkout_intent_{order.product_id}')
    same_intention = (isinstance(intention, dict)
        and intention.get('creation_key') == str(order.creation_key))
    can_restart = (same_intention and DigitalProduct.live().filter(
        pk=order.product_id).exists() and _ready(order.product)
        and any(_restart_eligibility(order)))
    return {'state': state, 'title': title, 'message': message,
            'terminal': terminal, 'can_restart': can_restart,
            'payment_date_label': 'Fecha de pago observado' if state == 'observed' else 'Fecha de pago',
            'paid_at_display': timezone.localtime(paid_at).strftime('%d/%m/%Y %H:%M') if paid_at else '',
            'entitlement_granted': state == 'confirmed'}


def _private_result(response):
    patch_cache_control(response, private=True, no_store=True)
    patch_vary_headers(response, ['Cookie'])
    return response


@require_GET
def result(request):
    order, choices = _authorized_result_order(request)
    if order is None:
        if choices:
            return _private_result(render(request, 'store/result.html',
                {'choices': [{'order': choice,
                              'reference': format_commercial_reference(choice.public_id)}
                             for choice in choices]}))
        return _private_result(render(request, 'store/result.html',
            {'missing': True}, status=404))
    return _private_result(render(request, 'store/result.html', {
        'order': order, 'projection': _result_payload(request, order),
        'commercial_reference': format_commercial_reference(order.public_id),
        'amount': Decimal(order.amount_minor) / 100,
        'result_url': _result_url(order),
        'status_url': reverse('store_result_status') + '?pedido=' + str(order.public_id),
    }))


@require_GET
def result_status(request):
    order, choices = _authorized_result_order(request)
    if order is None:
        return _private_result(JsonResponse({'state': 'selection_required'
            if choices else 'unavailable'}, status=409 if choices else 404))
    try:
        payload = _result_payload(request, order)
    except DatabaseError:
        return _private_result(JsonResponse({'state': 'temporarily_unavailable'}, status=503))
    return _private_result(JsonResponse(payload))


@csrf_exempt
def webhook(request):
    secret = os.getenv('STRIPE_TEST_WEBHOOK_SECRET', '')
    account = os.getenv('STRIPE_TEST_ACCOUNT_ID', '')
    if not settings.STRIPE_TEST_ADAPTER_ENABLED or not secret.startswith('whsec_') or not account.startswith('acct_'):
        return HttpResponse(status=503)
    return receive_webhook_http(request, WebhookEndpointConfig(account, 'test', secret))


def _private_delivery(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        response = view(request, *args, **kwargs)
        # Chrome sends Origin: null on form POSTs from a no-referrer document.
        html = response.get('Content-Type', '').startswith('text/html')
        response['Referrer-Policy'] = 'same-origin' if html and response.status_code != 405 else 'no-referrer'
        response['Cache-Control'] = 'private, no-store'
        return response

    return wrapped


@_private_delivery
def access(request, access_id, token):
    try:
        access_record = resolve_access(access_id, token)
    except AccessDenied as exc:
        return render(request, 'store/access.html', {'error': str(exc)}, status=403)
    remaining = max(0, access_record.entitlement.download_limit - completed_count(access_record))
    return render(request, 'store/access.html', {'access_record': access_record,
        'token': token, 'remaining': remaining,
        'commercial_reference': format_commercial_reference(
            access_record.entitlement.order.public_id)})


@_private_delivery
def download(request, access_id, token):
    if request.method != 'POST':
        return HttpResponse(status=405)
    try:
        access_record = resolve_access(access_id, token)
        version, attempt = begin_download(access_record)
    except AccessDenied as exc:
        return render(request, 'store/access.html', {'error': str(exc)}, status=403)
    filename = version.download_name or (access_record.entitlement.order.product.slug + '.bin')
    response = StreamingHttpResponse(stream_private_version(version, attempt),
        content_type='application/octet-stream')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response['Content-Length'] = str(version.size_bytes)
    return response


def recover(request):
    form = RecoveryEmailForm(request.POST or None)
    sent = False
    if request.method == 'POST':
        if form.is_valid():
            recover_email(form.cleaned_data['email'], request.META.get('REMOTE_ADDR', 'local'))
        sent = True
    return render(request, 'store/recover.html', {'form': form, 'sent': sent})
