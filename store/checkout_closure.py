"""Authenticated TEST requery followed by restricted, atomic unpaid closure."""

import hashlib
import uuid
from dataclasses import dataclass
from django.utils import timezone

from store.financial_provider import ProviderEvidenceIncomplete, ProviderUnavailable
from store.financial_policy import (LATE_PAYMENT_CONFIRMED,
    LATE_PAYMENT_CONTRADICTORY, LATE_PAYMENT_PARTIAL)
from store.financial_services import FinancialConflict, _provider_facts
from store.models import CheckoutRequest, Order, PaymentAttempt, PaymentProviderEvent


@dataclass(frozen=True)
class ClosureResult:
    state: str
    reason: str = ''
    evidence_id: int | None = None


def close_unpaid_test_order(*, order_id, provider, finance_connection):
    """A provider query is performed outside DB locks; SQL rechecks before closure."""
    order = Order.objects.get(pk=order_id)
    if order.state == Order.State.CLOSED_UNPAID:
        return ClosureResult('closed', 'already_closed')
    if order.state != Order.State.AWAITING_PAYMENT or order.environment != 'test':
        return ClosureResult('review', 'order_not_open')
    attempt = PaymentAttempt.objects.get(order=order, state=PaymentAttempt.State.SESSION_OPEN)
    request = CheckoutRequest.objects.get(attempt=attempt, state=CheckoutRequest.State.BOUND)
    if not request.session_id or request.session_id != attempt.checkout_session_id:
        return ClosureResult('review', 'session_binding_mismatch')
    checked_at = timezone.now()
    try:
        session = provider.get_session(request.session_id)
        if session is None:
            return ClosureResult('pending', 'session_unknown')
        lines = provider.get_all_lines(session.id)
    except (ProviderUnavailable, ProviderEvidenceIncomplete):
        return ClosureResult('pending', 'provider_unavailable')
    except (KeyError, ValueError, AttributeError):
        return ClosureResult('review', 'provider_response_incomplete')
    if (provider.account_id != attempt.provider_account_id
            or provider.environment != 'test'
            or session.id != request.session_id
            or session.account_id != attempt.provider_account_id
            or session.environment != order.environment
            or session.client_reference_id != str(order.public_id)
            or session.operation_id != str(attempt.operation_id)
            or session.mode != 'payment'
            or session.amount_total != order.amount_minor
            or session.currency.upper() != order.currency
            or any((session.amount_discount, session.amount_tax, session.amount_shipping))
            or len(lines) != 1 or lines[0].quantity != 1
            or lines[0].price_id != order.stripe_price_id_snapshot
            or lines[0].product_id != order.stripe_product_id_snapshot
            or lines[0].amount_total != order.amount_minor
            or lines[0].currency.upper() != order.currency):
        return ClosureResult('review', 'provider_purchase_mismatch')
    if session.status != 'expired' or session.payment_status != 'unpaid':
        return ClosureResult('pending', 'session_not_terminal_unpaid')
    def persist(presence, reason, *, intent=None, charges=(), scanned=False,
                review=False, close=False):
        charge_digest = (hashlib.sha256('|'.join(sorted(
            f'{c.id}:{c.payment_intent_id}:{c.captured}:{c.amount_captured}:'
            f'{c.amount_refunded}:{c.disputed}' for c in charges)).encode()).hexdigest()
            if scanned else '')
        facts = (order.pk, attempt.pk, request.pk, attempt.provider_account_id,
            order.environment, session.id, session.status, session.payment_status,
            presence, intent.id if intent else session.payment_intent_id,
            intent.status if intent else '', intent.amount if intent else None,
            intent.amount_received if intent else None,
            intent.amount_capturable if intent else None,
            intent.currency.upper() if intent else '', scanned,
            len(charges) if scanned else None, charge_digest, order.amount_minor,
            order.currency, order.stripe_price_id_snapshot,
            order.stripe_product_id_snapshot, 1, reason,
            'review' if review else 'observed')
        observation_window = int(checked_at.timestamp()) // 300
        source_key = uuid.uuid5(uuid.NAMESPACE_URL,
            'bl02b-observation|' + '|'.join(str(value) for value in facts)
            + f'|window:{observation_window}')
        try:
            with finance_connection.transaction():
                with finance_connection.cursor() as cursor:
                    cursor.execute('SELECT public.store_bl02b_record('
                        '%s::uuid,%s::bigint,%s::bigint,%s::bigint,'
                        '%s,%s,%s,%s,%s,%s,%s,%s,%s::bigint,%s::bigint,%s::bigint,'
                        '%s,%s::boolean,%s::integer,%s,%s::bigint,%s,%s,%s,%s::integer,%s,%s,%s::timestamptz)',
                        (str(source_key), *facts, checked_at))
                    evidence_id = cursor.fetchone()[0]
                    if close:
                        cursor.execute('SELECT public.store_bl02b_close(%s::bigint)',
                                       (evidence_id,))
                        cursor.fetchone()
        except Exception:
            finance_connection.rollback()
            raise
        return ClosureResult('closed' if close else 'review' if review else 'pending',
                             reason, evidence_id)
    presence = session.payment_intent_presence
    intent = None
    charges = ()
    if presence == 'unknown':
        return persist('unknown', 'payment_intent_unknown')
    if presence == 'absent':
        if session.payment_intent_id:
            return persist('unknown', 'payment_intent_presence_mismatch', review=True)
        return persist('absent', 'provider_expired_unpaid', close=True)
    if presence != 'present' or not session.payment_intent_id:
        return persist('incomplete', 'payment_intent_presence_mismatch')
    try:
        intent = provider.get_intent(session.payment_intent_id)
    except ProviderUnavailable:
        return persist('error', 'provider_unavailable')
    except (KeyError, ValueError, AttributeError):
        return persist('incomplete', 'provider_response_incomplete')
    if (intent.id != session.payment_intent_id
            or intent.account_id != attempt.provider_account_id
            or intent.environment != order.environment
            or intent.amount != order.amount_minor
            or intent.currency.upper() != order.currency):
        return persist('unknown', 'payment_intent_not_proven_unpaid',
                       intent=intent, review=True)
    if intent.status != 'canceled':
        return persist('unknown', 'payment_intent_not_canceled', intent=intent,
                       review=intent.amount_received > 0)
    try:
        charges = provider.get_charges_for_intent(intent.id)
        success_events = provider.find_success_events(intent.id)
    except ProviderEvidenceIncomplete:
        return persist('incomplete', 'charge_evidence_incomplete', intent=intent)
    except ProviderUnavailable:
        return persist('error', 'provider_unavailable', intent=intent)
    except (KeyError, ValueError, AttributeError):
        return persist('incomplete', 'provider_response_incomplete', intent=intent)
    contradictory = (intent.amount_received != 0 or intent.amount_capturable != 0
        or bool(success_events)
        or any(c.payment_intent_id != intent.id
               or c.account_id != attempt.provider_account_id
               or c.environment != order.environment
               or c.currency.upper() != order.currency
               or c.captured or c.amount_captured != 0
               or c.amount_refunded != 0 or c.disputed for c in charges))
    if contradictory:
        return persist('canceled', 'payment_intent_not_proven_unpaid',
                       intent=intent, charges=charges, scanned=True, review=True)
    return persist('canceled', 'provider_expired_unpaid',
                   intent=intent, charges=charges, scanned=True, close=True)


