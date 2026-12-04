"""B-03D: pruebas con Stripe simulado y sesiones PostgreSQL de roles distintos."""

import tempfile
import json
import uuid
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from threading import Barrier, Event, current_thread
from unittest.mock import Mock, patch

import psycopg
from psycopg import sql
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.core.management import call_command
from django.db import ProgrammingError, connection, connections
from django.test import RequestFactory, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from store.admin import DeliveryEntitlementAdmin, FinancialInvestigationAdmin
from store.checkout_provider import PriceQuote, SimulatedCheckoutProvider
from store.checkout_services import CheckoutPending, start_checkout
from store.checkout_closure import (close_unpaid_test_order,
                                    investigate_late_test_payment)
from store.delivery_services import (AccessDenied, _token, begin_download, completed_count,
    drain_recovery_outbox, ensure_access, recover_email, resolve_access,
    send_delivery_notice, stream_private_version)
from store.financial_provider import (ProviderCharge, ProviderEvidenceIncomplete,
                                      ProviderUnavailable,
                                      ProviderEvent, ProviderIntent, ProviderLine,
                                      ProviderSession, SimulatedFinancialProvider)
from store.financial_services import (FinancialConflict, _identity_value, _record_identity_with_key,
                                      _reconcile_payment,
                                      reconcile_simulated_payment, reconcile_test_payment)
from store.financial_investigations import process_investigation
from store.stripe_test_provider import StripeTestProvider
from store.test_stripe_test_provider import Page
from store.models import (CheckoutClosureEvidence, CheckoutDeliveryIdentity,
                          CheckoutRequest, DeliveryAccess, DeliveryDownloadAttempt,
                          DeliveryEntitlement, FinancialInvestigation,
                          FinancialInvestigationObservation, FinancialVerification, Order, OrderAuditEvent,
                          PaymentAttempt, PaymentProviderEvent)
from store.order_services import OrderConflict, create_order
from store.test_checkout_sessions import checkout_fixture
from store.test_webhook_evidence import CONFIG, event_body, signed
from store.views import detail as store_detail_view, restart_checkout, result as store_result_view
from store.webhook_evidence import receive_authenticated_event


