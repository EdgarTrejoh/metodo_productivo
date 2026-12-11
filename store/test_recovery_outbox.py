"""BL-01C: recuperación consolidada con PostgreSQL y correo sintéticos."""

import smtplib
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

import psycopg
from psycopg import sql
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core import mail
from django.core.mail import get_connection
from django.core.management import call_command
from django.db import connection, connections
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice
from django.utils import timezone

from config.urls import site as otp_admin_site
from store.checkout_provider import PriceQuote, SimulatedCheckoutProvider
from store.checkout_services import start_checkout
from store.commercial_reference import format_commercial_reference
from store.delivery_services import (
    AccessDenied, DownloadCounts, _recovery_remaining, _token, begin_download, completed_count,
    drain_recovery_outbox, download_counts, ensure_access, recover_email,
    resolve_access, send_delivery_notice, send_recovery_notice, stream_private_version,
)
from store.financial_provider import (
    ProviderEvent, ProviderIntent, ProviderLine, ProviderSession,
    SimulatedFinancialProvider,
)
from store.financial_services import reconcile_simulated_payment
from store.models import (
    DeliveryAccess, DeliveryDownloadAttempt, DeliveryEntitlement, DeliveryRecoveryItem,
    DeliveryRecoveryRequest, Order,
)
from store.order_services import create_order
from store.test_checkout_sessions import checkout_fixture


class RecoveryEligibilityTests(SimpleTestCase):
    def test_smtp_timeout_is_finite(self):
        self.assertGreater(settings.EMAIL_TIMEOUT, 0)
        self.assertLessEqual(settings.EMAIL_TIMEOUT, 30)
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend'):
            self.assertEqual(get_connection().timeout, settings.EMAIL_TIMEOUT)

    @patch('store.delivery_services.download_counts',
           return_value=DownloadCounts(completed=0, reserved=0, remaining=3))
    def test_restricted_and_expired_rights_are_ineligible(self, counts):
        now = timezone.now()
        order = SimpleNamespace(state=Order.State.PAID)
        right = SimpleNamespace(status='active', expires_at=now + timedelta(days=1),
                                environment='test', order=order)
        access = SimpleNamespace(entitlement=right)
        self.assertEqual(_recovery_remaining(access, now), 3)
        for status in ('suspended', 'revoked'):
            right.status = status
            self.assertEqual(_recovery_remaining(access, now), 0)
        right.status = 'active'
        right.expires_at = now
        self.assertEqual(_recovery_remaining(access, now), 0)
        right.expires_at = now + timedelta(days=1)
        order.state = Order.State.REVIEW
        self.assertEqual(_recovery_remaining(access, now), 0)
        self.assertEqual(counts.call_count, 1)


