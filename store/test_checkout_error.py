"""Contingencias TI-03 con pedidos sintéticos, sin proveedor externo."""

import uuid
from unittest.mock import patch

from django.db import connection
from django.test import Client, RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from store import views
from store.order_services import close_unpaid_order, create_order
from store.test_orders import published_product


@override_settings(CHECKOUT_RETURN_ORIGIN='http://testserver')
class CheckoutErrorTests(TestCase):
    def setUp(self):
        self.product = published_product()
        self.client = Client(enforce_csrf_checks=True)
        self.ready = self.enterContext(patch('store.views._ready', return_value=True))
        self.enterContext(patch('store.views.StripeTestProvider.from_environment'))
        self.start = self.enterContext(patch('store.views.start_checkout'))
        self.detail = reverse('store_detail', args=[self.product.slug])
        self.checkout = reverse('store_checkout', args=[self.product.slug])
        self.restart = reverse('store_restart_checkout', args=[self.product.slug])
        self.client.get(self.detail)
        self.key = f'checkout_intent_{self.product.pk}'
        self.intent = self.client.session[self.key]
        self.order = create_order(product_id=self.product.pk, environment='test',
                                  creation_key=uuid.UUID(self.intent['creation_key']))
        self.url = views._result_url(self.order)
        self.csrf = self.client.cookies['csrftoken'].value
        self.fields = dict(expected_order=str(self.order.public_id),
                           expected_intent=str(self.order.creation_key), csrfmiddlewaretoken=self.csrf)

    def error(self, exc):
        self.start.side_effect = exc
        return self.client.post(self.checkout, {'intent': self.intent['creation_key'],
                                                'csrfmiddlewaretoken': self.csrf})

    def check_actions(self, page, *, query=True, restart=False):
        self.assertEqual(page.status_code, 409)
        self.assertEqual(page['Referrer-Policy'], 'same-origin')
        self.assertIn('no-store', page['Cache-Control'])
        self.assertIn('private', page['Cache-Control'])
        self.assertIn('Cookie', page['Vary'])
        for text in ('noindex,nofollow', 'Este aviso no confirma', reverse('store_recover'),
                     reverse('contact'), 'Volver a la tienda'):
            self.assertContains(page, text, status_code=409)
        self.assertContains(page, '<main', count=1, status_code=409)
        self.assertContains(page, f'href="{self.url}"', count=int(query), status_code=409)
        self.assertContains(page, '<form', count=int(restart), status_code=409)
        if restart:
            for text in (f'method="post" action="{self.restart}"', 'name="csrfmiddlewaretoken"',
                         f'name="expected_order" value="{self.order.public_id}"',
                         f'name="expected_intent" value="{self.order.creation_key}"'):
                self.assertContains(page, text, status_code=409)
        else:
            self.assertNotContains(page, str(self.order.creation_key), status_code=409)
            self.assertNotContains(page, 'Iniciar una compra nueva', status_code=409)
        if not query:
            self.assertNotContains(page, '?pedido=', status_code=409)
            self.assertNotContains(page, str(self.order.public_id), status_code=409)

    def test_pending_and_refused_restart_link_only_to_current_order(self):
        message = 'La sesión vinculada requiere conciliación.'
        page = self.error(views.CheckoutPending(message))
        self.check_actions(page)
        self.assertContains(page, message, status_code=409)
        self.assertEqual(self.client.get(self.url).context['order'], self.order)
        self.assertEqual(Client().get(self.url).status_code, 404)
        refused = self.client.post(self.restart, self.fields)
        self.check_actions(refused)
        self.assertContains(refused, 'compra o sesión pendiente de resolver', status_code=409)
        self.assertEqual(self.client.session[self.key], self.intent)

    def test_identity_and_missing_context(self):
        other = create_order(product_id=self.product.pk, environment='test', creation_key=uuid.uuid4())
        session = self.client.session
        session['last_checkout_order'] = str(other.public_id)
        session.save()
        self.ready.return_value = False
        page = self.client.post(self.checkout, {'intent': self.intent['creation_key'],
                                                'csrfmiddlewaretoken': self.csrf})
        self.check_actions(page)
        self.assertNotContains(page, str(other.public_id), status_code=409)
        self.check_actions(self.client.post(self.checkout, {'csrfmiddlewaretoken': self.csrf}), query=False)
        self.ready.return_value = True
        invalid = self.client.post(self.checkout, {'intent': other.creation_key, 'csrfmiddlewaretoken': self.csrf})
        self.check_actions(invalid, query=False)
        self.assertNotContains(invalid, str(other.public_id), status_code=409)
        with patch('store.views._session_result_orders', return_value=[other]):
            self.check_actions(self.error(views.OrderConflict()), query=False)

    def test_private_errors_and_escaped_message(self):
        for error in (views.StripeProviderDataError, views.OrderConflict, views.InvalidOrderOperation,
                      views.FileVersionError):
            with self.subTest(error=error):
                page = self.error(error('internal_secret'))
                self.check_actions(page)
                self.assertNotContains(page, 'internal_secret', status_code=409)
        page = self.error(views.CheckoutPending('Revisión <b>pendiente</b>'))
        self.assertContains(page, '&lt;b&gt;pendiente&lt;/b&gt;', status_code=409)
        with patch('store.views.create_order', side_effect=views.FileVersionError()):
            self.check_actions(self.client.post(self.checkout, {'intent': self.intent['creation_key'],
                                                               'csrfmiddlewaretoken': self.csrf}))

    def test_eligibility_is_read_only_and_rechecked_on_post(self):
        close_unpaid_order(order_id=self.order.pk)
        request = RequestFactory().post(self.checkout)
        request.session = {self.key: self.intent.copy()}
        with CaptureQueriesContext(connection) as queries:
            page = views._checkout_error(request, self.product, self.intent['creation_key'],
                                         'Incidencia', order=self.order, check_restart=True)
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('UPDATE', 'INSERT', 'DELETE'))
                             for q in queries))
        self.assertEqual(request.session, {self.key: self.intent})
        self.assertContains(page, self.restart, status_code=409)
        for error in (views.OrderConflict, views.FileVersionError, views.StripeProviderDataError):
            self.check_actions(self.error(error()), restart=True)
        self.check_actions(self.error(views.CheckoutPending('Pago en revisión.')))
        with patch('store.views._restart_eligibility', return_value=(False, False)):
            self.check_actions(self.client.post(self.restart, self.fields))
        with patch('store.views.checkout_lineage_is_safe', side_effect=lambda order, lock: not lock):
            self.check_actions(self.client.post(self.restart, self.fields))
        self.assertEqual(self.client.session[self.key], self.intent)
        accepted = self.client.post(self.restart, self.fields, HTTP_ORIGIN='http://testserver')
        self.assertRedirects(accepted, self.detail, fetch_redirect_response=False)
        self.assertNotIn(self.key, self.client.session)
        self.assertEqual(self.client.session[f'checkout_predecessor_{self.product.pk}'], self.order.pk)

    def test_unrelated_rejections_keep_http_contract(self):
        self.assertEqual(self.client.get(self.restart).status_code, 405)
        for field in ('expected_order', 'expected_intent'):
            page = self.client.post(self.restart, {**self.fields, field: str(uuid.uuid4())})
            self.assertEqual((page.status_code, page.content), (409, b''))
        self.assertEqual(self.client.post(self.restart, {}).status_code, 403)
        self.assertEqual(self.client.post(self.restart, self.fields, HTTP_ORIGIN='null').status_code, 403)
        self.assertEqual(Client().post(self.restart, self.fields).status_code, 409)
        self.assertEqual(self.client.session[self.key], self.intent)