class FinancialConfirmationTests(TransactionTestCase):
    databases = {'default'}
    role_passwords = {}

    def assert_current_recovery_schema(self):
        """Una reversión parcial no puede contaminar la prueba siguiente."""
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM django_migrations WHERE app='store' "
                           "AND name IN ('0020_checkout_delivery_identity', "
                           "'0021_recovery_outbox', '0022_async_capture_evidence', "
                           "'0023_financial_investigation', "
                           "'0024_checkout_closure_evidence') ORDER BY name")
            self.assertEqual([row[0] for row in cursor.fetchall()], [
                '0020_checkout_delivery_identity', '0021_recovery_outbox',
                '0022_async_capture_evidence', '0023_financial_investigation',
                '0024_checkout_closure_evidence'])
            cursor.execute("SELECT column_name FROM information_schema.columns "
                           "WHERE table_schema='public' "
                           "AND table_name='store_deliveryrecoveryrequest' "
                           "AND column_name='delivery_state'")
            self.assertEqual(cursor.fetchone(), ('delivery_state',))
            cursor.execute("SELECT to_regclass('public.store_deliveryrecoveryitem')")
            self.assertIsNotNone(cursor.fetchone()[0])
            cursor.execute("SELECT column_name FROM information_schema.columns "
                           "WHERE table_schema='public' "
                           "AND table_name='store_financialverification' "
                           "AND column_name='charge_amount_captured'")
            self.assertEqual(cursor.fetchone(), ('charge_amount_captured',))
            cursor.execute("SELECT to_regclass('public.store_financialinvestigation')")
            self.assertIsNotNone(cursor.fetchone()[0])
            cursor.execute("SELECT to_regclass('public.store_financialinvestigationobservation')")
            self.assertIsNotNone(cursor.fetchone()[0])
            cursor.execute("SELECT to_regclass('public.store_checkoutclosureevidence')")
            self.assertIsNotNone(cursor.fetchone()[0])

    def assert_partially_reverted_recovery_schema(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM django_migrations WHERE app='store' "
                           "AND name IN ('0020_checkout_delivery_identity', "
                           "'0021_recovery_outbox', '0022_async_capture_evidence', "
                           "'0023_financial_investigation') ORDER BY name")
            self.assertEqual([row[0] for row in cursor.fetchall()], [
                '0020_checkout_delivery_identity'])
            cursor.execute("SELECT column_name FROM information_schema.columns "
                           "WHERE table_schema='public' "
                           "AND table_name='store_deliveryrecoveryrequest' "
                           "AND column_name='delivery_state'")
            self.assertIsNone(cursor.fetchone())
            cursor.execute("SELECT to_regclass('public.store_deliveryrecoveryitem')")
            self.assertIsNone(cursor.fetchone()[0])

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != 'postgresql':
            return
        cls.role_passwords = {
            'mp_b03d_test_finance': uuid.uuid4().hex,
            'mp_b03d_test_web': uuid.uuid4().hex,
            'mp_b03d_test_public': uuid.uuid4().hex,
        }
        with connection.cursor() as cursor:
            cursor.execute("""
              DO $$ BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mp_b03d_test_finance') THEN
                  CREATE ROLE mp_b03d_test_finance LOGIN;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mp_b03d_test_web') THEN
                  CREATE ROLE mp_b03d_test_web LOGIN;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mp_b03d_test_public') THEN
                  CREATE ROLE mp_b03d_test_public LOGIN;
                END IF;
              END $$;
              GRANT mp_b03d_executor_test TO mp_b03d_test_finance;
              GRANT USAGE ON SCHEMA public TO mp_b03d_test_web;
              GRANT USAGE ON SCHEMA public TO mp_b03d_test_public;
              GRANT SELECT, UPDATE ON public.store_order, public.store_paymentattempt,
                public.store_paymentproviderevent TO mp_b03d_test_web;
              GRANT SELECT ON public.store_deliveryentitlement TO mp_b03d_test_web;
              GRANT SELECT, INSERT, UPDATE ON public.store_deliveryaccess TO mp_b03d_test_web;
              GRANT USAGE, SELECT ON SEQUENCE public.store_deliveryaccess_id_seq
                TO mp_b03d_test_web;
              GRANT INSERT ON public.store_deliveryentitlement TO mp_b03d_test_web;
              GRANT INSERT ON public.store_orderauditevent TO mp_b03d_test_web;
              GRANT USAGE, SELECT ON SEQUENCE public.store_orderauditevent_id_seq
                TO mp_b03d_test_web;
              GRANT SELECT, INSERT ON public.store_financialinvestigation TO mp_b03d_test_web;
              GRANT USAGE, SELECT ON SEQUENCE public.store_financialinvestigation_id_seq
                TO mp_b03d_test_web;
            """)
            for role, password in cls.role_passwords.items():
                cursor.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(
                    sql.Identifier(role), sql.Literal(password)))

    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('La frontera de roles y concurrencia requiere PostgreSQL.')
        # Migration tests may reverse and reinstall the leaf between cases.
        with connection.cursor() as cursor:
            cursor.execute('GRANT SELECT, INSERT ON public.store_financialinvestigation '
                           'TO mp_b03d_test_web')
            cursor.execute('GRANT USAGE, SELECT ON SEQUENCE '
                           'public.store_financialinvestigation_id_seq TO mp_b03d_test_web')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings_context = override_settings(PRIVATE_PRODUCT_ROOT=Path(self.temp.name))
        self.settings_context.enable()
        self.addCleanup(self.settings_context.disable)
        self.product, self.version, self.order, checkout_provider, self.file = checkout_fixture(
            self.temp.name, f'finance-{uuid.uuid4().hex}')
        self.operation = uuid.uuid4()
        self.key = uuid.uuid4()
        result = start_checkout(order_id=self.order.pk, operation_id=self.operation,
            request_idempotency_key=self.key, provider=checkout_provider,
            return_origin='https://example.invalid')
        self.attempt_id = result.attempt_id
        self.session_id = result.session_id
        self.intent_id = f'pi_test_{uuid.uuid4().hex}'
        now = timezone.now().replace(microsecond=0)
        self.success_time = now - timedelta(seconds=5)
        self.identity_email = 'fixture@example.invalid'
        self.provider = SimulatedFinancialProvider(account_id='acct_synthetic', environment='test',
            sessions={self.session_id: ProviderSession(self.session_id, 'acct_synthetic', 'test',
                now - timedelta(minutes=1), 'complete', 'paid', 'payment', self.intent_id,
                49900, 'MXN', str(self.order.public_id),
                customer_email=self.identity_email)},
            intents={self.intent_id: ProviderIntent(self.intent_id, 'acct_synthetic', 'test',
                now - timedelta(minutes=1), 'succeeded', 'automatic', 49900, 49900, 'MXN')},
            lines={self.session_id: (ProviderLine('price_synthetic', 'prod_synthetic', 1, 49900, 'MXN'),)},
            events={'evt_success': ProviderEvent('evt_success', 'acct_synthetic', 'test',
                'payment_intent.succeeded', self.intent_id, self.success_time)})

    def role_connection(self, role):
        config = connection.settings_dict
        conn = psycopg.connect(host=config['HOST'], port=config['PORT'], dbname=config['NAME'],
            user=role, password=self.role_passwords[role], autocommit=True)
        self.addCleanup(conn.close)
        return conn

    def _restart_request(self):
        return RequestFactory().post('/tienda/reiniciar/', {
            'expected_order': str(self.order.public_id),
            'expected_intent': str(self.order.creation_key),
        })

    def reconcile(self, *, provider_event_id=None, finance=None):
        finance = finance or self.role_connection('mp_b03d_test_finance')
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], customer_email=self.identity_email)
        return reconcile_simulated_payment(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance, provider_event_id=provider_event_id)

    def async_capture(self, **changes):
        intent = self.provider.intents[self.intent_id]
        self.provider.intents[self.intent_id] = replace(intent,
            capture_method='automatic_async', amount_capturable=0,
            latest_charge_id='ch_synthetic')
        charge = ProviderCharge('ch_synthetic', self.intent_id, 'acct_synthetic',
            'test', True, 49900, 49900, 'MXN', 0, False)
        self.provider.charges['ch_synthetic'] = replace(charge, **changes)

    def _expired_session(self, *, presence='absent', intent_id=''):
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], status='expired',
            payment_status='unpaid', payment_intent_id=intent_id,
            payment_intent_presence=presence, operation_id=str(self.operation),
            customer_email=None)

    def _closed_successor(self, predecessor, finance):
        operation, key = uuid.uuid4(), uuid.uuid4()
        order = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test',
            predecessor_order_id=predecessor.pk)
        checkout_provider = SimulatedCheckoutProvider(prices={
            'price_synthetic': PriceQuote('price_synthetic', 'prod_synthetic',
                49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        result = start_checkout(order_id=order.pk, operation_id=operation,
            request_idempotency_key=key, provider=checkout_provider,
            return_origin='https://example.invalid')
        self.provider.sessions[result.session_id] = replace(
            self.provider.sessions[self.session_id], id=result.session_id,
            status='expired', payment_status='unpaid', payment_intent_id='',
            payment_intent_presence='absent', client_reference_id=str(order.public_id),
            operation_id=str(operation))
        self.provider.lines[result.session_id] = self.provider.lines[self.session_id]
        self.assertEqual(close_unpaid_test_order(order_id=order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        return order

    def test_bl02d_ri_b09_ancestor_partial_payment_blocks_successor_checkout(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.async_capture()
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        second = self._closed_successor(self.order, finance)
        third = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test',
            predecessor_order_id=second.pk)
        self.provider.sessions[self.session_id] = paid_session
        self.provider.charges.pop('ch_synthetic')
        self.assertEqual(reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).reason,
            'partial_payment_after_unpaid_closure')
        checkout_provider = SimulatedCheckoutProvider(prices={
            'price_synthetic': PriceQuote('price_synthetic', 'prod_synthetic',
                49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=third.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
                return_origin='https://example.invalid')
        self.assertEqual(checkout_provider.create_calls, 0)
        with self.assertRaises(OrderConflict):
            create_order(product_id=self.product.pk, creation_key=uuid.uuid4(),
                environment='test', predecessor_order_id=second.pk)

    def test_bl02d_ri_b09_ancestor_contradiction_blocks_successor_checkout(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.async_capture()
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        second = self._closed_successor(self.order, finance)
        third = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test',
            predecessor_order_id=second.pk)
        self.provider.sessions[self.session_id] = paid_session
        self.provider.charges['ch_synthetic'] = replace(
            self.provider.charges['ch_synthetic'], amount_refunded=1)
        self.assertEqual(reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).reason,
            'contradictory_payment_after_unpaid_closure')
        checkout_provider = SimulatedCheckoutProvider(prices={
            'price_synthetic': PriceQuote('price_synthetic', 'prod_synthetic',
                49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=third.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
                return_origin='https://example.invalid')
        self.assertEqual(checkout_provider.create_calls, 0)

    def test_bl02d_ri_b09_ancestor_event_during_session_is_bound_not_exposed(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        second = self._closed_successor(self.order, finance)
        third = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test',
            predecessor_order_id=second.pk)
        checkout_provider = SimulatedCheckoutProvider(prices={
            'price_synthetic': PriceQuote('price_synthetic', 'prod_synthetic',
                49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        create_session = checkout_provider.create_session
        def event_during_session(**kwargs):
            body = event_body(session_id=self.session_id,
                operation_id=self.operation, order_id=self.order.public_id)
            receive_authenticated_event(body, signed(body), CONFIG)
            return create_session(**kwargs)
        checkout_provider.create_session = event_during_session
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=third.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
                return_origin='https://example.invalid')
        bound = CheckoutRequest.objects.get(attempt__order=third)
        self.assertEqual(bound.state, CheckoutRequest.State.BOUND)
        self.assertTrue(bound.session_id)
        self.assertEqual(checkout_provider.create_calls, 1)
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=third.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
                return_origin='https://example.invalid')
        self.assertEqual(checkout_provider.create_calls, 1)

    def test_bl02d_ri_c05_active_hold_blocks_valid_restart_form(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        self._bl02_case(kind='hold', order=self.order)
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session['checkout_result_orders'] = [str(self.order.public_id)]
        session[f'checkout_intent_{self.product.pk}'] = {
            'creation_key': str(self.order.creation_key), 'product_id': self.product.pk}
        session.save()
        payload = self.client.get(reverse('store_result_status')
            + '?pedido=' + str(self.order.public_id)).json()
        self.assertEqual((payload['state'], payload['can_restart']), ('issue', False))
        response = self.client.post(reverse('store_restart_checkout',
            args=[self.product.slug]), {
                'expected_order': str(self.order.public_id),
                'expected_intent': str(self.order.creation_key)})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.session[f'checkout_intent_{self.product.pk}']
                         ['creation_key'], str(self.order.creation_key))

    def test_bl02d_simultaneous_restarts_cannot_create_two_successors(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        session = self.client.session
        session[f'checkout_intent_{self.product.pk}'] = {
            'creation_key': str(self.order.creation_key), 'product_id': self.product.pk}
        session.save()
        writers = [SessionStore(session_key=session.session_key) for _ in range(2)]
        for writer in writers:
            list(writer.items())  # Ambas peticiones leen el mismo estado anterior.
        keys = []
        for writer in writers:
            restart = self._restart_request()
            restart.session = writer
            self.assertEqual(restart_checkout(restart, self.product.slug).status_code, 302)
            detail = RequestFactory().get('/tienda/producto/')
            detail.session = writer
            with override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True):
                self.assertEqual(store_detail_view(detail, self.product.slug).status_code, 200)
            keys.append(uuid.UUID(writer[f'checkout_intent_{self.product.pk}']
                                  ['creation_key']))
        self.assertNotEqual(keys[0], keys[1])
        def create(key):
            try:
                return create_order(product_id=self.product.pk,
                    creation_key=key, environment='test',
                    predecessor_order_id=self.order.pk).pk
            except OrderConflict:
                return 'blocked'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(create, keys))
        self.assertEqual(sum(isinstance(value, int) for value in results), 1)
        self.assertEqual(results.count('blocked'), 1)
        writers[0].save()
        writers[1].save()
        self.assertEqual(Order.objects.filter(product=self.product).count(), 2)
        self.assertEqual(OrderAuditEvent.objects.filter(
            action='checkout_restarted_from_closed',
            correlation_id=self.order.public_id).count(), 1)
        from store.views import _restart_eligibility, _result_projection
        self.order.refresh_from_db()
        self.assertEqual(_restart_eligibility(self.order), (False, False))
        self.assertEqual(_result_projection(self.order)[0], 'closed')
        selected = keys[results.index(next(value for value in results
            if isinstance(value, int)))]
        self.assertEqual(create_order(product_id=self.product.pk,
            creation_key=selected, environment='test',
            predecessor_order_id=self.order.pk).pk,
            next(value for value in results if isinstance(value, int)))

    def test_bl02d_inconsistent_lineage_is_not_used_for_checkout(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        second = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test',
            predecessor_order_id=self.order.pk)
        OrderAuditEvent.objects.create(order=self.order, operation_id=uuid.uuid4(),
            subject='order', actor='system', action='checkout_restarted_from_closed',
            correlation_id=second.public_id)
        checkout_provider = SimulatedCheckoutProvider(prices={
            'price_synthetic': PriceQuote('price_synthetic', 'prod_synthetic',
                49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=second.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
                return_origin='https://example.invalid')
        self.assertEqual(checkout_provider.create_calls, 0)

    def test_bl02d_hold_on_predecessor_blocks_existing_successor_checkout(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        second = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test',
            predecessor_order_id=self.order.pk)
        self._bl02_case(kind='hold', order=self.order)
        checkout_provider = SimulatedCheckoutProvider(prices={
            'price_synthetic': PriceQuote('price_synthetic', 'prod_synthetic',
                49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=second.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
                return_origin='https://example.invalid')
        self.assertEqual(checkout_provider.create_calls, 0)

    def test_bl02b_explicit_absence_closes_atomically_and_idempotently(self):
        self._expired_session()
        finance = self.role_connection('mp_b03d_test_finance')
        result = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(result.state, 'closed')
        self.order.refresh_from_db()
        attempt = PaymentAttempt.objects.get(pk=self.attempt_id)
        evidence = CheckoutClosureEvidence.objects.get(pk=result.evidence_id)
        self.assertEqual((self.order.state, attempt.state, evidence.pi_presence,
                          evidence.result), ('closed_unpaid', 'expired', 'absent', 'closed'))
        self.assertEqual(attempt.checkout_session_id, self.session_id)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        self.assertEqual(CheckoutClosureEvidence.objects.filter(order=self.order).count(), 1)

    def test_bl02b_ri_b04_slow_query_cannot_refresh_stale_observation(self):
        self._expired_session()
        finance = self.role_connection('mp_b03d_test_finance')
        old = timezone.now() - timedelta(minutes=6)
        with patch('store.checkout_closure.timezone.now', return_value=old):
            with self.assertRaisesRegex(psycopg.Error,
                    'closure requires complete unpaid evidence'):
                close_unpaid_test_order(order_id=self.order.pk,
                    provider=self.provider, finance_connection=finance)
        self.assertEqual(Order.objects.get(pk=self.order.pk).state,
                         Order.State.AWAITING_PAYMENT)
        self.assertFalse(CheckoutClosureEvidence.objects.filter(order=self.order).exists())
        fresh = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(fresh.state, 'closed')
        self.assertEqual(CheckoutClosureEvidence.objects.get(pk=fresh.evidence_id).checked_at.date(),
                         timezone.now().date())

    def test_bl02b_canceled_zero_closes_but_capture_blocks(self):
        self._expired_session(presence='present', intent_id=self.intent_id)
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], status='canceled',
            amount_received=0, amount_capturable=0)
        self.provider.events.clear()
        finance = self.role_connection('mp_b03d_test_finance')
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'closed')
        self.assertEqual(CheckoutClosureEvidence.objects.get(order=self.order).pi_presence,
                         'canceled')

    def test_bl02b_unknown_and_incomplete_do_not_close(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session(presence='unknown')
        result = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(result.reason, 'payment_intent_unknown')
        self.assertEqual(CheckoutClosureEvidence.objects.get(order=self.order).pi_presence,
                         'unknown')
        self._expired_session(presence='present', intent_id=self.intent_id)
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], status='canceled', amount_received=1,
            amount_capturable=0)
        result = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(result.reason, 'payment_intent_not_proven_unpaid')
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.AWAITING_PAYMENT)
        self.assertEqual(CheckoutClosureEvidence.objects.filter(order=self.order).count(), 2)

    def test_bl02b_prior_financial_contradiction_blocks_later_negative_claim(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session(presence='present', intent_id=self.intent_id)
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], status='canceled',
            amount_received=1, amount_capturable=0)
        self.provider.events.clear()
        first = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((first.state, first.reason),
                         ('review', 'payment_intent_not_proven_unpaid'))
        self.assertEqual(CheckoutClosureEvidence.objects.get(pk=first.evidence_id).result,
                         'review')
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], amount_received=0)
        with self.assertRaisesRegex(psycopg.Error, 'closure requires complete unpaid evidence'):
            close_unpaid_test_order(order_id=self.order.pk,
                provider=self.provider, finance_connection=finance)
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.AWAITING_PAYMENT)
        self.assertEqual(CheckoutClosureEvidence.objects.filter(order=self.order).count(), 1)

    def test_bl02b_ri_b05_review_is_visible_and_investigable_in_admin(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session(presence='present', intent_id=self.intent_id)
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], status='canceled',
            amount_received=1, amount_capturable=0)
        self.provider.events.clear()
        result = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(result.state, 'review')
        user = get_user_model().objects.create_user(
            'bl02b-review-test', password='test-only', is_staff=True)
        user.user_permissions.add(Permission.objects.get(
            codename='view_checkoutclosureevidence'))
        user.user_permissions.add(Permission.objects.get(
            codename='view_financialinvestigation'))
        user.user_permissions.add(Permission.objects.get(
            codename='request_financial_investigation'))
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='bl02b-test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        listing = self.client.get(reverse('otpadmin:store_checkoutclosureevidence_changelist'))
        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, 'Contradicción: revisión financiera pendiente')
        self.assertContains(listing, 'Solicitar investigación')
        detail = self.client.get(reverse('otpadmin:store_checkoutclosureevidence_change',
                                         args=[result.evidence_id]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, 'Contradicción: revisión financiera pendiente')
        self.assertEqual(self.client.post(reverse(
            'otpadmin:store_checkoutclosureevidence_change',
            args=[result.evidence_id]), {'result': 'closed'}).status_code, 403)
        investigation = self.client.post(reverse('otpadmin:store_financialinvestigation_add'),
            {'kind': 'investigate', 'order': self.order.pk, 'provider_event': '',
             'reason_code': 'operator_review', 'request_key': str(uuid.uuid4()),
             '_save': 'Save'})
        self.assertEqual(investigation.status_code, 302)
        self.assertEqual(FinancialInvestigation.objects.filter(order=self.order,
            kind='investigate').count(), 1)
        self.assertEqual(CheckoutClosureEvidence.objects.get(pk=result.evidence_id).result,
                         'review')

    def test_bl02b_transient_unknown_can_be_followed_by_explicit_absence(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session(presence='unknown')
        first = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((first.state, first.reason), ('pending', 'payment_intent_unknown'))
        self._expired_session(presence='absent')
        second = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(second.state, 'closed')
        self.assertNotEqual(first.evidence_id, second.evidence_id)
        self.assertEqual(list(CheckoutClosureEvidence.objects.filter(order=self.order)
            .order_by('pk').values_list('result', flat=True)), ['observed', 'closed'])

    def test_bl02b_worker_closes_expired_bound_session(self):
        from store.management.commands.process_test_payments import Command
        self._expired_session()
        finance = self.role_connection('mp_b03d_test_finance')
        with patch('store.management.commands.process_test_payments.drain_recovery_outbox'):
            Command()._cycle(self.provider, finance)
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.CLOSED_UNPAID)
        self.assertEqual(CheckoutClosureEvidence.objects.filter(order=self.order,
            result='closed').count(), 1)

    def test_bl02b_exact_commercial_and_account_correlation_required(self):
        self._expired_session()
        original = self.provider.sessions[self.session_id]
        finance = self.role_connection('mp_b03d_test_finance')
        for field, value in (
            ('account_id', 'acct_other'), ('environment', 'live'),
            ('client_reference_id', str(uuid.uuid4())),
            ('operation_id', str(uuid.uuid4())), ('amount_total', 49901),
            ('currency', 'USD'),
        ):
            with self.subTest(field=field):
                self.provider.sessions[self.session_id] = replace(original, **{field: value})
                result = close_unpaid_test_order(order_id=self.order.pk,
                    provider=self.provider, finance_connection=finance)
                self.assertEqual(result.reason, 'provider_purchase_mismatch')
        self.provider.sessions[self.session_id] = original
        self.provider.lines[self.session_id] = (
            replace(self.provider.lines[self.session_id][0], product_id='prod_other'),)
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).reason,
            'provider_purchase_mismatch')
        self.assertFalse(CheckoutClosureEvidence.objects.filter(order=self.order).exists())

    def test_bl02b_unbound_intention_remains_open_without_recreating_session(self):
        other_root = Path(self.temp.name) / 'unbound'
        other_root.mkdir()
        with override_settings(PRIVATE_PRODUCT_ROOT=other_root):
            _, _, order, _, _ = checkout_fixture(other_root, f'unbound-{uuid.uuid4().hex}')
        finance = self.role_connection('mp_b03d_test_finance')
        self.provider.calls.clear()
        result = close_unpaid_test_order(order_id=order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((result.state, result.reason), ('review', 'order_not_open'))
        self.assertEqual(self.provider.calls, [])
        self.assertFalse(CheckoutClosureEvidence.objects.filter(order=order).exists())

    def test_bl02b_hold_and_signed_paid_event_prevent_closure(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        self._bl02_case(kind='hold', order=self.order)
        with self.assertRaisesRegex(psycopg.Error, 'closure requires complete unpaid evidence'):
            close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
                finance_connection=finance)
        self.assertFalse(CheckoutClosureEvidence.objects.filter(order=self.order).exists())

    def test_bl02b_signed_payment_event_prevents_negative_transition(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.state, PaymentProviderEvent.State.PENDING)
        with self.assertRaisesRegex(psycopg.Error, 'closure requires complete unpaid evidence'):
            close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
                finance_connection=finance)
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.AWAITING_PAYMENT)
        self.assertFalse(CheckoutClosureEvidence.objects.filter(order=self.order).exists())

    def test_bl02b_canceled_charge_and_query_error_preserve_uncertainty(self):
        self._expired_session(presence='present', intent_id=self.intent_id)
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], status='canceled',
            amount_received=0, amount_capturable=0)
        self.provider.events.clear()
        finance = self.role_connection('mp_b03d_test_finance')
        self.provider.get_charges_for_intent = Mock(side_effect=ProviderUnavailable('synthetic'))
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'pending')
        self.provider.get_charges_for_intent = Mock(return_value=(ProviderCharge(
            'ch_synthetic', self.intent_id, 'acct_synthetic', 'test', True,
            49900, 49900, 'MXN', 0, False),))
        result = close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((result.state, result.reason),
                         ('review', 'payment_intent_not_proven_unpaid'))
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.AWAITING_PAYMENT)

    def test_bl02b_two_finance_workers_close_once(self):
        self._expired_session()
        finance = [self.role_connection('mp_b03d_test_finance') for _ in range(2)]
        barrier = Barrier(2)
        original = self.provider.get_session

        def query(session_id):
            barrier.wait(timeout=5)
            return original(session_id)

        self.provider.get_session = query

        def worker(finance_connection):
            try:
                return close_unpaid_test_order(order_id=self.order.pk,
                    provider=self.provider, finance_connection=finance_connection)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, finance))
        self.assertEqual([result.state for result in results], ['closed', 'closed'])
        self.assertEqual(CheckoutClosureEvidence.objects.filter(order=self.order).count(), 1)
        self.assertEqual(OrderAuditEvent.objects.filter(order=self.order,
            action='provider_unpaid_closure').count(), 1)

    def test_bl02b_closure_and_financial_confirmation_are_exclusive(self):
        paid_provider = self.provider
        closed_provider = deepcopy(self.provider)
        closed_provider.sessions[self.session_id] = replace(
            closed_provider.sessions[self.session_id], status='expired',
            payment_status='unpaid', payment_intent_id='',
            payment_intent_presence='absent', operation_id=str(self.operation))
        barrier = Barrier(2)
        for provider in (paid_provider, closed_provider):
            original = provider.get_session
            queried = [False]
            def query(session_id, original=original, queried=queried):
                if not queried[0]:
                    queried[0] = True
                    barrier.wait(timeout=5)
                return original(session_id)
            provider.get_session = query
        finance_paid = self.role_connection('mp_b03d_test_finance')
        finance_close = self.role_connection('mp_b03d_test_finance')

        def paid():
            try:
                return reconcile_simulated_payment(order_id=self.order.pk,
                    provider=paid_provider, finance_connection=finance_paid).state
            except (PaymentAttempt.DoesNotExist, FinancialConflict,
                    psycopg.errors.RaiseException):
                return 'blocked'
            finally:
                connections.close_all()

        def close():
            try:
                return close_unpaid_test_order(order_id=self.order.pk,
                    provider=closed_provider, finance_connection=finance_close).state
            except psycopg.errors.RaiseException:
                return 'blocked'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            paid_future = pool.submit(paid)
            close_future = pool.submit(close)
            paid_state, close_state = paid_future.result(), close_future.result()
        self.order.refresh_from_db()
        if self.order.state == Order.State.PAID:
            self.assertEqual((paid_state, close_state), ('applied', 'blocked'))
            self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
            self.assertFalse(CheckoutClosureEvidence.objects.filter(order=self.order).exists())
        else:
            self.assertEqual(self.order.state, Order.State.CLOSED_UNPAID)
            self.assertEqual((paid_state, close_state), ('review', 'closed'))
            self.assertEqual(FinancialInvestigation.objects.filter(order=self.order,
                kind='incident', reason_code='paid_after_unpaid_closure').count(), 1)
            self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02b_ri_b02_close_wins_after_paid_requery_starts(self):
        paid_provider = self.provider
        closed_provider = deepcopy(self.provider)
        closed_provider.sessions[self.session_id] = replace(
            closed_provider.sessions[self.session_id], status='expired',
            payment_status='unpaid', payment_intent_id='',
            payment_intent_presence='absent', operation_id=str(self.operation))
        query_started, resume_query = Event(), Event()
        original = paid_provider.get_session
        first = [True]
        def paused_query(session_id):
            if first[0]:
                first[0] = False
                query_started.set()
                self.assertTrue(resume_query.wait(timeout=5))
            return original(session_id)
        paid_provider.get_session = paused_query
        finance_paid = self.role_connection('mp_b03d_test_finance')
        finance_close = self.role_connection('mp_b03d_test_finance')
        def paid():
            try:
                return reconcile_simulated_payment(order_id=self.order.pk,
                    provider=paid_provider, finance_connection=finance_paid)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(paid)
            self.assertTrue(query_started.wait(timeout=5))
            closed = close_unpaid_test_order(order_id=self.order.pk,
                provider=closed_provider, finance_connection=finance_close)
            resume_query.set()
            result = future.result(timeout=10)
        self.assertEqual((closed.state, result.state, result.reason),
                         ('closed', 'review', 'paid_after_unpaid_closure'))
        self.assertEqual(FinancialInvestigation.objects.filter(order=self.order,
            kind='incident', reason_code='paid_after_unpaid_closure').count(), 1)
        self.assertEqual(Order.objects.get(pk=self.order.pk).state,
                         Order.State.CLOSED_UNPAID)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02b_closed_intention_can_restart_but_late_payment_blocks(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        request = self._restart_request()
        request.session = {f'checkout_intent_{self.product.pk}': {
            'creation_key': str(self.order.creation_key)}}
        response = restart_checkout(request, self.product.slug)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn(f'checkout_intent_{self.product.pk}', request.session)
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        receive_authenticated_event(body, signed(body), CONFIG)
        request = self._restart_request()
        request.session = {f'checkout_intent_{self.product.pk}': {
            'creation_key': str(self.order.creation_key)}}
        self.assertEqual(restart_checkout(request, self.product.slug).status_code, 409)

    def test_bl02b_ri_b03_restarted_intention_checks_prior_late_payment(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        session = {f'checkout_intent_{self.product.pk}': {
            'creation_key': str(self.order.creation_key)}}
        restart_request = self._restart_request()
        restart_request.session = session
        self.assertEqual(restart_checkout(restart_request, self.product.slug).status_code, 302)
        detail_request = RequestFactory().get('/tienda/producto/')
        detail_request.session = session
        with override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True):
            self.assertEqual(store_detail_view(detail_request, self.product.slug).status_code, 200)
        new_intention = session[f'checkout_intent_{self.product.pk}']
        self.assertEqual(new_intention['predecessor_order_id'], self.order.pk)
        new_order = create_order(product_id=self.product.pk,
            creation_key=uuid.UUID(new_intention['creation_key']), environment='test',
            predecessor_order_id=new_intention['predecessor_order_id'])
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], status='complete',
            payment_status='paid', payment_intent_id=self.intent_id,
            payment_intent_presence='present')
        body_data = json.loads(event_body(session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id))
        body_data['data']['object']['payment_intent'] = self.intent_id
        body = json.dumps(body_data, sort_keys=True).encode()
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        investigate_late_test_payment(event_id=event.pk,
            provider=self.provider, finance_connection=finance)
        checkout_provider = SimulatedCheckoutProvider(prices={'price_synthetic': PriceQuote(
            'price_synthetic', 'prod_synthetic', 49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=new_order.pk,
                operation_id=uuid.UUID(new_intention['operation_id']),
                request_idempotency_key=uuid.UUID(new_intention['request_key']),
                provider=checkout_provider, return_origin='https://example.invalid')

    def test_bl02b_ri_b03_late_event_during_new_session_is_not_exposed(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        session = {f'checkout_intent_{self.product.pk}': {
            'creation_key': str(self.order.creation_key)}}
        restart_request = self._restart_request()
        restart_request.session = session
        self.assertEqual(restart_checkout(restart_request, self.product.slug).status_code, 302)
        detail_request = RequestFactory().get('/tienda/producto/')
        detail_request.session = session
        with override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True):
            store_detail_view(detail_request, self.product.slug)
        intention = session[f'checkout_intent_{self.product.pk}']
        new_order = create_order(product_id=self.product.pk,
            creation_key=uuid.UUID(intention['creation_key']), environment='test',
            predecessor_order_id=intention['predecessor_order_id'])
        checkout_provider = SimulatedCheckoutProvider(prices={'price_synthetic': PriceQuote(
            'price_synthetic', 'prod_synthetic', 49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        create_session = checkout_provider.create_session
        def late_during_session(**kwargs):
            body = event_body(session_id=self.session_id,
                operation_id=self.operation, order_id=self.order.public_id)
            receive_authenticated_event(body, signed(body), CONFIG)
            return create_session(**kwargs)
        checkout_provider.create_session = late_during_session
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=new_order.pk,
                operation_id=uuid.UUID(intention['operation_id']),
                request_idempotency_key=uuid.UUID(intention['request_key']),
                provider=checkout_provider, return_origin='https://example.invalid')
        self.assertEqual(Order.objects.get(pk=new_order.pk).state,
                         Order.State.AWAITING_PAYMENT)
        bound = CheckoutRequest.objects.get(attempt__order=new_order)
        self.assertEqual(bound.state, CheckoutRequest.State.BOUND)
        self.assertEqual(bound.session_id,
            checkout_provider.sessions[intention['request_key']].session_id)
        self.assertEqual(checkout_provider.create_calls, 1)
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=new_order.pk,
                operation_id=uuid.UUID(intention['operation_id']),
                request_idempotency_key=uuid.UUID(intention['request_key']),
                provider=checkout_provider, return_origin='https://example.invalid')
        self.assertEqual(checkout_provider.create_calls, 1)

    def test_bl02b_ri_b06_partial_without_webhook_blocks_restarted_lineage(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.async_capture()
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        session = {f'checkout_intent_{self.product.pk}': {
            'creation_key': str(self.order.creation_key)}}
        request = self._restart_request()
        request.session = session
        self.assertEqual(restart_checkout(request, self.product.slug).status_code, 302)
        detail_request = RequestFactory().get('/tienda/producto/')
        detail_request.session = session
        with override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True):
            store_detail_view(detail_request, self.product.slug)
        intention = session[f'checkout_intent_{self.product.pk}']
        self.assertEqual(intention['predecessor_order_id'], self.order.pk)
        repeated = self._restart_request()
        repeated.session = session
        self.assertEqual(restart_checkout(repeated, self.product.slug).status_code, 409)
        self.assertEqual(session[f'checkout_intent_{self.product.pk}']['creation_key'],
                         intention['creation_key'])
        new_order = create_order(product_id=self.product.pk,
            creation_key=uuid.UUID(intention['creation_key']), environment='test',
            predecessor_order_id=intention['predecessor_order_id'])
        self.provider.sessions[self.session_id] = paid_session
        self.provider.charges.pop('ch_synthetic')
        self.assertEqual(reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).reason,
            'partial_payment_after_unpaid_closure')
        self.assertFalse(PaymentProviderEvent.objects.filter(order=self.order).exists())
        request = self._restart_request()
        request.session = {f'checkout_intent_{self.product.pk}': {
            'creation_key': str(self.order.creation_key)}}
        self.assertEqual(restart_checkout(request, self.product.slug).status_code, 409)
        checkout_provider = SimulatedCheckoutProvider(prices={'price_synthetic': PriceQuote(
            'price_synthetic', 'prod_synthetic', 49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        with self.assertRaises(CheckoutPending):
            start_checkout(order_id=new_order.pk,
                operation_id=uuid.UUID(intention['operation_id']),
                request_idempotency_key=uuid.UUID(intention['request_key']),
                provider=checkout_provider, return_origin='https://example.invalid')
        self.assertEqual(checkout_provider.create_calls, 0)
        independent = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test')
        self.assertTrue(start_checkout(order_id=independent.pk,
            operation_id=uuid.uuid4(), request_idempotency_key=uuid.uuid4(),
            provider=checkout_provider,
            return_origin='https://example.invalid').session_id)
        self.assertEqual(checkout_provider.create_calls, 1)

    def test_bl02b_ri_b06_contradictory_without_webhook_blocks_new_order(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.async_capture()
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.provider.sessions[self.session_id] = paid_session
        self.provider.charges['ch_synthetic'] = replace(
            self.provider.charges['ch_synthetic'], amount_refunded=1)
        self.assertEqual(reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).reason,
            'contradictory_payment_after_unpaid_closure')
        self.assertFalse(PaymentProviderEvent.objects.filter(order=self.order).exists())
        with self.assertRaises(OrderConflict):
            create_order(product_id=self.product.pk,
                creation_key=uuid.uuid4(), environment='test',
                predecessor_order_id=self.order.pk)

    def test_bl02b_ri_b03_clean_closure_allows_independent_new_checkout(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        new_order = create_order(product_id=self.product.pk,
            creation_key=uuid.uuid4(), environment='test',
            predecessor_order_id=self.order.pk)
        checkout_provider = SimulatedCheckoutProvider(prices={'price_synthetic': PriceQuote(
            'price_synthetic', 'prod_synthetic', 49900, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        result = start_checkout(order_id=new_order.pk,
            operation_id=uuid.uuid4(), request_idempotency_key=uuid.uuid4(),
            provider=checkout_provider, return_origin='https://example.invalid')
        self.assertTrue(result.session_id)
        self.assertEqual(Order.objects.get(pk=new_order.pk).state,
                         Order.State.AWAITING_PAYMENT)
        self.assertEqual(Order.objects.get(pk=self.order.pk).state,
                         Order.State.CLOSED_UNPAID)
        self.assertNotEqual(new_order.creation_key, self.order.creation_key)

    def test_bl02b_web_cannot_close_or_write_negative_evidence(self):
        web = self.role_connection('mp_b03d_test_web')
        with self.assertRaises(psycopg.Error):
            with web.cursor() as cursor:
                cursor.execute('SELECT public.store_bl02b_close(1)')
        with self.assertRaises(psycopg.Error):
            with web.cursor() as cursor:
                cursor.execute('INSERT INTO public.store_checkoutclosureevidence '
                               '(source_key) VALUES (%s::uuid)', (str(uuid.uuid4()),))
        anonymous = self.role_connection('mp_b03d_test_public')
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            with anonymous.cursor() as cursor:
                cursor.execute('SELECT public.store_bl02b_close(1)')

    def test_bl02b_migration_preserves_existing_purchase_and_blocks_loss(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.order.refresh_from_db()
        before = (self.order.state, self.order.amount_minor,
                  self.order.stripe_price_id_snapshot,
                  PaymentAttempt.objects.get(pk=self.attempt_id).checkout_session_id,
                  OrderAuditEvent.objects.filter(order=self.order).count())
        try:
            call_command('migrate', 'store', '0023', verbosity=0, interactive=False)
            with connection.cursor() as cursor:
                cursor.execute("SELECT to_regclass('public.store_checkoutclosureevidence')")
                self.assertIsNone(cursor.fetchone()[0])
        finally:
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)
        self.order.refresh_from_db()
        self.assertEqual((self.order.state, self.order.amount_minor,
                          self.order.stripe_price_id_snapshot,
                          PaymentAttempt.objects.get(pk=self.attempt_id).checkout_session_id,
                          OrderAuditEvent.objects.filter(order=self.order).count()), before)
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        with self.assertRaisesRegex(RuntimeError, 'negative evidence exists'):
            call_command('migrate', 'store', '0023', verbosity=0, interactive=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass('public.store_checkoutclosureevidence')")
            self.assertIsNotNone(cursor.fetchone()[0])

    def test_bl02b_0023_to_0024_preserves_paid_right_and_access(self):
        result = self.reconcile()
        entitlement = DeliveryEntitlement.objects.get(pk=result.entitlement_id)
        access = ensure_access(entitlement)
        before = (entitlement.pk, entitlement.paid_at, entitlement.expires_at,
                  entitlement.file_sha256, entitlement.download_limit,
                  access.pk, access.email, access.token_generation)
        try:
            call_command('migrate', 'store', '0023', verbosity=0, interactive=False)
            with connection.cursor() as cursor:
                cursor.execute("SELECT to_regclass('public.store_checkoutclosureevidence')")
                self.assertIsNone(cursor.fetchone()[0])
        finally:
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)
        entitlement.refresh_from_db()
        access.refresh_from_db()
        self.assertEqual((entitlement.pk, entitlement.paid_at, entitlement.expires_at,
                          entitlement.file_sha256, entitlement.download_limit,
                          access.pk, access.email, access.token_generation), before)
        self.assertEqual(CheckoutClosureEvidence.objects.count(), 0)

    def test_bl02b_ri_a4_07_web_cannot_forge_financial_requery(self):
        event = PaymentProviderEvent.objects.create(
            provider='stripe', provider_account_id='acct_synthetic',
            environment='test', external_event_id=f'evt_{uuid.uuid4().hex}',
            event_type='checkout.session.completed', external_object_id=self.session_id,
            raw_sha256='0'*64, provider_created_at=timezone.now(),
            verified_at=timezone.now(), state='verified')
        event.order = self.order
        event.attempt_id = self.attempt_id
        event.state = 'pending_reconciliation'
        event.save(update_fields=['order', 'attempt', 'state'])
        web = self.role_connection('mp_b03d_test_web')
        with self.assertRaisesRegex(psycopg.Error, 'unauthorized requery audit'):
            with web.cursor() as cursor:
                cursor.execute('INSERT INTO public.store_orderauditevent '
                    '(order_id,attempt_id,operation_id,subject,actor,actor_ref,action,'
                    'from_state,to_state,reason,correlation_id,occurred_at) VALUES '
                    '(%s,%s,%s::uuid,%s,%s,%s,%s,%s,%s,%s,%s::uuid,now())',
                    (self.order.pk,self.attempt_id,str(uuid.uuid4()),'attempt','system',
                     f'event:{event.pk}','late_event_requery','pending','ready',
                     '0'*64,str(uuid.uuid4())))
        anonymous = self.role_connection('mp_b03d_test_public')
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            with anonymous.cursor() as cursor:
                cursor.execute('INSERT INTO public.store_orderauditevent '
                    '(order_id,attempt_id,operation_id,subject,actor,actor_ref,action,'
                    'from_state,to_state,reason,occurred_at) VALUES '
                    '(%s,%s,%s::uuid,%s,%s,%s,%s,%s,%s,%s,now())',
                    (self.order.pk,self.attempt_id,str(uuid.uuid4()),'attempt','system',
                     f'event:{event.pk}','late_event_requery','pending','ready','0'*64))
        with web.cursor() as cursor:
            cursor.execute('INSERT INTO public.store_orderauditevent '
                '(order_id,attempt_id,operation_id,subject,actor,actor_ref,action,'
                'from_state,to_state,reason,occurred_at) VALUES '
                '(%s,%s,%s::uuid,%s,%s,%s,%s,%s,%s,%s,now())',
                (self.order.pk,self.attempt_id,str(uuid.uuid4()),'attempt','system',
                 'web','ordinary_note','','',''))

    def test_bl02b_ri_a4_07_financial_requery_is_bound_to_one_event(self):
        self.async_capture()
        applied = self.reconcile()
        body_a = event_body(session_id=self.session_id, operation_id=self.operation,
                            order_id=self.order.public_id)
        body_b = event_body(session_id=self.session_id, operation_id=self.operation,
                            order_id=self.order.public_id)
        first, _ = receive_authenticated_event(body_a, signed(body_a), CONFIG)
        second, _ = receive_authenticated_event(body_b, signed(body_b), CONFIG)
        finance = self.role_connection('mp_b03d_test_finance')
        result, identity_key = _record_identity_with_key(finance,
            applied.verification_id, self.identity_email, source=f'late-event-{first.pk}')
        self.assertEqual(result, 'valid')
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_record_requery('
                '%s::bigint,%s::bigint,%s::uuid,%s)',
                (first.pk, applied.verification_id, str(identity_key), '0'*64))
            audit_id = cursor.fetchone()[0]
            self.assertEqual(OrderAuditEvent.objects.get(pk=audit_id).actor_ref,
                             f'event:{first.pk}')
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'does not corroborate'):
                cursor.execute('SELECT public.store_bl02_corrob_event('
                    '%s::bigint,%s::bigint,%s::uuid,%s::bigint)',
                    (second.pk, applied.verification_id, str(identity_key), audit_id))
            cursor.execute('SELECT public.store_bl02_corrob_event('
                '%s::bigint,%s::bigint,%s::uuid,%s::bigint)',
                (first.pk, applied.verification_id, str(identity_key), audit_id))
            self.assertTrue(cursor.fetchone()[0])

    def test_bl02b_late_paid_webhook_creates_priority_incident_without_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], status='complete',
            payment_status='paid', payment_intent_id=self.intent_id,
            payment_intent_presence='present')
        body_data = json.loads(event_body(session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id))
        body_data['data']['object']['payment_intent'] = self.intent_id
        body = json.dumps(body_data, sort_keys=True).encode()
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.state, PaymentProviderEvent.State.PENDING)
        result = investigate_late_test_payment(event_id=event.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((result.state, result.reason),
                         ('review', 'paid_after_unpaid_closure'))
        case = FinancialInvestigation.objects.get(pk=result.evidence_id)
        self.assertEqual((case.state, case.reason_code, case.provider_event_id),
                         ('review', 'paid_after_unpaid_closure', event.pk))
        self.assertEqual(investigate_late_test_payment(event_id=event.pk,
            provider=self.provider, finance_connection=finance).evidence_id, case.pk)
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.CLOSED_UNPAID)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02b_late_different_intent_remains_contradictory_and_prioritized(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session(presence='present', intent_id=self.intent_id)
        original_intent = self.provider.intents[self.intent_id]
        self.provider.intents[self.intent_id] = replace(original_intent,
            status='canceled', amount_received=0, amount_capturable=0)
        self.provider.events.clear()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        later_intent_id = f'pi_test_{uuid.uuid4().hex}'
        self.provider.intents[later_intent_id] = replace(original_intent, id=later_intent_id)
        self.provider.events['evt_later'] = ProviderEvent('evt_later',
            'acct_synthetic', 'test', 'payment_intent.succeeded', later_intent_id,
            self.success_time)
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], status='complete',
            payment_status='paid', payment_intent_id=later_intent_id,
            payment_intent_presence='present')
        body_data = json.loads(event_body(session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id))
        body_data['data']['object']['payment_intent'] = later_intent_id
        body = json.dumps(body_data, sort_keys=True).encode()
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.state, PaymentProviderEvent.State.CONTRADICTION)
        result = investigate_late_test_payment(event_id=event.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(result.reason, 'paid_after_unpaid_closure')
        self.assertEqual(FinancialInvestigation.objects.get(pk=result.evidence_id).state,
                         'review')
        self.assertEqual(PaymentProviderEvent.objects.get(pk=event.pk).state,
                         PaymentProviderEvent.State.CONTRADICTION)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02b_ri_b01_worker_processes_contradictory_late_event(self):
        from store.management.commands.process_test_payments import Command
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], status='complete',
            payment_status='paid', payment_intent_id=self.intent_id,
            payment_intent_presence='present')
        body_data = json.loads(event_body(session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id))
        body_data['data']['object']['payment_intent'] = self.intent_id
        body = json.dumps(body_data, sort_keys=True).encode()
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        PaymentProviderEvent.objects.filter(pk=event.pk).update(
            state=PaymentProviderEvent.State.CONTRADICTION,
            reason_code='synthetic_late_conflict')
        with patch('store.management.commands.process_test_payments.drain_recovery_outbox'):
            Command()._cycle(self.provider, finance)
        self.assertEqual(FinancialInvestigation.objects.filter(provider_event=event,
            kind='incident', reason_code='paid_after_unpaid_closure').count(), 1)
        self.assertEqual(PaymentProviderEvent.objects.get(pk=event.pk).state,
                         PaymentProviderEvent.State.CONTRADICTION)
        self.assertEqual(Order.objects.get(pk=self.order.pk).state,
                         Order.State.CLOSED_UNPAID)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        with patch('store.management.commands.process_test_payments.drain_recovery_outbox'):
            Command()._cycle(self.provider, finance)
        self.assertEqual(FinancialInvestigation.objects.filter(provider_event=event,
            kind='incident', reason_code='paid_after_unpaid_closure').count(), 1)

    def test_bl02b_ri_b02_paid_requery_without_local_webhook_records_incident(self):
        finance = self.role_connection('mp_b03d_test_finance')
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.provider.sessions[self.session_id] = paid_session
        result = reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((result.state, result.reason),
                         ('review', 'paid_after_unpaid_closure'))
        self.assertEqual(FinancialInvestigation.objects.filter(order=self.order,
            provider_event__isnull=True, kind='incident',
            reason_code='paid_after_unpaid_closure').count(), 1)
        self.assertEqual(OrderAuditEvent.objects.filter(order=self.order,
            action='late_payment_after_closure').count(), 1)
        self.assertEqual(reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).state, 'review')
        self.assertEqual(FinancialInvestigation.objects.filter(order=self.order,
            kind='incident').count(), 1)
        self.assertEqual(Order.objects.get(pk=self.order.pk).state,
                         Order.State.CLOSED_UNPAID)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02b_ri_b02_partial_paid_requery_remains_in_priority_review(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.async_capture()
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.provider.sessions[self.session_id] = paid_session
        self.provider.charges.pop('ch_synthetic')
        result = reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((result.state, result.reason),
                         ('review', 'partial_payment_after_unpaid_closure'))
        self.assertEqual(FinancialInvestigation.objects.filter(order=self.order,
            kind='incident', result_code='priority_financial_review').count(), 1)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02b_ri_b02_explicit_investigation_of_closed_order_is_audited(self):
        finance = self.role_connection('mp_b03d_test_finance')
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.provider.sessions[self.session_id] = paid_session
        case = self._bl02_case(order=self.order)
        self.assertTrue(process_investigation(case.pk, provider=self.provider,
            finance_connection=finance,
            investigate=lambda **kwargs: _reconcile_payment(
                **kwargs, allow_confirmation=False)))
        case.refresh_from_db()
        self.assertEqual((case.state, case.result_code),
                         ('review', 'paid_after_unpaid_closure'))
        self.assertEqual(FinancialInvestigationObservation.objects.filter(
            investigation=case, result_code='paid_after_unpaid_closure').count(), 1)
        self.assertEqual(FinancialInvestigation.objects.filter(order=self.order,
            kind='incident', reason_code='paid_after_unpaid_closure').count(), 1)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02b_ri_b01_old_unresolved_events_do_not_starve_new_event(self):
        from store.management.commands.process_test_payments import Command
        finance = self.role_connection('mp_b03d_test_finance')
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], status='complete',
            payment_status='paid', payment_intent_id=self.intent_id,
            payment_intent_presence='present')
        for _ in range(20):
            old = PaymentProviderEvent.objects.create(
                provider='stripe', provider_account_id='acct_synthetic',
                environment='test', external_event_id=f'evt_{uuid.uuid4().hex}',
                event_type='checkout.session.completed', external_object_id=self.session_id,
                raw_sha256='0'*64, provider_created_at=timezone.now(),
                verified_at=timezone.now(), state='verified',
                claimed_payment_intent_id='pi_other', claimed_payment_status='paid',
                claimed_amount_minor=self.order.amount_minor,
                claimed_currency=self.order.currency)
            old.order = self.order
            old.attempt_id = self.attempt_id
            old.state = PaymentProviderEvent.State.CONTRADICTION
            old.save(update_fields=['order', 'attempt', 'state'])
        body_data = json.loads(event_body(session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id))
        body_data['data']['object']['payment_intent'] = self.intent_id
        body = json.dumps(body_data, sort_keys=True).encode()
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.order_id, self.order.pk)
        self.assertEqual(event.state, PaymentProviderEvent.State.PENDING)
        with patch('store.management.commands.process_test_payments.drain_recovery_outbox'):
            Command()._cycle(self.provider, finance)
            self.assertEqual(PaymentProviderEvent.objects.filter(order=self.order,
                last_attempt_at__isnull=False).count(), 20)
            self.assertEqual(list(PaymentProviderEvent.objects.filter(order=self.order,
                state__in=(PaymentProviderEvent.State.PENDING,
                           PaymentProviderEvent.State.CONTRADICTION))
                .order_by('retry_count', 'last_attempt_at', 'pk')
                .values_list('pk', flat=True)[:1]),
                [event.pk])
            Command()._cycle(self.provider, finance)
        self.assertEqual(FinancialInvestigation.objects.filter(provider_event=event,
            kind='incident', reason_code='paid_after_unpaid_closure').count(), 1)
        self.assertGreater(PaymentProviderEvent.objects.filter(order=self.order,
            last_attempt_at__isnull=False).count(), 20)

    def test_bl02_async_capture_full_path_and_idempotence(self):
        self.async_capture()
        finance = self.role_connection('mp_b03d_test_finance')
        result = self.reconcile(finance=finance)
        self.assertEqual(result.state, 'applied')
        verification = FinancialVerification.objects.get(pk=result.verification_id)
        self.assertEqual((verification.capture_method, verification.charge_id,
                          verification.charge_amount_captured,
                          verification.charge_account_id,
                          verification.charge_environment),
                         ('automatic_async', 'ch_synthetic', 49900, 'acct_synthetic', 'test'))
        self.assertEqual(self.reconcile(finance=finance).entitlement_id, result.entitlement_id)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_async_capture_rejects_contradictory_charge(self):
        for changes, reason in (
            ({'captured': False}, 'charge_not_captured'),
            ({'amount_captured': 49899}, 'charge_amount_mismatch'),
            ({'amount_refunded': 1}, 'charge_refunded_or_disputed'),
            ({'disputed': True}, 'charge_refunded_or_disputed'),
            ({'payment_intent_id': 'pi_other'}, 'charge_correlation_mismatch'),
            ({'currency': 'USD'}, 'charge_terms_mismatch'),
            ({'account_id': 'acct_other'}, 'charge_correlation_mismatch'),
            ({'environment': 'live'}, 'charge_correlation_mismatch'),
        ):
            with self.subTest(changes=changes):
                self.async_capture(**changes)
                result = self.reconcile()
                self.assertEqual((result.state, result.reason), ('review', reason))
                verification = FinancialVerification.objects.get(pk=result.verification_id)
                self.assertEqual(verification.state, 'review')
                self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_async_capture_pending_evidence(self):
        self.async_capture()
        self.provider.charges.clear()
        result = self.reconcile()
        self.assertEqual((result.state, result.reason), ('pending_delivery', 'charge_unavailable'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.provider.get_charge = Mock(side_effect=ProviderEvidenceIncomplete('synthetic'))
        result = self.reconcile()
        self.assertEqual((result.state, result.reason), ('pending_delivery', 'charge_incomplete'))
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], amount_capturable=None)
        result = self.reconcile()
        self.assertEqual((result.state, result.reason),
                         ('pending_delivery', 'capture_evidence_incomplete'))
        self.assertEqual(FinancialVerification.objects.filter(order=self.order,
            state='pending_delivery').count(), 3)

    def test_bl02_async_identity_absent_holds_delivery(self):
        self.async_capture()
        self.identity_email = None
        result = self.reconcile()
        self.assertEqual((result.state, result.reason), ('review', 'identity_absent'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_async_identity_invalid_holds_delivery(self):
        self.async_capture()
        self.identity_email = 'invalid address'
        result = self.reconcile()
        self.assertEqual((result.state, result.reason), ('review', 'identity_invalid'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_async_identity_contradiction_holds_delivery(self):
        self.async_capture()
        self.identity_email = None
        self.assertEqual(self.reconcile().reason, 'identity_absent')
        self.identity_email = 'later@example.invalid'
        result = self.reconcile()
        self.assertEqual((result.state, result.reason), ('review', 'identity_conflict'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_async_intent_and_charge_preconditions(self):
        self.async_capture()
        intent = self.provider.intents[self.intent_id]
        for facts, reason in (
            ({'amount_received': 49899}, 'amount_received_mismatch'),
            ({'amount_capturable': 1}, 'amount_capturable_mismatch'),
        ):
            with self.subTest(facts=facts):
                self.provider.intents[self.intent_id] = replace(intent, **facts)
                result = self.reconcile()
                self.assertEqual((result.state, result.reason), ('review', reason))
                self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.provider.intents[self.intent_id] = intent

    def test_bl02_async_sql_revalidates_and_restricts_financial_authority(self):
        self.async_capture()
        finance = self.role_connection('mp_b03d_test_finance')
        web = self.role_connection('mp_b03d_test_web')
        signature = ('public.store_b03d_record_async(uuid,bigint,bigint,bigint,text,text,'
            'text,text,text,timestamptz,bigint,text,text,text,integer,text,text,'
            'text,text,text,bigint,bigint,text,text,text,text,boolean,bigint,bigint,text,bigint,boolean)')
        with finance.cursor() as cursor:
            cursor.execute('SELECT has_function_privilege(current_user, %s, %s)',
                           (signature, 'EXECUTE'))
            self.assertTrue(cursor.fetchone()[0])
            cursor.execute('SELECT EXISTS(SELECT 1 FROM pg_proc p, '
                           'LATERAL aclexplode(p.proacl) a WHERE p.oid=%s::regprocedure '
                           "AND a.grantee=0 AND a.privilege_type='EXECUTE')", (signature,))
            self.assertFalse(cursor.fetchone()[0])
        with web.cursor() as cursor:
            cursor.execute('SELECT has_function_privilege(current_user, %s, %s)',
                           (signature, 'EXECUTE'))
            self.assertFalse(cursor.fetchone()[0])
        args = (uuid.uuid4(), self.order.pk, self.attempt_id, None,
            'acct_synthetic', 'test', self.session_id, self.intent_id, 'evt_success',
            self.success_time, 49900, 'MXN', 'price_synthetic', 'prod_synthetic',
            1, 'ready', '', 'complete', 'paid', 'succeeded', 49900, 0,
            'ch_synthetic', self.intent_id, 'acct_synthetic', 'test', False,
            49900, 49900, 'MXN', 0, False)
        query = 'SELECT public.store_b03d_record_async(' + ','.join(['%s'] * len(args)) + ')'
        with finance.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'async capture evidence is not conforming'):
                cursor.execute(query, args)
        with web.cursor() as cursor:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute(query, args)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_async_concurrent_reconciliation_grants_once(self):
        self.async_capture()
        finance = [self.role_connection('mp_b03d_test_finance') for _ in range(2)]
        barrier = Barrier(2)

        def worker(finance_connection):
            barrier.wait(timeout=5)
            try:
                return reconcile_simulated_payment(order_id=self.order.pk,
                    provider=self.provider, finance_connection=finance_connection)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, finance))
        self.assertEqual([result.state for result in results], ['applied', 'applied'])
        self.assertEqual(len({result.entitlement_id for result in results}), 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_async_evidence_blocks_automatic_schema_reversal(self):
        self.async_capture()
        self.assertEqual(self.reconcile().state, 'applied')
        try:
            with self.assertRaisesRegex(RuntimeError, 'async evidence exists'):
                call_command('migrate', 'store', '0021', verbosity=0, interactive=False)
        finally:
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)
        self.assert_current_recovery_schema()
        self.assertEqual(FinancialVerification.objects.get(order=self.order).capture_method,
                         'automatic_async')

    def test_bl02_async_signed_webhook_replay_does_not_duplicate_right(self):
        self.async_capture()
        body = event_body(session_id=self.session_id, operation_id=self.operation,
            order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        first = self.reconcile(provider_event_id=event.pk)
        self.assertEqual(first.state, 'applied')
        duplicate, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(duplicate.pk, event.pk)
        self.assertEqual(self.reconcile().entitlement_id, first.entitlement_id)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_async_private_file_unavailable_holds_concession(self):
        self.async_capture()
        self.file.unlink()
        held = self.reconcile()
        self.assertEqual((held.state, held.reason),
                         ('pending_delivery', 'file_temporarily_unavailable'))
        verification = FinancialVerification.objects.get(pk=held.verification_id)
        self.assertEqual(verification.capture_method, 'automatic_async')
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.file.write_bytes(b'synthetic checkout file')
        self.assertEqual(self.reconcile().state, 'applied')

    def test_bl02_ready_async_cannot_be_reused_as_automatic(self):
        self.async_capture()
        with patch('store.financial_services._record_identity',
                   side_effect=RuntimeError('synthetic interruption')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic interruption'):
                self.reconcile()
        self.assertEqual(FinancialVerification.objects.get(order=self.order).state, 'ready')
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], capture_method='automatic')
        result = self.reconcile()
        self.assertEqual((result.state, result.reason),
                         ('review', 'provider_purchase_mismatch'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_ready_automatic_cannot_be_reused_as_async(self):
        with patch('store.financial_services._record_identity',
                   side_effect=RuntimeError('synthetic interruption')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic interruption'):
                self.reconcile()
        self.assertIsNone(FinancialVerification.objects.get(order=self.order).capture_method)
        self.async_capture()
        result = self.reconcile()
        self.assertEqual((result.state, result.reason),
                         ('review', 'provider_purchase_mismatch'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_later_capture_contradiction_blocks_earlier_ready(self):
        self.async_capture()
        with patch('store.financial_services._record_identity',
                   side_effect=RuntimeError('synthetic interruption')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic interruption'):
                self.reconcile()
        favorable = self.provider.charges['ch_synthetic']
        self.provider.charges['ch_synthetic'] = replace(favorable, amount_refunded=49900)
        contradictory = self.reconcile()
        self.assertEqual((contradictory.state, contradictory.reason),
                         ('review', 'charge_refunded_or_disputed'))
        self.provider.charges['ch_synthetic'] = favorable
        held = self.reconcile()
        self.assertEqual((held.state, held.reason), ('review', 'financial_conflict'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_incomplete_charge_keeps_durable_paid_observation(self):
        self.async_capture()
        self.provider.charges.clear()
        pending = self.reconcile()
        self.assertEqual((pending.state, pending.reason),
                         ('pending_delivery', 'charge_unavailable'))
        observed = FinancialVerification.objects.get(pk=pending.verification_id)
        self.assertEqual((observed.state, observed.paid_at, observed.payment_intent_id),
                         ('pending_delivery', self.success_time, self.intent_id))
        self.assertEqual(CheckoutDeliveryIdentity.objects.get(
            verification=observed).result, 'valid')
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.async_capture()
        applied = self.reconcile()
        self.assertEqual(applied.state, 'applied')
        self.assertEqual(FinancialVerification.objects.get(pk=observed.pk).state,
                         'pending_delivery')
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_postgrant_refund_records_review_without_revocation(self):
        self.async_capture()
        first = self.reconcile()
        self.assertEqual(first.state, 'applied')
        self.provider.charges['ch_synthetic'] = replace(
            self.provider.charges['ch_synthetic'], amount_refunded=49900)
        later = self.reconcile()
        self.assertEqual((later.state, later.reason, later.entitlement_id),
                         ('applied', 'charge_refunded_or_disputed', first.entitlement_id))
        self.assertEqual(FinancialVerification.objects.filter(
            order=self.order, state='review',
            reason_code='charge_refunded_or_disputed').count(), 1)
        self.assertEqual(self.reconcile().entitlement_id, first.entitlement_id)
        self.assertEqual(FinancialVerification.objects.filter(
            order=self.order, state='review',
            reason_code='charge_refunded_or_disputed').count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def _race_async_ready_against(self, contradictory_provider):
        from store import financial_services
        finance = [self.role_connection('mp_b03d_test_finance') for _ in range(2)]
        ready = Event()
        release = Event()
        record_identity = financial_services._record_identity

        def pause_after_ready(*args, **kwargs):
            result = record_identity(*args, **kwargs)
            if current_thread().name.startswith('favorable'):
                ready.set()
                if not release.wait(timeout=10):
                    raise RuntimeError('synthetic race timeout')
            return result

        def reconcile(provider, finance_connection):
            try:
                return reconcile_simulated_payment(order_id=self.order.pk,
                    provider=provider, finance_connection=finance_connection)
            finally:
                connections.close_all()

        with patch('store.financial_services._record_identity', side_effect=pause_after_ready):
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix='favorable') as good:
                with ThreadPoolExecutor(max_workers=1, thread_name_prefix='contradictory') as bad:
                    future = good.submit(reconcile, self.provider, finance[0])
                    self.assertTrue(ready.wait(timeout=10))
                    contrary = bad.submit(reconcile, contradictory_provider,
                                          finance[1]).result(timeout=15)
                    release.set()
                    favorable = future.result(timeout=15)
        return favorable, contrary

    def test_bl02_concurrent_refund_blocks_ready_before_grant(self):
        self.async_capture()
        contrary = deepcopy(self.provider)
        contrary.charges['ch_synthetic'] = replace(
            contrary.charges['ch_synthetic'], amount_refunded=49900)
        favorable, contradictory = self._race_async_ready_against(contrary)
        self.assertEqual((contradictory.state, contradictory.reason),
                         ('review', 'charge_refunded_or_disputed'))
        self.assertEqual((favorable.state, favorable.reason),
                         ('review', 'financial_conflict'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_concurrent_capture_method_change_blocks_ready(self):
        self.async_capture()
        contrary = deepcopy(self.provider)
        contrary.intents[self.intent_id] = replace(
            contrary.intents[self.intent_id], capture_method='automatic')
        favorable, contradictory = self._race_async_ready_against(contrary)
        self.assertEqual((contradictory.state, contradictory.reason),
                         ('review', 'provider_purchase_mismatch'))
        self.assertEqual((favorable.state, favorable.reason),
                         ('review', 'financial_conflict'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_same_async_key_rejects_different_state_and_facts(self):
        self.async_capture()
        with patch('store.financial_services._record_identity',
                   side_effect=RuntimeError('synthetic interruption')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic interruption'):
                self.reconcile()
        ready = FinancialVerification.objects.get(order=self.order)
        args = (ready.source_key, self.order.pk, self.attempt_id, None,
            'acct_synthetic', 'test', self.session_id, self.intent_id, 'evt_success',
            self.success_time, 49900, 'MXN', 'price_synthetic', 'prod_synthetic',
            1, 'review', 'charge_refunded_or_disputed', 'complete', 'paid',
            'succeeded', 49900, 0, 'ch_synthetic', self.intent_id,
            'acct_synthetic', 'test', True, 49900, 49900, 'MXN', 49900, False)
        query = 'SELECT public.store_b03d_record_async(' + ','.join(['%s'] * len(args)) + ')'
        with self.role_connection('mp_b03d_test_finance').cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'conflicting async verification key'):
                cursor.execute(query, args)
        self.assertEqual(FinancialVerification.objects.filter(order=self.order).count(), 1)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_periodic_and_webhook_observe_same_incomplete_charge(self):
        self.async_capture()
        self.provider.charges.clear()
        periodic = self.reconcile()
        body = event_body(session_id=self.session_id, operation_id=self.operation,
            order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        webhook = self.reconcile(provider_event_id=event.pk)
        self.assertEqual((periodic.state, webhook.state),
                         ('pending_delivery', 'pending_delivery'))
        self.assertEqual(FinancialVerification.objects.filter(order=self.order,
            state='pending_delivery').count(), 2)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def _ready_without_identity(self, finance):
        # Prueba SQL de bajo nivel: simula una READY histórica anterior a la evidencia.
        with finance.cursor() as cursor:
            cursor.execute("""SELECT public.store_b03d_record(
              %s::uuid,%s::bigint,%s::bigint,NULL::bigint,%s,%s,%s,%s,%s,
              %s::timestamptz,%s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
              (str(uuid.uuid4()), self.order.pk, self.attempt_id, 'acct_synthetic',
               'test', self.session_id, self.intent_id, 'evt_success', self.success_time,
               self.order.amount_minor, 'MXN', self.order.stripe_price_id_snapshot,
               self.order.stripe_product_id_snapshot, 1, 'ready', ''))
            return FinancialVerification.objects.get(pk=cursor.fetchone()[0])

    def _record_identity(self, finance, verification, result='valid', email='lab@example.invalid'):
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_bl01_record_identity(%s::bigint,%s::uuid,%s,%s)',
                (verification.pk, str(uuid.uuid4()), result, email))
            return cursor.fetchone()[0]

    def _confirm_identity(self, finance, verification):
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)', (verification.pk,))
            return cursor.fetchone()[0]

    def _pending_verification(self, finance):
        with finance.cursor() as cursor:
            cursor.execute("""SELECT public.store_b03d_record(
              %s::uuid,%s::bigint,%s::bigint,NULL::bigint,%s,%s,%s,%s,%s,
              %s::timestamptz,%s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
              (str(uuid.uuid4()), self.order.pk, self.attempt_id, 'acct_synthetic',
               'test', self.session_id, self.intent_id, 'evt_success', self.success_time,
               self.order.amount_minor, 'MXN', self.order.stripe_price_id_snapshot,
               self.order.stripe_product_id_snapshot, 1, 'pending_delivery',
               'file_temporarily_unavailable'))
            return FinancialVerification.objects.get(pk=cursor.fetchone()[0])

    def test_bl01_identity_valid_financial_confirmation_and_replay(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.assertEqual(self.order.buyer_email, '')
        snapshots = (self.order.amount_minor, self.order.stripe_price_id_snapshot,
                     self.order.file_revision_snapshot, self.order.file_sha256_snapshot)
        verification = self._ready_without_identity(finance)
        identity_id = self._record_identity(finance, verification)
        identity = CheckoutDeliveryIdentity.objects.get(pk=identity_id)
        self.assertEqual((identity.verification_id, identity.result, identity.source),
            (verification.pk, 'valid', 'stripe_session_customer_details'))
        entitlement_id = self._confirm_identity(finance, verification)
        self.assertEqual(self._confirm_identity(finance, verification), entitlement_id)
        self.order.refresh_from_db()
        verification.refresh_from_db()
        self.assertEqual((self.order.state, self.order.buyer_email, verification.state),
            ('paid', 'lab@example.invalid', 'applied'))
        self.assertEqual((self.order.amount_minor, self.order.stripe_price_id_snapshot,
                          self.order.file_revision_snapshot, self.order.file_sha256_snapshot), snapshots)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        entitlement = DeliveryEntitlement.objects.get(pk=entitlement_id)
        access = ensure_access(entitlement)
        self.assertEqual(access.email, self.order.buyer_email)
        self.assertEqual(ensure_access(entitlement).pk, access.pk)
        self.assertEqual(DeliveryAccess.objects.filter(entitlement=entitlement).count(), 1)
        self.assertEqual(DeliveryEntitlementAdmin(DeliveryEntitlement, admin.site).completed_downloads(entitlement), 0)

    def test_bl01_reconciler_records_checkout_identity_without_manual_insert(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.identity_email = '  Checkout@Example.invalid  '
        result = self.reconcile(finance=finance)
        self.assertEqual(result.state, 'applied')
        self.order.refresh_from_db()
        self.assertEqual(self.order.buyer_email, 'checkout@example.invalid')
        evidence = CheckoutDeliveryIdentity.objects.get(verification_id=result.verification_id)
        self.assertEqual((evidence.email, evidence.result),
                         ('checkout@example.invalid', 'valid'))
        self.assertEqual(self.reconcile(finance=finance).entitlement_id, result.entitlement_id)
        self.assertEqual(CheckoutDeliveryIdentity.objects.count(), 1)

    @override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True)
    def test_bl02c_result_moves_from_pending_to_confirmed_after_grant(self):
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session['checkout_result_orders'] = [str(self.order.public_id)]
        session[f'checkout_intent_{self.product.pk}'] = {
            'creation_key': str(self.order.creation_key)}
        session.save()
        url = reverse('store_result_status') + '?pedido=' + str(self.order.public_id)
        self.assertEqual(self.client.get(url).json()['state'], 'pending')
        self.assertEqual(self.reconcile().state, 'applied')
        confirmed = self.client.get(url).json()
        self.assertEqual((confirmed['state'], confirmed['terminal']),
                         ('confirmed', True))
        self.assertTrue(confirmed['can_restart'])
        page = self.client.get(reverse('store_result')
            + '?pedido=' + str(self.order.public_id) + '&estado=cancelado')
        self.assertContains(page, 'Compra confirmada')
        self.assertNotContains(page, 'correo enviado')
        self.assertNotContains(page, '/static/store_result.js')
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.product.status = 'draft'
        self.product.save()
        self.assertEqual(self.client.get(url).json()['state'], 'confirmed')
        self.assertFalse(self.client.get(url).json()['can_restart'])

    def test_bl02c_observed_payment_without_grant_remains_distinct(self):
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session.save()
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], customer_email=None)
        result = reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider,
            finance_connection=self.role_connection('mp_b03d_test_finance'))
        self.assertEqual(result.state, 'review')
        status = self.client.get(reverse('store_result_status')
            + '?pedido=' + str(self.order.public_id) + '&estado=cancelado').json()
        self.assertEqual((status['state'], status['can_restart']),
                         ('observed', False))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    @override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True)
    def test_bl02c_closed_unpaid_then_late_partial_payment_shows_issue(self):
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session[f'checkout_intent_{self.product.pk}'] = {
            'creation_key': str(self.order.creation_key)}
        session.save()
        finance = self.role_connection('mp_b03d_test_finance')
        paid_session = self.provider.sessions[self.session_id]
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance)
        url = reverse('store_result_status') + '?pedido=' + str(self.order.public_id)
        closed = self.client.get(url).json()
        self.assertEqual((closed['state'], closed['can_restart']), ('closed', True))
        self.async_capture()
        self.provider.sessions[self.session_id] = paid_session
        self.provider.charges.pop('ch_synthetic')
        self.assertEqual(reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).reason,
            'partial_payment_after_unpaid_closure')
        issue = self.client.get(url).json()
        self.assertEqual((issue['state'], issue['can_restart']), ('issue', False))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02c_closed_with_pending_paid_event_requires_review(self):
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session[f'checkout_intent_{self.product.pk}'] = {
            'creation_key': str(self.order.creation_key)}
        session.save()
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=self.role_connection('mp_b03d_test_finance'))
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.state, PaymentProviderEvent.State.PENDING)
        response = self.client.get(reverse('store_result_status')
            + '?pedido=' + str(self.order.public_id)).json()
        self.assertEqual((response['state'], response['can_restart']),
                         ('issue', False))
        self.assertEqual(self.client.post(reverse('store_restart_checkout',
            args=[self.product.slug]), {
                'expected_order': str(self.order.public_id),
                'expected_intent': str(self.order.creation_key)}).status_code, 409)

    def test_bl02c_closed_with_active_hold_requires_review(self):
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session.save()
        self._expired_session()
        close_unpaid_test_order(order_id=self.order.pk, provider=self.provider,
            finance_connection=self.role_connection('mp_b03d_test_finance'))
        self._bl02_case(kind='hold', order=self.order)
        response = self.client.get(reverse('store_result_status')
            + '?pedido=' + str(self.order.public_id)).json()
        self.assertEqual((response['state'], response['can_restart']),
                         ('issue', False))

    def test_bl02c_negative_evidence_review_does_not_claim_payment_or_impago(self):
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session.save()
        self._expired_session(presence='present', intent_id=self.intent_id)
        self.provider.intents[self.intent_id] = replace(
            self.provider.intents[self.intent_id], status='canceled',
            amount_received=1, amount_capturable=0)
        self.provider.events.clear()
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider,
            finance_connection=self.role_connection('mp_b03d_test_finance')).state,
            'review')
        response = self.client.get(reverse('store_result_status')
            + '?pedido=' + str(self.order.public_id)).json()
        self.assertEqual(response['state'], 'issue')
        self.assertNotIn('confirmado', response['message'])
        self.assertNotIn('sin pago', response['message'])
        self.order.refresh_from_db()
        self.assertEqual(self.order.state, Order.State.AWAITING_PAYMENT)
        self.assertEqual(close_unpaid_test_order(order_id=self.order.pk,
            provider=self.provider,
            finance_connection=self.role_connection('mp_b03d_test_finance')).state,
            'review')
        with self.assertRaises(OrderConflict):
            create_order(product_id=self.product.pk, creation_key=uuid.uuid4(),
                environment='test', predecessor_order_id=self.order.pk)

    def test_bl02c_historical_grant_remains_confirmed_with_late_review(self):
        session = self.client.session
        session['last_checkout_order'] = str(self.order.public_id)
        session.save()
        self.assertEqual(self.reconcile().state, 'applied')
        entitlement = DeliveryEntitlement.objects.get(order=self.order)
        self._bl02_case(kind='incident', order=self.order)
        response = self.client.get(reverse('store_result_status')
            + '?pedido=' + str(self.order.public_id)).json()
        self.assertEqual(response['state'], 'confirmed')
        self.assertTrue(DeliveryEntitlement.objects.filter(pk=entitlement.pk).exists())

    def test_bl01_historical_ready_without_identity_is_requeried(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        self.assertFalse(CheckoutDeliveryIdentity.objects.filter(verification=ready).exists())
        result = self.reconcile(finance=finance)
        self.assertEqual((result.state, result.verification_id), ('applied', ready.pk))
        self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
            verification=ready, result='valid').count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl01_absent_and_invalid_checkout_email_hold_observed_payment(self):
        for email, reason in ((None, 'identity_absent'), ('not-an-email', 'identity_invalid')):
            with self.subTest(reason=reason):
                finance = self.role_connection('mp_b03d_test_finance')
                self.provider.sessions[self.session_id] = replace(
                    self.provider.sessions[self.session_id], customer_email=email)
                result = reconcile_simulated_payment(order_id=self.order.pk,
                    provider=self.provider, finance_connection=finance)
                self.assertEqual((result.state, result.reason), ('review', reason))
                self.assertEqual(FinancialVerification.objects.filter(
                    order=self.order, state='review', reason_code=reason,
                    paid_at__isnull=False).count(), 1)
                self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
                    verification_id__in=FinancialVerification.objects.filter(order=self.order)
                    .values('pk')).count(), 1)
                self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
                browser_return = RequestFactory().get('/tienda/resultado/?estado=cancelado')
                browser_return.session = {'last_checkout_order': str(self.order.public_id)}
                message = store_result_view(browser_return).content.decode()
                self.assertIn('pago TEST está registrado', message)
                self.assertNotIn('No se ha confirmado el pago', message)
                with self.assertRaisesRegex(CheckoutPending, 'pago en revisión'):
                    start_checkout(order_id=self.order.pk, operation_id=self.operation,
                        request_idempotency_key=self.key,
                        provider=SimulatedCheckoutProvider(prices={},
                            account_id='acct_synthetic', environment='test'),
                        return_origin='https://example.invalid')
                again = reconcile_simulated_payment(order_id=self.order.pk,
                    provider=self.provider, finance_connection=finance)
                self.assertEqual((again.state, again.verification_id),
                                 ('review', result.verification_id))
                self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
                    verification__order=self.order).count(), 1)
                # Cada variante usa una nueva orden; la siguiente subprueba la crea abajo.
                if reason == 'identity_absent':
                    self._new_checkout_for_identity_case()

    def _new_checkout_for_identity_case(self):
        second_root = Path(self.temp.name) / 'identity-case-2'
        second_root.mkdir()
        second_settings = override_settings(PRIVATE_PRODUCT_ROOT=second_root)
        second_settings.enable()
        self.addCleanup(second_settings.disable)
        self.product, self.version, self.order, checkout_provider, self.file = checkout_fixture(
            second_root, f'identity-{uuid.uuid4().hex}')
        self.operation = uuid.uuid4()
        self.key = uuid.uuid4()
        self.session_id = start_checkout(order_id=self.order.pk, operation_id=self.operation,
            request_idempotency_key=self.key, provider=checkout_provider,
            return_origin='https://example.invalid').session_id
        self.attempt_id = PaymentAttempt.objects.get(order=self.order).pk
        self.intent_id = f'pi_test_{uuid.uuid4().hex}'
        self.provider.sessions = {self.session_id: replace(next(iter(self.provider.sessions.values())),
            id=self.session_id, payment_intent_id=self.intent_id,
            client_reference_id=str(self.order.public_id))}
        self.provider.intents = {self.intent_id: replace(next(iter(self.provider.intents.values())),
            id=self.intent_id)}
        self.provider.lines = {self.session_id: (ProviderLine('price_synthetic',
            'prod_synthetic', 1, 49900, 'MXN'),)}
        self.provider.events = {'evt_success_second': ProviderEvent('evt_success_second',
            'acct_synthetic', 'test', 'payment_intent.succeeded', self.intent_id,
            self.success_time)}

    def test_bl01_different_authenticated_session_observation_blocks_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        with patch('store.financial_services._file_status', return_value=(
                'pending_delivery', 'file_temporarily_unavailable')):
            first = self.reconcile(finance=finance)
        self.assertEqual(first.state, 'pending_delivery')
        self.identity_email = 'different@example.invalid'
        second = self.reconcile(finance=finance)
        self.assertEqual((second.state, second.reason), ('review', 'identity_conflict'))
        self.assertEqual(FinancialVerification.objects.filter(order=self.order,
            state='ready').count(), 1)
        self.assertTrue(CheckoutDeliveryIdentity.objects.filter(result='conflict',
            verification__order=self.order).exists())
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl01_concurrent_checkout_calls_cannot_recharge_observed_payment(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], customer_email=None)
        self.assertEqual(reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance).reason, 'identity_absent')
        checkout_provider = SimulatedCheckoutProvider(prices={},
            account_id='acct_synthetic', environment='test')
        gate = Barrier(2)

        def call(_):
            gate.wait(timeout=5)
            try:
                start_checkout(order_id=self.order.pk, operation_id=self.operation,
                    request_idempotency_key=self.key, provider=checkout_provider,
                    return_origin='https://example.invalid')
            except CheckoutPending as exc:
                self.assertIn('pago en revisión', str(exc))
                return 'blocked'
            finally:
                connections.close_all()
            return 'unexpected_session'

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(call, range(2))), ['blocked', 'blocked'])
        self.assertEqual(checkout_provider.create_calls, 0)
        self.assertEqual(PaymentAttempt.objects.filter(order=self.order).count(), 1)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl01_late_authenticated_identity_conflict_keeps_applied_right(self):
        finance = self.role_connection('mp_b03d_test_finance')
        first = self.reconcile(finance=finance)
        self.identity_email = 'later@example.invalid'
        later = self.reconcile(finance=finance)
        self.assertEqual((later.state, later.reason, later.entitlement_id),
                         ('applied', 'identity_conflict', first.entitlement_id))
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.assertTrue(CheckoutDeliveryIdentity.objects.filter(
            verification_id=first.verification_id, result='conflict').exists())
        self.identity_email = 'fixture@example.invalid'
        retry = self.reconcile(finance=finance)
        self.assertEqual((retry.state, retry.reason, retry.entitlement_id),
                         ('applied', 'identity_conflict', first.entitlement_id))

    def test_bl01_concurrent_distinct_authenticated_identities_are_both_recorded(self):
        finance = [self.role_connection('mp_b03d_test_finance') for _ in range(2)]
        first_provider = self.provider
        second_provider = SimulatedFinancialProvider(account_id='acct_synthetic',
            environment='test', sessions={self.session_id: replace(
                self.provider.sessions[self.session_id],
                customer_email='other@example.invalid')},
            intents=self.provider.intents, lines=self.provider.lines,
            events=self.provider.events)
        second_started, first_done = Event(), Event()
        original_session = second_provider.get_session
        original_intent = second_provider.get_intent

        def second_session(session_id):
            result = original_session(session_id)
            second_started.set()
            return result

        def delayed_intent(intent_id):
            if not first_done.wait(timeout=5):
                raise AssertionError('La primera conciliación no concluyó')
            return original_intent(intent_id)

        second_provider.get_session = second_session
        second_provider.get_intent = delayed_intent

        def run(item):
            provider, role = item
            try:
                return reconcile_simulated_payment(order_id=self.order.pk,
                    provider=provider, finance_connection=role)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            later_future = pool.submit(run, (second_provider, finance[1]))
            self.assertTrue(second_started.wait(timeout=5))
            first_result = pool.submit(run, (first_provider, finance[0])).result()
            first_done.set()
            later_result = later_future.result()
        self.assertEqual((first_result.state, later_result.state), ('applied', 'applied'))
        self.assertEqual(later_result.reason, 'identity_conflict')
        self.assertEqual(first_result.entitlement_id, later_result.entitlement_id)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
            verification__order=self.order).count(), 2)
        self.assertTrue(CheckoutDeliveryIdentity.objects.filter(
            verification__order=self.order, result='conflict').exists())

    def test_bl01_email_policy_rejects_invalid_shapes(self):
        self.assertEqual(_identity_value('  BUYER+TEST@Example.Invalid  '),
                         ('valid', 'buyer+test@example.invalid'))
        for value in ('bad..dots@example.invalid', 'bad@-domain.invalid',
                      'bad@example..invalid', 'bad name@example.invalid',
                      'bad<name>@example.invalid', 'bad@example.invalid\ncc:x',
                      'a@b', 42):
            with self.subTest(value=value):
                self.assertEqual(_identity_value(value), ('invalid', ''))

    def test_bl01_sql_identity_rejects_same_invalid_shapes(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        for value in ('bad..dots@example.invalid', 'bad@-domain.invalid',
                      'bad@example..invalid', 'bad<name>@example.invalid'):
            with self.subTest(value=value), finance.cursor() as cursor:
                with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                            'BL-01B: invalid normalized email'):
                    cursor.execute('SELECT public.store_bl01_record_identity(%s::bigint,%s::uuid,%s,%s)',
                        (ready.pk, str(uuid.uuid4()), 'valid', value))
        self.assertFalse(CheckoutDeliveryIdentity.objects.filter(verification=ready).exists())
        self._record_identity(finance, ready, email='  BUYER+TEST@Example.Invalid  ')
        self.assertEqual(CheckoutDeliveryIdentity.objects.get(verification=ready).email,
                         'buyer+test@example.invalid')

    def test_bl01_rollback_refuses_new_order(self):
        self.assert_current_recovery_schema()
        try:
            with self.assertRaisesRegex(RuntimeError, 'new orders exist'):
                call_command('migrate', 'store', '0019', verbosity=0, interactive=False)
            self.assert_partially_reverted_recovery_schema()
            self.assertIn(CheckoutDeliveryIdentity._meta.db_table,
                          connection.introspection.table_names())
            self.assertTrue(Order.objects.filter(pk=self.order.pk).exists())
        finally:
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)
            self.assert_current_recovery_schema()

    def test_bl01_rollback_refuses_identity_evidence(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        self._record_identity(finance, ready, email='rollback@example.invalid')
        self.assert_current_recovery_schema()
        try:
            with self.assertRaisesRegex(RuntimeError, 'identity evidence exists'):
                call_command('migrate', 'store', '0019', verbosity=0, interactive=False)
            self.assert_partially_reverted_recovery_schema()
            self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
                verification=ready).count(), 1)
        finally:
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)
            self.assert_current_recovery_schema()

    def test_bl01_open_checkout_does_not_record_absent_identity(self):
        finance = self.role_connection('mp_b03d_test_finance')
        complete = self.provider.sessions[self.session_id]
        succeeded = self.provider.intents[self.intent_id]
        self.provider.sessions[self.session_id] = replace(complete,
            status='open', payment_status='unpaid', customer_email=None)
        self.provider.intents[self.intent_id] = replace(succeeded,
            status='requires_payment_method', amount_received=0)
        pending = reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((pending.state, pending.reason), ('pending', 'payment_pending'))
        self.assertFalse(FinancialVerification.objects.filter(order=self.order).exists())
        self.assertFalse(CheckoutDeliveryIdentity.objects.exists())
        self.provider.sessions[self.session_id] = complete
        self.provider.intents[self.intent_id] = succeeded
        applied = reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual(applied.state, 'applied')
        self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
            verification__order=self.order, result='valid').count(), 1)

    @override_settings(DJANGO_ENV='local', STRIPE_TEST_ADAPTER_ENABLED=True)
    def test_bl01_completed_purchase_can_start_independent_intention(self):
        paid = self.reconcile()
        self.assertEqual(paid.state, 'applied')
        previous = {'creation_key': str(self.order.creation_key),
                    'operation_id': str(self.operation), 'request_key': str(self.key),
                    'product_id': self.product.pk}
        request = self._restart_request()
        request.session = {f'checkout_intent_{self.product.pk}': previous}
        response = restart_checkout(request, self.product.slug)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn(f'checkout_intent_{self.product.pk}', request.session)
        detail_request = RequestFactory().get('/tienda/producto/')
        detail_request.session = request.session
        self.assertEqual(store_detail_view(detail_request, self.product.slug).status_code, 200)
        next_intent = detail_request.session[f'checkout_intent_{self.product.pk}']
        self.assertNotEqual(next_intent['creation_key'], previous['creation_key'])
        self.assertNotEqual(next_intent['operation_id'], previous['operation_id'])
        self.assertNotEqual(next_intent['request_key'], previous['request_key'])
        next_order = create_order(product_id=self.product.pk,
            creation_key=uuid.UUID(next_intent['creation_key']), environment='test')
        checkout_provider = SimulatedCheckoutProvider(prices={
            'price_synthetic': PriceQuote('price_synthetic', 'prod_synthetic',
                self.order.amount_minor, 'MXN', 'acct_synthetic', 'test')},
            account_id='acct_synthetic', environment='test')
        next_checkout = start_checkout(order_id=next_order.pk,
            operation_id=uuid.UUID(next_intent['operation_id']),
            request_idempotency_key=uuid.UUID(next_intent['request_key']),
            provider=checkout_provider, return_origin='https://example.invalid')
        self.assertNotEqual(next_order.pk, self.order.pk)
        self.assertNotEqual(next_checkout.session_id, self.session_id)
        self.assertEqual(checkout_provider.create_calls, 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl01_open_session_cannot_restart_existing_intention(self):
        previous = {'creation_key': str(self.order.creation_key),
                    'operation_id': str(self.operation), 'request_key': str(self.key),
                    'product_id': self.product.pk}
        request = self._restart_request()
        request.session = {f'checkout_intent_{self.product.pk}': previous}
        self.assertEqual(restart_checkout(request, self.product.slug).status_code, 409)
        self.assertEqual(request.session[f'checkout_intent_{self.product.pk}'], previous)

    def test_bl01_observed_payment_withheld_delivery_cannot_restart(self):
        finance = self.role_connection('mp_b03d_test_finance')
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], customer_email=None)
        observed = reconcile_simulated_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance)
        self.assertEqual((observed.state, observed.reason), ('review', 'identity_absent'))
        previous = {'creation_key': str(self.order.creation_key),
                    'operation_id': str(self.operation), 'request_key': str(self.key),
                    'product_id': self.product.pk}
        request = self._restart_request()
        session_key = f'checkout_intent_{self.product.pk}'
        request.session = {session_key: previous}
        self.assertEqual(restart_checkout(request, self.product.slug).status_code, 409)
        self.assertEqual(request.session[session_key], previous)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl01_restart_and_financial_confirmation_serialize_on_order(self):
        finance = self.role_connection('mp_b03d_test_finance')
        session_key = f'checkout_intent_{self.product.pk}'
        previous = {'creation_key': str(self.order.creation_key),
                    'operation_id': str(self.operation), 'request_key': str(self.key),
                    'product_id': self.product.pk}
        request = self._restart_request()
        request.session = {session_key: previous}
        gate = Barrier(2)

        def confirm():
            gate.wait(timeout=5)
            try:
                return reconcile_simulated_payment(order_id=self.order.pk,
                    provider=self.provider, finance_connection=finance)
            finally:
                connections.close_all()

        def restart():
            gate.wait(timeout=5)
            try:
                return restart_checkout(request, self.product.slug).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda function: function(), (confirm, restart)))
        self.assertEqual(results[0].state, 'applied')
        self.assertIn(results[1], (302, 409))
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        if results[1] == 302:
            self.assertNotIn(session_key, request.session)
        else:
            self.assertEqual(request.session[session_key], previous)

    def test_bl01_admin_quota_and_availability_after_identity_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        verification = self._ready_without_identity(finance)
        self._record_identity(finance, verification)
        entitlement = DeliveryEntitlement.objects.get(
            pk=self._confirm_identity(finance, verification))
        access = ensure_access(entitlement)
        view = DeliveryEntitlementAdmin(DeliveryEntitlement, admin.site)
        self.assertEqual((view.completed_downloads(entitlement),
                          view.remaining_downloads(entitlement),
                          view.operational_availability(entitlement)), (0, 3, 'Disponible'))
        DeliveryDownloadAttempt.objects.bulk_create([
            DeliveryDownloadAttempt(access=access, state=DeliveryDownloadAttempt.State.COMPLETED,
                finished_at=timezone.now()) for _ in range(3)])
        entitlement = DeliveryEntitlement.objects.get(pk=entitlement.pk)
        self.assertEqual((view.completed_downloads(entitlement),
                          view.remaining_downloads(entitlement),
                          view.operational_availability(entitlement)), (3, 0, 'Agotada'))
        entitlement.refresh_from_db()
        self.assertEqual((entitlement.status, entitlement.successful_downloads), ('active', 0))

    def test_bl01_identity_missing_invalid_and_conflicting_block_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        verification = self._ready_without_identity(finance)
        self._record_identity(finance, verification, 'absent', '')
        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                    'B-03D: confirmation requires reconciliation'):
            self._confirm_identity(finance, verification)
        self._record_identity(finance, verification, 'invalid', '')
        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                    'B-03D: confirmation requires reconciliation'):
            self._confirm_identity(finance, verification)
        self._record_identity(finance, verification, 'valid', 'first@example.invalid')
        self._record_identity(finance, verification, 'valid', 'second@example.invalid')
        self.assertTrue(CheckoutDeliveryIdentity.objects.filter(
            verification=verification, result='conflict').exists())
        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                    'B-03D: confirmation requires reconciliation'):
            self._confirm_identity(finance, verification)
        self.order.refresh_from_db()
        attempt = PaymentAttempt.objects.get(pk=self.attempt_id)
        verification.refresh_from_db()
        self.assertEqual((self.order.state, self.order.buyer_email,
                          attempt.state, verification.state),
                         ('awaiting_payment', '', 'session_open', 'ready'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.assertFalse(DeliveryAccess.objects.exists())

    def test_bl01_paid_identity_incident_is_durable_review_without_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        with finance.cursor() as cursor:
            cursor.execute("""SELECT public.store_b03d_record(
              %s::uuid,%s::bigint,%s::bigint,NULL::bigint,%s,%s,%s,%s,%s,
              %s::timestamptz,%s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
              (str(uuid.uuid4()), self.order.pk, self.attempt_id, 'acct_synthetic',
               'test', self.session_id, self.intent_id, 'evt_success', self.success_time,
               self.order.amount_minor, 'MXN', self.order.stripe_price_id_snapshot,
               self.order.stripe_product_id_snapshot, 1, 'review', 'identity_invalid'))
            review_id = cursor.fetchone()[0]
        review = FinancialVerification.objects.get(pk=review_id)
        self.assertEqual((review.state, review.reason_code, review.paid_at),
                         ('review', 'identity_invalid', self.success_time))
        self._record_identity(finance, ready)
        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                    'B-03D: confirmation requires reconciliation'):
            self._confirm_identity(finance, ready)
        self.order.refresh_from_db()
        self.assertEqual((self.order.state, self.order.buyer_email),
                         ('awaiting_payment', ''))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl01_different_emails_across_same_operation_verifications_block_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        pending = self._pending_verification(finance)
        self.assertEqual((pending.order_id, pending.attempt_id,
                          pending.provider_account_id, pending.environment,
                          pending.session_id, pending.payment_intent_id),
                         (ready.order_id, ready.attempt_id,
                          ready.provider_account_id, ready.environment,
                          ready.session_id, ready.payment_intent_id))
        first_id = self._record_identity(finance, pending, email='first@example.invalid')
        second_id = self._record_identity(finance, ready, email='second@example.invalid')
        self.assertEqual((CheckoutDeliveryIdentity.objects.get(pk=first_id).result,
                          CheckoutDeliveryIdentity.objects.get(pk=second_id).result),
                         ('valid', 'conflict'))
        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                    'B-03D: confirmation requires reconciliation'):
            self._confirm_identity(finance, ready)
        self.order.refresh_from_db()
        self.assertEqual((self.order.state, self.order.buyer_email), ('awaiting_payment', ''))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl01_same_email_across_operation_verifications_allows_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        pending = self._pending_verification(finance)
        self._record_identity(finance, pending, email='same@example.invalid')
        second_id = self._record_identity(finance, ready, email='same@example.invalid')
        self.assertEqual(CheckoutDeliveryIdentity.objects.get(pk=second_id).result, 'valid')
        entitlement_id = self._confirm_identity(finance, ready)
        self.order.refresh_from_db()
        self.assertEqual((self.order.state, self.order.buyer_email),
                         ('paid', 'same@example.invalid'))
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.get(order=self.order).pk, entitlement_id)

    def test_bl01_late_different_verification_blocks_before_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        pending = self._pending_verification(finance)
        self._record_identity(finance, ready, email='first@example.invalid')
        later_id = self._record_identity(finance, pending, email='second@example.invalid')
        self.assertEqual(CheckoutDeliveryIdentity.objects.get(pk=later_id).result, 'conflict')
        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                    'B-03D: confirmation requires reconciliation'):
            self._confirm_identity(finance, ready)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl01_cross_verification_conflict_after_grant_preserves_right(self):
        finance = self.role_connection('mp_b03d_test_finance')
        ready = self._ready_without_identity(finance)
        pending = self._pending_verification(finance)
        self._record_identity(finance, ready, email='first@example.invalid')
        entitlement_id = self._confirm_identity(finance, ready)
        later_id = self._record_identity(finance, pending,
            email='second@example.invalid')
        self.assertEqual(CheckoutDeliveryIdentity.objects.get(pk=later_id).result, 'conflict')
        self.assertEqual(self._confirm_identity(finance, ready), entitlement_id)
        self.order.refresh_from_db()
        self.assertEqual((self.order.state, self.order.buyer_email),
                         ('paid', 'first@example.invalid'))
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl01_identity_roles_and_access_immutability(self):
        finance = self.role_connection('mp_b03d_test_finance')
        web = self.role_connection('mp_b03d_test_web')
        verification = self._ready_without_identity(finance)
        with connection.cursor() as cursor:
            cursor.execute("""SELECT
              has_table_privilege('mp_b03d_test_web',
                'public.store_checkoutdeliveryidentity', 'INSERT'),
              has_table_privilege('mp_b03d_test_finance',
                'public.store_checkoutdeliveryidentity', 'INSERT'),
              has_function_privilege('mp_b03d_test_web',
                'public.store_bl01_record_identity(bigint,uuid,text,text)', 'EXECUTE'),
              has_function_privilege('mp_b03d_test_finance',
                'public.store_bl01_record_identity(bigint,uuid,text,text)', 'EXECUTE'),
              (SELECT prosecdef FROM pg_proc WHERE oid=
                'public.store_bl01_record_identity(bigint,uuid,text,text)'::regprocedure),
              (SELECT proconfig FROM pg_proc WHERE oid=
                'public.store_bl01_record_identity(bigint,uuid,text,text)'::regprocedure)""")
            web_insert, finance_insert, web_execute, finance_execute, definer, config = cursor.fetchone()
        self.assertEqual((web_insert, finance_insert, web_execute,
                          finance_execute, definer), (False, False, False, True, True))
        self.assertIn('search_path=pg_catalog, public, pg_temp', config)
        with web.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'BL-01B: delivery identity is protected'):
                cursor.execute('UPDATE public.store_order SET buyer_email=%s WHERE id=%s',
                    ('wrong@example.invalid', self.order.pk))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)', (verification.pk,))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT public.store_bl01_record_identity(%s::bigint,%s::uuid,%s,%s)',
                    (verification.pk, str(uuid.uuid4()), 'valid', 'wrong@example.invalid'))
        self._record_identity(finance, verification)
        entitlement = DeliveryEntitlement.objects.get(pk=self._confirm_identity(finance, verification))
        access = ensure_access(entitlement)
        with connection.cursor() as cursor:
            with self.assertRaisesRegex(ProgrammingError,
                                        'BL-01B: delivery access identity is immutable'):
                cursor.execute('UPDATE public.store_deliveryaccess SET email=%s WHERE id=%s',
                    ('wrong@example.invalid', access.pk))
            with self.assertRaisesRegex(ProgrammingError,
                                        'BL-01B: delivery access identity is immutable'):
                cursor.execute('UPDATE public.store_deliveryaccess SET entitlement_id=%s WHERE id=%s',
                    (entitlement.pk + 1, access.pk))
            with self.assertRaisesRegex(ProgrammingError,
                                        'BL-01B: identity evidence is immutable'):
                cursor.execute('DELETE FROM public.store_checkoutdeliveryidentity WHERE verification_id=%s',
                    (verification.pk,))
        access.refresh_from_db()
        self.assertEqual((access.email, access.entitlement_id),
                         ('lab@example.invalid', entitlement.pk))

    def test_bl01_new_order_cannot_embed_unverified_email(self):
        new_order = Order.objects.get(pk=self.order.pk)
        new_order.pk = None
        new_order._state.adding = True
        new_order.public_id = uuid.uuid4()
        new_order.creation_key = uuid.uuid4()
        new_order.state = Order.State.CREATED
        new_order.buyer_email = 'unverified@example.invalid'
        with self.assertRaisesRegex(ProgrammingError,
                                    'B-02A: invalid initial order state'):
            new_order.save()
        self.assertEqual(Order.objects.count(), 1)

    def test_bl01_effective_web_access_and_finance_result_permissions(self):
        finance = self.role_connection('mp_b03d_test_finance')
        web = self.role_connection('mp_b03d_test_web')
        verification = self._ready_without_identity(finance)
        observation_key = uuid.uuid4()
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_bl01_record_identity(%s::bigint,%s::uuid,%s,%s)',
                (verification.pk, str(observation_key), 'valid', 'lab@example.invalid'))
            cursor.execute('SELECT public.store_bl01_identity_result(%s::uuid)',
                (str(observation_key),))
            self.assertEqual(cursor.fetchone()[0], 'valid')
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT id FROM public.store_checkoutdeliveryidentity LIMIT 1')
        entitlement_id = self._confirm_identity(finance, verification)
        with web.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'BL-01B: delivery access requires authorized identity'):
                cursor.execute("""INSERT INTO public.store_deliveryaccess
                  (public_id, entitlement_id, email, token_generation,
                   emailed_generation, created_at, last_emailed_at)
                  VALUES (%s::uuid,%s,%s,1,0,now(),NULL)""",
                  (str(uuid.uuid4()), entitlement_id, 'wrong@example.invalid'))
            cursor.execute("""INSERT INTO public.store_deliveryaccess
              (public_id, entitlement_id, email, token_generation,
               emailed_generation, created_at, last_emailed_at)
              VALUES (%s::uuid,%s,%s,1,0,now(),NULL) RETURNING id""",
              (str(uuid.uuid4()), entitlement_id, 'lab@example.invalid'))
            access_id = cursor.fetchone()[0]
            cursor.execute('UPDATE public.store_deliveryaccess SET token_generation=2 WHERE id=%s',
                           (access_id,))
            cursor.execute('SELECT token_generation FROM public.store_deliveryaccess WHERE id=%s',
                           (access_id,))
            self.assertEqual(cursor.fetchone()[0], 2)
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'BL-01B: delivery access identity is immutable'):
                cursor.execute('UPDATE public.store_deliveryaccess SET email=%s WHERE id=%s',
                    ('wrong@example.invalid', access_id))
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'BL-01B: delivery access identity is immutable'):
                cursor.execute('UPDATE public.store_deliveryaccess SET entitlement_id=%s WHERE id=%s',
                    (entitlement_id + 1, access_id))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT id FROM public.store_checkoutdeliveryidentity LIMIT 1')
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('UPDATE public.store_checkoutdeliveryidentity SET result=%s',
                    ('invalid',))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT public.store_bl01_identity_result(%s::uuid)',
                    (str(observation_key),))
        with connection.cursor() as cursor:
            cursor.execute("""SELECT EXISTS (
              SELECT 1 FROM pg_proc p, LATERAL aclexplode(p.proacl) acl
              WHERE p.oid IN (
                'public.store_b03d_record(uuid,bigint,bigint,bigint,text,text,text,text,text,timestamptz,bigint,text,text,text,integer,text,text)'::regprocedure,
                'public.store_b03d_confirm(bigint)'::regprocedure,
                'public.store_bl01_record_identity(bigint,uuid,text,text)'::regprocedure,
                'public.store_bl01_identity_result(uuid)'::regprocedure)
                AND acl.grantee=0 AND acl.privilege_type='EXECUTE')""")
            self.assertFalse(cursor.fetchone()[0])
        access = DeliveryAccess.objects.get(pk=access_id)
        self.assertEqual((access.email, access.entitlement_id, access.token_generation),
                         ('lab@example.invalid', entitlement_id, 2))

    def test_bl01_identity_late_conflict_preserves_applied_purchase(self):
        finance = self.role_connection('mp_b03d_test_finance')
        verification = self._ready_without_identity(finance)
        self._record_identity(finance, verification)
        entitlement_id = self._confirm_identity(finance, verification)
        self._record_identity(finance, verification, 'valid', 'other@example.invalid')
        self.assertTrue(CheckoutDeliveryIdentity.objects.filter(
            verification=verification, result='conflict').exists())
        self.assertEqual(self._confirm_identity(finance, verification), entitlement_id)
        self.order.refresh_from_db()
        self.assertEqual((self.order.state, self.order.buyer_email),
                         ('paid', 'lab@example.invalid'))
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl01_identity_grant_failure_rolls_back_entire_confirmation(self):
        finance = self.role_connection('mp_b03d_test_finance')
        verification = self._ready_without_identity(finance)
        self._record_identity(finance, verification)
        with connection.cursor() as cursor:
            cursor.execute("""CREATE FUNCTION public.test_bl01_abort_grant() RETURNS trigger
              LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic grant failure'; END $$;
              CREATE TRIGGER test_bl01_abort_grant BEFORE INSERT ON public.store_deliveryentitlement
              FOR EACH ROW EXECUTE FUNCTION public.test_bl01_abort_grant();""")
        try:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'synthetic grant failure'):
                self._confirm_identity(finance, verification)
        finally:
            with connection.cursor() as cursor:
                cursor.execute('DROP TRIGGER test_bl01_abort_grant ON public.store_deliveryentitlement')
                cursor.execute('DROP FUNCTION public.test_bl01_abort_grant()')
        self.order.refresh_from_db()
        verification.refresh_from_db()
        attempt = PaymentAttempt.objects.get(pk=self.attempt_id)
        self.assertEqual((self.order.state, self.order.buyer_email, attempt.state,
                          verification.state), ('awaiting_payment', '', 'session_open', 'ready'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.assertIsNotNone(self._confirm_identity(finance, verification))

    def test_bl01_identity_concurrent_confirmation_and_conflict(self):
        finance = self.role_connection('mp_b03d_test_finance')
        verification = self._ready_without_identity(finance)
        self._record_identity(finance, verification)
        config = connection.settings_dict
        gate = Barrier(2)

        def run_confirm():
            with psycopg.connect(host=config['HOST'], port=config['PORT'], dbname=config['NAME'],
                user='mp_b03d_test_finance',
                password=self.role_passwords['mp_b03d_test_finance'], autocommit=True) as worker:
                gate.wait(timeout=5)
                try:
                    return ('confirmed', self._confirm_identity(worker, verification))
                except psycopg.errors.RaiseException as exc:
                    if 'B-03D: confirmation requires reconciliation' not in str(exc):
                        raise
                    return ('blocked', None)

        def run_conflict():
            with psycopg.connect(host=config['HOST'], port=config['PORT'], dbname=config['NAME'],
                user='mp_b03d_test_finance',
                password=self.role_passwords['mp_b03d_test_finance'], autocommit=True) as worker:
                gate.wait(timeout=5)
                return self._record_identity(worker, verification, 'valid', 'other@example.invalid')

        with ThreadPoolExecutor(max_workers=2) as pool:
            confirmation = pool.submit(run_confirm)
            conflict = pool.submit(run_conflict)
            result = confirmation.result(timeout=10)
            conflict.result(timeout=10)
        self.order.refresh_from_db()
        if result[0] == 'confirmed':
            self.assertEqual(self.order.state, 'paid')
            self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        else:
            self.assertEqual(self.order.state, 'awaiting_payment')
            self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.assertTrue(CheckoutDeliveryIdentity.objects.filter(
            verification=verification, result='conflict').exists())

    def test_bl01_identity_from_other_financial_verification_cannot_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        first = self._ready_without_identity(finance)
        second_directory = Path(self.temp.name) / 'second'
        second_directory.mkdir()
        with override_settings(PRIVATE_PRODUCT_ROOT=second_directory):
            _, _, second_order, second_checkout, _ = checkout_fixture(
                second_directory, f'other-{uuid.uuid4().hex}')
            second_session = start_checkout(order_id=second_order.pk, operation_id=uuid.uuid4(),
                request_idempotency_key=uuid.uuid4(), provider=second_checkout,
                return_origin='https://example.invalid').session_id
        now = timezone.now().replace(microsecond=0)
        second_intent = f'pi_test_{uuid.uuid4().hex}'
        second_provider = SimulatedFinancialProvider(account_id='acct_synthetic', environment='test',
            sessions={second_session: ProviderSession(second_session, 'acct_synthetic', 'test',
                now - timedelta(minutes=1), 'complete', 'paid', 'payment', second_intent,
                49900, 'MXN', str(second_order.public_id))},
            intents={second_intent: ProviderIntent(second_intent, 'acct_synthetic', 'test',
                now - timedelta(minutes=1), 'succeeded', 'automatic', 49900, 49900, 'MXN')},
            lines={second_session: (ProviderLine('price_synthetic', 'prod_synthetic', 1, 49900, 'MXN'),)},
            events={'evt_second': ProviderEvent('evt_second', 'acct_synthetic', 'test',
                'payment_intent.succeeded', second_intent, now - timedelta(seconds=5))})
        second_attempt = PaymentAttempt.objects.get(order=second_order)
        with finance.cursor() as cursor:
            cursor.execute("""SELECT public.store_b03d_record(
              %s::uuid,%s::bigint,%s::bigint,NULL::bigint,%s,%s,%s,%s,%s,
              %s::timestamptz,%s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
              (str(uuid.uuid4()), second_order.pk, second_attempt.pk, 'acct_synthetic',
               'test', second_session, second_intent, 'evt_second',
               now - timedelta(seconds=5), second_order.amount_minor, 'MXN',
               second_order.stripe_price_id_snapshot,
               second_order.stripe_product_id_snapshot, 1, 'ready', ''))
            second = FinancialVerification.objects.get(pk=cursor.fetchone()[0])
        self.assertNotEqual((first.order_id, first.attempt_id, first.session_id),
                            (second.order_id, second.attempt_id, second.session_id))
        self._record_identity(finance, second)
        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                    'B-03D: confirmation requires reconciliation'):
            self._confirm_identity(finance, first)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                       CHECKOUT_RETURN_ORIGIN='http://127.0.0.1:8777')
    def test_browser_delivery_recovery_limit_and_controlled_expiry(self):
        self.identity_email = 'comprador-sintetico@example.invalid'
        result = self.reconcile()
        self.assertEqual(result.state, 'applied')
        entitlement = DeliveryEntitlement.objects.select_related('order').get(pk=result.entitlement_id)
        access = ensure_access(entitlement)
        self.assertTrue(send_delivery_notice(access))
        self.assertFalse(send_delivery_notice(access))
        self.assertEqual(len(mail.outbox), 1)
        original_token = _token(access)
        self.assertEqual(resolve_access(access.public_id, original_token).pk, access.pk)
        version, first = begin_download(access)
        self.assertGreater(len(b''.join(stream_private_version(version, first))), 0)
        self.assertEqual(completed_count(access), 1)
        expiring_version, expiring_attempt = begin_download(access)
        stream = stream_private_version(expiring_version, expiring_attempt)
        self.assertGreater(len(next(stream)), 0)
        from unittest.mock import patch
        with patch('store.delivery_services.timezone.now', return_value=entitlement.expires_at):
            self.assertEqual(list(stream), [])
        expiring_attempt.refresh_from_db()
        self.assertEqual(expiring_attempt.state, DeliveryDownloadAttempt.State.INTERRUPTED)
        self.assertEqual(completed_count(access), 1)
        self.assertTrue(recover_email(access.email, '127.0.0.1'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(drain_recovery_outbox(), 1)
        access.refresh_from_db()
        self.assertEqual(len(mail.outbox), 2)
        with self.assertRaises(AccessDenied):
            resolve_access(access.public_id, original_token)
        renewed = resolve_access(access.public_id, _token(access))
        self.assertEqual(renewed.pk, access.pk)
        second_version, second = begin_download(access)
        third_version, third = begin_download(access)
        with self.assertRaises(AccessDenied):
            begin_download(access)
        b''.join(stream_private_version(second_version, second))
        b''.join(stream_private_version(third_version, third))
        self.assertEqual(completed_count(access), 3)
        with self.assertRaises(AccessDenied):
            begin_download(access)
        with self.subTest('expiry'), self.settings(USE_TZ=True):
            from unittest.mock import patch
            with patch('store.delivery_services.timezone.now', return_value=entitlement.expires_at):
                with self.assertRaises(AccessDenied):
                    resolve_access(access.public_id, _token(access))

    def test_entitlement_admin_uses_attempts_for_quota_and_derived_availability(self):
        self.identity_email = 'admin-entitlement@example.invalid'
        result = self.reconcile()
        entitlement = DeliveryEntitlement.objects.get(pk=result.entitlement_id)
        access = ensure_access(entitlement)
        user = get_user_model().objects.create_user(
            'admin-entitlement-test', password='only-for-test', is_staff=True, is_superuser=True)
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        admin_view = DeliveryEntitlementAdmin(DeliveryEntitlement, admin.site)
        list_url = reverse('otpadmin:store_deliveryentitlement_changelist')
        detail_url = reverse('otpadmin:store_deliveryentitlement_change', args=[entitlement.pk])
        request = RequestFactory().get(list_url)
        request.user = user

        def displayed():
            records = list(admin_view.get_queryset(request))
            self.assertEqual(len(records), 1)
            record = records[0]
            with self.assertNumQueries(0):
                values = (admin_view.completed_downloads(record),
                          admin_view.remaining_downloads(record),
                          admin_view.operational_availability(record))
            return values

        self.assertEqual(displayed(), (0, 3, 'Disponible'))
        DeliveryDownloadAttempt.objects.create(
            access=access, state=DeliveryDownloadAttempt.State.COMPLETED,
            finished_at=timezone.now())
        self.assertEqual(displayed(), (1, 2, 'Disponible'))
        reservations = [DeliveryDownloadAttempt.objects.create(access=access) for _ in range(2)]
        self.assertEqual(displayed(), (1, 2, 'No utilizable (reservas activas)'))
        DeliveryDownloadAttempt.objects.filter(pk__in=[item.pk for item in reservations]).update(
            state=DeliveryDownloadAttempt.State.INTERRUPTED, finished_at=timezone.now())
        self.assertEqual(displayed(), (1, 2, 'Disponible'))
        DeliveryDownloadAttempt.objects.bulk_create([
            DeliveryDownloadAttempt(access=access, state=DeliveryDownloadAttempt.State.COMPLETED,
                                    finished_at=timezone.now()) for _ in range(2)])
        self.assertEqual(displayed(), (3, 0, 'Agotada'))
        list_response = self.client.get(list_url)
        detail_response = self.client.get(detail_url)
        self.assertEqual((list_response.status_code, detail_response.status_code), (200, 200))
        for response in (list_response, detail_response):
            self.assertContains(response, 'Estado del derecho')
            self.assertContains(response, 'Límite original de descargas')
            self.assertContains(response, 'Descargas completadas')
            self.assertContains(response, 'Descargas restantes')
            self.assertContains(response, 'Agotada')
            self.assertNotContains(response, 'successful_downloads')
            self.assertNotContains(response, 'Successful downloads')
        detail_record = detail_response.context['original']
        self.assertEqual((admin_view.completed_downloads(detail_record),
                          admin_view.remaining_downloads(detail_record),
                          admin_view.operational_availability(detail_record)),
                         (3, 0, 'Agotada'))

        with patch('store.admin.timezone.now', return_value=entitlement.expires_at):
            self.assertEqual(displayed()[2], 'Vencida')
        restricted = list(admin_view.get_queryset(request))[0]
        restricted.status = DeliveryEntitlement.Status.REVOKED
        self.assertEqual(admin_view.operational_availability(restricted), 'No utilizable')
        self.assertFalse(admin_view.has_add_permission(request))
        self.assertFalse(admin_view.has_change_permission(request, entitlement))
        self.assertFalse(admin_view.has_delete_permission(request, entitlement))
        self.assertEqual(self.client.post(detail_url, {'status': 'revoked'}).status_code, 403)
        entitlement.refresh_from_db()
        self.assertEqual((entitlement.status, entitlement.download_limit,
                          entitlement.successful_downloads), ('active', 3, 0))
        self.assertEqual(DeliveryDownloadAttempt.objects.filter(access=access,
            state=DeliveryDownloadAttempt.State.COMPLETED).count(), 3)

    def test_parallel_download_reservations_respect_limit(self):
        self.identity_email = 'paralelo@example.invalid'
        result = self.reconcile()
        access = ensure_access(DeliveryEntitlement.objects.select_related('order').get(
            pk=result.entitlement_id))
        barrier = Barrier(6)

        def reserve(_):
            try:
                barrier.wait(timeout=10)
                begin_download(access)
                return True
            except AccessDenied:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(reserve, range(6)))
        self.assertEqual(sum(results), 3)
        self.assertEqual(DeliveryDownloadAttempt.objects.filter(
            access=access, state=DeliveryDownloadAttempt.State.RESERVED).count(), 3)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                       CHECKOUT_RETURN_ORIGIN='http://127.0.0.1:8777')
    def test_parallel_recovery_respects_email_limit(self):
        self.identity_email = 'recuperacion@example.invalid'
        result = self.reconcile()
        access = ensure_access(DeliveryEntitlement.objects.select_related('order').get(
            pk=result.entitlement_id))
        barrier = Barrier(6)

        def recover(_):
            try:
                barrier.wait(timeout=10)
                return recover_email(access.email, '127.0.0.1')
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(recover, range(6)))
        self.assertEqual(sum(results), 3)
        access.refresh_from_db()
        self.assertEqual(access.token_generation, 4)

    @override_settings(STRIPE_TEST_ADAPTER_ENABLED=True)
    def test_sdk_contract_confirms_synthetic_payment_via_restricted_role(self):
        """La normalización TEST llega a las guardas B-03D sin contactar Stripe."""
        session = self.provider.sessions[self.session_id]
        intent = self.provider.intents[self.intent_id]
        event = self.provider.events['evt_success']
        sdk = Mock()
        sdk.v1.accounts.retrieve_current.return_value = {
            'id': 'acct_synthetic', 'livemode': False}
        sdk.v1.checkout.sessions.retrieve.return_value = dict(
            id=session.id, livemode=False, url='', status='complete',
            expires_at=int(session.created.timestamp()) + 3600,
            created=int(session.created.timestamp()), payment_status='paid',
            mode='payment', payment_intent=self.intent_id,
            amount_total=49900, currency='mxn', client_reference_id=str(self.order.public_id),
            total_details={'amount_discount': 0, 'amount_tax': 0, 'amount_shipping': 0},
            customer_details={'email': 'sdk@example.invalid'},
            automatic_tax={'enabled': False}, payment_method_types=['card'],
            allow_promotion_codes=False, adaptive_pricing={'enabled': False})
        sdk.v1.payment_intents.retrieve.return_value = dict(
            id=intent.id, livemode=False, created=int(intent.created.timestamp()),
            status='succeeded', capture_method='automatic', amount=49900,
            amount_received=49900, currency='mxn')
        sdk.v1.checkout.sessions.line_items.list.return_value = Page([dict(
            price={'id': 'price_synthetic', 'product': 'prod_synthetic'},
            quantity=1, amount_total=49900, currency='mxn')])
        sdk.v1.events.list.return_value = Page([dict(id=event.id,
            livemode=False, type='payment_intent.succeeded',
            created=int(event.created.timestamp()), account=None,
            data={'object': {'id': self.intent_id}})])
        adapter = StripeTestProvider(client=sdk, account_id='acct_synthetic')
        finance = self.role_connection('mp_b03d_test_finance')
        first = reconcile_test_payment(order_id=self.order.pk, provider=adapter,
            finance_connection=finance)
        second = reconcile_test_payment(order_id=self.order.pk, provider=adapter,
            finance_connection=finance)
        self.assertEqual((first.state, second.state), ('applied', 'applied'))
        self.assertEqual(first.entitlement_id, second.entitlement_id)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        sdk.v1.accounts.retrieve_current.assert_called_once()

    def test_paid_purchase_without_webhook_and_idempotent_retry(self):
        first = self.reconcile()
        self.assertEqual(first.state, 'applied')
        self.order.refresh_from_db()
        attempt = PaymentAttempt.objects.get(pk=self.attempt_id)
        entitlement = DeliveryEntitlement.objects.get(order=self.order)
        self.assertEqual((self.order.state, attempt.state), ('paid', 'succeeded'))
        self.assertEqual(self.order.paid_at, self.success_time)
        self.assertEqual(FinancialVerification.objects.get(state='applied').paid_at_source,
                         'stripe_pi_succeeded_event_created')
        self.assertEqual(entitlement.expires_at, self.success_time + timedelta(hours=336))
        self.assertEqual(entitlement.file_sha256, self.version.sha256)
        self.assertEqual(self.reconcile().entitlement_id, first.entitlement_id)
        self.assertEqual(FinancialVerification.objects.filter(order=self.order).count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.assertEqual(OrderAuditEvent.objects.filter(order=self.order, action='entitlement_granted').count(), 1)
        self.assertEqual(set(OrderAuditEvent.objects.filter(order=self.order,
            action__in=['paid', 'succeeded', 'entitlement_granted']).values_list(
                'correlation_id', flat=True)), {entitlement.grant_correlation_id})

    def test_signed_session_event_is_applied_only_with_provider_success(self):
        body = event_body(session_id=self.session_id, operation_id=self.operation,
            order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.state, PaymentProviderEvent.State.PENDING)
        result = self.reconcile(provider_event_id=event.pk)
        event.refresh_from_db()
        self.assertEqual(result.state, 'applied')
        self.assertEqual(event.state, PaymentProviderEvent.State.APPLIED)
        self.assertIsNotNone(event.processed_at)

    def test_missing_success_time_and_unavailable_file_do_not_partially_confirm(self):
        self.provider.events.clear()
        result = self.reconcile()
        self.assertEqual((result.state, result.reason), ('review', 'missing_success_event'))
        self.assertEqual(FinancialVerification.objects.get(state='review').paid_at_source, '')
        self.assertFalse(DeliveryEntitlement.objects.exists())
        self.provider.events['evt_success'] = ProviderEvent('evt_success', 'acct_synthetic',
            'test', 'payment_intent.succeeded', self.intent_id, self.success_time)
        self.file.unlink()
        pending = self.reconcile()
        self.assertEqual(pending.state, 'pending_delivery')
        with self.role_connection('mp_b03d_test_finance').cursor() as cursor:
            with self.assertRaises(psycopg.Error):
                cursor.execute('SELECT public.store_b03d_confirm(%s)', (pending.verification_id,))
        self.assertIsNone(self.order.__class__.objects.get(pk=self.order.pk).paid_at)
        self.assertEqual(PaymentAttempt.objects.get(pk=self.attempt_id).state, 'session_open')
        self.file.write_bytes(b'synthetic checkout file')
        self.assertEqual(self.reconcile().state, 'applied')
        self.assertEqual(DeliveryEntitlement.objects.count(), 1)

    def test_web_role_admin_and_sql_cannot_confirm(self):
        self.assertNotIn(Order, admin.site._registry)
        self.assertNotIn(PaymentAttempt, admin.site._registry)
        self.assertNotIn(DeliveryEntitlement, admin.site._registry)
        self.assertNotIn(FinancialVerification, admin.site._registry)
        web = self.role_connection('mp_b03d_test_web')
        with web.cursor() as cursor:
            with self.assertRaises(psycopg.Error):
                cursor.execute('SELECT public.store_b03d_confirm(%s)', (1,))
            with self.assertRaises(psycopg.Error):
                cursor.execute("UPDATE public.store_order SET state='paid', paid_at=now() WHERE id=%s",
                               (self.order.pk,))
            with self.assertRaises(psycopg.Error):
                cursor.execute("UPDATE public.store_paymentattempt SET state='succeeded' WHERE id=%s",
                               (self.attempt_id,))
            with self.assertRaises(psycopg.Error):
                cursor.execute('INSERT INTO public.store_deliveryentitlement(order_id) VALUES (%s)',
                               (self.order.pk,))
        order = Order.objects.get(pk=self.order.pk)
        order.state = Order.State.PAID
        order.paid_at = timezone.now()
        with self.assertRaises(Exception):
            order.save()
        self.assertFalse(DeliveryEntitlement.objects.exists())

    def test_entitlement_insert_failure_rolls_back_every_financial_state(self):
        with connection.cursor() as cursor:
            cursor.execute("""
              CREATE FUNCTION public.b03d_test_entitlement_failure() RETURNS trigger
              LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic grant failure'; END $$;
              CREATE TRIGGER b03d_test_entitlement_failure_trg BEFORE INSERT
                ON public.store_deliveryentitlement FOR EACH ROW
                EXECUTE FUNCTION public.b03d_test_entitlement_failure();
            """)
        try:
            with self.assertRaises(psycopg.Error):
                self.reconcile()
            self.assertEqual(Order.objects.get(pk=self.order.pk).state, 'awaiting_payment')
            self.assertEqual(PaymentAttempt.objects.get(pk=self.attempt_id).state, 'session_open')
            self.assertFalse(DeliveryEntitlement.objects.exists())
            self.assertEqual(FinancialVerification.objects.get(order=self.order).state, 'ready')
        finally:
            with connection.cursor() as cursor:
                cursor.execute('DROP TRIGGER b03d_test_entitlement_failure_trg ON public.store_deliveryentitlement')
                cursor.execute('DROP FUNCTION public.b03d_test_entitlement_failure()')
        self.assertEqual(self.reconcile().state, 'applied')

    def test_event_application_failure_rolls_back_entitlement(self):
        body = event_body(session_id=self.session_id, operation_id=self.operation,
            order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        with connection.cursor() as cursor:
            cursor.execute("""
              CREATE FUNCTION public.b03d_test_event_failure() RETURNS trigger
              LANGUAGE plpgsql AS $$ BEGIN
                IF NEW.state='applied' THEN RAISE EXCEPTION 'synthetic event failure'; END IF;
                RETURN NEW;
              END $$;
              CREATE TRIGGER b03d_test_event_failure_trg BEFORE UPDATE
                ON public.store_paymentproviderevent FOR EACH ROW
                EXECUTE FUNCTION public.b03d_test_event_failure();
            """)
        try:
            with self.assertRaises(psycopg.Error):
                self.reconcile(provider_event_id=event.pk)
            self.assertEqual(Order.objects.get(pk=self.order.pk).state, 'awaiting_payment')
            self.assertEqual(PaymentAttempt.objects.get(pk=self.attempt_id).state, 'session_open')
            self.assertFalse(DeliveryEntitlement.objects.exists())
            event.refresh_from_db()
            self.assertEqual(event.state, 'pending_reconciliation')
        finally:
            with connection.cursor() as cursor:
                cursor.execute('DROP TRIGGER b03d_test_event_failure_trg ON public.store_paymentproviderevent')
                cursor.execute('DROP FUNCTION public.b03d_test_event_failure()')
        self.assertEqual(self.reconcile(provider_event_id=event.pk).state, 'applied')

    def test_contradictory_signed_event_blocks_grant(self):
        body = event_body(event_id='evt_conflict', session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id)
        receive_authenticated_event(body, signed(body), CONFIG)
        changed = event_body(event_id='evt_conflict', session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id, amount=49800)
        receive_authenticated_event(changed, signed(changed), CONFIG)
        self.assertEqual(self.reconcile().reason, 'unresolved_contradiction')
        self.assertEqual(FinancialVerification.objects.get(state='review').reason_code,
                         'unresolved_contradiction')
        self.assertFalse(DeliveryEntitlement.objects.exists())

    def test_provider_commercial_mismatch_and_pending_do_not_grant(self):
        original = self.provider.lines[self.session_id]
        self.provider.lines[self.session_id] = (replace(original[0], quantity=2),)
        self.assertEqual(self.reconcile().reason, 'provider_purchase_mismatch')
        self.provider.lines[self.session_id] = original
        old = self.provider.intents[self.intent_id]
        self.provider.intents[self.intent_id] = replace(old, amount_received=49800)
        self.assertEqual(self.reconcile().reason, 'amount_received_mismatch')
        self.assertEqual(FinancialVerification.objects.filter(state='review').count(), 2)
        self.provider.intents[self.intent_id] = replace(old, status='processing')
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], payment_status='unpaid')
        self.assertEqual(self.reconcile().state, 'pending')
        self.assertFalse(DeliveryEntitlement.objects.exists())

    def test_provider_outage_and_inconsistent_success_time(self):
        self.provider.fail_next = True
        self.assertEqual(self.reconcile().reason, 'provider_unavailable')
        self.assertFalse(FinancialVerification.objects.exists())
        self.provider.events['evt_success'] = replace(self.provider.events['evt_success'],
            created=timezone.now() + timedelta(hours=1))
        self.assertEqual(self.reconcile().reason, 'success_event_mismatch')
        self.assertEqual(FinancialVerification.objects.get().state, 'review')
        self.assertFalse(DeliveryEntitlement.objects.exists())

    def test_audit_failure_rolls_back_financial_transition(self):
        with connection.cursor() as cursor:
            cursor.execute("""
              CREATE FUNCTION public.b03d_test_audit_failure() RETURNS trigger
              LANGUAGE plpgsql AS $$ BEGIN
                IF NEW.action='entitlement_granted' THEN
                  RAISE EXCEPTION 'synthetic audit failure';
                END IF;
                RETURN NEW;
              END $$;
              CREATE TRIGGER b03d_test_audit_failure_trg BEFORE INSERT
                ON public.store_orderauditevent FOR EACH ROW
                EXECUTE FUNCTION public.b03d_test_audit_failure();
            """)
        try:
            with self.assertRaises(psycopg.Error):
                self.reconcile()
            self.assertEqual(Order.objects.get(pk=self.order.pk).state, 'awaiting_payment')
            self.assertEqual(PaymentAttempt.objects.get(pk=self.attempt_id).state, 'session_open')
            self.assertFalse(DeliveryEntitlement.objects.exists())
            self.assertEqual(FinancialVerification.objects.get(order=self.order).state, 'ready')
        finally:
            with connection.cursor() as cursor:
                cursor.execute('DROP TRIGGER b03d_test_audit_failure_trg ON public.store_orderauditevent')
                cursor.execute('DROP FUNCTION public.b03d_test_audit_failure()')
        self.assertEqual(self.reconcile().state, 'applied')

    def test_two_finance_connections_grant_only_once(self):
        finance = [self.role_connection('mp_b03d_test_finance') for _ in range(2)]
        barrier = Barrier(2)

        def worker(finance_connection):
            barrier.wait(timeout=5)
            try:
                return reconcile_simulated_payment(order_id=self.order.pk, provider=self.provider,
                    finance_connection=finance_connection)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, finance))
        self.assertEqual([result.state for result in results], ['applied', 'applied'])
        self.assertEqual(len({result.entitlement_id for result in results}), 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
            verification__order=self.order).count(), 1)
        self.assertEqual(OrderAuditEvent.objects.filter(order=self.order, action='entitlement_granted').count(), 1)


    def _bl02_case(self, *, kind='investigate', order=None, event=None):
        user = get_user_model().objects.create_user(
            f'financial-operator-{uuid.uuid4().hex[:12]}', password='test-only',
            is_staff=True)
        return FinancialInvestigation.objects.create(
            request_key=uuid.uuid4(), kind=kind, state='requested',
            order=order, provider_event=event, requested_by=user,
            reason_code='operator_review', hold_active=kind == 'hold')

    def test_bl02_admin_request_requires_permission_and_otp(self):
        user = get_user_model().objects.create_user(
            'bl02-admin-test', password='test-only', is_staff=True)
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='bl02-test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        url = reverse('otpadmin:store_financialinvestigation_add')
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {'kind': 'investigate',
            'order': self.order.pk, 'reason_code': 'operator_review',
            'request_key': str(uuid.uuid4())}).status_code, 403)
        user.user_permissions.add(Permission.objects.get(
            codename='request_financial_investigation'))
        user.user_permissions.add(Permission.objects.get(
            codename='view_financialinvestigation'))
        self.assertEqual(self.client.get(url).status_code, 200)
        request_key = str(uuid.uuid4())
        response = self.client.post(url, {'kind': 'investigate', 'order': self.order.pk,
                                          'provider_event': '', 'reason_code': 'operator_review',
                                          'request_key': request_key, '_save': 'Save'})
        self.assertEqual(response.status_code, 302)
        case = FinancialInvestigation.objects.get(kind='investigate')
        self.assertEqual((case.order_id, case.requested_by_id, case.state),
                         (self.order.pk, user.pk, 'requested'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        repeated = self.client.post(url, {'kind': 'investigate', 'order': self.order.pk,
            'provider_event': '', 'reason_code': 'operator_review',
            'request_key': request_key, '_save': 'Save'})
        self.assertEqual(repeated.status_code, 302)
        self.assertEqual(FinancialInvestigation.objects.filter(kind='investigate').count(), 1)
        self.assertEqual(self.client.get(reverse(
            'otpadmin:store_financialinvestigation_changelist')).status_code, 200)
        self.assertEqual(self.client.post(url, {'kind': 'hold', 'order': self.order.pk,
            'provider_event': '', 'reason_code': 'operator_review',
            'request_key': str(uuid.uuid4()), '_save': 'Save'}).status_code, 403)
        user.user_permissions.add(Permission.objects.get(
            codename='reserve_financial_operation'))
        self.assertEqual(self.client.post(url, {'kind': 'hold', 'order': self.order.pk,
            'provider_event': '', 'reason_code': 'historical_hold',
            'request_key': str(uuid.uuid4()), '_save': 'Save'}).status_code, 302)
        self.assertTrue(FinancialInvestigation.objects.get(kind='hold').hold_active)
        self.assertEqual(FinancialInvestigation.objects.filter(kind='hold').count(), 1)
        view = FinancialInvestigationAdmin(FinancialInvestigation, admin.site)
        self.assertFalse(view.has_change_permission(RequestFactory().get(url), case))

    def test_bl02_hold_blocks_confirmation_and_finance_only_releases(self):
        self.async_capture()
        hold = self._bl02_case(kind='hold', order=self.order)
        finance = self.role_connection('mp_b03d_test_finance')
        result = self.reconcile(finance=finance)
        self.assertEqual((result.state, result.reason),
                         ('pending_delivery', 'financial_operation_reserved'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        ready = FinancialVerification.objects.get(pk=result.verification_id)
        self.assertEqual(ready.state, 'ready')
        web = self.role_connection('mp_b03d_test_web')
        with web.cursor() as cursor:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT public.store_bl02_release_hold(%s::bigint,%s)',
                               (hold.pk, 'authorized_release'))
            with self.assertRaises(psycopg.Error):
                cursor.execute('UPDATE public.store_financialinvestigation '
                               'SET hold_active=false WHERE id=%s', (hold.pk,))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)', (ready.pk,))
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_release_hold(%s::bigint,%s)',
                           (hold.pk, 'authorized_release'))
        hold.refresh_from_db()
        self.assertFalse(hold.hold_active)
        self.assertEqual(hold.state, 'completed')
        self.assertEqual(self.reconcile(finance=finance).state, 'applied')
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_hold_blocks_webhook_financial_path(self):
        self.async_capture()
        self._bl02_case(kind='hold', order=self.order)
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        held = self.reconcile(provider_event_id=event.pk)
        self.assertEqual((held.state, held.reason),
                         ('pending_delivery', 'financial_operation_reserved'))
        event.refresh_from_db()
        self.assertEqual(event.state, PaymentProviderEvent.State.PENDING)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_subsanable_conflict_requires_explicit_finance_resolution(self):
        finance = self.role_connection('mp_b03d_test_finance')
        intent = self.provider.intents[self.intent_id]
        self.provider.intents[self.intent_id] = replace(intent, capture_method='manual')
        first = self.reconcile(finance=finance)
        self.assertEqual((first.state, first.reason), ('review', 'capture_method_mismatch'))
        self.provider.intents[self.intent_id] = intent
        second = self.reconcile(finance=finance)
        self.assertEqual((second.state, second.reason), ('review', 'financial_conflict'))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_resolve_conflict('
                           '%s::bigint,%s::bigint,%s::uuid)',
                           (first.verification_id, second.verification_id, str(uuid.uuid4())))
            resolution_id = cursor.fetchone()[0]
        self.assertEqual(FinancialInvestigation.objects.get(pk=resolution_id).kind,
                         'resolution')
        self.assertEqual(self.reconcile(finance=finance).state, 'applied')
        self.assertEqual(FinancialVerification.objects.get(pk=first.verification_id).state,
                         'review')
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_new_conflict_after_resolution_blocks_grant(self):
        finance = self.role_connection('mp_b03d_test_finance')
        intent = self.provider.intents[self.intent_id]
        self.provider.intents[self.intent_id] = replace(intent, capture_method='manual')
        first = self.reconcile(finance=finance)
        self.provider.intents[self.intent_id] = intent
        second = self.reconcile(finance=finance)
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_resolve_conflict('
                           '%s::bigint,%s::bigint,%s::uuid)',
                           (first.verification_id, second.verification_id, str(uuid.uuid4())))
        self.provider.intents[self.intent_id] = replace(intent, amount_received=0)
        new = self.reconcile(finance=finance)
        self.assertEqual(new.reason, 'amount_received_mismatch')
        self.provider.intents[self.intent_id] = intent
        self.assertEqual(self.reconcile(finance=finance).reason, 'financial_conflict')
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_resolution_rejects_evidence_of_another_purchase(self):
        finance = self.role_connection('mp_b03d_test_finance')
        intent = self.provider.intents[self.intent_id]
        self.provider.intents[self.intent_id] = replace(intent, capture_method='manual')
        first = self.reconcile(finance=finance)
        self.provider.intents[self.intent_id] = intent
        other_root = Path(self.temp.name) / 'second'
        other_root.mkdir()
        with override_settings(PRIVATE_PRODUCT_ROOT=other_root):
            _, _, other_order, other_checkout, _ = checkout_fixture(
                other_root, f'other-{uuid.uuid4().hex}')
        with override_settings(PRIVATE_PRODUCT_ROOT=other_root):
            other_start = start_checkout(order_id=other_order.pk,
                operation_id=uuid.uuid4(), request_idempotency_key=uuid.uuid4(),
                provider=other_checkout, return_origin='https://example.invalid')
        other_intent = f'pi_test_{uuid.uuid4().hex}'
        original_session = self.provider.sessions[self.session_id]
        self.provider.sessions[other_start.session_id] = replace(original_session,
            id=other_start.session_id, payment_intent_id=other_intent,
            client_reference_id=str(other_order.public_id))
        self.provider.intents[other_intent] = replace(intent, id=other_intent)
        self.provider.lines[other_start.session_id] = self.provider.lines[self.session_id]
        self.provider.events[f'evt_{other_intent}'] = ProviderEvent(
            f'evt_{other_intent}', 'acct_synthetic', 'test',
            'payment_intent.succeeded', other_intent, self.success_time)
        with override_settings(PRIVATE_PRODUCT_ROOT=other_root):
            other_ready = _reconcile_payment(order_id=other_order.pk,
                provider=self.provider, finance_connection=finance, allow_confirmation=False)
        self.assertEqual(other_ready.state, 'ready')
        with finance.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'conflict evidence is insufficient'):
                cursor.execute('SELECT public.store_bl02_resolve_conflict('
                    '%s::bigint,%s::bigint,%s::uuid)',
                    (first.verification_id, other_ready.verification_id,
                     str(uuid.uuid4())))
        self.assertFalse(FinancialInvestigation.objects.filter(kind='resolution').exists())

    def test_bl02_postgrant_incident_and_late_corrob_are_distinct(self):
        self.async_capture()
        finance = self.role_connection('mp_b03d_test_finance')
        first = self.reconcile(finance=finance)
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        later = self.reconcile(finance=finance, provider_event_id=event.pk)
        self.assertEqual(later.entitlement_id, first.entitlement_id)
        event.refresh_from_db()
        self.assertEqual((event.state, event.reason_code), ('corroborated', 'late_correlated'))
        self.provider.charges['ch_synthetic'] = replace(
            self.provider.charges['ch_synthetic'], amount_refunded=49900)
        self.assertEqual(self.reconcile(finance=finance).reason,
                         'charge_refunded_or_disputed')
        self.assertEqual(self.reconcile(finance=finance).entitlement_id,
                         first.entitlement_id)
        self.assertEqual(FinancialInvestigation.objects.filter(
            kind='incident', reason_code='charge_refunded_or_disputed').count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02b_ri_b08_worker_corrob_late_paid_event_once(self):
        from store.management.commands.process_test_payments import Command
        finance = self.role_connection('mp_b03d_test_finance')
        first = self.reconcile(finance=finance)
        body = event_body(session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.state, PaymentProviderEvent.State.PENDING)
        def reconcile_under_test(**kwargs):
            return reconcile_simulated_payment(**kwargs)
        with (patch('store.management.commands.process_test_payments.reconcile_test_payment',
                    side_effect=reconcile_under_test) as reconcile,
              patch('store.management.commands.process_test_payments.send_delivery_notice'),
              patch('store.management.commands.process_test_payments.drain_recovery_outbox')):
            Command()._cycle(self.provider, finance)
            event.refresh_from_db()
            self.assertEqual(event.state, PaymentProviderEvent.State.CORROBORATED)
            Command()._cycle(self.provider, finance)
            self.assertEqual(reconcile.call_count, 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.get(order=self.order).pk,
                         first.entitlement_id)

    def test_bl02b_ri_b08_worker_retains_contradictory_paid_event(self):
        from store.management.commands.process_test_payments import Command
        finance = self.role_connection('mp_b03d_test_finance')
        first = self.reconcile(finance=finance)
        body_data = json.loads(event_body(session_id=self.session_id,
            operation_id=self.operation, order_id=self.order.public_id))
        body_data['data']['object']['payment_intent'] = 'pi_other'
        body = json.dumps(body_data, sort_keys=True).encode()
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.assertEqual(event.state, PaymentProviderEvent.State.CONTRADICTION)
        with (patch('store.management.commands.process_test_payments.reconcile_test_payment') as reconcile,
              patch('store.management.commands.process_test_payments.send_delivery_notice'),
              patch('store.management.commands.process_test_payments.drain_recovery_outbox')):
            Command()._cycle(self.provider, finance)
            self.assertEqual(reconcile.call_count, 0)
        event.refresh_from_db()
        self.assertEqual(event.state, PaymentProviderEvent.State.CONTRADICTION)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.get(order=self.order).pk,
                         first.entitlement_id)

    def test_bl02_postgrant_temporary_failure_is_durable_without_revocation(self):
        self.async_capture()
        finance = self.role_connection('mp_b03d_test_finance')
        first = self.reconcile(finance=finance)
        with patch.object(self.provider, 'get_charge', side_effect=ProviderUnavailable()):
            second = self.reconcile(finance=finance)
        self.assertEqual((second.entitlement_id, second.reason),
                         (first.entitlement_id, 'charge_unavailable'))
        self.assertEqual(FinancialInvestigation.objects.filter(
            kind='incident', reason_code='charge_unavailable').count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_unknown_session_investigation_does_not_force_order(self):
        body = event_body(session_id='cs_test_external_synthetic')
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        case = self._bl02_case(event=event)
        now = timezone.now().replace(microsecond=0)
        self.provider.sessions[event.external_object_id] = ProviderSession(
            event.external_object_id, 'acct_synthetic', 'test', now,
            'complete', 'paid', 'payment', 'pi_test_external', 49900, 'MXN',
            str(uuid.uuid4()))
        finance = self.role_connection('mp_b03d_test_finance')
        self.assertTrue(process_investigation(case.pk, provider=self.provider,
            finance_connection=finance))
        case.refresh_from_db()
        event.refresh_from_db()
        self.assertEqual((case.state, case.result_code), ('review', 'unknown_session'))
        self.assertEqual(FinancialInvestigationObservation.objects.filter(
            investigation=case, result_code='unknown_session').count(), 1)
        self.assertIsNone(event.order_id)
        self.assertFalse(DeliveryEntitlement.objects.exists())

    def test_bl02_reserved_investigation_records_facts_without_grant(self):
        hold = self._bl02_case(kind='hold', order=self.order)
        case = self._bl02_case(order=self.order)
        finance = self.role_connection('mp_b03d_test_finance')
        self.assertTrue(process_investigation(case.pk, provider=self.provider,
            finance_connection=finance,
            investigate=lambda **kwargs: _reconcile_payment(
                **kwargs, allow_confirmation=False)))
        case.refresh_from_db()
        hold.refresh_from_db()
        self.assertEqual((case.state, case.result_code), ('completed', 'ready'))
        self.assertEqual(FinancialInvestigationObservation.objects.filter(
            investigation=case, verification__state='ready').count(), 1)
        self.assertTrue(hold.hold_active)
        self.assertEqual(FinancialVerification.objects.filter(
            order=self.order, state='ready').count(), 1)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())
        self.assertFalse(process_investigation(case.pk, provider=self.provider,
            finance_connection=finance,
            investigate=lambda **kwargs: _reconcile_payment(
                **kwargs, allow_confirmation=False)))

    def test_bl02_temporary_investigation_result_has_durable_backoff(self):
        case = self._bl02_case(order=self.order)
        finance = self.role_connection('mp_b03d_test_finance')
        with patch.object(self.provider, 'get_session', side_effect=ProviderUnavailable()):
            self.assertTrue(process_investigation(case.pk, provider=self.provider,
                finance_connection=finance,
                investigate=lambda **kwargs: _reconcile_payment(
                    **kwargs, allow_confirmation=False)))
        case.refresh_from_db()
        self.assertEqual((case.state, case.result_code, case.retry_count),
                         ('pending', 'provider_unavailable', 1))
        self.assertEqual(list(FinancialInvestigationObservation.objects.filter(
            investigation=case).values_list('attempt_number', 'result_code')),
            [(1, 'provider_unavailable')])
        self.assertFalse(process_investigation(case.pk, provider=self.provider,
            finance_connection=finance,
            investigate=lambda **kwargs: _reconcile_payment(
                **kwargs, allow_confirmation=False)))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_refund_cannot_be_resolved_as_subsanable(self):
        self.async_capture(amount_refunded=49900)
        finance = self.role_connection('mp_b03d_test_finance')
        first = self.reconcile(finance=finance)
        self.assertEqual(first.reason, 'charge_refunded_or_disputed')
        self.async_capture()
        second = self.reconcile(finance=finance)
        self.assertEqual(second.reason, 'financial_conflict')
        with finance.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'conflict evidence is insufficient'):
                cursor.execute('SELECT public.store_bl02_resolve_conflict('
                    '%s::bigint,%s::bigint,%s::uuid)',
                    (first.verification_id, second.verification_id, str(uuid.uuid4())))
        self.assertFalse(FinancialInvestigation.objects.filter(kind='resolution').exists())
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_late_webhook_claimed_intent_mismatch_remains_contradiction(self):
        self.async_capture()
        first = self.reconcile()
        data = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        import json
        payload = json.loads(data)
        payload['data']['object']['payment_intent'] = 'pi_test_other_synthetic'
        changed = json.dumps(payload).encode()
        event, _ = receive_authenticated_event(changed, signed(changed), CONFIG)
        self.assertEqual((event.state, event.reason_code),
                         ('contradiction', 'payment_intent_mismatch'))
        self.assertEqual(DeliveryEntitlement.objects.get(order=self.order).pk,
                         first.entitlement_id)

    def test_bl02_hold_insert_serializes_with_financial_confirmation(self):
        finance = self.role_connection('mp_b03d_test_finance')
        prepared = _reconcile_payment(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance, allow_confirmation=False)
        self.assertEqual(prepared.state, 'ready')
        user = get_user_model().objects.create_user(
            'bl02-concurrent-test', password='test-only')
        web = self.role_connection('mp_b03d_test_web')
        web.autocommit = False
        with web.cursor() as cursor:
            cursor.execute("""INSERT INTO public.store_financialinvestigation
                (request_key,kind,state,order_id,requested_by_id,reason_code,
                 result_code,hold_active,requested_at,retry_count)
                VALUES (%s::uuid,'hold','requested',%s::bigint,%s::bigint,
                        'operator_review','',true,now(),0)""",
                (str(uuid.uuid4()), self.order.pk, user.pk))
        def confirm():
            other = self.role_connection('mp_b03d_test_finance')
            try:
                with other.cursor() as cursor:
                    cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)',
                                   (prepared.verification_id,))
            except psycopg.errors.RaiseException as exc:
                return str(exc).splitlines()[0]
            return 'unexpected_confirmation'
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(confirm)
            web.commit()
            self.assertIn('financial operation reserved', future.result(timeout=10))
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_concurrent_identical_requests_have_one_open_case(self):
        user = get_user_model().objects.create_user(
            'bl02-double-post-test', password='test-only')
        barrier = Barrier(2)

        def insert_case(_):
            web = self.role_connection('mp_b03d_test_web')
            barrier.wait(timeout=10)
            try:
                with web.cursor() as cursor:
                    cursor.execute("""INSERT INTO public.store_financialinvestigation
                        (request_key,kind,state,order_id,requested_by_id,reason_code,
                         result_code,hold_active,requested_at,retry_count)
                        VALUES (%s::uuid,'investigate','requested',%s::bigint,
                                %s::bigint,'operator_review','',false,now(),0)""",
                        (str(uuid.uuid4()), self.order.pk, user.pk))
                return 'inserted'
            except psycopg.errors.UniqueViolation:
                return 'duplicate'

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = sorted(pool.map(insert_case, range(2)))
        self.assertEqual(outcomes, ['duplicate', 'inserted'])
        self.assertEqual(FinancialInvestigation.objects.filter(
            kind='investigate', order=self.order).count(), 1)

    def test_bl02_web_cannot_insert_financial_resolution_or_execute_functions(self):
        user = get_user_model().objects.create_user(
            'bl02-web-sql-test', password='test-only')
        web = self.role_connection('mp_b03d_test_web')
        with web.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'unauthorized investigation request'):
                cursor.execute("""INSERT INTO public.store_financialinvestigation
                    (request_key,kind,state,order_id,requested_by_id,reason_code,
                     result_code,hold_active,requested_at,retry_count)
                    VALUES (%s::uuid,'resolution','completed',%s::bigint,%s::bigint,
                            'operator_review','resolved',false,now(),0)""",
                    (str(uuid.uuid4()), self.order.pk, user.pk))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cursor.execute('SELECT public.store_bl02_resolve_conflict('
                    '%s::bigint,%s::bigint,%s::uuid)',
                    (0, 0, str(uuid.uuid4())))
        with connection.cursor() as cursor:
            cursor.execute("SELECT EXISTS (SELECT 1 FROM aclexplode((SELECT proacl "
                "FROM pg_proc WHERE oid='public.store_bl02_resolve_conflict(bigint,bigint,uuid)'::regprocedure)) "
                "WHERE grantee=0 AND privilege_type='EXECUTE')")
            self.assertFalse(cursor.fetchone()[0])

    def test_bl02_0023_preserves_historical_paid_purchase_and_blocks_reverse(self):
        first = self.reconcile()
        entitlement = DeliveryEntitlement.objects.get(pk=first.entitlement_id)
        before = (self.order.pk, first.verification_id, entitlement.file_sha256,
                  entitlement.expires_at, entitlement.download_limit)
        try:
            call_command('migrate', 'store', '0022', verbosity=0, interactive=False)
            with connection.cursor() as cursor:
                cursor.execute("SELECT name FROM django_migrations WHERE app='store' "
                               "AND name='0023_financial_investigation'")
                self.assertIsNone(cursor.fetchone())
                cursor.execute("SELECT to_regclass('public.store_financialinvestigation')")
                self.assertIsNone(cursor.fetchone()[0])
                cursor.execute("SELECT to_regclass('public.store_financialinvestigationobservation')")
                self.assertIsNone(cursor.fetchone()[0])
            call_command('migrate', 'store', '0023', verbosity=0, interactive=False)
            self.assert_current_recovery_schema()
            unchanged = DeliveryEntitlement.objects.get(pk=first.entitlement_id)
            self.assertEqual((self.order.pk, first.verification_id, unchanged.file_sha256,
                              unchanged.expires_at, unchanged.download_limit), before)
            self._bl02_case(order=self.order)
            with self.assertRaisesRegex(RuntimeError, 'investigation evidence exists'):
                call_command('migrate', 'store', '0022', verbosity=0, interactive=False)
            self.assert_current_recovery_schema()
        finally:
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)

    def test_bl02_ri_a4_event_target_accepts_only_exact_correlated_verification(self):
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        case = self._bl02_case(event=event)
        finance = self.role_connection('mp_b03d_test_finance')
        self.assertTrue(process_investigation(case.pk, provider=self.provider,
            finance_connection=finance,
            investigate=lambda **kwargs: _reconcile_payment(
                **kwargs, allow_confirmation=False)))
        case.refresh_from_db()
        self.assertIsNone(case.order_id)
        self.assertEqual(case.result_code, 'ready')
        self.assertEqual(FinancialVerification.objects.get(
            pk=case.result_verification_id).order_id, self.order.pk)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_ri_a4_event_target_rejects_unrelated_verification(self):
        unrelated = event_body(session_id='cs_test_unrelated_synthetic')
        event, _ = receive_authenticated_event(unrelated, signed(unrelated), CONFIG)
        case = self._bl02_case(event=event)
        finance = self.role_connection('mp_b03d_test_finance')
        prepared = _reconcile_payment(order_id=self.order.pk,
            provider=self.provider, finance_connection=finance,
            allow_confirmation=False)
        self.assertEqual(prepared.state, 'ready')
        with finance.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_claim_investigation(%s::bigint)',
                           (case.pk,))
            claim = cursor.fetchone()[0]
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'claim is not current'):
                cursor.execute('SELECT public.store_bl02_finish_investigation('
                               '%s::bigint,%s::bigint,%s,%s,%s::bigint)',
                               (case.pk, claim, 'completed', 'ready',
                                prepared.verification_id))
        self.assertIsNone(FinancialInvestigation.objects.get(
            pk=case.pk).result_verification_id)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_ri_a4_stale_claim_cannot_finish_newer_claim(self):
        case = self._bl02_case(order=self.order)
        finance_a = self.role_connection('mp_b03d_test_finance')
        finance_b = self.role_connection('mp_b03d_test_finance')
        with finance_a.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_claim_investigation(%s::bigint)',
                           (case.pk,))
            first = cursor.fetchone()[0]
        # Test database only: advance the lease without waiting two minutes.
        with connection.cursor() as cursor:
            cursor.execute('ALTER TABLE public.store_financialinvestigation DISABLE TRIGGER '
                           'store_bl02_case_guard_trg')
            try:
                cursor.execute("UPDATE public.store_financialinvestigation SET "
                               "lease_until=now()-interval '1 second' WHERE id=%s",
                               (case.pk,))
            finally:
                cursor.execute('ALTER TABLE public.store_financialinvestigation ENABLE TRIGGER '
                               'store_bl02_case_guard_trg')
        with finance_b.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_claim_investigation(%s::bigint)',
                           (case.pk,))
            second = cursor.fetchone()[0]
        self.assertNotEqual(first, second)
        with finance_a.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'claim is not current'):
                cursor.execute('SELECT public.store_bl02_finish_investigation('
                               '%s::bigint,%s::bigint,%s,%s,%s::bigint)',
                               (case.pk, first, 'completed', 'ready', None))
        with finance_b.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_finish_investigation('
                           '%s::bigint,%s::bigint,%s,%s,%s::bigint)',
                           (case.pk, second, 'pending', 'provider_unavailable', None))
        self.assertEqual(list(FinancialInvestigationObservation.objects.filter(
            investigation=case).values_list('attempt_number', flat=True)), [second])

    def test_bl02_ri_a4_explicit_paid_automatic_requeries_provider(self):
        first = self.reconcile()
        finance = self.role_connection('mp_b03d_test_finance')
        case = self._bl02_case(order=self.order)
        with patch.object(self.provider, 'get_intent', wraps=self.provider.get_intent) as query:
            self.assertTrue(process_investigation(case.pk, provider=self.provider,
                finance_connection=finance,
                investigate=lambda **kwargs: _reconcile_payment(
                    **kwargs, allow_confirmation=False)))
        self.assertGreaterEqual(query.call_count, 1)
        self.assertEqual(DeliveryEntitlement.objects.get(order=self.order).pk,
                         first.entitlement_id)
        another = self._bl02_case(order=self.order)
        intent = self.provider.intents[self.intent_id]
        self.provider.intents[self.intent_id] = replace(intent, capture_method='manual')
        self.assertTrue(process_investigation(another.pk, provider=self.provider,
            finance_connection=finance,
            investigate=lambda **kwargs: _reconcile_payment(
                **kwargs, allow_confirmation=False)))
        another.refresh_from_db()
        self.assertEqual((another.state, another.result_code),
                         ('completed', 'capture_method_mismatch'))
        self.assertEqual(FinancialInvestigation.objects.filter(
            kind='incident', reason_code='capture_method_mismatch').count(), 1)
        self.assertEqual(DeliveryEntitlement.objects.get(order=self.order).pk,
                         first.entitlement_id)

    def test_bl02_ri_a4_identity_conflict_blocks_late_corroboration(self):
        self.async_capture()
        first = self.reconcile()
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.provider.sessions[self.session_id] = replace(
            self.provider.sessions[self.session_id], customer_email='other@example.invalid')
        finance = self.role_connection('mp_b03d_test_finance')
        result = _reconcile_payment(order_id=self.order.pk, provider=self.provider,
            finance_connection=finance, provider_event_id=event.pk)
        self.assertEqual(result.reason, 'identity_conflict')
        event.refresh_from_db()
        self.assertNotEqual(event.state, PaymentProviderEvent.State.CORROBORATED)
        self.assertEqual(DeliveryEntitlement.objects.get(order=self.order).pk,
                         first.entitlement_id)

    def test_bl02_ri_a4_corroboration_needs_new_identity_observation(self):
        self.async_capture()
        first = self.reconcile()
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        finance = self.role_connection('mp_b03d_test_finance')
        identity_result, identity_key = _record_identity_with_key(
            finance, first.verification_id, self.identity_email,
            source=f'late-event-{event.pk}')
        self.assertEqual(identity_result, 'valid')
        with finance.cursor() as cursor:
            with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                        'does not corroborate'):
                cursor.execute('SELECT public.store_bl02_corrob_event('
                               '%s::bigint,%s::bigint,%s::uuid,%s::bigint)',
                               (event.pk, first.verification_id, str(identity_key), None))
        event.refresh_from_db()
        self.assertEqual((event.state, event.order_id, event.attempt_id),
                         (PaymentProviderEvent.State.PENDING, self.order.pk,
                          self.attempt_id))
        self.assertTrue(CheckoutDeliveryIdentity.objects.filter(
            observation_key=identity_key, verification_id=first.verification_id,
            result='valid', email=self.identity_email,
            observed_at__gte=event.received_at).exists())
        self.order.refresh_from_db()
        self.assertEqual(self.order.buyer_email, self.identity_email)
        with connection.cursor() as cursor:
            cursor.execute("""SELECT f.state='applied',e.state='pending_reconciliation',
                e.order_id=f.order_id,e.attempt_id=f.attempt_id,
                e.provider_account_id=f.provider_account_id,
                e.environment=f.environment,e.external_object_id=f.session_id
                FROM store_financialverification f, store_paymentproviderevent e
                WHERE f.id=%s AND e.id=%s""", (first.verification_id, event.pk))
            self.assertEqual(cursor.fetchone(), (True,) * 7)
            cursor.execute("""SELECT EXISTS(SELECT 1 FROM store_checkoutdeliveryidentity i
                JOIN store_order o ON o.id=%s
                WHERE i.observation_key=%s AND i.verification_id=%s
                  AND i.result='valid' AND i.email=o.buyer_email
                  AND i.observed_at>=(SELECT received_at FROM store_paymentproviderevent
                                     WHERE id=%s))""",
                (self.order.pk, str(identity_key), first.verification_id, event.pk))
            self.assertTrue(cursor.fetchone()[0])
        result = self.reconcile(finance=finance, provider_event_id=event.pk)
        self.assertEqual(result.entitlement_id, first.entitlement_id)
        event.refresh_from_db()
        self.assertEqual(event.state, PaymentProviderEvent.State.CORROBORATED)
        self.assertEqual(self.reconcile(finance=finance,
            provider_event_id=event.pk).entitlement_id, first.entitlement_id)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=self.order).count(), 1)

    def test_bl02_ri_a4_web_role_can_spoof_requester_but_cannot_grant(self):
        user = get_user_model().objects.create_user(
            'bl02-requester-spoof-test', password='test-only')
        web = self.role_connection('mp_b03d_test_web')
        with web.cursor() as cursor:
            cursor.execute("""INSERT INTO public.store_financialinvestigation
                (request_key,kind,state,order_id,requested_by_id,reason_code,
                 result_code,hold_active,requested_at,retry_count)
                VALUES (%s::uuid,'investigate','requested',%s::bigint,
                        %s::bigint,'operator_review','',false,now(),0)""",
                (str(uuid.uuid4()), self.order.pk, user.pk))
        self.assertEqual(FinancialInvestigation.objects.get(
            kind='investigate').requested_by_id, user.pk)
        self.assertFalse(DeliveryEntitlement.objects.filter(order=self.order).exists())

    def test_bl02_ri_a4_reverse_refuses_corrob_without_cases(self):
        self.async_capture()
        self.reconcile()
        body = event_body(session_id=self.session_id, operation_id=self.operation,
                          order_id=self.order.public_id)
        event, _ = receive_authenticated_event(body, signed(body), CONFIG)
        self.reconcile(provider_event_id=event.pk)
        self.assertEqual(PaymentProviderEvent.objects.get(pk=event.pk).state,
                         PaymentProviderEvent.State.CORROBORATED)
        self.assertFalse(FinancialInvestigation.objects.exists())
        try:
            with self.assertRaisesRegex(RuntimeError, 'corroborated'):
                call_command('migrate', 'store', '0022', verbosity=0, interactive=False)
            self.assert_current_recovery_schema()
        finally:
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)


