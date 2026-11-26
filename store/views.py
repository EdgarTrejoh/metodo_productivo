import os
import uuid

from django import forms
from django.conf import settings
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

from .models import DigitalProduct, Order


class CheckoutEmailForm(forms.Form):
    email = forms.EmailField(label='Correo para recibir el acceso', max_length=254)


def _ready(product):
    return bool(settings.DJANGO_ENV == 'local' and settings.STRIPE_TEST_ADAPTER_ENABLED
                and product.stripe_environment == 'test' and product.stripe_product_id
                and product.stripe_price_id and product.sellable_file_version_id)


def index(request):
    return render(request, 'store/index.html', {'products': DigitalProduct.live().select_related('image')})


def detail(request, slug):
    product = get_object_or_404(DigitalProduct.live().select_related('image'), slug=slug)
    return render(request, 'store/detail.html', {
        'product': product,
        'show_test_checkout': _ready(product),
    })


def checkout(request, slug):
    if request.method != 'POST':
        return redirect('store_detail', slug=slug)
    product = get_object_or_404(DigitalProduct.live(), slug=slug)
    if not _ready(product):
        return render(request, 'store/checkout_error.html', {'message': 'Este producto aún no está preparado para venta TEST.'}, status=409)
    form = CheckoutEmailForm(request.POST)
    if not form.is_valid():
        return render(request, 'store/checkout_error.html', {'message': 'Indica un correo válido para la entrega.'}, status=400)
    email = form.cleaned_data['email'].strip().lower()
    session_key = f'checkout_intent_{product.pk}'
    intention = request.session.get(session_key)
    if intention and intention['email'] != email:
        return render(request, 'store/checkout_error.html', {'message': 'Esta intención ya está asociada a otro correo. Termina o cancela la compra antes de iniciar otra.'}, status=409)
    if not intention:
        intention = {'creation_key': str(uuid.uuid4()), 'operation_id': str(uuid.uuid4()),
                     'request_key': str(uuid.uuid4()), 'email': email}
        request.session[session_key] = intention
    try:
        order = create_order(product_id=product.pk, creation_key=uuid.UUID(intention['creation_key']), environment='test')
        if order.buyer_email and order.buyer_email != email:
            raise OrderConflict('La intención corresponde a otro correo.')
        if not order.buyer_email:
            order.buyer_email = email
            order.save(update_fields=['buyer_email', 'updated_at'])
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
    request.session.pop(f'checkout_intent_{product.pk}', None)
    return redirect('store_detail', slug=slug)


def result(request):
    order = Order.objects.filter(public_id=request.session.get('last_checkout_order')).first()
    if not order:
        return redirect('store')
    return render(request, 'store/result.html', {'order': order,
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
    form = CheckoutEmailForm(request.POST or None)
    sent = False
    if request.method == 'POST':
        if form.is_valid():
            recover_email(form.cleaned_data['email'], request.META.get('REMOTE_ADDR', 'local'))
        sent = True
    return render(request, 'store/recover.html', {'form': form, 'sent': sent})
