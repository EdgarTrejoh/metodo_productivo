import hashlib
import json
import tempfile
import uuid
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from django.db import DatabaseError, IntegrityError, connection, connections, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from store.checkout_provider import PriceQuote, SimulatedCheckoutProvider
from store.checkout_services import CheckoutPending, start_checkout
from store.file_versions import select_sellable_file_version
from store.models import CheckoutRequest, DeliveryEntitlement, Order, OrderAuditEvent, PaymentAttempt, ProductFileVersion
from store.order_services import (InvalidOrderOperation, OrderConflict,
                                  _write_authorized_state, create_order,
                                  prepare_payment_attempt)
from store.test_orders import published_product


def checkout_fixture(root, slug):
    product = published_product(slug=slug)
    product.stripe_product_id = 'prod_synthetic'
    product.stripe_price_id = 'price_synthetic'
    product.save()
    content = b'synthetic checkout file'
    revision = uuid.uuid4().hex
    path = Path(root) / 'synthetic-object' / revision
    path.parent.mkdir()
    path.write_bytes(content)
    version = ProductFileVersion.objects.create(product=product, backend='local',
        object_identifier='synthetic-object', version_id=revision,
        sha256=hashlib.sha256(content).hexdigest(), size_bytes=len(content))
    select_sellable_file_version(product_id=product.pk, version_id=version.pk)
    order = create_order(product_id=product.pk, creation_key=uuid.uuid4(), environment='test')
    provider = SimulatedCheckoutProvider(prices={'price_synthetic': PriceQuote(
        'price_synthetic', 'prod_synthetic', 49900, 'MXN', 'acct_synthetic', 'test')},
        account_id='acct_synthetic', environment='test')
    return product, version, order, provider, path


