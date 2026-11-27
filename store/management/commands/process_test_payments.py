"""Isolated TEST worker: provider requery and restricted PostgreSQL confirmation."""

import os
import time

import psycopg
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from store.delivery_services import (drain_recovery_outbox, ensure_access,
                                     send_delivery_notice)
from store.financial_services import reconcile_test_payment
from store.models import CheckoutRequest, DeliveryEntitlement, Order, PaymentProviderEvent
from store.stripe_test_provider import StripeTestProvider


class Command(BaseCommand):
    help = 'Concilia Checkout Stripe TEST con el rol financiero aislado.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **options):
        if (settings.DJANGO_ENV != 'local' or not settings.STRIPE_TEST_ADAPTER_ENABLED
                or os.getenv('PGDATABASE') != 'mp_int_02_integration'):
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
        candidates = {}
        events = PaymentProviderEvent.objects.filter(
            environment='test', state=PaymentProviderEvent.State.PENDING,
            event_type__in=('checkout.session.completed', 'checkout.session.async_payment_succeeded'),
            order__isnull=False).order_by('pk')[:20]
        for event in events:
            candidates[event.order_id] = event.pk
        requests = CheckoutRequest.objects.filter(
            state=CheckoutRequest.State.BOUND, attempt__order__state=Order.State.AWAITING_PAYMENT,
            attempt__order__environment='test').select_related('attempt').order_by('pk')[:20]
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
