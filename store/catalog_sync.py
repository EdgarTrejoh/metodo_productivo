"""Sincronización administrativa del catálogo TEST; conserva Price IDs en órdenes."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from store.checkout_provider import ProviderUncertain
from store.financial_provider import ProviderUnavailable
from store.models import DigitalProduct
from store.stripe_test_provider import StripeProviderDataError, StripeTestProvider, _id, _test_object, _value


class CatalogSyncPending(ValueError):
    pass


def _minor(price):
    return int(price * 100)


def _product_id(raw):
    _test_object(raw)
    product_id = _id(raw)
    if not product_id.startswith('prod_'):
        raise CatalogSyncPending('Stripe devolvió un producto incompatible; requiere revisión.')
    return product_id


def sync_test_catalog(product_id, *, provider=None):
    """Operación reintentable desde Admin. Nunca crea referencias LIVE."""
    provider = provider or StripeTestProvider.from_environment()
    provider._account()
    with transaction.atomic():
        product = DigitalProduct.objects.select_for_update().get(pk=product_id)
        if product.stripe_environment not in ('', 'test') or product.currency != 'MXN':
            raise CatalogSyncPending('Solo se permite un producto con moneda MXN y entorno TEST.')
        if product.price is None or product.price <= 0:
            raise CatalogSyncPending('Define un precio positivo antes de preparar la venta.')
        if _minor(product.price) < 1000:
            raise CatalogSyncPending('Stripe requiere al menos 10.00 MXN para una compra con tarjeta.')
        if not product.sellable_file_version_id:
            raise CatalogSyncPending('Carga y verifica el archivo comercial antes de preparar la venta.')
        if product.stripe_product_id:
            stripe_product_id = product.stripe_product_id
        else:
            if product.catalog_sync_started_at is None:
                product.catalog_sync_started_at = timezone.now()
                product.catalog_sync_name_snapshot = product.name
                product.save(update_fields=['catalog_sync_started_at', 'catalog_sync_name_snapshot', 'updated_at'])
            if timezone.now() - product.catalog_sync_started_at >= timedelta(hours=23):
                raise CatalogSyncPending('El resultado de creación requiere conciliación manual antes de reintentar.')
            stripe_product_id = None
            name = product.catalog_sync_name_snapshot
    # El proveedor no se llama mientras se mantiene un bloqueo de PostgreSQL.
    try:
        if not stripe_product_id:
            raw = provider._call(provider._client.v1.products.create, {
                'name': name,
                'metadata': {'mp_product_id': str(product_id), 'mp_environment': 'test'},
            }, options={'idempotency_key': f'mp-test-product-{product_id}'}, creation=True)
            stripe_product_id = _product_id(raw)
            with transaction.atomic():
                product = DigitalProduct.objects.select_for_update().get(pk=product_id)
                if product.stripe_product_id and product.stripe_product_id != stripe_product_id:
                    raise CatalogSyncPending('La identidad Stripe del producto cambió; requiere revisión.')
                product.stripe_product_id = stripe_product_id
                product.stripe_environment = 'test'
                product.save(update_fields=['stripe_product_id', 'stripe_environment', 'updated_at'])
        raw_product = provider._call(provider._client.v1.products.retrieve, stripe_product_id)
        if _product_id(raw_product) != stripe_product_id:
            raise CatalogSyncPending('La identidad del producto TEST no coincide.')
        product = DigitalProduct.objects.get(pk=product_id)
        minor = _minor(product.price)
        if product.stripe_price_id:
            quote = provider.get_price(product.stripe_price_id)
            if quote.product_id == stripe_product_id and quote.amount_minor == minor:
                return product
            raise CatalogSyncPending('El precio guardado no coincide; revisa el producto antes de continuar.')
        lookup_key = f'mp-test-{product_id}-{minor}-mxn'
        prices = provider._call(provider._client.v1.prices.list, params={'lookup_keys': [lookup_key], 'limit': 10})
        matches = list(_value(prices, 'data') or [])
        if len(matches) > 1:
            raise CatalogSyncPending('Hay varios precios con la misma clave; requiere revisión.')
        if matches:
            price_id = _id(matches[0])
        else:
            raw_price = provider._call(provider._client.v1.prices.create, {
                'product': stripe_product_id, 'currency': 'mxn', 'unit_amount': minor,
                'lookup_key': lookup_key,
            }, options={'idempotency_key': lookup_key}, creation=True)
            _test_object(raw_price)
            price_id = _id(raw_price)
        quote = provider.get_price(price_id)
        if quote.product_id != stripe_product_id or quote.amount_minor != minor or not quote.active:
            raise CatalogSyncPending('El precio Stripe TEST no coincide con la ficha local.')
        with transaction.atomic():
            product = DigitalProduct.objects.select_for_update().get(pk=product_id)
            if _minor(product.price) != minor or product.stripe_product_id != stripe_product_id:
                raise CatalogSyncPending('El producto cambió durante la sincronización; requiere revisión.')
            product.stripe_price_id = price_id
            product.save(update_fields=['stripe_price_id', 'updated_at'])
        return product
    except (ProviderUncertain, ProviderUnavailable, StripeProviderDataError) as exc:
        raise CatalogSyncPending('Stripe TEST no confirmó el catálogo; reintenta la misma operación o revisa el resultado.') from exc
