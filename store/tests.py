from datetime import timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import ProtectedError
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice
from PIL import Image

from content.models import Article, MediaAsset, PublicationStatus
from .file_versions import LocalVersionStorage
from .catalog_sync import sync_test_catalog
from .checkout_provider import PriceQuote
from .models import DigitalProduct, ProductFileVersion


TEST_LINK = 'https://buy.stripe.com/test_AbC123456789'


class StoreTests(TransactionTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        media_setting = override_settings(MEDIA_ROOT=folder.name)
        media_setting.enable()
        self.addCleanup(media_setting.disable)

    def image(self):
        buffer = BytesIO()
        Image.new('RGB', (100, 60), '#16786e').save(buffer, format='PNG')
        return MediaAsset.objects.create(
            name='Imagen sintética', alt_text='Imagen de prueba',
            image=SimpleUploadedFile('prueba.png', buffer.getvalue(), content_type='image/png'),
        )

    def data(self, slug='producto-de-prueba', **overrides):
        values = {
            'name': 'Producto sintético', 'slug': slug, 'summary': 'Resumen sintético',
            'description': 'Descripción de prueba.', 'benefits': 'Beneficio de prueba.',
            'version': '0.1', 'software_requirements': 'Software de prueba.',
            'contents': 'Archivo de prueba.', 'delivery_terms': 'Entrega de prueba.',
            'price': '499.00', 'currency': 'MXN', 'private_file_key': 'archivo-de-prueba',
            'status': PublicationStatus.DRAFT,
        }
        values.update(overrides)
        return values

    def verified_admin(self):
        user = get_user_model().objects.create_user('admin-tienda-prueba', password='only-for-test', is_staff=True, is_superuser=True)
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        return user

    def test_empty_and_draft_are_not_public(self):
        self.assertContains(self.client.get(reverse('store')), 'Todavía no hay productos digitales publicados')
        product = DigitalProduct.objects.create(name='Borrador', slug='borrador')
        self.assertNotContains(self.client.get(reverse('store')), 'Borrador')
        self.assertEqual(self.client.get(reverse('store_detail', args=[product.slug])).status_code, 404)
        self.assertEqual(self.client.get(reverse('otpadmin:store_digitalproduct_preview', args=[product.pk])).status_code, 302)

    def test_catalog_recovers_purchases_and_handles_products_with_or_without_image(self):
        without_image = DigitalProduct.objects.create(**self.data(status=PublicationStatus.PUBLISHED))
        with_image = DigitalProduct.objects.create(**self.data(
            'producto-con-imagen', image=self.image(), status=PublicationStatus.PUBLISHED,
        ))
        response = self.client.get(reverse('store'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('store_recover'))
        self.assertContains(response, 'Recupera el acceso a tus compras')
        self.assertContains(response, 'store-card-placeholder', count=1)
        self.assertContains(response, 'class="article-card-image"', count=1)
        self.assertContains(response, reverse('store_detail', args=[without_image.slug]))
        self.assertContains(response, reverse('store_detail', args=[with_image.slug]))
        self.assertContains(response, '499.00 MXN', count=2)

    def test_product_detail_keeps_checkout_identity_and_shows_terms(self):
        product = DigitalProduct.objects.create(**self.data(status=PublicationStatus.PUBLISHED))
        client = Client(enforce_csrf_checks=True)
        with patch('store.views._ready', return_value=True):
            response = client.get(reverse('store_detail', args=[product.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'store-image-placeholder')
        self.assertNotContains(response, 'class="detail-cover"')
        self.assertContains(response, 'href="#entrega"')
        self.assertContains(response, '<li>Beneficio de prueba.</li>')
        self.assertContains(response, '499.00 MXN')
        self.assertContains(response, 'Entrega de prueba.')
        self.assertContains(response, 'Cómo funciona la compra')
        self.assertContains(response, reverse('store_recover'))
        action = reverse('store_checkout', args=[product.slug])
        self.assertContains(response, f'<form action="{action}" method="post">')
        intent = client.session[f'checkout_intent_{product.pk}']['creation_key']
        self.assertContains(response, f'name="intent" value="{intent}"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertNotContains(response, 'name="email"')
        self.assertEqual(client.session[f'checkout_intent_{product.pk}']['product_id'], product.pk)

    def test_publishing_requires_complete_data_and_rejects_bad_references(self):
        with self.assertRaises(ValidationError):
            DigitalProduct.objects.create(name='Incompleto', slug='incompleto', status=PublicationStatus.PUBLISHED)
        with self.assertRaises(ValidationError):
            DigitalProduct.objects.create(**self.data(stripe_product_id='prod_test', stripe_price_id='price_test'))
        product = DigitalProduct.objects.create(**self.data())
        product.private_file_key = ''
        product.status = PublicationStatus.PUBLISHED
        with self.assertRaises(ValidationError):
            product.save()

    def test_admin_creates_second_product_without_route_or_template_change(self):
        self.verified_admin()
        add = reverse('otpadmin:store_digitalproduct_add')
        image = self.image()
        first = self.data(image=image.pk)
        second = self.data('segundo-producto', name='Segundo producto sintético', image=image.pk)
        for values in (first, second):
            response = self.client.post(add, values)
            self.assertEqual(response.status_code, 302, response.context)
        self.assertEqual(DigitalProduct.objects.count(), 2)
        second_product = DigitalProduct.objects.get(slug='segundo-producto')
        preview = reverse('otpadmin:store_digitalproduct_preview', args=[second_product.pk])
        self.assertContains(self.client.get(preview), 'Segundo producto sintético')
        self.assertContains(self.client.get(preview), 'noindex,nofollow')
        self.assertEqual(self.client.get(reverse('store_detail', args=[second_product.slug])).status_code, 404)
        self.assertEqual(Client().get(image.public_url).status_code, 404)
        with self.assertRaises(ProtectedError):
            image.delete()
        change = reverse('otpadmin:store_digitalproduct_change', args=[second_product.pk])
        second['status'] = PublicationStatus.PUBLISHED
        self.assertEqual(self.client.post(change, second).status_code, 302)
        self.assertContains(self.client.get(reverse('store')), 'Segundo producto sintético')
        self.assertContains(self.client.get(reverse('store_detail', args=[second_product.slug])), '499.00 MXN')
        image_response = self.client.get(image.public_url)
        try:
            self.assertEqual(image_response.status_code, 200)
        finally:
            image_response.close()
        second['summary'] = 'Resumen editado desde Admin'
        self.assertEqual(self.client.post(change, second).status_code, 302)
        self.assertContains(self.client.get(reverse('store_detail', args=[second_product.slug])), second['summary'])
        second['status'] = PublicationStatus.RETIRED
        self.assertEqual(self.client.post(change, second).status_code, 302)
        self.assertEqual(self.client.get(reverse('store_detail', args=[second_product.slug])).status_code, 404)
        self.assertNotContains(self.client.get(reverse('store')), 'Segundo producto sintético')
        self.assertEqual(Client().get(image.public_url).status_code, 404)
        self.assertTrue(DigitalProduct.objects.filter(pk=second_product.pk, status=PublicationStatus.RETIRED).exists())

    def test_admin_upload_selects_immutable_version_and_keeps_prior_bytes(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        storage_setting = override_settings(PRIVATE_PRODUCT_ROOT=Path(folder.name))
        storage_setting.enable()
        self.addCleanup(storage_setting.disable)
        self.verified_admin()
        values = self.data(stripe_environment='test', status=PublicationStatus.PUBLISHED)
        values['commercial_file'] = SimpleUploadedFile('primera.pdf', b'%PDF-first')
        response = self.client.post(reverse('otpadmin:store_digitalproduct_add'), values)
        self.assertEqual(response.status_code, 302, response.context)
        product = DigitalProduct.objects.get(slug='producto-de-prueba')
        first = product.sellable_file_version
        self.assertIsNotNone(first)
        self.assertEqual(first.size_bytes, len(b'%PDF-first'))
        with LocalVersionStorage().open_version(first.object_identifier, first.version_id) as handle:
            self.assertEqual(handle.read(), b'%PDF-first')
        values['commercial_file'] = SimpleUploadedFile('segunda.pdf', b'%PDF-second')
        response = self.client.post(reverse('otpadmin:store_digitalproduct_change', args=[product.pk]), values)
        self.assertEqual(response.status_code, 302, response.context)
        product.refresh_from_db()
        self.assertEqual(ProductFileVersion.objects.filter(product=product).count(), 2)
        self.assertNotEqual(first.pk, product.sellable_file_version_id)
        with LocalVersionStorage().open_version(first.object_identifier, first.version_id) as handle:
            self.assertEqual(handle.read(), b'%PDF-first')

    def test_admin_catalog_sync_creates_one_test_product_and_reuses_price(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        storage_setting = override_settings(PRIVATE_PRODUCT_ROOT=Path(folder.name))
        storage_setting.enable()
        self.addCleanup(storage_setting.disable)
        self.verified_admin()
        values = self.data(stripe_environment='test', status=PublicationStatus.PUBLISHED)
        values['commercial_file'] = SimpleUploadedFile('venta.pdf', b'%PDF-sale')
        response = self.client.post(reverse('otpadmin:store_digitalproduct_add'), values)
        self.assertEqual(response.status_code, 302, response.context)
        product = DigitalProduct.objects.get(slug='producto-de-prueba')
        products = SimpleNamespace(
            create=Mock(return_value={'id': 'prod_TestCatalog1', 'livemode': False}),
            retrieve=Mock(return_value={'id': 'prod_TestCatalog1', 'livemode': False}),
        )
        prices = SimpleNamespace(
            list=Mock(return_value={'data': []}),
            create=Mock(return_value={'id': 'price_TestCatalog1', 'livemode': False}),
        )
        provider = SimpleNamespace(
            _account=Mock(), _client=SimpleNamespace(v1=SimpleNamespace(products=products, prices=prices)),
            _call=lambda method, *args, **kwargs: method(*args, **{k: v for k, v in kwargs.items() if k != 'creation'}),
            get_price=Mock(return_value=PriceQuote('price_TestCatalog1', 'prod_TestCatalog1', 49900, 'MXN', 'acct_test', 'test')),
        )
        first = sync_test_catalog(product.pk, provider=provider)
        self.assertEqual(first.stripe_price_id, 'price_TestCatalog1')
        self.assertEqual(first.stripe_environment, 'test')
        sync_test_catalog(product.pk, provider=provider)
        self.assertEqual(products.create.call_count, 1)
        self.assertEqual(prices.create.call_count, 1)

    def test_preview_requires_otp_and_model_permission(self):
        product = DigitalProduct.objects.create(**self.data())
        preview = reverse('otpadmin:store_digitalproduct_preview', args=[product.pk])
        user = get_user_model().objects.create_user('sin-otp', password='only-for-test', is_staff=True, is_superuser=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get(preview).status_code, 302)
        device = TOTPDevice.objects.create(user=user, name='test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        response = self.client.get(preview)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'noindex,nofollow')
        self.assertContains(response, 'Vista previa privada')
        self.assertContains(response, 'id="buybox"')
        self.assertContains(response, 'Entrega de prueba.')
        self.assertNotContains(response, reverse('store_recover'))
        self.assertNotContains(response, '<form')
        directives = {item.strip() for item in response['Cache-Control'].split(',')}
        self.assertTrue({'private', 'no-store'}.issubset(directives))
        self.client.logout()
        restricted = get_user_model().objects.create_user('sin-permiso', password='only-for-test', is_staff=True)
        self.client.force_login(restricted)
        device = TOTPDevice.objects.create(user=restricted, name='test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        self.assertEqual(self.client.get(preview).status_code, 404)

    def test_future_publication_and_blog_image_behavior(self):
        image = self.image()
        product = DigitalProduct.objects.create(**self.data(image=image, status=PublicationStatus.PUBLISHED, published_at=timezone.now()))
        response = self.client.get(image.public_url)
        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()
        product.published_at = timezone.now() + timedelta(days=1)
        product.save()
        self.assertEqual(self.client.get(image.public_url).status_code, 404)
        self.assertEqual(self.client.get(reverse('store_detail', args=[product.slug])).status_code, 404)
        Article.objects.create(
            title='Artículo sintético', slug='articulo-sintetico', summary='Resumen', body='<p>Contenido</p>',
            category=Article.Category.DATA, cta_target=Article.Cta.TOOLS,
            featured_image=image, status=PublicationStatus.PUBLISHED, published_at=timezone.now(),
        )
        response = self.client.get(image.public_url)
        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()

    def test_test_payment_link_is_validated_and_labeled_in_admin(self):
        for url in (
            'http://buy.stripe.com/test_AbC123',
            'https://evil.buy.stripe.com/test_AbC123',
            'https://buy.stripe.com/live_AbC123',
            'https://buy.stripe.com/test_AbC123?next=example',
            'https://buy.stripe.com/test_AbC123/',
        ):
            with self.subTest(url=url), self.assertRaises(ValidationError):
                DigitalProduct.objects.create(**self.data(
                    stripe_environment='test', stripe_test_payment_url=url,
                ))
        with self.assertRaises(ValidationError):
            DigitalProduct.objects.create(**self.data(
                stripe_environment='live', stripe_test_payment_url=TEST_LINK,
            ))
        self.verified_admin()
        response = self.client.get(reverse('otpadmin:store_digitalproduct_add'))
        self.assertNotContains(response, 'Enlace de pago Stripe TEST')

    def test_legacy_payment_link_never_bypasses_integrated_checkout(self):
        demo = DigitalProduct.objects.create(**self.data(
            slug='demo-299', name='DEMO sintético', price='299.00',
            status=PublicationStatus.PUBLISHED,
        ))
        product = DigitalProduct.objects.create(**self.data(
            slug='producto-test-499', status=PublicationStatus.PUBLISHED,
            stripe_environment='test', stripe_test_payment_url=TEST_LINK,
        ))
        product_url = reverse('store_detail', args=[product.slug])
        demo_url = reverse('store_detail', args=[demo.slug])
        with override_settings(DEBUG=True, STORE_TEST_CHECKOUT_ENABLED=True, STRIPE_TEST_ADAPTER_ENABLED=True):
            response = self.client.get(product_url)
            self.assertNotContains(response, TEST_LINK)
            self.assertContains(response, 'La compra en línea todavía no está disponible.')
            self.assertNotContains(self.client.get(demo_url), 'Comprar con Stripe TEST')
            product.status = PublicationStatus.DRAFT
            product.save()
            self.assertEqual(self.client.get(product_url).status_code, 404)
            product.status = PublicationStatus.PUBLISHED
            product.save()
            self.assertNotContains(self.client.get(product_url), TEST_LINK)
