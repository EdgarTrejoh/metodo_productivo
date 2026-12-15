"""BL-02C: resultado público de sólo lectura y autorizado por sesión."""

import tempfile
import uuid
import hashlib
from pathlib import Path
from unittest.mock import patch

from django.contrib.sessions.backends.db import SessionStore
from django.db import DatabaseError
from django.test import Client, RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse

from store.file_versions import select_sellable_file_version
from store.commercial_reference import format_commercial_reference
from store.models import (DeliveryDownloadAttempt, FinancialVerification, Order,
                          ProductFileVersion)
from store.order_services import create_order
from store.test_checkout_sessions import checkout_fixture
from store.test_orders import published_product
from store.views import checkout as checkout_view


@override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True,
                   CHECKOUT_RETURN_ORIGIN='https://example.invalid')
class PublicResultTests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        context = override_settings(PRIVATE_PRODUCT_ROOT=Path(self.temp.name))
        context.enable()
        self.addCleanup(context.disable)
        self.product, _, self.order, _, _ = checkout_fixture(
            self.temp.name, f'result-{uuid.uuid4().hex}')
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session['checkout_result_orders'] = [str(self.order.public_id)]
        session[f'checkout_intent_{self.product.pk}'] = {
            'creation_key': str(self.order.creation_key), 'product_id': self.product.pk}
        session.save()

    def url(self, order=None):
        return reverse('store_result') + '?pedido=' + str((order or self.order).public_id)

    def status_url(self, order=None):
        return reverse('store_result_status') + '?pedido=' + str((order or self.order).public_id)

    def second_product(self):
        product = published_product(slug=f'result-second-{uuid.uuid4().hex}')
        product.stripe_product_id = 'prod_synthetic'
        product.stripe_price_id = 'price_synthetic'
        product.save()
        content = b'second synthetic file'
        revision = uuid.uuid4().hex
        path = Path(self.temp.name) / 'second-object' / revision
        path.parent.mkdir()
        path.write_bytes(content)
        version = ProductFileVersion.objects.create(product=product,
            backend='local', object_identifier='second-object', version_id=revision,
            sha256=hashlib.sha256(content).hexdigest(), size_bytes=len(content))
        select_sellable_file_version(product_id=product.pk, version_id=version.pk)
        return product

    def test_pending_ignores_return_parameter_and_keeps_manual_refresh(self):
        response = self.client.get(self.url() + '&estado=cancelado')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Verificando la operación')
        self.assertContains(response, 'Consultar de nuevo')
        self.assertContains(response, reverse('store_recover'))
        self.assertContains(response, '/static/store_result.js')
        self.assertNotContains(response, 'No se ha confirmado el pago')
        self.assertIn('no-store', response['Cache-Control'])
        self.assertIn('Cookie', response['Vary'])
        status = self.client.get(self.status_url() + '&estado=confirmado')
        self.assertEqual((status.json()['state'], status.json()['terminal']),
                         ('pending', False))
        self.assertIn('no-store', status['Cache-Control'])
        self.assertNotContains(status, 'buyer_email')

    def test_summary_uses_order_snapshot_and_never_claims_unverified_right(self):
        snapshot = (self.order.product_name_snapshot,
                    self.order.product_version_snapshot, self.order.amount_minor)
        type(self.product).objects.filter(pk=self.product.pk).update(
            name='Nombre actual distinto', version='versión nueva', price='999.00')
        response = self.client.get(self.url())
        self.assertContains(response, snapshot[0])
        self.assertContains(response, snapshot[1])
        self.assertContains(response, f'{snapshot[2] / 100:.2f} MXN')
        self.assertNotContains(response, 'Nombre actual distinto')
        self.assertContains(response, format_commercial_reference(self.order.public_id))
        self.assertContains(response, 'id="store-result-payment" hidden')
        self.assertContains(response, 'id="store-result-entitlement" hidden')
        self.assertContains(response, 'id="store-result-access" hidden')
        status = self.client.get(self.status_url()).json()
        self.assertEqual((status['state'], status['paid_at_display'],
                          status['entitlement_granted']), ('pending', '', False))

    def test_result_presentation_tracks_server_flags_without_submitting(self):
        for state, allowed in [('closed', False), ('closed', True),
                               ('confirmed', False), ('confirmed', True)]:
            payload = dict(state=state, title='Título del servidor', message='Mensaje del servidor',
                           terminal=True, can_restart=allowed, entitlement_granted=state == 'confirmed',
                           payment_date_label='Fecha de pago', paid_at_display='')
            with self.subTest(state=state, allowed=allowed), patch(
                    'store.views._result_payload', return_value=payload):
                page = self.client.get(self.url())
                self.assertContains(page, f'data-state="{state}" data-terminal="true"')
                self.assertContains(page, 'Mensaje del servidor')
                self.assertContains(page, 'name="csrfmiddlewaretoken"')
                self.assertContains(page, f'name="expected_order" value="{self.order.public_id}"')
                self.assertContains(page, f'name="expected_intent" value="{self.order.creation_key}"')
                action = reverse('store_restart_checkout', args=[self.product.slug])
                hidden = '' if allowed else ' hidden'
                self.assertContains(page, f'method="post" action="{action}"{hidden}>')
                self.assertContains(page, 'id="refresh" hidden')
                self.assertNotContains(page, 'correo enviado')

    def test_result_privacy_and_identity_across_html_and_json(self):
        for url in [self.url(), self.status_url(), reverse('store_result'), reverse('store_result_status')]:
            for browser in [self.client, Client()]:
                response = browser.get(url)
                self.assertIn('private', response['Cache-Control'])
                self.assertIn('no-store', response['Cache-Control'])
                self.assertIn('Cookie', response['Vary'])
                if response['Content-Type'].startswith('text/html'):
                    self.assertContains(response, 'noindex,nofollow', status_code=response.status_code)
        page = self.client.get(self.url())
        self.assertContains(page, f'data-status-url="{self.status_url()}"')
        self.assertContains(page, f'href="{self.url()}"')
        self.assertContains(page, 'Entorno TEST')
        missing = Client().get(self.url())
        self.assertContains(missing, reverse('store_recover'), status_code=404)
        self.assertNotContains(missing, 'data-status-url', status_code=404)
        self.assertEqual(Client().get(self.status_url()).json(), {'state': 'unavailable'})
        self.assertEqual(self.client.get(reverse('store_result_status')).json(),
                         {'state': 'selection_required'})

    def test_other_session_and_guessed_identifier_cannot_read_order(self):
        stranger = Client()
        for url in (self.url(), self.status_url()):
            response = stranger.get(url)
            self.assertEqual(response.status_code, 404)
            self.assertNotIn(str(self.order.public_id), response.content.decode())
            self.assertNotIn(format_commercial_reference(self.order.public_id),
                             response.content.decode())
        self.assertEqual(self.client.get(reverse('store_result')
            + '?pedido=' + str(uuid.uuid4())).status_code, 404)
        self.assertEqual(self.client.get(self.status_url() + '&pedido=bad').status_code, 404)

    def test_two_tabs_retain_their_own_result_and_legacy_requires_selection(self):
        second = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test')
        session = self.client.session
        session['checkout_result_orders'].append(str(second.public_id))
        session['last_checkout_order'] = str(second.public_id)
        session.save()
        first_page = self.client.get(self.url())
        second_page = self.client.get(self.url(second))
        self.assertContains(first_page, str(self.order.public_id))
        self.assertNotContains(first_page, str(second.public_id))
        self.assertContains(second_page, str(second.public_id))
        self.assertEqual(self.client.get(reverse('store_result_status')).status_code, 409)
        legacy = self.client.get(reverse('store_result') + '?estado=pendiente')
        self.assertContains(legacy, 'Selecciona la compra')
        self.assertContains(first_page, 'id="store-result-restart"')
        self.assertContains(first_page, 'hidden')

    def test_legacy_result_without_order_requires_selection_when_ambiguous(self):
        second = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test')
        session = self.client.session
        session['checkout_result_orders'].append(str(second.public_id))
        session['last_checkout_order'] = str(second.public_id)
        session.save()
        page = self.client.get(reverse('store_result') + '?estado=cancelado')
        self.assertContains(page, 'Selecciona la compra')
        self.assertContains(page, str(self.order.public_id))
        self.assertContains(page, str(second.public_id))
        self.assertNotContains(page, 'Operación cerrada sin pago')
        self.assertEqual(self.client.get(reverse('store_result_status')).status_code,
                         409)

    def test_legacy_result_without_order_requires_selection_with_one_reference(self):
        response = self.client.get(reverse('store_result') + '?estado=pendiente')
        self.assertContains(response, 'Selecciona la compra')
        self.assertContains(response, str(self.order.public_id))
        self.assertEqual(self.client.get(reverse('store_result_status')).status_code,
                         409)

    def test_stale_restart_form_cannot_restart_another_intention(self):
        other = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test')
        with patch('store.views._restart_eligibility', return_value=(True, False)):
            page = self.client.get(self.url())
            self.assertContains(page, 'name="expected_order"')
            session = self.client.session
            session[f'checkout_intent_{self.product.pk}'] = {
                'creation_key': str(other.creation_key), 'product_id': self.product.pk}
            session.save()
            response = self.client.post(reverse('store_restart_checkout',
                args=[self.product.slug]), {'expected_order': str(self.order.public_id),
                'expected_intent': str(self.order.creation_key)})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.session[f'checkout_intent_{self.product.pk}']
                         ['creation_key'], str(other.creation_key))

    def test_two_sequential_public_checkouts_keep_individual_result_urls(self):
        from store.checkout_provider import PriceQuote, SimulatedCheckoutProvider

        second_product = self.second_product()
        provider = SimulatedCheckoutProvider(prices={'price_synthetic': PriceQuote(
            'price_synthetic', 'prod_synthetic', 49900, 'MXN',
            'acct_synthetic', 'test')}, account_id='acct_synthetic', environment='test')
        browser = Client()
        with patch('store.views.StripeTestProvider.from_environment', return_value=provider):
            orders = []
            for product in (self.product, second_product):
                browser.get(reverse('store_detail', args=[product.slug]))
                intention = browser.session[f'checkout_intent_{product.pk}']
                response = browser.post(reverse('store_checkout', args=[product.slug]),
                    {'intent': intention['creation_key']})
                self.assertEqual(response.status_code, 302)
                orders.append(Order.objects.get(creation_key=intention['creation_key']))
        self.assertEqual(provider.create_calls, 2)
        for order in orders:
            self.assertContains(browser.get(self.url(order)), str(order.public_id))
            self.assertEqual(browser.get(self.status_url(order)).json()['state'], 'pending')
        selection = browser.get(reverse('store_result'))
        self.assertContains(selection, 'Selecciona la compra')
        for order in orders:
            self.assertContains(selection, str(order.public_id))

    def test_two_checkout_posts_with_stale_session_writers_keep_result_access(self):
        from store.checkout_provider import PriceQuote, SimulatedCheckoutProvider

        second_product = self.second_product()
        provider = SimulatedCheckoutProvider(prices={'price_synthetic': PriceQuote(
            'price_synthetic', 'prod_synthetic', 49900, 'MXN',
            'acct_synthetic', 'test')}, account_id='acct_synthetic', environment='test')
        browser = Client()
        intents = []
        for product in (self.product, second_product):
            browser.get(reverse('store_detail', args=[product.slug]))
            intents.append(browser.session[f'checkout_intent_{product.pk}'])
        key = browser.session.session_key
        first_writer = SessionStore(session_key=key)
        second_writer = SessionStore(session_key=key)
        list(first_writer.items())
        list(second_writer.items())
        with patch('store.views.StripeTestProvider.from_environment', return_value=provider):
            for product, intention, session in zip(
                    (self.product, second_product), intents,
                    (first_writer, second_writer)):
                request = RequestFactory().post(reverse('store_checkout',
                    args=[product.slug]), {'intent': intention['creation_key']})
                request.session = session
                self.assertEqual(checkout_view(request, product.slug).status_code, 302)
        first_writer.save()
        second_writer.save()
        orders = [Order.objects.get(creation_key=intent['creation_key'])
                  for intent in intents]
        stored = browser.session['checkout_result_orders']
        self.assertEqual(len(stored), 1)  # Django SessionStore: última escritura gana.
        for order in orders:
            self.assertContains(browser.get(self.url(order)), str(order.public_id))

    def test_lost_session_reference_after_intent_removed_only_affects_lookup(self):
        second = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test')
        before = (Order.objects.count(), FinancialVerification.objects.count(),
                  DeliveryDownloadAttempt.objects.count())
        session = self.client.session
        session['checkout_result_orders'] = [str(second.public_id)]
        session['last_checkout_order'] = str(second.public_id)
        session.pop(f'checkout_intent_{self.product.pk}', None)
        session.save()
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.assertContains(self.client.get(self.url(second)), str(second.public_id))
        self.assertEqual(before, (Order.objects.count(),
            FinancialVerification.objects.count(), DeliveryDownloadAttempt.objects.count()))

    def test_status_get_is_read_only_and_does_not_call_stripe(self):
        before = (Order.objects.count(), FinancialVerification.objects.count(),
                  DeliveryDownloadAttempt.objects.count())
        with patch('store.views.StripeTestProvider.from_environment',
                   side_effect=AssertionError('Stripe must not be called')):
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(self.status_url())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(any(query['sql'].lstrip().upper().startswith(
            ('INSERT', 'UPDATE', 'DELETE')) for query in queries))
        self.assertEqual(before, (Order.objects.count(),
            FinancialVerification.objects.count(), DeliveryDownloadAttempt.objects.count()))

    def test_temporary_status_error_does_not_report_payment_failure(self):
        with patch('store.views._result_payload', side_effect=DatabaseError):
            response = self.client.get(self.status_url())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'state': 'temporarily_unavailable'})
        self.assertIn('no-store', response['Cache-Control'])