class RecoveryOutboxTests(TransactionTestCase):
    databases = {'default'}

    def restore_store_leaf(self):
        leaves = MigrationExecutor(connection).loader.graph.leaf_nodes('store')
        self.assertEqual(len(leaves), 1)
        call_command('migrate', 'store', leaves[0][1], verbosity=0, interactive=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM django_migrations WHERE app='store' "
                           "AND name IN ('0020_checkout_delivery_identity', "
                           "'0021_recovery_outbox', '0022_async_capture_evidence', "
                           "'0023_financial_investigation', "
                           "'0024_checkout_closure_evidence') "
                           "ORDER BY name")
            self.assertEqual([row[0] for row in cursor.fetchall()], [
                '0020_checkout_delivery_identity', '0021_recovery_outbox',
                '0022_async_capture_evidence', '0023_financial_investigation',
                '0024_checkout_closure_evidence'])
            cursor.execute("SELECT column_name FROM information_schema.columns "
                           "WHERE table_schema='public' AND "
                           "((table_name='store_deliveryrecoveryrequest' "
                           "AND column_name='delivery_state') OR "
                           "(table_name='store_financialverification' "
                           "AND column_name='charge_amount_captured')) "
                           "ORDER BY table_name")
            self.assertEqual([row[0] for row in cursor.fetchall()],
                             ['delivery_state', 'charge_amount_captured'])
            cursor.execute("SELECT to_regclass('public.store_deliveryrecoveryitem')")
            self.assertIsNotNone(cursor.fetchone()[0])
            cursor.execute("SELECT to_regclass('public.store_financialinvestigation')")
            self.assertIsNotNone(cursor.fetchone()[0])
            cursor.execute("SELECT to_regclass('public.store_financialinvestigationobservation')")
            self.assertIsNotNone(cursor.fetchone()[0])
            cursor.execute("SELECT to_regclass('public.store_checkoutclosureevidence')")
            self.assertIsNotNone(cursor.fetchone()[0])

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != 'postgresql':
            return
        cls.role_password = uuid.uuid4().hex
        with connection.cursor() as cursor:
            cursor.execute("""DO $$ BEGIN
              IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mp_bl01c_finance') THEN
                CREATE ROLE mp_bl01c_finance LOGIN;
              END IF;
            END $$;
            GRANT mp_b03d_executor_test TO mp_bl01c_finance;""")
            cursor.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(
                sql.Identifier('mp_bl01c_finance'), sql.Literal(cls.role_password)))

    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('El lote y la concurrencia requieren PostgreSQL.')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        settings_context = override_settings(
            PRIVATE_PRODUCT_ROOT=Path(self.temp.name),
            CHECKOUT_RETURN_ORIGIN='https://example.invalid',
            EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
        settings_context.enable()
        self.addCleanup(settings_context.disable)
        mail.outbox = []
        db = connection.settings_dict
        self.finance = psycopg.connect(host=db['HOST'], port=db['PORT'], dbname=db['NAME'],
            user='mp_bl01c_finance', password=self.role_password, autocommit=True)
        self.addCleanup(self.finance.close)
        self.email = 'buyer-bl01c@example.invalid'

    def make_access(self, *, email=None, product=None, create_access=True):
        email = email or self.email
        if product is None:
            fixture_root = Path(self.temp.name) / uuid.uuid4().hex
            fixture_root.mkdir()
            with override_settings(PRIVATE_PRODUCT_ROOT=fixture_root):
                product, _, order, checkout_provider, source_file = checkout_fixture(
                    str(fixture_root), f'recovery-{uuid.uuid4().hex}')
            shared_file = Path(self.temp.name) / 'synthetic-object' / source_file.name
            shared_file.parent.mkdir(exist_ok=True)
            source_file.replace(shared_file)
        else:
            order = create_order(product_id=product.pk, creation_key=uuid.uuid4(),
                                 environment='test')
            checkout_provider = SimulatedCheckoutProvider(prices={
                product.stripe_price_id: PriceQuote(product.stripe_price_id,
                    product.stripe_product_id, 49900, 'MXN', 'acct_synthetic', 'test')},
                account_id='acct_synthetic', environment='test')
        result = start_checkout(order_id=order.pk, operation_id=uuid.uuid4(),
            request_idempotency_key=uuid.uuid4(), provider=checkout_provider,
            return_origin='https://example.invalid')
        now = timezone.now().replace(microsecond=0)
        intent_id = f'pi_test_{uuid.uuid4().hex}'
        event_id = f'evt_test_{uuid.uuid4().hex}'
        provider = SimulatedFinancialProvider(account_id='acct_synthetic',
            environment='test', sessions={result.session_id: ProviderSession(
                result.session_id, 'acct_synthetic', 'test', now - timedelta(minutes=1),
                'complete', 'paid', 'payment', intent_id, 49900, 'MXN',
                str(order.public_id), customer_email=email)},
            intents={intent_id: ProviderIntent(intent_id, 'acct_synthetic', 'test',
                now - timedelta(minutes=1), 'succeeded', 'automatic', 49900, 49900,
                'MXN')}, lines={result.session_id: (
                    ProviderLine(product.stripe_price_id, product.stripe_product_id,
                                 1, 49900, 'MXN'),)},
            events={event_id: ProviderEvent(event_id, 'acct_synthetic', 'test',
                'payment_intent.succeeded', intent_id, now - timedelta(seconds=5))})
        confirmed = reconcile_simulated_payment(order_id=order.pk, provider=provider,
                                                 finance_connection=self.finance)
        self.assertEqual(confirmed.state, 'applied')
        right = DeliveryEntitlement.objects.select_related('order').get(
            pk=confirmed.entitlement_id)
        return (ensure_access(right) if create_access else right), product

    def complete(self, access, count):
        for _ in range(count):
            DeliveryDownloadAttempt.objects.create(access=access,
                state=DeliveryDownloadAttempt.State.COMPLETED,
                finished_at=timezone.now())

    def latest_batch(self):
        return DeliveryRecoveryRequest.objects.latest('pk')

    def test_single_right_and_independent_quota(self):
        access, _ = self.make_access()
        self.assertTrue(send_delivery_notice(access))
        mail.outbox.clear()
        old_token = _token(access)
        right = access.entitlement
        baseline = (right.expires_at, right.download_limit, right.file_version_id,
                    right.file_sha256, right.successful_downloads)
        self.complete(access, 1)
        self.assertTrue(recover_email(self.email, 'source-single'))
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(drain_recovery_outbox(), 1)
        access.refresh_from_db()
        right.refresh_from_db()
        batch = self.latest_batch()
        self.assertEqual((batch.delivery_state, batch.send_attempts,
                          batch.items.count()), ('sent', 1, 1))
        self.assertEqual((access.token_generation, access.emailed_generation), (2, 2))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Recuperación', mail.outbox[0].subject)
        self.assertIn('Descargas restantes: 2', mail.outbox[0].body)
        self.assertIn(format_commercial_reference(right.order.public_id), mail.outbox[0].body)
        self.assertNotIn(str(right.order.public_id), mail.outbox[0].body)
        self.assertEqual((right.expires_at, right.download_limit, right.file_version_id,
                          right.file_sha256, right.successful_downloads), baseline)
        self.assertEqual(completed_count(access), 1)
        with self.assertRaises(AccessDenied):
            resolve_access(access.public_id, old_token)
        self.assertEqual(resolve_access(access.public_id, _token(access)).pk, access.pk)
        self.assertFalse(send_delivery_notice(access))
        self.assertEqual(len(mail.outbox), 1)

    def test_admin_history_is_read_only_and_respects_permissions(self):
        access, _ = self.make_access()
        right = access.entitlement
        self.complete(access, 1)
        DeliveryDownloadAttempt.objects.create(access=access,
            state=DeliveryDownloadAttempt.State.INTERRUPTED,
            finished_at=timezone.now())
        self.assertTrue(recover_email(self.email, 'admin-history'))
        self.assertEqual(drain_recovery_outbox(), 1)
        batch = self.latest_batch()
        access.refresh_from_db()
        before = (right.download_limit, right.expires_at,
                  access.token_generation, completed_count(access), batch.send_attempts)
        user = get_user_model().objects.create_superuser(
            username=f'history-{uuid.uuid4().hex}', email='admin@example.invalid',
            password='test-only')
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='history', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        right_page = self.client.get(reverse('otpadmin:store_deliveryentitlement_change',
                                             args=[right.pk]))
        self.assertContains(right_page, format_commercial_reference(right.order.public_id))
        self.assertContains(right_page, 'Descarga completada')
        self.assertContains(right_page, 'Descarga interrumpida')
        self.assertContains(right_page, 'Generación actual: 2')
        self.assertContains(right_page, 'Descargas restantes')
        batch_page = self.client.get(reverse('otpadmin:store_deliveryrecoveryrequest_change',
                                             args=[batch.pk]))
        self.assertContains(batch_page, format_commercial_reference(right.order.public_id))
        self.assertContains(batch_page, 'generación 2')
        self.assertContains(batch_page, 'Enviado')
        for page in (right_page, batch_page):
            self.assertNotContains(page, _token(access))
            self.assertNotContains(page, batch.email_sha256)
            self.assertNotContains(page, batch.source_sha256)
        right.refresh_from_db()
        access.refresh_from_db()
        batch.refresh_from_db()
        self.assertEqual((right.download_limit, right.expires_at,
                          access.token_generation, completed_count(access), batch.send_attempts),
                         before)
        limited = get_user_model().objects.create_user(
            username=f'limited-{uuid.uuid4().hex}', is_staff=True, password='test-only')
        limited.user_permissions.add(Permission.objects.get(
            content_type__app_label='store', codename='view_deliveryentitlement'))
        self.client.force_login(limited)
        device = TOTPDevice.objects.create(user=limited, name='limited', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        limited_page = self.client.get(reverse('otpadmin:store_deliveryentitlement_change',
                                               args=[right.pk]))
        self.assertContains(limited_page, 'Detalle restringido por permisos')
        self.assertNotContains(limited_page, 'Descarga completada')
        self.assertNotContains(limited_page, 'Generación actual: 2')
        self.assertEqual(self.client.get(reverse(
            'otpadmin:store_deliverydownloadattempt_changelist')).status_code, 403)
        self.assertEqual(self.client.get(reverse(
            'otpadmin:store_deliveryrecoveryrequest_change', args=[batch.pk])).status_code, 403)

    def test_admin_related_history_excludes_records_outside_object_permission_or_queryset(self):
        access, _ = self.make_access()
        right = access.entitlement
        self.complete(access, 1)
        hidden_attempt = DeliveryDownloadAttempt.objects.create(
            access=access, state=DeliveryDownloadAttempt.State.INTERRUPTED,
            finished_at=timezone.now())
        self.assertTrue(recover_email(self.email, 'admin-related-scope'))
        batch = self.latest_batch()
        user = get_user_model().objects.create_superuser(
            username=f'scoped-{uuid.uuid4().hex}', email='admin@example.invalid',
            password='test-only')
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='scoped', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        right_url = reverse('otpadmin:store_deliveryentitlement_change', args=[right.pk])
        batch_url = reverse('otpadmin:store_deliveryrecoveryrequest_change', args=[batch.pk])
        access_admin = otp_admin_site._registry[DeliveryAccess]
        attempt_admin = otp_admin_site._registry[DeliveryDownloadAttempt]
        order_admin = otp_admin_site._registry[Order]

        with patch.object(access_admin, 'has_view_or_change_permission', return_value=False):
            page = self.client.get(right_url)
            self.assertContains(page, 'Detalle restringido por permisos')
            self.assertNotContains(page, 'Generación actual: 2')
            self.assertNotContains(page, 'Descarga completada')
            page = self.client.get(batch_url)
            self.assertContains(page, 'Sin compras incluidas o autorizadas')
            self.assertNotContains(page, format_commercial_reference(right.order.public_id))

        with patch.object(access_admin, 'get_queryset', return_value=DeliveryAccess.objects.none()):
            page = self.client.get(right_url)
            self.assertNotContains(page, 'Generación actual: 2')
            self.assertNotContains(page, 'Descarga completada')
            page = self.client.get(batch_url)
            self.assertNotContains(page, format_commercial_reference(right.order.public_id))

        original_permission = attempt_admin.has_view_or_change_permission
        with patch.object(attempt_admin, 'has_view_or_change_permission',
                          side_effect=lambda request, obj=None: (
                              obj is None or obj.pk != hidden_attempt.pk)
                          and original_permission(request, obj)):
            page = self.client.get(right_url)
            self.assertContains(page, 'Descarga completada')
            self.assertNotContains(page, 'Descarga interrumpida')
            self.assertNotContains(page, f'#{hidden_attempt.pk} ·')

        with patch.object(order_admin, 'has_view_or_change_permission', return_value=False):
            page = self.client.get(batch_url)
            self.assertContains(page, 'Sin compras incluidas o autorizadas')
            self.assertNotContains(page, format_commercial_reference(right.order.public_id))

    def test_access_summary_and_initial_notice_use_same_reference_without_get_consumption(self):
        access, _ = self.make_access()
        right = access.entitlement
        reference = format_commercial_reference(right.order.public_id)
        self.assertTrue(send_delivery_notice(access))
        self.assertIn(reference, mail.outbox[0].body)
        self.assertIn(right.order.product_version_snapshot, mail.outbox[0].body)
        self.assertIn('Descargas restantes: 3', mail.outbox[0].body)
        url = reverse('store_access', args=[access.public_id, _token(access)])
        page = self.client.get(url)
        self.assertContains(page, reference)
        self.assertContains(page, right.order.product_name_snapshot)
        self.assertContains(page, right.order.product_version_snapshot)
        self.assertContains(page, 'Descargas restantes:')
        self.assertEqual(completed_count(access), 0)
        self.complete(access, 3)
        exhausted = self.client.get(url)
        self.assertContains(exhausted, 'La cuota de descargas')
        self.assertNotContains(exhausted, 'Descargar archivo adquirido')
        self.assertEqual(completed_count(access), 3)
        with patch('store.delivery_services.timezone.now', return_value=right.expires_at):
            expired = self.client.get(url)
        self.assertEqual(expired.status_code, 403)
        self.assertContains(expired, 'La vigencia del acceso concluyó', status_code=403)
        self.assertNotContains(expired, reference, status_code=403)

    def test_pre_0021_recovered_notice_keeps_existing_retry_path(self):
        access, _ = self.make_access()
        DeliveryAccess.objects.filter(pk=access.pk).update(token_generation=2)
        access.refresh_from_db()
        self.assertTrue(send_delivery_notice(access))
        access.refresh_from_db()
        self.assertEqual(access.emailed_generation, 2)
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(send_delivery_notice(access))

    def test_distinct_products_and_repeated_purchase_share_one_message(self):
        first, product = self.make_access()
        second, _ = self.make_access()
        third, _ = self.make_access(product=product)
        self.assertEqual(first.entitlement.order.product_id,
                         third.entitlement.order.product_id)
        self.assertNotEqual(first.entitlement.order_id, third.entitlement.order_id)
        self.assertTrue(recover_email(self.email, 'source-multiple'))
        self.assertEqual(drain_recovery_outbox(), 1)
        batch = self.latest_batch()
        self.assertEqual(batch.items.count(), 3)
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        self.assertEqual(body.count('Acceso: '), 3)
        for access in (first, second, third):
            self.assertIn(format_commercial_reference(access.entitlement.order.public_id), body)
            self.assertIn(str(access.public_id), body)
            access.refresh_from_db()
            self.assertEqual((access.token_generation, access.emailed_generation), (2, 2))

    def test_exhausted_latest_right_does_not_hide_older_available_right(self):
        first, product = self.make_access()
        exhausted, _ = self.make_access(product=product)
        self.complete(exhausted, 3)
        self.assertTrue(recover_email(self.email, 'source-exhausted'))
        self.assertEqual(drain_recovery_outbox(), 1)
        self.assertEqual(self.latest_batch().items.count(), 1)
        first.refresh_from_db()
        exhausted.refresh_from_db()
        self.assertEqual((first.token_generation, exhausted.token_generation), (2, 1))
        self.assertIn(str(first.public_id), mail.outbox[0].body)
        self.assertNotIn(str(exhausted.public_id), mail.outbox[0].body)
        self.complete(first, 3)
        mail.outbox.clear()
        self.assertFalse(recover_email(self.email, 'source-exhausted-again'))
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(self.latest_batch().accepted)
        self.assertEqual(self.latest_batch().delivery_state, 'none')

    def test_absent_buyer_and_other_buyer_are_isolated(self):
        first, _ = self.make_access()
        other, _ = self.make_access(email='other-bl01c@example.invalid')
        self.assertFalse(recover_email('absent@example.invalid', 'source-absent'))
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(recover_email(self.email, 'source-isolated'))
        self.assertEqual(drain_recovery_outbox(), 1)
        other.refresh_from_db()
        self.assertEqual(other.token_generation, 1)
        self.assertNotIn(str(other.public_id), mail.outbox[0].body)
        self.assertIn(str(first.public_id), mail.outbox[0].body)

    def test_active_reservations_do_not_exhaust_the_right_permanently(self):
        access, _ = self.make_access()
        for _ in range(3):
            DeliveryDownloadAttempt.objects.create(access=access)
        self.assertEqual(download_counts(access).remaining, 3)
        self.assertTrue(recover_email(self.email, 'source-reserved'))
        self.assertEqual(drain_recovery_outbox(), 1)
        self.assertIn('Descargas restantes: 3', mail.outbox[0].body)

    def test_expired_right_has_no_mail_or_rotation(self):
        access, _ = self.make_access()
        with patch('store.delivery_services.timezone.now',
                   return_value=access.entitlement.expires_at):
            self.assertFalse(recover_email(self.email, 'source-expired'))
        access.refresh_from_db()
        self.assertEqual(access.token_generation, 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_source_limit_counts_requests_not_rights(self):
        first, _ = self.make_access()
        second, _ = self.make_access()
        for index in range(10):
            self.assertFalse(recover_email(f'unknown-{index}@example.invalid',
                                           'shared-source'))
        self.assertFalse(recover_email(self.email, 'shared-source'))
        self.assertEqual(DeliveryRecoveryRequest.objects.count(), 11)
        self.assertEqual(DeliveryRecoveryItem.objects.count(), 0)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.token_generation, second.token_generation), (1, 1))

    def test_more_than_twenty_delayed_or_claimed_batches_do_not_starve_ready(self):
        now = timezone.now()
        for index in range(22):
            DeliveryRecoveryRequest.objects.create(
                email_sha256=f'{index:064x}', source_sha256='a' * 64,
                accepted=True, delivery_state=('pending' if index % 2 else 'sending'),
                send_attempts=2, last_attempt_at=now,
                last_result_code='smtp_rejected')
        first, _ = self.make_access()
        second, _ = self.make_access(email='other-ready@example.invalid')
        self.assertTrue(recover_email(self.email, 'source-ready-first'))
        self.assertTrue(recover_email('other-ready@example.invalid', 'source-ready-second'))
        self.assertEqual(drain_recovery_outbox(limit=1), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(drain_recovery_outbox(limit=1), 1)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(drain_recovery_outbox(limit=1), 0)
        self.assertEqual(DeliveryRecoveryRequest.objects.filter(
            delivery_state='sent').count(), 2)
        self.assertEqual(DeliveryRecoveryRequest.objects.filter(
            delivery_state__in=('pending', 'sending')).count(), 22)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.token_generation, second.token_generation), (2, 2))

    def test_granted_right_without_access_is_materialized_for_recovery(self):
        right, _ = self.make_access(create_access=False)
        self.assertFalse(DeliveryAccess.objects.filter(entitlement=right).exists())
        self.assertTrue(recover_email(self.email.upper(), 'source-without-access'))
        access = DeliveryAccess.objects.get(entitlement=right)
        self.assertEqual((access.email, access.token_generation,
                          access.emailed_generation), (self.email, 2, 0))
        self.assertEqual(self.latest_batch().items.get().access_id, access.pk)
        self.assertFalse(send_delivery_notice(access))
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(drain_recovery_outbox(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(f'Referencia de compra: {format_commercial_reference(right.order.public_id)}', mail.outbox[0].body)
        self.assertEqual(DeliveryEntitlement.objects.filter(order=right.order).count(), 1)

    def test_worker_initial_notice_races_with_recovery_without_individual_gen_two(self):
        right, _ = self.make_access(create_access=False)
        barrier = Barrier(2)

        def initial():
            try:
                barrier.wait(timeout=10)
                return send_delivery_notice(ensure_access(right))
            finally:
                connections.close_all()

        def recovery():
            try:
                barrier.wait(timeout=10)
                return recover_email(self.email, 'source-race-initial')
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(initial), pool.submit(recovery)]
            self.assertTrue(futures[1].result())
            futures[0].result()
        access = DeliveryAccess.objects.get(entitlement=right)
        self.assertEqual(access.token_generation, 2)
        self.assertEqual(drain_recovery_outbox(), 1)
        subjects = [message.subject for message in mail.outbox]
        self.assertEqual(sum('Recuperación' in subject for subject in subjects), 1)
        self.assertLessEqual(sum('Acceso a tu producto' in subject for subject in subjects), 1)
        self.assertFalse(send_delivery_notice(access))

    def test_download_and_recovery_race_preserves_quota(self):
        access, _ = self.make_access()
        right = access.entitlement
        original_limit = right.download_limit
        original_expiry = right.expires_at
        barrier = Barrier(2)

        def download():
            try:
                barrier.wait(timeout=10)
                version, attempt = begin_download(access)
                return len(b''.join(stream_private_version(version, attempt)))
            finally:
                connections.close_all()

        def recovery():
            try:
                barrier.wait(timeout=10)
                return recover_email(self.email, 'source-race-download')
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(download), pool.submit(recovery)]
            self.assertGreater(futures[0].result(), 0)
            self.assertTrue(futures[1].result())
        access.refresh_from_db()
        right.refresh_from_db()
        self.assertEqual((completed_count(access), download_counts(access).remaining), (1, 2))
        self.assertEqual((right.download_limit, right.expires_at),
                         (original_limit, original_expiry))
        self.assertEqual(drain_recovery_outbox(), 1)
        self.assertIn('Descargas restantes: 2', mail.outbox[0].body)

    def test_smtp_uncertain_and_durable_worker_retry(self):
        access, _ = self.make_access()
        self.assertTrue(recover_email(self.email, 'source-smtp'))
        with patch('store.delivery_services.send_mail',
                   side_effect=smtplib.SMTPServerDisconnected('synthetic')):
            self.assertEqual(drain_recovery_outbox(), 0)
        batch = self.latest_batch()
        self.assertEqual((batch.delivery_state, batch.last_result_code,
                          batch.send_attempts), ('pending', 'smtp_outcome_uncertain', 1))
        self.assertEqual(len(mail.outbox), 0)
        generation = DeliveryRecoveryItem.objects.get(request=batch).generation
        DeliveryRecoveryRequest.objects.filter(pk=batch.pk).update(
            last_attempt_at=timezone.now() - timedelta(minutes=10))
        connections.close_all()  # El worker reconstruye desde PostgreSQL, no desde memoria.
        self.assertEqual(drain_recovery_outbox(), 1)
        batch.refresh_from_db()
        access.refresh_from_db()
        self.assertEqual((batch.delivery_state, batch.send_attempts), ('sent', 2))
        self.assertEqual((access.token_generation, access.emailed_generation),
                         (generation, generation))
        self.assertEqual(len(mail.outbox), 1)

    def test_confirmed_smtp_rejection_is_distinguished(self):
        self.make_access()
        self.assertTrue(recover_email(self.email, 'source-rejected'))
        with patch('store.delivery_services.send_mail',
                   side_effect=smtplib.SMTPRecipientsRefused({})):
            self.assertEqual(drain_recovery_outbox(), 0)
        batch = self.latest_batch()
        self.assertEqual((batch.delivery_state, batch.last_result_code),
                         ('pending', 'smtp_rejected'))
        self.assertEqual(len(mail.outbox), 0)

    def test_new_request_supersedes_unsent_generation(self):
        access, _ = self.make_access()
        self.assertTrue(recover_email(self.email, 'source-first'))
        first = self.latest_batch()
        self.assertTrue(recover_email(self.email, 'source-second'))
        second = self.latest_batch()
        first.refresh_from_db()
        self.assertEqual((first.delivery_state, second.delivery_state),
                         ('superseded', 'pending'))
        self.assertFalse(send_recovery_notice(first.pk))
        self.assertTrue(send_recovery_notice(second.pk))
        access.refresh_from_db()
        self.assertEqual(access.token_generation, 3)
        self.assertEqual(DeliveryRecoveryItem.objects.get(request=second).generation, 3)
        self.assertEqual(len(mail.outbox), 1)

    def test_exhaustion_between_prepare_and_send_omits_link(self):
        first, _ = self.make_access()
        second, _ = self.make_access()
        self.assertTrue(recover_email(self.email, 'source-later-exhausted'))
        batch = self.latest_batch()
        self.complete(second, 3)
        self.assertTrue(send_recovery_notice(batch.pk))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(str(first.public_id), mail.outbox[0].body)
        self.assertNotIn(str(second.public_id), mail.outbox[0].body)

    def test_expiry_between_prepare_and_send_omits_link(self):
        access, _ = self.make_access()
        self.assertTrue(recover_email(self.email, 'source-later-expired'))
        batch = self.latest_batch()
        with patch('store.delivery_services.timezone.now',
                   return_value=access.entitlement.expires_at):
            self.assertFalse(send_recovery_notice(batch.pk))
        batch.refresh_from_db()
        self.assertEqual((batch.delivery_state, batch.last_result_code),
                         ('superseded', 'no_eligible_at_send'))
        self.assertEqual(len(mail.outbox), 0)

    def test_two_workers_claim_one_batch_once(self):
        self.make_access()
        self.assertTrue(recover_email(self.email, 'source-workers'))
        batch = self.latest_batch()
        barrier = Barrier(2)

        def worker(_):
            try:
                barrier.wait(timeout=10)
                return send_recovery_notice(batch.pk)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, range(2)))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(len(mail.outbox), 1)
        batch.refresh_from_db()
        self.assertEqual(batch.send_attempts, 1)

    def test_concurrent_requests_keep_limits_and_only_current_link(self):
        access, _ = self.make_access()
        barrier = Barrier(2)

        def request(index):
            try:
                barrier.wait(timeout=10)
                return recover_email(self.email, f'source-concurrent-{index}')
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(request, range(2))), [True, True])
        batches = list(DeliveryRecoveryRequest.objects.order_by('pk'))
        self.assertEqual([batch.delivery_state for batch in batches],
                         ['superseded', 'pending'])
        self.assertEqual(DeliveryRecoveryItem.objects.count(), 2)
        self.assertTrue(send_recovery_notice(batches[-1].pk))
        access.refresh_from_db()
        self.assertEqual(access.token_generation, 3)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(recover_email(self.email, 'source-third'))
        self.assertEqual(drain_recovery_outbox(), 1)
        self.assertFalse(recover_email(self.email, 'source-fourth'))
        access.refresh_from_db()
        self.assertEqual(access.token_generation, 4)
        self.assertEqual(DeliveryRecoveryRequest.objects.count(), 4)

    def test_http_post_queues_then_worker_sends_without_enumeration(self):
        first, _ = self.make_access()
        second, _ = self.make_access()
        client = Client(enforce_csrf_checks=True)
        url = reverse('store_recover')
        get_response = client.get(url)
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, 'name="csrfmiddlewaretoken"')
        self.assertEqual(client.post(url, {'email': self.email}).status_code, 403)
        token = client.cookies['csrftoken'].value
        with patch('store.delivery_services.send_mail',
                   side_effect=AssertionError('SMTP no debe ejecutarse en POST')):
            known = client.post(url, {'email': self.email}, HTTP_X_CSRFTOKEN=token)
        unknown = client.post(url, {'email': 'absent-bl01c@example.invalid'},
                              HTTP_X_CSRFTOKEN=token)
        invalid = client.post(url, {'email': 'invalid-email'}, HTTP_X_CSRFTOKEN=token)
        self.assertEqual((known.status_code, unknown.status_code,
                          invalid.status_code), (200, 200, 200))
        self.assertEqual(known.content, unknown.content)
        self.assertEqual(known.content, invalid.content)
        self.assertEqual(len(mail.outbox), 0)
        batch = DeliveryRecoveryRequest.objects.get(accepted=True)
        self.assertEqual((batch.delivery_state, batch.send_attempts), ('pending', 0))
        self.assertEqual(drain_recovery_outbox(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].body.count('Acceso: '), 2)
        self.assertIn(str(first.public_id), mail.outbox[0].body)
        self.assertIn(str(second.public_id), mail.outbox[0].body)
        self.assertEqual(DeliveryRecoveryRequest.objects.count(), 2)

    def test_0021_preserves_historical_request_and_purchase(self):
        access, _ = self.make_access()
        self.complete(access, 1)
        historical = DeliveryRecoveryRequest.objects.create(
            email_sha256='a' * 64, source_sha256='b' * 64, accepted=True)
        order = access.entitlement.order
        baseline = (order.state, order.buyer_email, order.file_revision_snapshot,
                    order.file_sha256_snapshot, access.entitlement.expires_at,
                    access.entitlement.download_limit, access.token_generation,
                    completed_count(access), historical.email_sha256, historical.accepted)
        try:
            call_command('migrate', 'store', '0020', verbosity=0, interactive=False)
            call_command('migrate', 'store', '0021', verbosity=0, interactive=False)
            order.refresh_from_db()
            access.entitlement.refresh_from_db()
            access.refresh_from_db()
            historical.refresh_from_db()
            self.assertEqual((order.state, order.buyer_email,
                order.file_revision_snapshot, order.file_sha256_snapshot,
                access.entitlement.expires_at, access.entitlement.download_limit,
                access.token_generation, completed_count(access),
                historical.email_sha256, historical.accepted), baseline)
            self.assertEqual((historical.delivery_state, historical.send_attempts,
                              historical.items.count()), ('none', 0, 0))
        finally:
            self.restore_store_leaf()

    def test_0021_reverse_refuses_prepared_batch(self):
        self.make_access()
        self.assertTrue(recover_email(self.email, 'source-reverse'))
        batch = self.latest_batch()
        try:
            with self.assertRaisesRegex(RuntimeError, 'no se puede descartar evidencia'):
                call_command('migrate', 'store', '0020', verbosity=0, interactive=False)
            self.assertEqual(DeliveryRecoveryItem.objects.filter(request=batch).count(), 1)
            with connection.cursor() as cursor:
                cursor.execute("SELECT name FROM django_migrations WHERE app='store' "
                               "AND name IN ('0021_recovery_outbox', "
                               "'0022_async_capture_evidence') ORDER BY name")
                self.assertEqual([row[0] for row in cursor.fetchall()],
                                 ['0021_recovery_outbox'])
                cursor.execute("SELECT column_name FROM information_schema.columns "
                               "WHERE table_name='store_financialverification' "
                               "AND column_name='charge_amount_captured'")
                self.assertIsNone(cursor.fetchone())
                cursor.execute("SELECT to_regclass('public.store_deliveryrecoveryitem')")
                self.assertIsNotNone(cursor.fetchone()[0])
        finally:
            self.restore_store_leaf()