class CheckoutServiceTests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        context = override_settings(PRIVATE_PRODUCT_ROOT=Path(self.temp.name))
        context.enable()
        self.addCleanup(context.disable)
        self.product, self.version, self.order, self.provider, self.path = checkout_fixture(
            self.temp.name, f'checkout-{uuid.uuid4().hex}')
        self.operation = uuid.uuid4()
        self.key = uuid.uuid4()

    def start(self):
        return start_checkout(order_id=self.order.pk, operation_id=self.operation,
            request_idempotency_key=self.key, provider=self.provider,
            return_origin='https://example.invalid')

    def test_one_line_exact_price_and_repeated_intention(self):
        first = self.start()
        second = self.start()
        self.assertEqual(first, second)
        self.assertEqual(self.provider.create_calls, 1)
        self.assertEqual((self.provider.last_request['mode'], self.provider.last_request['quantity'],
                          self.provider.last_request['payment_method_types']), ('payment', 1, ('card',)))
        self.assertEqual(PaymentAttempt.objects.filter(order=self.order).count(), 1)
        self.assertEqual(CheckoutRequest.objects.filter(attempt_id=first.attempt_id, state='bound').count(), 1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.AWAITING_PAYMENT)
        self.assertIsNone(self.order.paid_at)
        self.assertFalse(DeliveryEntitlement.objects.exists())
        self.assertEqual(OrderAuditEvent.objects.filter(order=self.order, action='session_open').count(), 1)
        self.assertEqual(OrderAuditEvent.objects.filter(order=self.order, action='awaiting_payment').count(), 1)
        with self.assertRaises(OrderConflict):
            start_checkout(order_id=self.order.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=self.provider,
                return_origin='https://example.invalid')

    def test_existing_checkout_request_keeps_legacy_return_urls(self):
        attempt = prepare_payment_attempt(order_id=self.order.pk,
            operation_id=self.operation, provider_account_id='acct_synthetic',
            request_idempotency_key=self.key)
        params = dict(mode='payment', price_id='price_synthetic', quantity=1,
            payment_method_types=('card',),
            success_url='https://example.invalid/tienda/resultado/?estado=pendiente',
            cancel_url='https://example.invalid/tienda/resultado/?estado=cancelado',
            client_reference_id=str(self.order.public_id), operation_id=self.operation)
        digest = hashlib.sha256(json.dumps(
            params, sort_keys=True, default=str).encode()).hexdigest()
        session = self.provider.create_session(idempotency_key=str(self.key), **params)
        request = CheckoutRequest.objects.create(attempt=attempt, parameters_sha256=digest)
        request.state = CheckoutRequest.State.BOUND
        request.session_id = session.session_id
        request.session_expires_at = session.expires_at
        request.save(update_fields=['state', 'session_id', 'session_expires_at'])
        _write_authorized_state(PaymentAttempt.objects.filter(pk=attempt.pk),
            state=PaymentAttempt.State.SESSION_OPEN,
            checkout_session_id=session.session_id, bound_at=timezone.now(),
            updated_at=timezone.now())
        _write_authorized_state(Order.objects.filter(pk=self.order.pk),
            state=Order.State.AWAITING_PAYMENT, updated_at=timezone.now())
        self.assertTrue(self.start().session_id)
        self.assertEqual(self.provider.last_request['success_url'], params['success_url'])
        self.assertEqual(self.provider.last_request['cancel_url'], params['cancel_url'])
        self.assertEqual(CheckoutRequest.objects.get(attempt=attempt).parameters_sha256,
                         digest)
        self.assertEqual(self.start().session_id, f'cs_test_{self.operation.hex}')
        self.assertEqual(self.provider.create_calls, 1)

    def test_lost_response_recovers_same_session(self):
        self.provider.lost_response_once = True
        with self.assertRaises(CheckoutPending):
            self.start()
        self.assertEqual(PaymentAttempt.objects.get(order=self.order).state, 'prepared')
        self.assertEqual(CheckoutRequest.objects.get(attempt__order=self.order).state, 'uncertain')
        result = self.start()
        self.assertEqual(result.session_id, f'cs_test_{self.operation.hex}')
        self.assertEqual(self.provider.create_calls, 1)
        self.assertFalse(DeliveryEntitlement.objects.exists())

    def test_session_id_cannot_bind_to_second_order(self):
        first = self.start()
        second_order = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test')
        session = self.provider.get_session(idempotency_key=str(self.key))
        with patch.object(self.provider, 'create_session', return_value=session):
            with self.assertRaises(IntegrityError):
                start_checkout(order_id=second_order.pk, operation_id=uuid.uuid4(),
                    request_idempotency_key=uuid.uuid4(), provider=self.provider,
                    return_origin='https://example.invalid')
        self.assertEqual(PaymentAttempt.objects.filter(checkout_session_id=first.session_id).count(), 1)

    def test_rejects_price_account_file_and_origin(self):
        self.provider.prices['price_synthetic'] = PriceQuote(
            'price_synthetic', 'prod_synthetic', 49800, 'MXN', 'acct_synthetic', 'test')
        with self.assertRaises(InvalidOrderOperation):
            self.start()
        self.assertFalse(PaymentAttempt.objects.exists())
        self.provider.prices['price_synthetic'] = PriceQuote(
            'price_synthetic', 'prod_synthetic', 49900, 'MXN', 'acct_synthetic', 'test')
        self.path.unlink()
        with self.assertRaises(ValueError):
            self.start()
        self.path.write_bytes(b'synthetic checkout file')
        with self.assertRaises(InvalidOrderOperation):
            start_checkout(order_id=self.order.pk, operation_id=self.operation,
                request_idempotency_key=self.key, provider=self.provider,
                return_origin='https://external.invalid')
        self.provider.account_id = 'acct_other'
        with self.assertRaises(InvalidOrderOperation):
            self.start()

    def test_direct_sql_cannot_fabricate_payment(self):
        self.start()
        if connection.vendor != 'postgresql':
            self.skipTest('Las guardas SQL financieras requieren PostgreSQL.')
        attempt = PaymentAttempt.objects.get(order=self.order)
        for table, row_id in (('store_order', self.order.pk), ('store_paymentattempt', attempt.pk)):
            field = 'state'
            target = 'paid' if table == 'store_order' else 'succeeded'
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(f'UPDATE {table} SET {field} = %s WHERE id = %s', [target, row_id])

    def test_direct_sql_cannot_skip_session_binding(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Las guardas SQL de Checkout requieren PostgreSQL.')
        attempt = PaymentAttempt.objects.create(order=self.order, operation_id=uuid.uuid4(),
            request_idempotency_key=uuid.uuid4(), attempt_number=1,
            provider_account_id='acct_synthetic', environment='test',
            amount_minor=49900, currency='MXN')
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("UPDATE store_paymentattempt SET state = 'session_open', checkout_session_id = 'cs_test_fake', bound_at = now() WHERE id = %s", [attempt.pk])
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("UPDATE store_order SET state = 'awaiting_payment' WHERE id = %s", [self.order.pk])


@override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True,
                   CHECKOUT_RETURN_ORIGIN='https://example.invalid')
