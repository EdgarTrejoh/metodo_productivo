"""Isolated TEST worker: provider requery and restricted PostgreSQL confirmation."""

import os
import time

import psycopg
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.models import F, Q
from django.utils import timezone
from datetime import timedelta

from store.delivery_services import (drain_recovery_outbox, ensure_access,
                                     send_delivery_notice)
from store.checkout_closure import (close_unpaid_test_order,
                                    investigate_late_test_payment)
from store.financial_services import reconcile_test_payment
from store.financial_investigations import process_investigation
from store.financial_policy import BLOCKING_LATE_PAYMENT_REASONS
from store.models import (CheckoutRequest, DeliveryEntitlement, FinancialInvestigation,
                          Order, PaymentProviderEvent)
from store.stripe_test_provider import StripeTestProvider


class Command(BaseCommand):
    help = 'Concilia Checkout Stripe TEST con el rol financiero aislado.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **options):
        if (settings.DJANGO_ENV not in ('local', 'staging') or not settings.STRIPE_TEST_ADAPTER_ENABLED
                or os.getenv('PGDATABASE') != settings.STORE_FINANCE_DATABASE):
            raise CommandError('El trabajador solo puede operar en la integración TEST aislada.')
        with connection.cursor() as cursor:
            cursor.execute('SELECT current_user')
            if cursor.fetchone()[0] != 'mpint02_web':
                raise CommandError('La conexión ORM requiere el rol web limitado.')
        if os.getenv('PGFINANCEUSER') != 'mpint02_finance' or not os.getenv('PGFINANCEPASSWORD'):
            raise CommandError('Falta el rol financiero aislado.')
        provider = StripeTestProvider.from_environment()
        finance = psycopg.connect(host=os.getenv('PGHOST', 'db'), port=os.getenv('PGPORT', '5432'),
            dbname=os.environ['PGDATABASE'], user=os.environ['PGFINANCEUSER'],
            password=os.environ['PGFINANCEPASSWORD'], autocommit=True)
        try:
            with finance.cursor() as cursor:
                cursor.execute("SELECT current_user, pg_has_role(current_user, 'mp_b03d_executor_test', 'member')")
                role, member = cursor.fetchone()
                if role != 'mpint02_finance' or not member:
                    raise CommandError('La conexión financiera carece del rol esperado.')
            while True:
                self._cycle(provider, finance)
                if options['once']:
                    break
                time.sleep(15)
        finally:
            finance.close()

    def _cycle(self, provider, finance):
        cutoff = timezone.now() - timedelta(minutes=1)
        cases = FinancialInvestigation.objects.filter(kind='investigate').filter(
            Q(state='requested') | Q(state='pending', claimed_at__lt=cutoff) |
            Q(state='claimed', lease_until__lt=timezone.now())).order_by('pk')[:20]
        for case_id in cases.values_list('pk', flat=True):
            try:
                process_investigation(case_id, provider=provider, finance_connection=finance)
            except Exception as exc:
                self.stderr.write('test_investigation_error=' + type(exc).__name__)
                finance.rollback()
        candidates = {}
        events = PaymentProviderEvent.objects.filter(
            environment='test', state__in=(PaymentProviderEvent.State.PENDING,
                                           PaymentProviderEvent.State.CONTRADICTION),
            event_type__in=('checkout.session.completed', 'checkout.session.async_payment_succeeded'),
            order__state=Order.State.AWAITING_PAYMENT).exclude(order__financial_investigations__kind='hold',
                order__financial_investigations__hold_active=True).order_by('pk')[:20]
        for event in events:
            candidates[event.order_id] = event.pk
        requests = CheckoutRequest.objects.filter(
            state=CheckoutRequest.State.BOUND, attempt__order__state=Order.State.AWAITING_PAYMENT,
            attempt__order__environment='test').exclude(
                attempt__order__financial_investigations__kind='hold',
                attempt__order__financial_investigations__hold_active=True
            ).select_related('attempt').order_by('pk')[:20]
        for item in requests:
            candidates.setdefault(item.attempt.order_id, None)
        applied = 0
        pending = 0
        for order_id, event_id in candidates.items():
            try:
                if event_id is None:
                    bound = CheckoutRequest.objects.get(attempt__order_id=order_id,
                        state=CheckoutRequest.State.BOUND)
                    session = provider.get_session(bound.session_id)
                    if session.status == 'expired' and session.payment_status == 'unpaid':
                        close_unpaid_test_order(order_id=order_id, provider=provider,
                            finance_connection=finance)
                        continue
                    if session.status != 'complete' or session.payment_status != 'paid':
                        pending += 1
                        continue
                result = reconcile_test_payment(order_id=order_id, provider=provider,
                    finance_connection=finance, provider_event_id=event_id)
            except Exception as exc:
                # No se registran datos del proveedor ni credenciales. El ciclo siguiente reintenta.
                self.stderr.write('test_reconciliation_error=' + type(exc).__name__)
                finance.rollback()
                continue
            if result.state == 'applied':
                applied += 1
            else:
                pending += 1
        if candidates:
            self.stdout.write(f'test_reconciliation_applied={applied} pending={pending}')
        paid_events = PaymentProviderEvent.objects.filter(
            environment='test', state=PaymentProviderEvent.State.PENDING,
            event_type__in=('checkout.session.completed',
                            'checkout.session.async_payment_succeeded'),
            order__state=Order.State.PAID).filter(
            Q(retry_count=0) | Q(last_attempt_at__lt=cutoff)
            ).order_by('retry_count', 'last_attempt_at', 'pk')[:20]
        for event_id, order_id in paid_events.values_list('pk', 'order_id'):
            try:
                reconcile_test_payment(order_id=order_id, provider=provider,
                    finance_connection=finance, provider_event_id=event_id)
            except Exception as exc:
                self.stderr.write('test_paid_late_event_error=' + type(exc).__name__)
                finance.rollback()
            finally:
                PaymentProviderEvent.objects.filter(
                    pk=event_id, state=PaymentProviderEvent.State.PENDING).update(
                    last_attempt_at=timezone.now(), retry_count=F('retry_count') + 1)
        late_events = PaymentProviderEvent.objects.filter(
            environment='test', state__in=(PaymentProviderEvent.State.PENDING,
                                           PaymentProviderEvent.State.CONTRADICTION),
            event_type__in=('checkout.session.completed',
                            'checkout.session.async_payment_succeeded'),
            order__state=Order.State.CLOSED_UNPAID).filter(
            Q(retry_count=0) | Q(last_attempt_at__lt=timezone.now()-timedelta(minutes=1))
            ).exclude(
            investigations__kind='incident',
            investigations__reason_code__in=BLOCKING_LATE_PAYMENT_REASONS).order_by(
                'retry_count', 'last_attempt_at', 'pk')[:20]
        for event_id in late_events.values_list('pk', flat=True):
            try:
                investigate_late_test_payment(event_id=event_id, provider=provider,
                    finance_connection=finance)
            except Exception as exc:
                self.stderr.write('test_late_payment_error=' + type(exc).__name__)
                finance.rollback()
            finally:
                PaymentProviderEvent.objects.filter(pk=event_id).update(
                    last_attempt_at=timezone.now(), retry_count=F('retry_count') + 1)
        for entitlement in DeliveryEntitlement.objects.filter(environment='test',
                status=DeliveryEntitlement.Status.ACTIVE).select_related('order').order_by('pk')[:20]:
            try:
                access = ensure_access(entitlement)
                send_delivery_notice(access)
            except Exception as exc:
                self.stderr.write('test_delivery_notice_error=' + type(exc).__name__)
        try:
            drain_recovery_outbox()
        except Exception as exc:
            self.stderr.write('test_recovery_notice_error=' + type(exc).__name__)
