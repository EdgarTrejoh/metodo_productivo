import os
import uuid

from django import forms
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt

from store.checkout_services import CheckoutPending, start_checkout
from store.delivery_services import (AccessDenied, begin_download, completed_count,
    recover_email, resolve_access, stream_private_version)
from store.file_versions import FileVersionError
from store.order_services import InvalidOrderOperation, OrderConflict, create_order
from store.stripe_test_provider import StripeProviderDataError, StripeTestProvider
from store.webhook_evidence import WebhookEndpointConfig, receive_webhook_http

from .models import (CheckoutRequest, DeliveryEntitlement, DigitalProduct,
                     FinancialInvestigation, FinancialVerification, Order,
                     PaymentAttempt, PaymentProviderEvent)


class RecoveryEmailForm(forms.Form):
    email = forms.EmailField(label='Correo para recibir el acceso', max_length=254)


def _ready(product):
    return bool(settings.DJANGO_ENV == 'local' and settings.STRIPE_TEST_ADAPTER_ENABLED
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


def checkout(request, slug):
    if request.method != 'POST':
        return redirect('store_detail', slug=slug)
    product = get_object_or_404(DigitalProduct.live(), slug=slug)
    if not _ready(product):
        return render(request, 'store/checkout_error.html', {'message': 'Este producto aún no está preparado para venta TEST.'}, status=409)
    session_key = f'checkout_intent_{product.pk}'
    intention = request.session.get(session_key)
    if (not isinstance(intention, dict) or intention.get('product_id') != product.pk
            or request.POST.get('intent') != intention.get('creation_key')
            or not intention.get('operation_id') or not intention.get('request_key')):
        return render(request, 'store/checkout_error.html',
                      {'message': 'La intención de compra no corresponde a esta sesión y producto.'}, status=409)
    try:
        order = create_order(product_id=product.pk,
            creation_key=uuid.UUID(intention['creation_key']), environment='test',
            predecessor_order_id=intention.get('predecessor_order_id'))
        request.session['last_checkout_order'] = str(order.public_id)
        if order.state == Order.State.PAID:
            return redirect('store_result')
        result = start_checkout(order_id=order.pk,
            operation_id=uuid.UUID(intention['operation_id']),
            request_idempotency_key=uuid.UUID(intention['request_key']),
            provider=StripeTestProvider.from_environment(),
            return_origin=settings.CHECKOUT_RETURN_ORIGIN)
    except (CheckoutPending, InvalidOrderOperation, OrderConflict, StripeProviderDataError, FileVersionError) as exc:
        return render(request, 'store/checkout_error.html',
                      {'message': str(exc), 'product': product}, status=409)
    return redirect(result.url)


def restart_checkout(request, slug):
    if request.method != 'POST':
        return HttpResponse(status=405)
    product = get_object_or_404(DigitalProduct.live(), slug=slug)
    session_key = f'checkout_intent_{product.pk}'
    intention = request.session.get(session_key)
    predecessor_id = None
    if isinstance(intention, dict) and intention.get('creation_key'):
        with transaction.atomic():
            order = Order.objects.select_for_update().filter(
                creation_key=intention['creation_key'], product=product).first()
            if order is None:
                return redirect('store_detail', slug=slug)
            paid_and_granted = (order.state == Order.State.PAID
                and FinancialVerification.objects.filter(order=order, state='applied').exists()
                and DeliveryEntitlement.objects.filter(order=order).exists())
            safely_closed = (order.state == Order.State.CLOSED_UNPAID
                and not FinancialVerification.objects.filter(order=order,
                    paid_at__isnull=False).exists()
                and not PaymentAttempt.objects.filter(order=order,
                    state__in=PaymentAttempt.ACTIVE_STATES).exists()
                and not CheckoutRequest.objects.filter(attempt__order=order,
                    state=CheckoutRequest.State.UNCERTAIN).exists()
                and not FinancialInvestigation.objects.filter(order=order,
                    kind=FinancialInvestigation.Kind.INCIDENT,
                    reason_code='paid_after_unpaid_closure').exists()
                and not PaymentProviderEvent.objects.filter(order=order).filter(
                    Q(claimed_payment_status='paid') |
                    Q(event_type__in=('checkout.session.completed',
                        'checkout.session.async_payment_succeeded',
                        'payment_intent.succeeded', 'charge.succeeded'))).exists())
            if not (paid_and_granted or safely_closed):
                return render(request, 'store/checkout_error.html',
                    {'message': 'Esta intención aún tiene una compra o sesión pendiente de resolver. Consulta su estado antes de iniciar otra.'},
                    status=409)
            if safely_closed:
                predecessor_id = order.pk
    request.session.pop(session_key, None)
    if predecessor_id is not None:
        request.session[f'checkout_predecessor_{product.pk}'] = predecessor_id
    return redirect('store_detail', slug=slug)


def result(request):
    order = Order.objects.filter(public_id=request.session.get('last_checkout_order')).first()
    if not order:
        return redirect('store')
    observed_payment = FinancialVerification.objects.filter(order=order, paid_at__isnull=False).exists()
    return render(request, 'store/result.html', {'order': order,
        'observed_payment': observed_payment,
        'cancelled': request.GET.get('estado') == 'cancelado'})


@csrf_exempt
def webhook(request):
    secret = os.getenv('STRIPE_TEST_WEBHOOK_SECRET', '')
    account = os.getenv('STRIPE_TEST_ACCOUNT_ID', '')
    if not settings.STRIPE_TEST_ADAPTER_ENABLED or not secret.startswith('whsec_') or not account.startswith('acct_'):
        return HttpResponse(status=503)
    return receive_webhook_http(request, WebhookEndpointConfig(account, 'test', secret))


def access(request, access_id, token):
    try:
        access_record = resolve_access(access_id, token)
    except AccessDenied as exc:
        return render(request, 'store/access.html', {'error': str(exc)}, status=403)
    remaining = max(0, access_record.entitlement.download_limit - completed_count(access_record))
    return render(request, 'store/access.html', {'access_record': access_record,
        'token': token, 'remaining': remaining})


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
    response['Cache-Control'] = 'private, no-store'
    return response


def recover(request):
    form = RecoveryEmailForm(request.POST or None)
    sent = False
    if request.method == 'POST':
        if form.is_valid():
            recover_email(form.cleaned_data['email'], request.META.get('REMOTE_ADDR', 'local'))
        sent = True
    return render(request, 'store/recover.html', {'form': form, 'sent': sent})