class CheckoutPublicIntentTests(TestCase):
    def test_public_checkout_uses_session_bound_intent_without_email(self):
        with tempfile.TemporaryDirectory() as root, override_settings(
                PRIVATE_PRODUCT_ROOT=Path(root)):
            product, _, _, provider, _ = checkout_fixture(root, 'public-intent')
            detail_url = reverse('store_detail', args=[product.slug])
            checkout_url = reverse('store_checkout', args=[product.slug])
            browser = Client(enforce_csrf_checks=True)
            detail = browser.get(detail_url)
            self.assertEqual(detail.status_code, 200)
            self.assertNotContains(detail, 'checkout-email')
            self.assertNotContains(detail, 'name="email"')
            intent = browser.session[f'checkout_intent_{product.pk}']
            self.assertEqual(intent['product_id'], product.pk)
            csrf = browser.cookies['csrftoken'].value
            with patch('store.views.StripeTestProvider.from_environment', return_value=provider):
                first = browser.post(checkout_url, {'intent': intent['creation_key'],
                    'csrfmiddlewaretoken': csrf})
                second = browser.post(checkout_url, {'intent': intent['creation_key'],
                    'csrfmiddlewaretoken': csrf})
            self.assertEqual((first.status_code, second.status_code), (302, 302))
            order = Order.objects.get(creation_key=intent['creation_key'])
            self.assertIn(str(order.public_id), browser.session['checkout_result_orders'])
            neutral_url = 'https://example.invalid/tienda/resultado/?pedido=' + str(order.public_id)
            self.assertEqual(provider.last_request['success_url'], neutral_url)
            self.assertEqual(provider.last_request['cancel_url'], neutral_url)
            self.assertEqual(order.buyer_email, '')
            self.assertEqual(PaymentAttempt.objects.filter(order=order).count(), 1)
            self.assertEqual(provider.create_calls, 1)
            other_browser = Client(enforce_csrf_checks=True)
            other_browser.get(detail_url)
            rejected = other_browser.post(checkout_url, {'intent': intent['creation_key'],
                'csrfmiddlewaretoken': other_browser.cookies['csrftoken'].value})
            self.assertEqual(rejected.status_code, 409)
            self.assertEqual(Order.objects.filter(creation_key=intent['creation_key']).count(), 1)
            second_root = Path(root) / 'second-product'
            second_root.mkdir()
            with override_settings(PRIVATE_PRODUCT_ROOT=second_root):
                other_product, _, _, _, _ = checkout_fixture(second_root, 'other-public-intent')
            other_url = reverse('store_checkout', args=[other_product.slug])
            self.assertEqual(browser.post(other_url, {'intent': intent['creation_key'],
                'csrfmiddlewaretoken': csrf}).status_code, 409)
            self.assertEqual(browser.post(reverse('store_restart_checkout', args=[product.slug]),
                {'csrfmiddlewaretoken': csrf}).status_code, 409)
            self.assertEqual(browser.session[f'checkout_intent_{product.pk}'], intent)

    def test_uncertain_session_cannot_restart_intention(self):
        with tempfile.TemporaryDirectory() as root, override_settings(
                PRIVATE_PRODUCT_ROOT=Path(root)):
            product, _, _, provider, _ = checkout_fixture(root, 'uncertain-intent')
            browser = Client(enforce_csrf_checks=True)
            browser.get(reverse('store_detail', args=[product.slug]))
            intent = browser.session[f'checkout_intent_{product.pk}']
            csrf = browser.cookies['csrftoken'].value
            provider.lost_response_once = True
            with patch('store.views.StripeTestProvider.from_environment', return_value=provider):
                response = browser.post(reverse('store_checkout', args=[product.slug]),
                    {'intent': intent['creation_key'], 'csrfmiddlewaretoken': csrf})
            self.assertEqual(response.status_code, 409)
            self.assertNotContains(response, '<form', status_code=409)
            order = Order.objects.get(creation_key=intent['creation_key'])
            result_url = reverse('store_result') + '?pedido=' + str(order.public_id)
            self.assertContains(response, f'href="{result_url}"', status_code=409)
            self.assertEqual(CheckoutRequest.objects.get(attempt__order=order).state,
                             CheckoutRequest.State.UNCERTAIN)
            restart = browser.post(reverse('store_restart_checkout', args=[product.slug]),
                {'csrfmiddlewaretoken': csrf, 'expected_order': order.public_id,
                 'expected_intent': order.creation_key})
            self.assertContains(restart, f'href="{result_url}"', status_code=409)
            self.assertNotContains(restart, '<form', status_code=409)
            self.assertEqual(browser.session[f'checkout_intent_{product.pk}'], intent)

    def test_missing_intent_cannot_create_order(self):
        with tempfile.TemporaryDirectory() as root, override_settings(
                PRIVATE_PRODUCT_ROOT=Path(root)):
            product, _, _, _, _ = checkout_fixture(root, 'missing-intent')
            before = Order.objects.count()
            response = self.client.post(reverse('store_checkout', args=[product.slug]),
                                        {'intent': str(uuid.uuid4()), 'email': 'forged@example.invalid'})
            self.assertEqual(response.status_code, 409)
            self.assertNotContains(response, 'name="expected_order"', status_code=409)
            self.assertEqual(Order.objects.count(), before)