def investigate_late_test_payment(*, event_id=None, order_id=None, provider,
                                  finance_connection):
    """Record a priority incident after authenticated requery; never grant or reopen."""
    if event_id is not None:
        event = PaymentProviderEvent.objects.select_related('order', 'attempt').get(pk=event_id)
        if (event.state not in (PaymentProviderEvent.State.PENDING,
                                PaymentProviderEvent.State.CONTRADICTION) or not event.order_id
                or not event.attempt_id or event.order.state != Order.State.CLOSED_UNPAID
                or (order_id is not None and event.order_id != order_id)):
            return ClosureResult('review', 'event_not_eligible')
        order, attempt = event.order, event.attempt
    else:
        if order_id is None:
            raise ValueError('order_id_required')
        event = None
        order = Order.objects.get(pk=order_id)
        if order.state != Order.State.CLOSED_UNPAID:
            return ClosureResult('review', 'order_not_closed')
        attempt = PaymentAttempt.objects.get(order=order, state=PaymentAttempt.State.EXPIRED)
    request = CheckoutRequest.objects.get(attempt=attempt, state=CheckoutRequest.State.BOUND)
    try:
        session, intent, line, success_event, issue, charge = _provider_facts(
            order, attempt, request, provider)
    except ProviderUnavailable:
        return ClosureResult('pending', 'provider_unavailable')
    except (FinancialConflict, KeyError, ValueError, AttributeError):
        return ClosureResult('review', 'late_payment_evidence_inconsistent')
    if (session.status != 'complete' or session.payment_status != 'paid'
            or intent.status != 'succeeded'):
        return ClosureResult('review', issue or 'payment_not_observed')
    reason = (LATE_PAYMENT_CONFIRMED if not issue and success_event is not None
              else LATE_PAYMENT_PARTIAL if issue in (
                  'charge_unavailable', 'charge_incomplete',
                  'capture_evidence_incomplete', 'missing_success_event')
              else LATE_PAYMENT_CONTRADICTORY)
    digest = hashlib.sha256('|'.join((
        session.id, intent.id, success_event.id if success_event else '',
        str(order.amount_minor),
        order.currency, line.price_id, line.product_id, charge.id if charge else '',
        reason, issue,
    )).encode()).hexdigest()
    source_key = uuid.uuid5(uuid.NAMESPACE_URL,
        f'bl02b-late|{order.pk}|{attempt.pk}|{event.pk if event else "requery"}|{digest}')
    try:
        with finance_connection.transaction():
            with finance_connection.cursor() as cursor:
                cursor.execute('SELECT public.store_bl02b_late_payment('
                    '%s::uuid,%s::bigint,%s::bigint,%s::bigint,%s,%s,%s,%s,%s::bigint,%s,%s,%s,%s,%s)',
                    (str(source_key), order.pk, attempt.pk, event.pk if event else None,
                     session.id, intent.id,
                     attempt.provider_account_id, order.environment, order.amount_minor,
                     order.currency, line.price_id, line.product_id, digest, reason))
                case_id = cursor.fetchone()[0]
    except Exception:
        finance_connection.rollback()
        raise
    return ClosureResult('review', reason, case_id)