class IdentityMigrationCompatibilityTests(TransactionTestCase):
    databases = {'default'}

    def test_bl01_historical_paid_order_survives_additive_migration(self):
        if connection.vendor != 'postgresql':
            self.skipTest('La migración y las guardas requieren PostgreSQL.')
        call_command('migrate', 'store', '0019', verbosity=0, interactive=False)
        try:
            with tempfile.TemporaryDirectory() as directory, override_settings(
                    PRIVATE_PRODUCT_ROOT=Path(directory)):
                _, _, order, checkout_provider, _ = checkout_fixture(
                    directory, f'historical-{uuid.uuid4().hex}')
                order.buyer_email = 'Historical@Example.Invalid'
                order.save(update_fields=['buyer_email', 'updated_at'])
                session_id = start_checkout(order_id=order.pk, operation_id=uuid.uuid4(),
                    request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
                    return_origin='https://example.invalid').session_id
                now = timezone.now().replace(microsecond=0)
                intent_id = f'pi_test_{uuid.uuid4().hex}'
                provider = SimulatedFinancialProvider(account_id='acct_synthetic', environment='test',
                    sessions={session_id: ProviderSession(session_id, 'acct_synthetic', 'test',
                        now - timedelta(minutes=1), 'complete', 'paid', 'payment', intent_id,
                        49900, 'MXN', str(order.public_id))},
                    intents={intent_id: ProviderIntent(intent_id, 'acct_synthetic', 'test',
                        now - timedelta(minutes=1), 'succeeded', 'automatic', 49900, 49900, 'MXN')},
                    lines={session_id: (ProviderLine('price_synthetic', 'prod_synthetic', 1, 49900, 'MXN'),)},
                    events={'evt_historical': ProviderEvent('evt_historical', 'acct_synthetic', 'test',
                        'payment_intent.succeeded', intent_id, now - timedelta(seconds=5))})
                role_password = uuid.uuid4().hex
                role = 'mp_bl01_hist_finance'
                with connection.cursor() as cursor:
                    cursor.execute("""DO $$ BEGIN
                      IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mp_bl01_hist_finance') THEN
                        CREATE ROLE mp_bl01_hist_finance LOGIN;
                      END IF;
                    END $$;
                    GRANT mp_b03d_executor_test TO mp_bl01_hist_finance;""")
                    cursor.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(
                        sql.Identifier(role), sql.Literal(role_password)))
                config = connection.settings_dict
                with psycopg.connect(host=config['HOST'], port=config['PORT'], dbname=config['NAME'],
                    user=role, password=role_password, autocommit=True) as finance:
                    historical_attempt = PaymentAttempt.objects.get(order=order)
                    with finance.cursor() as cursor:
                        cursor.execute("""SELECT public.store_b03d_record(
                          %s::uuid,%s::bigint,%s::bigint,NULL::bigint,%s,%s,%s,%s,%s,
                          %s::timestamptz,%s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
                          (str(uuid.uuid4()), order.pk, historical_attempt.pk, 'acct_synthetic',
                           'test', session_id, intent_id, 'evt_historical',
                           now - timedelta(seconds=5), order.amount_minor, 'MXN',
                           order.stripe_price_id_snapshot, order.stripe_product_id_snapshot,
                           1, 'ready', ''))
                        historical_verification_id = cursor.fetchone()[0]
                        cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)',
                                       (historical_verification_id,))
                        historical_entitlement_id = cursor.fetchone()[0]
                    entitlement = DeliveryEntitlement.objects.get(pk=historical_entitlement_id)
                    access = ensure_access(entitlement)
                    order.refresh_from_db()
                    acquired_version, download_attempt = begin_download(access)
                    self.assertEqual(b''.join(stream_private_version(
                        acquired_version, download_attempt)), b'synthetic checkout file')
                    download_attempt.refresh_from_db()
                    self.assertEqual(download_attempt.state, 'completed')
                    historical_verification = FinancialVerification.objects.only(
                        'id', 'state', 'source_key', 'paid_at', 'price_id', 'product_id',
                        'success_event_id').get(
                        pk=historical_verification_id)
                    baseline = (
                        tuple(getattr(order, name) for name in (
                            'state', 'buyer_email', 'paid_at', 'amount_minor', 'currency',
                            'product_name_snapshot', 'product_version_snapshot',
                            'delivery_terms_snapshot', 'stripe_price_id_snapshot',
                            'stripe_product_id_snapshot', 'file_key_snapshot',
                            'file_revision_snapshot', 'file_sha256_snapshot',
                            'file_size_bytes_snapshot')),
                        tuple(getattr(historical_verification, name) for name in (
                            'state', 'source_key', 'paid_at', 'price_id', 'product_id',
                            'success_event_id')),
                        tuple(getattr(entitlement, name) for name in (
                            'status', 'paid_at', 'expires_at', 'download_limit',
                            'file_object_identifier', 'file_version_id', 'file_sha256',
                            'file_size_bytes')),
                        tuple(getattr(access, name) for name in (
                            'public_id', 'email', 'token_generation', 'emailed_generation')),
                        tuple(getattr(download_attempt, name) for name in (
                            'state', 'started_at', 'finished_at')),
                        list(OrderAuditEvent.objects.filter(order=order).order_by('pk')
                            .values_list('pk', 'action', 'reason', 'correlation_id')),
                    )
                    pending_directory = Path(directory) / 'pending'
                    pending_directory.mkdir()
                    with override_settings(PRIVATE_PRODUCT_ROOT=pending_directory):
                        _, _, pending_order, pending_checkout, _ = checkout_fixture(
                            pending_directory, f'pending-{uuid.uuid4().hex}')
                        pending_order.buyer_email = 'historical-pending@example.invalid'
                        pending_order.save(update_fields=['buyer_email', 'updated_at'])
                        pending_session = start_checkout(order_id=pending_order.pk,
                            operation_id=uuid.uuid4(), request_idempotency_key=uuid.uuid4(),
                            provider=pending_checkout,
                            return_origin='https://example.invalid').session_id
                    pending_attempt = PaymentAttempt.objects.get(order=pending_order)
                    pending_intent_id = f'pi_test_{uuid.uuid4().hex}'
                    with finance.cursor() as cursor:
                        cursor.execute("""SELECT public.store_b03d_record(
                          %s::uuid,%s::bigint,%s::bigint,NULL::bigint,%s,%s,%s,%s,%s,
                          %s::timestamptz,%s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
                          (str(uuid.uuid4()), pending_order.pk, pending_attempt.pk,
                           'acct_synthetic', 'test', pending_session,
                           pending_intent_id, 'evt_pending_historical',
                           now - timedelta(seconds=5), pending_order.amount_minor, 'MXN',
                           pending_order.stripe_price_id_snapshot,
                           pending_order.stripe_product_id_snapshot, 1, 'ready', ''))
                        pending_verification_id = cursor.fetchone()[0]
                    pending_verification = FinancialVerification.objects.only(
                        'id', 'state', 'source_key', 'paid_at', 'price_id', 'product_id').get(
                        pk=pending_verification_id)
                    pending_order.refresh_from_db()
                    pending_baseline = (
                        tuple(getattr(pending_order, name) for name in (
                            'state', 'buyer_email', 'amount_minor', 'currency',
                            'stripe_price_id_snapshot', 'stripe_product_id_snapshot',
                            'file_key_snapshot', 'file_revision_snapshot',
                            'file_sha256_snapshot', 'file_size_bytes_snapshot')),
                        tuple(getattr(pending_verification, name) for name in (
                            'state', 'source_key', 'paid_at', 'price_id', 'product_id')),
                        list(OrderAuditEvent.objects.filter(order=pending_order).order_by('pk')
                            .values_list('pk', 'action', 'reason', 'correlation_id')),
                    )
                    call_command('migrate', 'store', '0023', verbosity=0, interactive=False)
                    order.refresh_from_db()
                    historical_verification.refresh_from_db()
                    self.assertIsNone(historical_verification.capture_method)
                    self.assertIsNone(historical_verification.charge_id)
                    entitlement.refresh_from_db()
                    access.refresh_from_db()
                    download_attempt.refresh_from_db()
                    self.assertEqual((
                        tuple(getattr(order, name) for name in (
                            'state', 'buyer_email', 'paid_at', 'amount_minor', 'currency',
                            'product_name_snapshot', 'product_version_snapshot',
                            'delivery_terms_snapshot', 'stripe_price_id_snapshot',
                            'stripe_product_id_snapshot', 'file_key_snapshot',
                            'file_revision_snapshot', 'file_sha256_snapshot',
                            'file_size_bytes_snapshot')),
                        tuple(getattr(historical_verification, name) for name in (
                            'state', 'source_key', 'paid_at', 'price_id', 'product_id',
                            'success_event_id')),
                        tuple(getattr(entitlement, name) for name in (
                            'status', 'paid_at', 'expires_at', 'download_limit',
                            'file_object_identifier', 'file_version_id', 'file_sha256',
                            'file_size_bytes')),
                        tuple(getattr(access, name) for name in (
                            'public_id', 'email', 'token_generation', 'emailed_generation')),
                        tuple(getattr(download_attempt, name) for name in (
                            'state', 'started_at', 'finished_at')),
                        list(OrderAuditEvent.objects.filter(order=order).order_by('pk')
                            .values_list('pk', 'action', 'reason', 'correlation_id')),
                    ), baseline)
                    self.assertEqual(completed_count(access), 1)
                    pending_order.refresh_from_db()
                    pending_verification.refresh_from_db()
                    self.assertIsNone(pending_verification.capture_method)
                    self.assertIsNone(pending_verification.charge_id)
                    self.assertEqual((
                        tuple(getattr(pending_order, name) for name in (
                            'state', 'buyer_email', 'amount_minor', 'currency',
                            'stripe_price_id_snapshot', 'stripe_product_id_snapshot',
                            'file_key_snapshot', 'file_revision_snapshot',
                            'file_sha256_snapshot', 'file_size_bytes_snapshot')),
                        tuple(getattr(pending_verification, name) for name in (
                            'state', 'source_key', 'paid_at', 'price_id', 'product_id')),
                        list(OrderAuditEvent.objects.filter(order=pending_order).order_by('pk')
                            .values_list('pk', 'action', 'reason', 'correlation_id')),
                    ), pending_baseline)
                    self.assertFalse(CheckoutDeliveryIdentity.objects.filter(
                        verification__order=order).exists())
                    provider.sessions[session_id] = replace(provider.sessions[session_id],
                        customer_email='historical@example.invalid')
                    same = reconcile_simulated_payment(order_id=order.pk,
                        provider=provider, finance_connection=finance)
                    self.assertEqual((same.state, same.reason, same.entitlement_id),
                                     ('applied', '', entitlement.pk))
                    self.assertEqual(CheckoutDeliveryIdentity.objects.get(
                        verification_id=historical_verification_id).result, 'valid')
                    provider.sessions[session_id] = replace(provider.sessions[session_id],
                        customer_email='different@example.invalid')
                    late = reconcile_simulated_payment(order_id=order.pk,
                        provider=provider, finance_connection=finance)
                    self.assertEqual((late.state, late.reason, late.entitlement_id),
                                     ('applied', 'identity_conflict', entitlement.pk))
                    self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
                        verification_id=historical_verification_id, result='conflict').count(), 1)
                    with finance.cursor() as cursor:
                        cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)',
                            (FinancialVerification.objects.get(order=order, state='applied').pk,))
                        self.assertEqual(cursor.fetchone()[0], entitlement.pk)
                        with self.assertRaisesRegex(psycopg.errors.RaiseException,
                                                    'B-03D: confirmation requires reconciliation'):
                            cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)',
                                (pending_verification_id,))
                    pending_provider = SimulatedFinancialProvider(
                        account_id='acct_synthetic', environment='test',
                        sessions={pending_session: ProviderSession(pending_session,
                            'acct_synthetic', 'test', now - timedelta(minutes=1),
                            'complete', 'paid', 'payment', pending_intent_id,
                            pending_order.amount_minor, 'MXN', str(pending_order.public_id),
                            customer_email='different@example.invalid')},
                        intents={pending_intent_id: ProviderIntent(pending_intent_id,
                            'acct_synthetic', 'test', now - timedelta(minutes=1),
                            'succeeded', 'automatic', pending_order.amount_minor,
                            pending_order.amount_minor, 'MXN')},
                        lines={pending_session: (ProviderLine(
                            pending_order.stripe_price_id_snapshot,
                            pending_order.stripe_product_id_snapshot, 1,
                            pending_order.amount_minor, 'MXN'),)},
                        events={'evt_pending_historical': ProviderEvent(
                            'evt_pending_historical', 'acct_synthetic', 'test',
                            'payment_intent.succeeded', pending_intent_id,
                            now - timedelta(seconds=5))})
                    with override_settings(PRIVATE_PRODUCT_ROOT=pending_directory):
                        held = reconcile_simulated_payment(order_id=pending_order.pk,
                            provider=pending_provider, finance_connection=finance)
                    self.assertEqual((held.state, held.reason),
                                     ('review', 'identity_mismatch'))
                    self.assertEqual(CheckoutDeliveryIdentity.objects.filter(
                        verification_id=pending_verification_id, result='valid').count(), 1)
                    self.assertEqual(Order.objects.get(pk=pending_order.pk).state,
                                     Order.State.AWAITING_PAYMENT)
                    self.assertEqual(Order.objects.get(pk=pending_order.pk).buyer_email,
                                     'historical-pending@example.invalid')
                    self.assertFalse(DeliveryEntitlement.objects.filter(
                        order_id=pending_order.pk).exists())
        finally:
            # Keep the test database on the current graph for runner teardown.
            call_command('migrate', 'store', '0024', verbosity=0, interactive=False)