class CheckoutConcurrencyTests(TransactionTestCase):
    @override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True,
                       CHECKOUT_RETURN_ORIGIN='https://example.invalid')
    def test_two_http_posts_same_session_csrf_and_intention_share_checkout(self):
        if connection.vendor != 'postgresql':
            self.skipTest('La concurrencia requiere PostgreSQL.')
        with tempfile.TemporaryDirectory() as root, override_settings(
                PRIVATE_PRODUCT_ROOT=Path(root)):
            product, _, _, provider, _ = checkout_fixture(root, 'http-concurrent')
            browser = Client(enforce_csrf_checks=True)
            browser.get(reverse('store_detail', args=[product.slug]))
            intent = browser.session[f'checkout_intent_{product.pk}']
            cookies = deepcopy(browser.cookies)
            checkout_url = reverse('store_checkout', args=[product.slug])
            csrf = browser.cookies['csrftoken'].value
            gate = Barrier(2)

            def post(_):
                worker = Client(enforce_csrf_checks=True)
                worker.cookies.update(cookies)
                gate.wait(timeout=5)
                try:
                    return worker.post(checkout_url, {'intent': intent['creation_key'],
                        'csrfmiddlewaretoken': csrf}).status_code
                finally:
                    connections.close_all()

            with patch('store.views.StripeTestProvider.from_environment', return_value=provider):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    statuses = list(pool.map(post, range(2)))
                retry = browser.post(checkout_url, {'intent': intent['creation_key'],
                    'csrfmiddlewaretoken': csrf})
            self.assertIn(302, statuses)
            self.assertTrue(all(code in (302, 409) for code in statuses))
            self.assertEqual(retry.status_code, 302)
            order = Order.objects.get(creation_key=intent['creation_key'])
            self.assertEqual(Order.objects.filter(creation_key=intent['creation_key']).count(), 1)
            self.assertEqual(PaymentAttempt.objects.filter(order=order).count(), 1)
            self.assertEqual(CheckoutRequest.objects.filter(attempt__order=order).count(), 1)
            self.assertEqual(provider.create_calls, 1)

    def test_same_intention_concurrent_posts_share_order_attempt_and_session(self):
        if connection.vendor != 'postgresql':
            self.skipTest('La concurrencia requiere PostgreSQL.')
        with tempfile.TemporaryDirectory() as root, override_settings(
                PRIVATE_PRODUCT_ROOT=Path(root)):
            product, _, _, provider, _ = checkout_fixture(root, 'same-intention')
            creation_key, operation, request_key = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
            barrier = __import__('threading').Barrier(2)

            def run():
                barrier.wait(timeout=5)
                try:
                    order = create_order(product_id=product.pk, creation_key=creation_key,
                                         environment='test')
                    return start_checkout(order_id=order.pk, operation_id=operation,
                        request_idempotency_key=request_key, provider=provider,
                        return_origin='https://example.invalid')
                except CheckoutPending:
                    return None
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(lambda _: run(), range(2)))
            order = Order.objects.get(creation_key=creation_key)
            self.assertEqual(PaymentAttempt.objects.filter(order=order).count(), 1)
            self.assertEqual(CheckoutRequest.objects.filter(attempt__order=order).count(), 1)
            self.assertEqual(provider.create_calls, 1)
            self.assertEqual(start_checkout(order_id=order.pk, operation_id=operation,
                request_idempotency_key=request_key, provider=provider,
                return_origin='https://example.invalid').session_id,
                PaymentAttempt.objects.get(order=order).checkout_session_id)

    def test_two_operations_create_one_active_attempt(self):
        if connection.vendor != 'postgresql':
            self.skipTest('La concurrencia requiere PostgreSQL.')
        with tempfile.TemporaryDirectory() as root:
            with override_settings(PRIVATE_PRODUCT_ROOT=Path(root)):
                _, _, order, provider, _ = checkout_fixture(root, 'checkout-concurrent')

                def run():
                    try:
                        return start_checkout(order_id=order.pk, operation_id=uuid.uuid4(),
                            request_idempotency_key=uuid.uuid4(), provider=provider,
                            return_origin='https://example.invalid')
                    except OrderConflict:
                        return None
                    finally:
                        connections.close_all()

                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(lambda _: run(), range(2)))
                self.assertEqual(sum(result is not None for result in results), 1)
                self.assertEqual(PaymentAttempt.objects.filter(order=order).count(), 1)
                self.assertEqual(provider.create_calls, 1)
